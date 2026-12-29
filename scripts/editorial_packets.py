"""Priority and JSONL format shared by review queues and sheet rendering."""
import json


PRIORITY = {
    'source_mismatch': 0,
    'shared_source_anchor': 1,
    'body_boundary': 2,
    'heading_or_annotation': 3,
    'reading_unconfirmed': 4,
    'image_confirmation': 5,
    'page_only': 6,
}


def rows(path):
    decode = json.JSONDecoder().decode
    with path.open() as stream:
        for line in stream:
            yield decode(line)
