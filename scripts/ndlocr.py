"""Run NDLOCR-Lite or NDLOCR v2.1 stage 3 on verified vertical print regions."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from typing import Any
import xml.etree.ElementTree as ET

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.printed_layout import CONFIG, prepare
from kokusho_etl.storage import canonical, load_json, save_immutable

CLI = Path('.runtime/ndlocr_cli').resolve()
RECOGNIZER = CLI / 'submodules/text_recognition_lightning'
VERSION = 'b844abf8e8251eb89e3e75b8b96c70be7d2c930e'
MODEL = '6cf224cd48d0c59cd677e4069c39c39f3639658d'
WEIGHTS = 'a0455e82acb35755800b3651c6aeb02c3248984ab9b2fdd385cd0ccf2224c491'
OUTPUT = Path('data/processed/ndlocr')
LITE = Path('.runtime/ndlocr-lite').resolve()
LITE_VERSION = '339d8e458774f8f63b833135df16ccae500eb04a'
LITE_CHARSET = 'f6ad5a2de444b495155866af811cf1a98309dcae3225db802767ea531a2dc529'


def verify_install():
    for repo, revision in [(CLI, VERSION), (RECOGNIZER, MODEL)]:
        actual = subprocess.check_output(['git', '-C', repo, 'rev-parse', 'HEAD'], text=True)
        if actual.strip() != revision:
            raise ValueError(f'Expected {repo} at {revision}')
    with (RECOGNIZER / 'models/resnet-orient2.ckpt').open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != WEIGHTS:
            raise ValueError('Unexpected NDLOCR checkpoint')


def load_weights(path):
    # The Lightning training checkpoint also serializes the network and config.
    import torch
    from torch import nn
    from omegaconf import DictConfig, ListConfig
    from omegaconf.base import Metadata, ContainerMetadata
    from omegaconf.nodes import AnyNode
    from submodules.text_recognition_lightning.src.models.components.resnet import (
        ResNet, ResNet_FeatureExtractor, BasicBlock,
    )
    classes = [int, list, dict, defaultdict, Any, Metadata, ContainerMetadata, AnyNode,
               DictConfig, ListConfig, nn.BatchNorm2d, nn.MaxPool2d, nn.Sequential,
               nn.ReLU, nn.Conv2d]
    classes.extend((c, 'src.models.components.resnet.' + c.__name__)
                   for c in (ResNet, ResNet_FeatureExtractor, BasicBlock))
    with torch.serialization.safe_globals(classes):
        return torch.load(path, map_location='cpu', weights_only=True)['state_dict']


class Inference:
    """Keep NDLOCR's data loader, network and CTC decoder. Skip training loss on Metal."""
    def __init__(self, device):
        self.device = device
        self.loaded = False

    def predict(self, model, datamodule, ckpt_path):
        import torch
        if not self.loaded:
            model.load_state_dict(load_weights(ckpt_path))
            model.eval().to(self.device)
            self.loaded = True
        datamodule.setup('predict')
        batches = []
        with torch.inference_mode():
            for images, _, meta in datamodule.predict_dataloader()[0]:
                logits, _ = model(images.to(self.device))
                indices = logits.argmax(2).cpu()
                lengths = [indices.size(1)] * len(indices)
                batches.append(dict(text=model.converter.decode(indices, lengths), **meta))
        return batches


def cli_engine(device):
    verify_install()
    sys.path.insert(0, str(CLI))
    import torch
    import yaml
    from cli.procs import LineOcrProcess

    class LocalLines(LineOcrProcess):
        def _remove_noise_elements(self, cfg):
            # Stage 3 constructs a GPU-only timing callback before prediction.
            cfg = super()._remove_noise_elements(cfg)
            cfg.callbacks = {}
            cfg.trainer.accelerator = 'cpu'
            cfg.datamodule.batch_size = 32
            cfg.datamodule.num_workers = 0
            cfg.datamodule.pin_memory = False
            cfg.datamodule.test_max_width = 704
            return cfg

    torch.set_num_threads(4)
    cfg = yaml.safe_load((CLI / 'config.yml').read_bytes())
    for key in ('char_list', 'saved_model'):
        cfg['line_ocr'][key] = str(CLI / cfg['line_ocr'][key])
    cfg.update(output_root=str(CLI.parent), dump=False)
    process = LocalLines(cfg, 3)
    process._object_dict['trainer'] = Inference(device)

    def predict(path, image, tree):
        result, = process.do(0, dict(img=image, xml=tree, img_path=str(path)))
        return [line.attrib['STRING'] for line in result['xml'].iter('LINE')]

    return predict, dict(cli=VERSION, recognizer=MODEL, weights_sha256=WEIGHTS, device=device)


