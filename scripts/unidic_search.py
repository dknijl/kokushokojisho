"""Build and publish the historical UniDic cross-dictionary search index."""
import argparse
import csv
import hashlib
import json
import struct
import tempfile
import zipfile
from collections import defaultdict
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from .unidic import BASE, CREDIT, LICENSE, LOCK, ROOT, acquire, sha256
else:
    from unidic import BASE, CREDIT, LICENSE, LOCK, ROOT, acquire, sha256

SOURCE_ID = "9000000002"
VERSION = "2026.12"
OUTPUT = ROOT / "data/processed/unidic-202612.jsonl"
RECEIPT = ROOT / "data/unidic-search-202612.json"
CHANGES = "国書古辞書が歴史系12辞書の語彙・読み・品詞・活用情報を抽出し、重複をまとめて検索用に再構成。"
RIGHTS = {"label": "CC BY-NC-SA 4.0", "url": LICENSE + "deed.ja"}


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def projected(raw):
    # lemma_id is the last column. Fields from the accent block may contain
    # quoted commas, as may a small number of lemmas and punctuation tokens.
    f = raw.split(b",", 22)
    if b'"' in b"".join(f[:22]):
        f = [s.encode() for s in next(csv.reader([raw.decode()]))]
    lemma_id = raw.rsplit(b",", 1)[1]
    pos = b"-".join(s for s in f[:4] if s != b"*")
    key = (lemma_id, f[7], f[6], pos)
    form = (f[4], f[5], f[10], f[21], f[8], f[20], f[9])
    return key + form


def partition(name, pin, buckets, index):
    path = acquire(name, pin["sha256"])
    with zipfile.ZipFile(path) as archive:
        notice = archive.read(name + "/README.txt").decode()
        if not all(s in notice for s in (CREDIT, RIGHTS["label"], pin["title"], VERSION)):
            raise ValueError(f"Incorrect rights or edition: {name}")
        with archive.open(name + "/sys.dic") as stream:
            _, version, kind, count, _, _, trie, tokens, length, _, charset = struct.unpack(
                "<10I32s", stream.read(72))
            if (version, kind, charset.rstrip(b"\0")) != (102, 0, b"utf-8") or tokens != 16*count:
                raise ValueError(f"Incorrect MeCab header: {name}")
            stream.read(trie + tokens)
            features = stream.read()
    if len(features) != length or features.count(b"\0") != count or not features.endswith(b"\0"):
        raise ValueError(f"Incomplete features: {name}")
    if b"\n" in features or b"\t" in features:
        raise ValueError("Unsafe field separator")
    start = 0
    suffix = b"\t" + str(index).encode() + b"\n"
    for _ in range(count):
        end = features.index(b"\0", start)
        fields = projected(features[start:end])
        buckets[int(fields[0]) % len(buckets)].write(b"\t".join(fields) + suffix)
        start = end+1
    return count


def grouped(bucket, names):
    # Bound memory even for the 2M+ row dictionaries. Repeated costs or
    # accents never create extra results, but keep each variant's provenance.
    lemmas = defaultdict(dict)
    for raw in bucket:
        lemma_id, lemma, reading, pos, tail = raw[:-1].split(b"\t", 4)
        form, index = tail.rsplit(b"\t", 1)
        rows = lemmas[lemma_id, lemma, reading, pos]
        rows[form] = rows.get(form, 0) | (1 << int(index))
    for key, rows in sorted(lemmas.items()):
        sets = defaultdict(list)
        for form, mask in sorted(rows.items()):
            fields = [x if x != "*" else "" for x in form.decode().split("\t")]
            sets[mask].append(fields)
        groups = [dict(editions=[name for i, name in enumerate(names) if mask & (1 << i)],
                       variants=variants) for mask, variants in sorted(sets.items())]
        yield [s.decode() for s in key], groups


def prepare():
    pins = json.loads(LOCK.read_bytes())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT.parent) as tmp:
        paths = [Path(tmp)/str(i) for i in range(64)]
        counts = {}
        with ExitStack() as stack:
            buckets = [stack.enter_context(path.open("wb")) for path in paths]
            for index, (name, pin) in enumerate(pins.items()):
                counts[name] = partition(name, pin, buckets, index)
                print(name, counts[name], flush=True)
        entries = variants = 0
        result = Path(tmp)/OUTPUT.name
        with result.open("wb") as out:
            for path in paths:
                with path.open("rb") as bucket:
                    for key, groups in grouped(bucket, pins):
                        out.write(encode([key, groups]) + b"\n")
                        entries += 1
                        variants += sum(len(g["variants"]) for g in groups)
        report = dict(version=VERSION, lock_sha256=sha256(LOCK), sha256=sha256(result),
                      entries=entries, variants=variants, tokens=counts)
        if json.loads(RECEIPT.read_bytes()) != report:
            raise ValueError("UniDic search projection differs from the pinned release")
        result.replace(OUTPUT)
        print(json.dumps(report, indent=2), flush=True)


