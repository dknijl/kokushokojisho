"""Find published entries that already cite selected Dainihon OCR ranges."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from time import perf_counter

from kokusho_etl.storage import canonical, digest, save_immutable
from scripts.editorial_citation_index import AVAILABLE
from scripts.index_dainihon_anchors import SOURCES
from scripts.verify_published_search import json_argument


def selected_ranges(rows, packet=None, *, anchors_only=False):
    ranges = {}
    ids = set()
    for row in rows:
        key, source, page = row["id"], row["source_id"], row["page"]
        if key in ids or source not in SOURCES:
            raise ValueError(f"Unexpected Dainihon candidate: {key}")
        ids.add(key)
        location, = row["geometry"]["locations"]
        if location["candidate_ids"] != [key]:
            raise ValueError(f"Different heading candidate: {key}")
        heading = location["citation"]
        if heading["page"] != page:
            raise ValueError(f"Different heading page: {key}")
        sources = [("heading", [heading])]
        if not anchors_only:
            sources.append(("draft", (row.get("entry_citations") or []) + (row.get("citations") or [])))
        for kind, citations in sources:
            for cite in citations:
                start, end, quote = cite.get("start"), cite.get("end"), cite.get("quote")
                if type(start) is not int or type(end) is not int or not 0 <= start < end or not quote:
                    if kind == "heading":
                        raise ValueError(f"Missing heading OCR range: {key}")
                    continue
                token = (key, source, cite["page"], start, end, quote)
                ranges.setdefault(token, kind)
    if packet is not None:
        cards = {card["key"]: card for card in packet}
        if len(cards) != len(packet) or cards.keys() != ids:
            raise ValueError("Dainihon packet and selection differ")
        for row in rows:
            key, source, page = row["id"], row["source_id"], row["page"]
            card = cards[key]
            if (card["source_id"], card["page"], card["ocr_sha256"]) != (
                source, page, row["geometry"]["source_page_sha256"]
            ):
                raise ValueError(f"Different Dainihon review window: {key}")
            for box in card["nearby"]:
                token = (key, source, page, box["a"], box["b"], box["quote"])
                if box["quote"] and 0 <= box["a"] < box["b"]:
                    ranges.setdefault(token, "window")
    if not ranges:
        raise ValueError("No Dainihon ranges selected")
    return [dict(key=k, source_id=s, page=p, a=a, b=b, quote=q, kind=kind)
            for (k, s, p, a, b, q), kind in sorted(ranges.items())]


def heading_owners_sql(anchors):
    """Probe the indexed identities derived from each candidate's printed position."""
    return f"""
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL jit=off;
SET LOCAL statement_timeout='45s';
WITH wanted AS MATERIALIZED (
  SELECT * FROM jsonb_to_recordset({json_argument(anchors)})
    a(key text,source_id text,page integer,a integer,b integer,quote text,bbox jsonb,page_hash text,image_key text)
), pages AS MATERIALIZED (
  SELECT p.source_id,p.page,p.raw_text,encode(sha256(convert_to(p.raw_text,'UTF8')),'hex') AS hash
  FROM published.ocr_pages p JOIN (SELECT DISTINCT source_id,page FROM wanted) w USING (source_id,page)
), checked AS MATERIALIZED (
  SELECT w.*,coalesce(p.hash=w.page_hash AND w.b<=length(p.raw_text)
                     AND substr(p.raw_text,w.a+1,w.b-w.a)=w.quote,false) AS pinned
  FROM wanted w LEFT JOIN pages p USING (source_id,page)
), wanted_pages AS MATERIALIZED (SELECT DISTINCT source_id,page FROM checked WHERE pinned),
entries AS MATERIALIZED (
  SELECT DISTINCT w.source_id,d.lexeme_id,d.detail
  FROM checked w CROSS JOIN LATERAL (
    SELECT e.lexeme_id,e.detail FROM published.entry_details e
    WHERE e.detail->>'extraction_id' IS NOT NULL
      AND e.detail->>'extraction_id' IN (w.key,w.image_key)
    OFFSET 0
  ) d JOIN published.entry_rank r ON r.lexeme_id=d.lexeme_id AND r.sources ? w.source_id
  WHERE w.pinned
), evidence AS (
  SELECT e.source_id,e.lexeme_id,e.detail->>'headword' AS title,
         e.detail->>'reading' AS reading,e.detail->>'extraction_id' AS extraction_id,
         (c.citation->>'page')::integer AS page,c.field,c.citation
  FROM entries e CROSS JOIN LATERAL (
    SELECT f->>'name' AS field,citation
    FROM jsonb_array_elements(coalesce(e.detail#>'{{machine_extraction,fields}}','[]'::jsonb)) f
    CROSS JOIN LATERAL jsonb_array_elements(f->'values') v
    CROSS JOIN LATERAL jsonb_array_elements(v->'citations') citation
    WHERE f->>'name' IN ('headword','reading')
    UNION ALL
    SELECT 'citation',citation FROM jsonb_array_elements(
         jsonb_path_query_array(e.detail,'$.senses[*].citations[*]')
         || coalesce(e.detail#>'{{machine_extraction,citations}}','[]'::jsonb)
         || coalesce(e.detail#>'{{headword_index,citations}}','[]'::jsonb)
         || coalesce(e.detail#>'{{source_transcription,citations}}','[]'::jsonb)) citation
  ) c
  WHERE c.citation->>'source_id'=e.source_id
), page_evidence AS MATERIALIZED (
  SELECT e.* FROM evidence e JOIN wanted_pages w USING (source_id,page)
), matches AS (
  SELECT DISTINCT w.key,w.source_id,w.page,e.lexeme_id::text AS existing_id,e.title,e.reading,
         e.extraction_id,e.field,
         (loc.exact_ocr AND e.citation->'bbox'=w.bbox) AS exact_anchor,
         e.citation->'bbox' AS existing_bbox
  FROM checked w JOIN page_evidence e USING (source_id,page)
  CROSS JOIN LATERAL (
    SELECT coalesce(bool_or(w.a<(s->>'char_end')::int AND (s->>'char_start')::int<w.b),false) AS overlaps,
           coalesce(bool_or(w.a=(s->>'char_start')::int AND w.b=(s->>'char_end')::int
                            AND w.quote=s->>'raw_text'),false) AS exact_ocr
    FROM jsonb_array_elements(CASE WHEN jsonb_typeof(e.citation->'ocr_ranges')='array'
      THEN e.citation->'ocr_ranges'
      ELSE jsonb_build_array(jsonb_build_object('char_start',e.citation->>'span_start',
            'char_end',e.citation->>'span_end','raw_text',e.citation->>'quote')) END) s
  ) loc
  WHERE w.pinned AND (loc.overlaps OR (e.citation->'ocr_ranges'='[]'::jsonb AND e.citation->'bbox'=w.bbox))
)
SELECT jsonb_build_object(
  'matches',coalesce((SELECT jsonb_agg(to_jsonb(m) ORDER BY key,existing_id,field,existing_bbox) FROM matches m),'[]'),
  'stale',coalesce((SELECT jsonb_agg(to_jsonb(c) ORDER BY key) FROM checked c WHERE NOT pinned),'[]'));
ROLLBACK;
"""


