"""Index source-bound visual OCR checks. Never change an editorial decision."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess
import tempfile

from kokusho_etl.storage import canonical, digest, load_json

WORKER = Path('scripts/scan_native/recognize.py')
CACHE = Path('.runtime/scan-review/ocr')
MODEL = Path('.runtime/ndlocr-lite/src')


def engine_id():
    files = [WORKER, Path('scripts/ndlocr.py'), Path('scripts/ndlocr_metal.py'),
             MODEL/'config/NDLmoji.yaml', *sorted((MODEL/'model').glob('parseq-*-tiny-*.onnx'))]
    return digest(canonical({str(path): digest(path.read_bytes()) for path in files}))


def inputs(items, images):
    jobs = {}
    references = {}
    def add(image, rect):
        key = digest(canonical([image['sha'], rect]))
        jobs.setdefault(image['sha'], dict(path=image['path'], sha=image['sha'],
                        w=image['w'], h=image['h'], regions={}))['regions'][key] = rect
        return key
    for row in items:
        found = []
        if 'boxes' in row:
            for n, i in row['boxes']:
                img = images[f'992954/{n}']
                *rect, text = img['lines'][i]
                found.append((add(img, rect), text, n, i))
        else:
            img = images[f"{row['pid']}/{row['page']}"]
            for *rect, text in row.get('ocr_lines', []):
                found.append((add(img, rect), text, row['page'], None))
        references[row['key']] = found
    return jobs, references


def reviewed(jobs, images, gold):
    # The recognizer receives only rectangles and scans, never the corrected text.
    from scripts.scan_review import GENKAI, register_image
    from kokusho_etl.langextract.corpus import source_pages, load_profile
    pages = {p['page']: p for p in source_pages(load_profile('genkai'))}
    result = {}
    for pin in gold.values():
        for group in [pin['printed_heading'], *pin['senses']]:
            for part in group:
                if 'ocr_slice' in part or 'box' not in part or 'ocr' not in part:
                    continue
                n, box = part['page'], part['box']
                page = pages[n]
                a, b, *coords = page['line_regions'][box]
                if page['raw_text'][a:b] != part['ocr']:
                    raise ValueError('Reviewed OCR changed')
                sha = pin['image_sha256'][str(n)]
                image = register_image(images, '992954', n, GENKAI/f'{n}.jpg', sha)
                rect = list(map(int, coords))
                key = digest(canonical([sha, rect]))
                jobs.setdefault(sha, dict(path=image['path'], sha=sha,
                                w=image['w'], h=image['h'], regions={}))['regions'][key] = rect
                result.setdefault(key, set()).add((part['ocr'], part['quote'], n,
                                                  part['ocr'] in (pin['index_reading'], pin['index_heading'])))
    return result


def recognize(jobs):
    engine = engine_id()
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (engine + '.json')
    previous = load_json(path) if path.exists() else {}
    results = previous.get('results', {})
    missing = []
    for job in jobs.values():
        needed = [(key, rect) for key, rect in job['regions'].items() if key not in results]
        if needed:
            missing.append(dict(job, regions=needed))
    count = sum(len(j['regions']) for j in missing)
    print(f'OCR: {len(missing)} scans, {count} new regions', flush=True)
    if missing:
        with tempfile.TemporaryFile() as source:
            source.write(canonical(missing))
            source.seek(0)
            command = ['.runtime/lite-env/bin/python', '-m', 'scripts.scan_native.recognize']
            with subprocess.Popen(command, stdin=source, stdout=subprocess.PIPE) as proc:
                meta = proc.stdout.readline()
                if not meta:
                    raise RuntimeError('Metal recognizer failed to start')
                settings = json.loads(meta)
                if previous and previous['settings'] != settings:
                    raise ValueError('Mixed OCR versions')
                expected = {key for job in missing for key, _ in job['regions']}
                for line in proc.stdout:
                    key, *value = json.loads(line)
                    expected.remove(key)
                    results[key] = value
                    if len(expected) % 5000 == 0:
                        print(f'OCR: {len(expected)} remaining', flush=True)
                if proc.wait() or expected:
                    raise RuntimeError('Incomplete recognition')
        with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
            tmp.write(canonical(dict(settings=settings, results=results)))
        Path(tmp.name).replace(path)
    return engine, results


def assess(original, prediction):
    if prediction == ['quality']:
        return 'quality'
    if len(prediction) != 3 or prediction[0] != 'read':
        raise ValueError('Invalid visual OCR result')
    _, gray, binary = prediction
    if not all(isinstance(t, str) and t.strip() for t in (original, gray, binary)):
        return 'missing'
    if any(c in value for value in (original, gray, binary) for c in ('〓', '�', '□')):
        return 'gap'
    if gray == binary != original:
        return 'conflict'
    if original != gray or original != binary:
        return 'uncertain'
    if len(original.strip()) < 2:
        return 'short'
    return 'equal'


def evaluate(gold, results):
    scores = defaultdict(Counter)
    for key, labels in gold.items():
        if len(labels) != 1:
            scores['excluded']['ambiguous'] += 1
            continue
        original, checked, n, indexed = next(iter(labels))
        status = assess(original, results[key])
        for group in ('all', 'odd' if n % 2 else 'even'):
            counts = scores[group]
            counts['regions'] += 1
            counts['corrections'] += int(original != checked)
            if status == 'equal':
                counts['equal'] += 1
                counts['false_agreement'] += int(original != checked)
                if indexed:
                    counts['indexed'] += 1
                    counts['false_indexed'] += int(original != checked)
            if status == 'conflict':
                counts['conflict'] += 1
                counts['correct_suggestion'] += int(checked == results[key][1])
    return dict(scores)


def can_fold(validation):
    return all(validation.get(group, {}).get('indexed', 0) >= 100
               and validation[group].get('false_indexed') == 0 for group in ('even', 'odd'))


def differences(original, reading):
    from difflib import SequenceMatcher
    if reading == original:
        return []
    return [[a, b, c, d] for op, a, b, c, d in SequenceMatcher(None, original, reading, autojunk=False).get_opcodes()
            if op != 'equal']


def annotate(items, references, results, fold=False):
    by_book = defaultdict(Counter)
    for item in items:
        checks = []
        counts = by_book[item['pid']]
        counts['items'] += 1
        for key, text, page, box in references[item['key']]:
            pred = results[key]
            status = assess(text, pred)
            if (fold and status == 'equal' and item['pid'] == '992954'
                    and text in (item['reading'], item['title']) and not item.get('unlocated')):
                status = 'indexed'
            counts[status] += 1
            readings = list(dict.fromkeys(pred[1:]))
            checks.append(dict(status=status, page=page, box=box, original=text,
                               readings=[dict(text=t, changes=differences(text, t)) for t in readings]))
        # A missing OCR location must remain visible even when the other locations agree.
        states = {c['status'] for c in checks}
        if not checks or item.get('unlocated'):
            states.add('missing')
        item['checks'] = checks
        item['priority'] = next(s for s in ('gap', 'conflict', 'quality', 'missing', 'uncertain', 'short', 'equal', 'indexed')
                                if s in states)
        counts['occurrences'] += len(checks)
        counts['no_ocr'] += int(not checks)
        counts['all_equal'] += int(item['priority'] in ('equal', 'indexed'))
    return dict(by_book)


def compare(items, images, version, plan, output, gold_file, *, auto=False, vision=None):
    jobs, refs = inputs(items, images)
    gold = reviewed(jobs, dict(images), load_json(gold_file))
    engine, results = recognize(jobs)
    validation = evaluate(gold, results)
    fold = can_fold(validation)
    books = annotate(items, refs, results, fold)
    totals = sum(books.values(), Counter())
    report = dict(version=version, plan_sha256=plan, engine=engine, validation=validation,
                  fold_index_matches=fold, totals=totals, books=books)
    if auto:
        from scripts import scan_auto
        report['auto'] = scan_auto.apply(items, images, scan_auto.noun_validation(gold, results),
                                         version, plan, engine, output, vision)
    output.mkdir(parents=True, exist_ok=True)
    target = output / f'ocr-v{version}.json'
    with tempfile.NamedTemporaryFile(dir=output, delete=False) as tmp:
        tmp.write((json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode())
    Path(tmp.name).replace(target)
    print(target, report['validation']['all'])
    return report