def public_row(key, groups, identity):
    lemma_id, lemma, reading, pos = key
    uid = int(hashlib.sha256(b"ninjal:unidic:" + encode(key)).hexdigest()[:15], 16)
    reading = None if reading == "*" else reading
    forms = {lemma: "headword"}
    if reading:
        forms[reading] = "reading"
    tags = {pos: None}
    bases = {}
    for group in groups:
        for ctype, cform, base, base_kana, orth, kana, pron in group["variants"]:
            if ctype:
                tags[ctype] = None
            if cform:
                tags[cform] = None
            if base:
                bases[base] = None
                forms.setdefault(base, "variant")
            if orth:
                forms.setdefault(orth, "inflected" if cform else "variant")
            for value in (base_kana, kana, pron):
                if value:
                    forms.setdefault(value, "reading")
    # Full variants and edition membership live in unidic.groups. Avoid
    # repeating thousands of inflected forms in the generic sidebar.
    detail = dict(id=str(uid), headword=lemma, reading=reading, part_of_speech=pos,
                  forms=[dict(text=s, type=forms[s]) for s in dict.fromkeys([lemma, *bases])],
                  senses=[], examples=[], artifact_id=identity,
                  unidic=dict(source_id=SOURCE_ID, lemma_id=lemma_id, version=VERSION,
                              credit=CREDIT, changes=CHANGES, license=RIGHTS, url=BASE, groups=groups))
    summary = "UniDic · " + "、".join(list(bases)[:5]) + " · " + " / ".join(tags)
    search = "\n".join([*forms, *tags])
    return uid, encode(detail).decode(), list(forms), summary[:240], search


def stage(report, pins, identity):
    from kokusho_etl.database import connect
    from psycopg.types.json import Jsonb

    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(724019)")
        prior = conn.execute("SELECT parameters FROM ingest.extraction_runs WHERE id=%s", (identity,)).fetchone()
        if prior:
            if prior["parameters"] != report:
                raise ValueError("UniDic run conflict")
            return
        asset = conn.execute("""
            INSERT INTO ingest.source_assets(provider,external_id,edition_label,manifest,
                rights_status,rights_checked_at,rights_checked_by,sha256,acquired_at)
            VALUES ('ninjal','unidic',%s,%s,'approved',now(),'NINJAL UniDic CC BY-NC-SA 4.0',%s,now())
            RETURNING id""", (VERSION, Jsonb(pins), report["lock_sha256"])).fetchone()["id"]
        conn.execute("""INSERT INTO ingest.extraction_runs(id,asset_id,parser_version,schema_version,parameters,state)
            VALUES (%s,%s,'unidic-search-v1',2,%s,'validated')""", (identity, asset, Jsonb(report)))


def publish():
    from kokusho_etl.database import connect
    from kokusho_etl.storage import canonical, digest
    from psycopg.types.json import Jsonb

    report = json.loads(RECEIPT.read_bytes())
    pins = json.loads(LOCK.read_bytes())
    if sha256(LOCK) != report["lock_sha256"] or sha256(OUTPUT) != report["sha256"]:
        raise ValueError("UniDic projection or version lock changed")
    identity = digest(encode(["unidic-search-v1", report]))
    stage(report, pins, identity)
    source = dict(id=SOURCE_ID, title="歴史系 UniDic", author=CREDIT, edition_label=VERSION,
                  provider="ninjal", external_id="unidic", source_url=BASE, catalog_url=BASE+"license",
                  iiif_manifest_url=None, rights=RIGHTS, entry_count=report["entries"],
                  modern_entry_count=0, quality=None, attribution=CREDIT, dataset_url=BASE,
                  transcription_version=VERSION, processing_notice=CHANGES, snapshot_date="2026-12-24")
    with connect(publisher=True) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(724019)")
        prior = conn.execute("""SELECT artifact_id FROM published.provisional_releases
            WHERE source_id='ninjal:unidic'""").fetchone()
        if prior:
            if prior["artifact_id"] != identity:
                raise ValueError("Review the existing UniDic release before replacing it")
            print("Already published", identity)
            return
        if not conn.execute("SELECT 1 FROM ingest.extraction_runs WHERE id=%s AND state='validated'",
                            (identity,)).fetchone():
            raise ValueError("UniDic run not validated")
        conn.execute("""CREATE TEMP TABLE unidic_rows(
            id bigint PRIMARY KEY, detail jsonb, forms text[], summary text, search_text text)""")
        checksum = hashlib.sha256()
        with OUTPUT.open("rb") as stream, conn.cursor().copy("COPY unidic_rows FROM STDIN") as copy:
            for line in stream:
                checksum.update(line)
                key, groups = json.loads(line)
                copy.write_row(public_row(key, groups, identity))
        if checksum.hexdigest() != report["sha256"]:
            raise ValueError("Input changed during publication")
        print("Indexing UniDic entries", flush=True)
        conn.execute("INSERT INTO published.sources VALUES (%s,%s)", (int(SOURCE_ID), Jsonb(source)))
        conn.execute("""INSERT INTO published.entry_documents(
            lexeme_id,headword,reading,part_of_speech,forms,summary,search_text,sort_key,source_count)
            SELECT id, detail->>'headword',detail->>'reading',detail->>'part_of_speech',
                forms,summary,search_text,detail->>'headword',1 FROM unidic_rows""")
        conn.execute("INSERT INTO published.entry_details SELECT id,detail FROM unidic_rows")
        count = conn.execute("""SELECT count(*) AS n FROM published.entry_rank
            WHERE sources ? '9000000002'""").fetchone()["n"]
        if count != report["entries"]:
            raise ValueError("UniDic source filter count mismatch. Apply migration 048 before publishing.")
        conn.execute("""INSERT INTO published.provisional_releases VALUES ('ninjal:unidic',%s,%s)""",
                     (identity, Jsonb(report)))
        versions = conn.execute("""SELECT source_id,artifact_id FROM published.provisional_releases
            ORDER BY source_id""").fetchall()
        conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
            'version',%s::text,'published_at',now(),'entry_count',(SELECT count(*) FROM published.entry_details),
            'sources',(SELECT jsonb_agg(id::text ORDER BY id) FROM published.sources)) WHERE singleton""",
                     (digest(canonical(versions)),))
    print("Published", count, identity)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "publish"])
    args = parser.parse_args()
    if args.action == "prepare":
        prepare()
    else:
        publish()
