"""Find published entries that already cite selected Dainihon OCR ranges."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from time import perf_counter

from kokusho_etl.storage import canonical, digest, save_immutable
from scripts.index_dainihon_anchors import SOURCES
from scripts.verify_published_search import json_argument


def selected_ranges(rows, packet=None):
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
        for kind, citations in (
            ("heading", [heading]),
            ("draft", (row.get("entry_citations") or []) + (row.get("citations") or [])),
        ):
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


def sql(ranges):
    return f"""
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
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
    WHERE c.cited_pages @> jsonb_build_array(w.page)
       OR c.cited_pages @> jsonb_build_array(w.page::text)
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
ROLLBACK;
"""


def run(selection, output, packet=None):
    start = perf_counter()
    raw = selection.read_bytes()
    rows = json.loads(raw)
    packet_data = packet.read_bytes() if packet else None
    ranges = selected_ranges(rows, json.loads(packet_data) if packet_data else None)
    command = [
        "docker", "--context", os.environ.get("DOCKER_CONTEXT", "colima"), "exec", "-i",
        "kojimaru-db-1", "psql", "-XAtq", "-U", "postgres", "-d", "kokusho", "-v", "ON_ERROR_STOP=1",
    ]
    matches = json.loads(subprocess.run(command, input=sql(ranges), text=True, stdout=subprocess.PIPE,
                                        check=True).stdout)
    result = dict(selection_sha256=digest(raw), packet_sha256=digest(packet_data) if packet_data else None,
                  candidates=len(rows), checked_ranges=len(ranges),
                  candidates_with_owners=len({r["key"] for r in matches["matches"] if r["kind"] != "window"}),
                  windows_with_owners=len({r["key"] for r in matches["matches"] if r["kind"] == "window"}),
                  elapsed_seconds=perf_counter() - start, **matches)
    save_immutable(output, canonical(result))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("selection", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--packet", type=Path)
    stats = run(**vars(parser.parse_args()))
    print(f"{stats['candidates_with_owners']}/{stats['candidates']} candidates with overlaps, "
          f"{stats['windows_with_owners']} surrounding windows with overlaps, "
          f"{len(stats['stale'])} stale spans, {stats['elapsed_seconds']:.3f}s")