def lite_files():
    revision = subprocess.check_output(['git', '-C', LITE, 'rev-parse', 'HEAD'], text=True)
    if revision.strip() != LITE_VERSION:
        raise ValueError(f'Expected NDLOCR-Lite at {LITE_VERSION}')
    src = LITE / 'src'
    args = SimpleNamespace(device='cpu', rec_classes=src / 'config/NDLmoji.yaml')
    if hashlib.sha256(args.rec_classes.read_bytes()).hexdigest() != LITE_CHARSET:
        raise ValueError('Changed NDLOCR-Lite character mapping')
    paths = []
    hashes = {}
    for length in (30, 50, 100):
        path, = (src / 'model').glob(f'parseq-*-{length}-tiny-*.onnx')
        with path.open('rb') as f:
            hashes[path.name] = hashlib.file_digest(f, 'sha256').hexdigest()
        paths.append(str(path))
    return args, paths, hashes


def lite_engine():
    args, paths, hashes = lite_files()
    models = []

    def predict(path, image, tree):
        if not models:
            sys.path.insert(0, str(LITE / 'src'))
        import ocr
        if not models:
            models[:] = [ocr.get_recognizer(args, p) for p in paths]
        rgb = image[:, :, ::-1]
        lines = []
        for i, line in enumerate(tree.iter('LINE')):
            x, y, w, h = crop_box(line)
            # Begin with PARSeq-30. Lite retries long readings with 50 and 100.
            lines.append(ocr.RecogLine(rgb[y:y+h, x:x+w], i, 3))
        return ocr.process_cascade(lines, *models)

    return predict, dict(cli=LITE_VERSION, recognizer='PARSeq', weights_sha256=hashes, device='cpu')


def cascade(count, predict):
    """Keep the original crop indices through both long-line retries."""
    results = [''] * count
    indices = list(range(count))
    for length, threshold in ((30,25), (50,45), (100,None)):
        if not indices:
            break
        for i,text in zip(indices,predict(length,indices),strict=True):
            results[i] = text
        if threshold is not None:
            indices = [i for i in indices if len(results[i]) >= threshold]
    return results


def decode_groups(boxes, predict):
    """Run a short first pass for squat crops. Never accept a truncated prefix."""
    pending = {10:[],31:[],51:[],101:[]}
    for i,(_,_,w,h) in enumerate(boxes):
        pending[10 if h < 5*w else 31].append(i)
    result = [None]*len(boxes)
    for size,indices in pending.items():
        if not indices:
            continue
        items = predict(size,indices)
        for i,(incomplete,tokens,features) in zip(indices,items,strict=True):
            if size == 10 and incomplete:
                pending[31].append(i)
            elif size == 31 and len(tokens) >= 25:
                pending[51].append(i)
            elif size == 51 and len(tokens) >= 45:
                pending[101].append(i)
            else:
                result[i] = (tokens,features)
    return result


def metal_engine(dictionary, *, calibrated=True, domain=True, short_prefix=False, lispect=None):
    args, paths, hashes = lite_files()
    if __package__:
        from .ndlocr_metal import MetalReader
    else:
        from ndlocr_metal import MetalReader
    reader = MetalReader(paths,hashes,args.rec_classes,dictionary,calibrated,lispect=lispect)
    adapter = None
    if dictionary == 'genkai' and calibrated and domain:
        if __package__:
            from .ndlocr_domain import GenkaiDecoder
        else:
            from ndlocr_domain import GenkaiDecoder
        adapter = GenkaiDecoder(reader.chars,reader.settings['bias_sha256'])
        reader.settings.update(version=3,domain_sha256=adapter.identity,
                               decoder='genkai-fp16-v3')

    def predict(path, image, tree):
        boxes = [crop_box(line) for line in tree.iter('LINE')]
        if adapter is not None:
            def project(size, indices):
                return reader.project(image,[boxes[i] for i in indices],size)
            return adapter.read(boxes,decode_groups(boxes,project))
        def read(length, indices):
            return reader.read(image, [boxes[i] for i in indices], length,
                               short_prefix=short_prefix)
        return cascade(len(boxes), read)

    return predict, dict(cli=LITE_VERSION, recognizer='PARSeq-MLX', weights_sha256=hashes,
                         device='mps', **reader.settings)


def crop_box(line):
    return [int(line.attrib[k]) for k in ('X', 'Y', 'WIDTH', 'HEIGHT')]


