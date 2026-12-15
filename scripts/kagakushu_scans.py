"""Acquire the 1617 Kagakushu witness with the repository's NDL IIIF checks."""
import argparse
import json
import urllib.request

from fetch_printed_scans import Downloader, ScanRedirect, acquire
from kokusho_etl.kagakushu import BODY, FOLDER, corpus
from kokusho_etl.providers import artifact

def fetch(numbers):
    pages, batch = corpus()
    if not numbers or not set(numbers).issubset(BODY):
        raise ValueError("Select text spreads 8 through 84")
    manifest = json.loads(artifact(batch, "manifest.json"))
    canvases = {int(c["label"]): c for c in manifest["sequences"][0]["canvases"]}
    client = Downloader(interval=1.5)
    client.opener = urllib.request.build_opener(ScanRedirect())
    for n in dict.fromkeys(numbers):
        print(*acquire(pages[n-1], canvases[n], FOLDER, None, client), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", type=int, nargs="+")
    fetch(parser.parse_args().pages)
