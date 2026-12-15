"""Pure translation from grounded coordinate artifacts to the search document contract.

This never calls publish_source or replaces a volume. NDL coordinate rules are
identified separately from LangExtract, even though both use the same fields.
"""
from .langextract.publication import extracted_senses, public_citations, record_forms
from .provisional import public_detail
from .providers import safe_url
from .storage import canonical, digest


def preview_item(entry, page, identity, *, printed=False):
    source = page["source"]
    pid = source["external_id"]
    if (entry["source_id"] != pid or entry["page"] != page["page"] or not entry["citations"]
            or entry["ocr_status"] != "uncorrected" or entry["status"] != "machine_extracted"):
        raise ValueError("Mismatched OCR entry")
    ranges = {}
    for c in entry["citations"]:
        a, b = c["start"], c["end"]
        if (c["page_id"] != page["id"] or c["page"] != entry["page"]
                or not 0 <= a < b <= len(page["raw_text"])
                or page["raw_text"][a:b] != c["quote"]
                or c.get("canvas_id", page["iiif_canvas_id"]) != page["iiif_canvas_id"]
                or c.get("source_url", page["source_url"]) != page["source_url"]
                or not any(lo <= a < b <= hi and [x, y, r-x, z-y] == c["bbox"]
                           for lo, hi, x, y, r, z in page["line_regions"])
                or any(a < hi and lo < b for lo, hi in ranges)):
            raise ValueError(f"Unverified source segment: {entry['id']}")
        ranges[a, b] = dict(source_id=pid, volume=entry.get("volume", page["volume"]),
                            page=entry["page"], raw_text=c["quote"], char_start=a, char_end=b,
                            source_url=page["source_url"], iiif_canvas_id=page["iiif_canvas_id"],
                            image_region=c["bbox"])
    if printed:
        # Same ID, original text and sense projection used for provisional v5 entries.
        card = dict(source, id=pid, rights=dict(label=source["rights"], url=safe_url(source["rights_url"])))
        detail = public_detail(entry, card, identity)
        fields = {k: [dict(text=entry[k])] for k in ("headword", "reading")}
        record = dict(fields=fields)
        detail["forms"] = record_forms(record, "printed")
        return dict(detail=detail, record=record)

    fields = {}
    for name, values in entry["fields"].items():
        if not values:
            continue
        fields[name] = []
        for v in values:
            parts = v["source_segments"]
            if not parts or any(s["page_id"] != page["id"] for s in parts):
                raise ValueError("Missing field evidence")
            segments = [ranges[s["char_start"], s["char_end"]] for s in parts]
            if "".join(s["raw_text"] for s in segments) != v["text"]:
                raise ValueError("Field quote differs from OCR")
            fields[name].append(dict(text=v["text"], source_segments=segments))
    if ([v["text"] for v in fields["headword"]] != [entry["headword"]]
            or [v["text"] for v in fields.get("reading", [])] != ([entry["reading"]] if entry["reading"] else [])
            or [v["text"] for v in fields.get("definition", [])] !=
               [s["definition_original"] for s in entry["senses"]]):
        raise ValueError("Field binding mismatch")
    record = dict(fields=fields)
    key = entry["id"]
    identifier = str(int(digest(key.encode())[:15], 16))
    evidence = dict(source_entry_key=key, record_sha256=digest(canonical(entry)), run_id=identity,
                    import_id=identity, engine="NDL-coordinate", engine_version=entry["parser_version"],
                    provider="local", model="coordinate-rules", model_versions=[], prompt_version="",
                    review_status="provisional", definition_status="extracted" if entry["senses"] else "not_extracted",
                    raw_text=entry["original_text"], citations=public_citations(ranges.values(), source),
                    input_hashes=[dict(page=entry["page"], sha256=page["input_sha256"])],
                    fields=[dict(name=name, values=[dict(text=v["text"], citations=public_citations(
                        v["source_segments"], source)) for v in values]) for name, values in fields.items()])
    for k in ("heading_method", "image_sha256", "red_mark"):
        if k in entry:
            evidence[k] = entry[k]
    detail = dict(id=identifier, headword=entry["headword"], reading=entry["reading"] or None,
                  part_of_speech=None, original_text=entry["original_text"], extraction_id=key,
                  artifact_id=identity, publication_status="provisional", forms=record_forms(record, "early"),
                  examples=[], senses=extracted_senses(record, source), machine_extraction=evidence)
    for i, value in enumerate(fields.get("examples", [])):
        citations = public_citations(value["source_segments"], source)
        detail["examples"].append(dict(id=str(int(digest(f"{key}:example:{i}".encode())[:15], 16)),
                                       lexeme_id=identifier, sense_id=None, quote=value["text"],
                                       source_url=citations[0]["source_url"], citations=citations,
                                       review_status="provisional"))
    return dict(record=record, detail=detail)