def input_box(rect, *, lite=False, inset_ratio=None, narrow_ratio=None):
    x, y, r, b = map(round, rect)
    if not (0 <= x < r and 0 <= y < b):
        raise ValueError('Invalid scan region')
    w, h = r - x, b - y
    # Only the original adapters avoid the inset for very tall lines.
    if narrow_ratio is not None and w < 49:
        inset_ratio = narrow_ratio
    inset = round(w * (0.08 if inset_ratio is None else inset_ratio))
    if h > 22 * (w - 2 * inset) and (not lite or inset_ratio is None):
        inset = 0
    w -= 2 * inset
    # The CLI clips at 704x32. PARSeq resizes the full vertical strip.
    if w > 22 * h or (not lite and h > 22 * w):
        raise ValueError('Region too long for NDLOCR input')
    return [x + inset, y, w, h]


def region_xml(regions, width, height, *, lite=False, inset_ratio=None, narrow_ratio=None):
    tree = ET.ElementTree(ET.Element('OCRDATASET'))
    target = ET.SubElement(tree.getroot(), 'PAGE')
    for _, _, *rect in regions:
        x, y, w, h = input_box(rect, lite=lite, inset_ratio=inset_ratio, narrow_ratio=narrow_ratio)
        if round(rect[2]) > width or round(rect[3]) > height:
            raise ValueError('Invalid scan region')
        ET.SubElement(target, 'LINE', X=str(x), Y=str(y), WIDTH=str(w),
                      HEIGHT=str(h), DIRECTION='縦')
    return tree


def read_image(image_path, grayscale):
    import cv2
    img = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE if grayscale else cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f'Cannot read {image_path}')
    return img


def scan_inputs(pages, folder, pipeline):
    """Decode at most one following JPEG while Metal processes the current one."""
    if not pipeline or len(pages) < 2:
        for page in pages:
            yield page, None
        return
    def path(page):
        return folder / f"{page['page']}.jpg"
    with ThreadPoolExecutor(max_workers=1) as worker:
        pending = worker.submit(read_image,path(pages[0]),True)
        for i,page in enumerate(pages):
            image = pending.result()
            if i+1 < len(pages):
                pending = worker.submit(read_image,path(pages[i+1]),True)
            yield page,image


def recognize(predict, image_path, page, *, lite=False, inset_ratio=None, metal=None, image=None):
    if image is None:
        image = read_image(image_path, grayscale=metal is not None)
    regions = page['line_regions']
    tree = region_xml(regions, image.shape[1], image.shape[0], lite=lite,
                      inset_ratio=metal['inset_ratio'] if metal else inset_ratio,
                      narrow_ratio=metal.get('narrow_ratio') if metal else None)
    readings = predict(image_path, image, tree)
    rows = []
    for region, mapping, line, text in zip(regions, page['printed_layout']['mapping'],
                                           tree.iter('LINE'), readings, strict=True):
        a, b, *xyxy = region
        row = dict(**mapping,xyxy=xyxy,input_xywh=crop_box(line),original=page['raw_text'][a:b])
        if metal and metal.get('version') == 3:
            text,row['unadapted'] = text
        row['ndlocr'] = text
        rows.append(row)
    return rows


def planned_rows(page, *, lite, inset_ratio=None, narrow_ratio=None):
    for mapping, (a,b,*rect) in zip(page['printed_layout']['mapping'],page['line_regions'],strict=True):
        yield dict(**mapping, xyxy=rect, input_xywh=input_box(rect, lite=lite, inset_ratio=inset_ratio, narrow_ratio=narrow_ratio),
                   original=page['raw_text'][a:b])


def check_completed(path, page, meta):
    """A text fingerprint cannot distinguish reordered boxes containing identical text."""
    prior = load_json(path)
    if any(prior.get(k) != v for k,v in meta.items()):
        raise ValueError(f'Existing OCR has different inputs or settings: {path}')
    expected = planned_rows(page, lite=meta['recognizer'] in ('PARSeq','PARSeq-MLX'),
                            inset_ratio=meta.get('inset_ratio'), narrow_ratio=meta.get('narrow_ratio'))
    for row, plan in zip(prior['lines'], expected, strict=True):
        if (not isinstance(row.get('ndlocr'),str)
                or canonical(row) != canonical(dict(plan, ndlocr=row['ndlocr']))):
            raise ValueError(f'Existing OCR has different regions: {path}')
    return prior