def owner_query(ranges, *, indexed=False):
    # Keep the page, source and span predicates identical on both paths. The
    # index narrows the candidates before any citation JSON is expanded.
    source_page = (
        "published.editorial_citation_keys(e.detail) && "
        "ARRAY[w.source_id || ':' || w.page::text, w.source_id || ':*'] AND"
        if indexed else ""
    )
    return f"""
WITH input AS MATERIALIZED (
  SELECT * FROM jsonb_to_recordset({json_argument(ranges)})
    t(key text,source_id text,page integer,a integer,b integer,quote text,kind text)
), checked AS MATERIALIZED (
  SELECT w.*,coalesce(w.b<=length(p.raw_text)
      AND substr(p.raw_text,w.a+1,w.b-w.a)=w.quote,false) AS pinned
  FROM input w LEFT JOIN published.ocr_pages p USING (source_id,page)
), pages AS (SELECT DISTINCT source_id,page FROM checked WHERE pinned),
owners AS MATERIALIZED (
  SELECT w.source_id,w.page,d.lexeme_id,d.detail FROM pages w
  CROSS JOIN LATERAL (
    SELECT e.lexeme_id,e.detail FROM published.entry_details e
    CROSS JOIN LATERAL (SELECT
        jsonb_path_query_array(e.detail,'$.senses[*].citations[*].page')
        || jsonb_path_query_array(e.detail,'$.machine_extraction.citations[*].page')
        || jsonb_path_query_array(e.detail,'$.headword_index.citations[*].page')
        || jsonb_path_query_array(e.detail,'$.source_transcription.citations[*].page') AS cited_pages) c
    WHERE {source_page} (c.cited_pages @> jsonb_build_array(w.page)
       OR c.cited_pages @> jsonb_build_array(w.page::text))
    OFFSET 0
  ) d JOIN published.entry_rank r ON r.lexeme_id=d.lexeme_id AND r.sources ? w.source_id
), citations AS MATERIALIZED (
  SELECT o.source_id,o.page,o.lexeme_id,o.detail->>'headword' AS title,
      o.detail->>'extraction_id' AS extraction_id,
      (span->>'char_start')::integer AS a,(span->>'char_end')::integer AS b
  FROM owners o CROSS JOIN LATERAL jsonb_array_elements(
      jsonb_path_query_array(o.detail,'$.senses[*].citations[*]')
      || coalesce(o.detail#>'{{machine_extraction,citations}}','[]'::jsonb)
      || coalesce(o.detail#>'{{headword_index,citations}}','[]'::jsonb)
      || coalesce(o.detail#>'{{source_transcription,citations}}','[]'::jsonb)) c
  CROSS JOIN LATERAL jsonb_array_elements(CASE
    WHEN jsonb_typeof(c->'ocr_ranges')='array' THEN c->'ocr_ranges'
    ELSE jsonb_build_array(jsonb_build_object('char_start',c->>'span_start','char_end',c->>'span_end')) END) span
  WHERE c->>'source_id'=o.source_id AND (c->>'page')::integer=o.page
), matches AS (
  SELECT DISTINCT w.key,w.source_id,w.page,w.kind,w.a,w.b,w.quote,
      c.lexeme_id::text AS existing_id,c.title,c.extraction_id
  FROM checked w JOIN citations c USING (source_id,page)
  WHERE w.pinned AND w.a<c.b AND c.a<w.b AND c.extraction_id IS DISTINCT FROM w.key
)
SELECT jsonb_build_object(
  'matches',coalesce((SELECT jsonb_agg(to_jsonb(m) ORDER BY key,page,a,existing_id) FROM matches m),'[]'),
  'stale',coalesce((SELECT jsonb_agg(to_jsonb(c) ORDER BY key,page,a) FROM checked c WHERE NOT pinned),'[]'));
"""


