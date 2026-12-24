"""Prepare the pinned historical UniDic editions for local analysis in /read."""
import argparse
import csv
import gzip
import hashlib
import json
import shutil
import struct
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "data/unidic-202612.json"
RAW = ROOT / "data/raw/unidic"
PUBLIC = ROOT / "frontend/unidic"
BASE = "https://unidic.ninjal.ac.jp/"
CREDIT = '国立国語研究所「通時コーパス」プロジェクト and 小木曽智信'
LICENSE = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
CHANGES = "国書古辞書が解析用の語彙・接続情報を抽出し、ブラウザ用に再構成・圧縮。"


def sha256(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def acquire(name, expected):
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / f"unidic-{name}-v202612.zip"
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=RAW) as tmp:
            with urllib.request.urlopen(BASE + "download/" + path.name, timeout=120) as response:
                shutil.copyfileobj(response, tmp)
            tmp.flush()
            if sha256(Path(tmp.name)) != expected:
                raise ValueError(f"Unexpected download: {path.name}")
            shutil.copyfile(tmp.name, path)
    if sha256(path) != expected:
        raise ValueError(f"Invalid SHA-256: {path}")
    return path


def unknown_words(chars, definition):
    count, = struct.unpack_from("<I", chars)
    names = [chars[4+i*32:36+i*32].rstrip(b"\0").decode() for i in range(count)]
    words = [[] for _ in names]
    for row in csv.reader(definition.splitlines()):
        if row and not row[0].startswith("#"):
            words[names.index(row[0])].append(list(map(int, row[1:4])))
    if not all(words) or len(chars) != 4 + 32*count + 65535*4:
        raise ValueError("Unexpected character categories")
    return words, chars[4+32*count:]


def lexicon(stream, matrix):
    # MeCab v102 UTF-8. Keep the double-array trie, replacing feature records
    # with offsets into a pool of NUL-terminated strings for the reader.
    _, version, kind, count, width, height, trie_size, size, length, _, encoding = (
        struct.unpack("<10I32s", stream.read(72)))
    if (version, kind, encoding.rstrip(b"\0")) != (102, 0, b"utf-8") or size != count*16:
        raise ValueError("Unsupported MeCab dictionary")
    if struct.unpack_from("<HH", matrix) != (width, height) or len(matrix) != 4 + width*height*2:
        raise ValueError("Incorrect connection matrix")
    trie = stream.read(trie_size)
    tokens = stream.read(size)
    features = stream.read()
    if len(features) != length:
        raise ValueError("Incorrect feature length")
    strings = bytearray()
    offsets = {}

    def intern(value):
        if value not in offsets:
            offsets[value] = len(strings)
            strings.extend(value + b"\0")
        return offsets[value]

    record = struct.Struct("<HHhHIII")
    records = bytearray(count*record.size)
    grammar = {}
    for i, (left, right, cost, offset) in enumerate(struct.iter_unpack("<HH2xhI4x", tokens)):
        raw = features[offset:features.index(b"\0", offset)]
        # Later accent columns can contain quoted commas.
        fields = raw.split(b",", 21)
        if b'"' in b"".join(fields[:21]):
            fields = [s.encode() for s in next(csv.reader([raw.decode()]))]
        pos = b"-".join(v for v in fields[:4] if v != b"*")
        tag = b"\t".join([pos, fields[4], fields[5]])
        record.pack_into(records, i*record.size, left, right, cost, grammar.setdefault(tag, len(grammar)),
                         intern(fields[10]), intern(fields[7]), intern(fields[20]))
    return trie, records, strings, [s.decode().split("\t") for s in grammar]


def prepare(name, pin):
    path = acquire(name, pin["sha256"])
    with zipfile.ZipFile(path) as archive:
        def read(file):
            return archive.read(name + "/" + file)

        title = pin["title"]
        original = "\n".join(read(f).decode() for f in ("AUTHORS", "LICENSE", "README.txt"))
        if not all(s in original for s in (CREDIT, "CC BY-NC-SA 4.0", title, "ver.2026.12")):
            raise ValueError(f"Unexpected license or edition: {name}")
        url = BASE + "archive/" + path.stem
        notice = f"{title} UniDic ver.2026.12\n{url}\n{CREDIT}\n{CHANGES}\nCC BY-NC-SA 4.0 {LICENSE}\n"
        unknown, chars = unknown_words(read("char.bin"), read("unk.def").decode())
        matrix = read("matrix.bin")
        with archive.open(name + "/sys.dic") as stream:
            trie, tokens, strings, grammar = lexicon(stream, matrix)

    # Header length and sections are little endian, aligned to four bytes.
    meta = dict(format=1, name=name, notice=notice, unknown=unknown, grammar=grammar,
                trie=len(trie), tokens=len(tokens), matrix=len(matrix))
    header = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    chunks = (struct.pack("<I", len(header)), header, chars, trie, tokens, matrix, strings)
    file = f"{path.stem}-1.gz"
    with tempfile.TemporaryDirectory(dir=PUBLIC) as work:
        tmp = Path(work) / file
        with tmp.open("wb") as out, gzip.GzipFile(fileobj=out, mode="wb", mtime=0, compresslevel=4) as compressed:
            for chunk in chunks:
                compressed.write(chunk)
        credit = Path(work) / f"{path.stem}.txt"
        credit.write_text(notice + "\n" + original, encoding="utf-8")
        credit.replace(PUBLIC / credit.name)
        tmp.replace(PUBLIC / file)
    return dict(name=name, title=title, bytes=(PUBLIC / file).stat().st_size,
                expanded=sum(map(len, chunks)), entries=len(tokens)//20)


def main():
    pins = json.loads(LOCK.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="space-separated edition IDs or all")
    names = parser.parse_args().names or ["chuko"]
    if names == ["all"]:
        names = list(pins)
    if not set(names) <= pins.keys():
        parser.error("Choose from all, " + ", ".join(pins))
    PUBLIC.mkdir(parents=True, exist_ok=True)
    index = PUBLIC / "index.json"
    installed = {row["name"]: row for row in json.loads(index.read_text())} if index.exists() else {}
    for name in names:
        row = prepare(name, pins[name])
        installed[name] = row
        rows = [installed[key] for key in pins if key in installed]
        tmp = index.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(index)
        print(row, flush=True)


if __name__ == "__main__":
    main()