def preview_rows(page, settings, cached):
    """Reuse only identical Lite inputs. Rebuild all offsets from inspected geometry."""
    layout = page['printed_layout']
    expected = dict(settings, source_id=page['source_id'], page=page['page'],
                    url=page['source_url'], geometry='estimated',
                    image_sha256=layout['image_sha256'], ocr_sha256=layout['ocr_sha256'])
    if any(cached.get(k) != v for k,v in expected.items()):
        raise ValueError('Stale NDLOCR-Lite preview')
    by_id = {}
    for row in cached['lines']:
        if not row['ocr_boxes'] or not isinstance(row['ndlocr'],str):
            raise ValueError('Invalid preview line')
        for i in row['ocr_boxes']:
            if type(i) is not int or i < 0 or i in by_id:
                raise ValueError('Invalid preview box')
            by_id[i] = row
    for plan in planned_rows(page, lite=True):
        ids = plan['ocr_boxes']
        row = by_id.get(ids[0])
        if (row is None or sorted(row['ocr_boxes']) != sorted(ids)
                or any(row[k] != plan[k] for k in ('original','xyxy','input_xywh'))):
            yield None
        else:
            plan['ndlocr'] = row['ndlocr']
            yield plan


def recognize_lite(predict, image_path, page, settings, ahead):
    if not ahead.is_file():
        return recognize(predict, image_path, page, lite=True)
    rows = list(preview_rows(page, settings, load_json(ahead)))
    missing = [i for i,row in enumerate(rows) if row is None]
    if missing:
        layout = page['printed_layout']
        subset = dict(page, line_regions=[page['line_regions'][i] for i in missing],
                      printed_layout=dict(layout, mapping=[layout['mapping'][i] for i in missing]))
        fresh = recognize(predict, image_path, subset, lite=True)
        for i,row in zip(missing,fresh,strict=True):
            rows[i] = row
    return rows


def choose_device(engine, device):
    if engine == 'metal':
        if device == 'cpu':
            raise ValueError('The Metal engine requires an Apple GPU')
        return 'mps'
    if device != 'auto':
        return device
    if engine == 'cli':
        import torch
        if torch.backends.mps.is_available():
            return 'mps'
    return 'cpu'


def run(dictionary, selected, engine, device, *, fresh=False):
    profile = load_profile(dictionary)
    pid = profile['source_id']
    layout = load_json(CONFIG)[pid]
    numbers = selected or sorted(map(int, layout['spreads']))
    _, pages = prepare(profile, source_pages(profile, numbers))
    device = choose_device(engine, device)
    if engine == 'metal':
        fresh = True
        predict, settings = metal_engine(dictionary)
    else:
        predict, settings = lite_engine() if engine == 'lite' else cli_engine(device)
    folder = OUTPUT if engine == 'cli' else OUTPUT / engine
    if settings.get('version') in (2,3):
        folder = OUTPUT / f"metal-v{settings['version']}"
    scans = Path('data/processed') / layout['folder']
    for page,image in scan_inputs(pages[::-1],scans,engine == 'metal'):
        n = page['page']
        path = folder / pid / f'{n}.json'
        meta = dict(source_id=pid, page=n, url=page['source_url'], **settings,
                    image_sha256=page['printed_layout']['image_sha256'],
                    ocr_sha256=page['printed_layout']['ocr_sha256'],
                    ordered_sha256=page['input_sha256'])
        if not fresh and path.exists():
            check_completed(path, page, meta)
            continue
        image_path = scans / f'{n}.jpg'
        if engine == 'lite' and not fresh:
            rows = recognize_lite(predict, image_path, page, settings, OUTPUT / 'ahead' / pid / path.name)
        else:
            rows = recognize(predict, image_path, page, lite=engine != 'cli',
                             metal=settings if engine == 'metal' else None, image=image)
        save_immutable(path, canonical(dict(**meta, lines=rows)))
        print(f'{pid}/{n}  {len(rows)} lines', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dictionary', choices=['genkai', 'jirin'])
    parser.add_argument('pages', nargs='*', type=int, help='default: all inspected spreads')
    parser.add_argument('--engine', choices=['cli', 'lite', 'metal'], default='lite')
    parser.add_argument('--fresh', action='store_true', help='Reread every crop even for completed pages')
    parser.add_argument('--device', choices=['auto', 'cpu', 'mps'], default='auto')
    args = parser.parse_args()
    if args.engine == 'lite' and args.device == 'mps':
        parser.error('Use CPU for the Lite ONNX models')
    if args.engine == 'metal' and args.device == 'cpu':
        parser.error('The Metal engine requires an Apple GPU')
    run(args.dictionary, args.pages, args.engine, args.device, fresh=args.fresh)