def sql(ranges):
    return (
        "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n"
        f"SELECT {AVAILABLE} AS citation_index\\gset\n"
        "\\if :citation_index\n"
        + owner_query(ranges, indexed=True)
        + "\\else\n"
        + owner_query(ranges)
        + "\\endif\nROLLBACK;\n"
    )


def run(selection, output, packet=None, anchors_only=False):
    start = perf_counter()
    if anchors_only and packet:
        raise ValueError("Review crops are not inputs to the heading anchor check")
    raw = selection.read_bytes()
    rows = json.loads(raw)
    packet_data = packet.read_bytes() if packet else None
    ranges = selected_ranges(rows, json.loads(packet_data) if packet_data else None, anchors_only=anchors_only)
    if anchors_only:
        geometry = {row['id']:row['geometry'] for row in rows}
        for r in ranges:
            location, = geometry[r['key']]['locations']
            r['bbox'] = location['citation']['bbox']
            r['page_hash'] = geometry[r['key']]['source_page_sha256']
            x, y, _, _ = r['bbox']
            r['image_key'] = f"dainihon:{r['source_id']}_{r['page']}:original:{round(x)}:{round(y)}"
    command = [
        "docker", "--context", os.environ.get("DOCKER_CONTEXT", "colima"), "exec", "-i",
        "kojimaru-db-1", "psql", "-XAtq", "-U", "postgres", "-d", "kokusho", "-v", "ON_ERROR_STOP=1",
    ]
    statement = heading_owners_sql(ranges) if anchors_only else sql(ranges)
    matches = json.loads(subprocess.run(command, input=statement, text=True, stdout=subprocess.PIPE,
                                        check=True).stdout)
    if anchors_only:
        matches['matches'] = [dict(r, kind='heading') for r in matches['matches']]
    result = dict(selection_sha256=digest(raw), packet_sha256=digest(packet_data) if packet_data else None,
                  candidates=len(rows), checked_ranges=len(ranges),
                  candidates_with_owners=len({r["key"] for r in matches["matches"] if r["kind"] != "window"}),
                  windows_with_owners=len({r["key"] for r in matches["matches"] if r["kind"] == "window"}),
                  elapsed_seconds=perf_counter() - start, **matches)
    if anchors_only:
        result['owner_scope'] = 'coordinate_entry_ids'
        result['exact_heading_claims'] = len({r['key'] for r in matches['matches']
                                             if r['field'] in ('headword','reading') and r['exact_anchor']})
    save_immutable(output, canonical(result))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--anchors-only", action='store_true', help="Check published entries with coordinate-derived IDs")
    stats = run(**vars(parser.parse_args()))
    print(f"{stats['candidates_with_owners']}/{stats['candidates']} candidates with overlaps, "
          f"{stats['windows_with_owners']} surrounding windows with overlaps, "
          f"{len(stats['stale'])} stale spans, {stats['elapsed_seconds']:.3f}s")
