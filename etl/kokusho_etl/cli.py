"""Acquisition, extraction, validation, review and publication are separate steps."""
import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path
from .storage import canonical, digest, load_json, save_immutable
from .providers import Downloader, artifact, batch_for, fetch_source, source_config
from .parsers import PARSER_VERSION, extract_genkai, extraction_identity, parse_layout
from . import database, publishing


def page_range(value):
    if not re.fullmatch(r'[1-9][0-9]*(?:-[1-9][0-9]*)?', value):
        raise argparse.ArgumentTypeError('Use a page number or inclusive range, e.g. 71-100')
    limits = [int(n) for n in value.split('-')]
    start, end = limits[0], limits[-1]
    if end < start or end-start > 999 or end > 10000:
        raise argparse.ArgumentTypeError('Invalid page range (maximum 1000 pages per run)')
    return list(range(start,end+1))


def extract(source, numbers):
    if source['provider']!='ndl' or source['external_id']!='992954':
        raise ValueError('The genkai parser is only validated for NDL PID 992954; other editions require their own adapter')
    batch_id,batch = batch_for(source)
    manifest = json.loads(artifact(batch,'manifest.json'))
    canvases = manifest.get('sequences',[{}])[0].get('canvases',[])
    pages = []
    for number in numbers:
        matching = [c for c in canvases if c.get('label')==str(number)]
        canvas = matching[0]['@id'] if len(matching)==1 else None
        page = parse_layout(artifact(batch,f'page-{number}.xml'),f"{source['external_id']}_{number}",number,canvas)
        if matching and (matching[0].get('width'),matching[0].get('height')) != (page['width'],page['height']):
            raise ValueError('Layout and IIIF image dimensions disagree; verify correspondence before extraction')
        pages.append(page)
    asset_hash = digest(canonical({name:record['sha256'] for name,record in batch['files'].items()}))
    run_id = extraction_identity(asset_hash,numbers)
    path = Path('data/processed')/f'{run_id}.json'
    if path.exists():
        prior = load_json(path)
        if prior['source'] != source:
            raise ValueError('Source policy changed; explicitly review and migrate the source before reusing this extraction')
        database.stage_run(prior)
        return {'run_id':run_id,'pages':len(prior['pages']),'candidates':len(prior['candidates']),'status':'existing_immutable_run'}
    run = {'id':run_id,'source':source,'asset_hash':asset_hash,'batch_id':batch_id,
           'acquired_at':batch['files']['metadata.json']['acquired_at'],'parser_version':PARSER_VERSION,
           'parameters':{'pages':numbers,'batch_id':batch_id},'pages':pages,'candidates':extract_genkai(pages)}
    save_immutable(path,canonical(run))
    database.stage_run(run)
    return {'run_id':run_id,'pages':len(pages),'candidates':len(run['candidates']),'status':'awaiting_validation_and_review'}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='command',required=True)
    from .langextract.command import add_parser
    add_parser(commands, page_range)
    krm = commands.add_parser('krm',help='Pinned KRM v1.2.7 TSV import (no OCR or LLM)')
    krm.add_argument('action',choices=['fetch','validate','import'])
    krm.add_argument('--publish',action='store_true')
    krm.add_argument('--dry-run',action='store_true')
    gi = commands.add_parser('genkai-index',help='Pinned NINJAL Genkai headword index')
    gi.add_argument('action',choices=['fetch','validate','import','link-headers'])
    gi.add_argument('--publish',action='store_true')
    gi.add_argument('--dry-run',action='store_true')
    wlsp = commands.add_parser('wlsp', help='NINJAL Word List by Semantic Principles')
    wlsp.add_argument('action', choices=['fetch', 'validate', 'import'])
    mode = wlsp.add_mutually_exclusive_group()
    mode.add_argument('--publish', action='store_true')
    mode.add_argument('--dry-run', action='store_true')
    kwrs = commands.add_parser('kwrs', help='NINJAL Wamyo Ruijusho, volumes 1–20')
    kwrs.add_argument('action', choices=['fetch', 'validate', 'import'])
    mode = kwrs.add_mutually_exclusive_group()
    mode.add_argument('--publish', action='store_true')
    mode.add_argument('--dry-run', action='store_true')
    jt = commands.add_parser('jisho-goi',help='Pinned public Iroha and Bunmei transcription tables')
    jt.add_argument('action',choices=['fetch','validate','import'])
    jt.add_argument('--dictionary',choices=['jiruisho','bunmei'],required=True)
    jt.add_argument('--publish',action='store_true')
    jt.add_argument('--dry-run',action='store_true')
    discover = commands.add_parser('discover')
    discover.add_argument('--source',choices=['ndl'],required=True)
    discover.add_argument('--title',required=True)
    for name in ('fetch','inspect','extract','load-ocr','publish-provisional'):
        command = commands.add_parser(name)
        command.add_argument('--source',choices=['ndl','kokusho'],required=True)
        command.add_argument('--id',required=True)
        if name in ('fetch','extract'): command.add_argument('--pages',type=page_range,default=[])
        if name=='fetch': command.add_argument('--refresh',action='store_true')
        if name=='extract': command.add_argument('--parser',choices=['genkai'],required=True)
        if name=='publish-provisional': command.add_argument('--artifact',help='Replay a retained immutable extraction after verifying current rights')
    validate = commands.add_parser('validate'); validate.add_argument('--run',required=True)
    review = commands.add_parser('review').add_subparsers(dest='action',required=True)
    export = review.add_parser('export'); export.add_argument('--run',required=True)
    export.add_argument('--format',choices=['jsonl'],default='jsonl')
    import_command = review.add_parser('import'); import_command.add_argument('--file',type=Path,required=True)
    publish = commands.add_parser('publish'); publish.add_argument('--run',required=True); publish.add_argument('--dry-run',action='store_true')
    rollback = commands.add_parser('rollback'); rollback.add_argument('--release',required=True)
    return p


def dispatch(args):
    if args.command=='lx':
        from .langextract.command import dispatch as dispatch_extraction
        return dispatch_extraction(args)
    if args.command == 'wlsp':
        from .wlsp import prepare
        data = prepare(fetch=args.action == 'fetch')
        if args.action != 'import' or args.dry_run:
            return data[-1]
        from .wlsp_import import import_wlsp
        return import_wlsp(*data, publish=args.publish)
    if args.command == 'kwrs':
        from .kwrs import prepare
        data = prepare(fetch=args.action == 'fetch')
        if args.action != 'import' or args.dry_run:
            return data[-1]
        from .kwrs_import import import_volumes
        return import_volumes(*data, publish=args.publish)
    if args.command=='jisho-goi':
        from .jisho_goi import fetch_public_tables,prepare_public_tables
        if args.action=='fetch':return fetch_public_tables()
        if args.action=='validate':return prepare_public_tables(args.dictionary)[4]
        from .jisho_goi_import import import_tables
        return import_tables(args.dictionary,publish=args.publish,dry_run=args.dry_run)
    if args.command=='genkai-index':
        if args.action=='link-headers':
            from .genkai_header_import import import_headers
            return import_headers(publish=args.publish and not args.dry_run)
        from .genkai_index import fetch_index,prepare_index
        if args.action=='fetch':return fetch_index()
        if args.action=='validate':return prepare_index()[-1]
        from .genkai_index_import import import_index
        return import_index(publish=args.publish,dry_run=args.dry_run)
    if args.command=='krm':
        from .krm import fetch_krm,prepare_krm
        if args.action=='fetch':return fetch_krm()
        if args.action=='validate':return prepare_krm()[3]
        from .krm_import import import_krm
        return import_krm(publish=args.publish,dry_run=args.dry_run)
    if args.command=='discover':
        url = 'https://lab.ndl.go.jp/dl/api/book/search?'+urllib.parse.urlencode({'keyword':args.title,'searchfield':'metaonly'})
        return json.loads(Downloader().get(url)[0])
    if args.command in ('fetch','inspect','extract','load-ocr','publish-provisional'):
        source = source_config(args.source,args.id)
        if args.command=='publish-provisional':
            from .provisional import publish_source
            return publish_source(args.id,args.artifact)
        if args.command=='load-ocr':
            from .ocr import load_ocr
            return load_ocr(source)
        if args.command=='fetch': return {'batch_id':fetch_source(source,pages=args.pages,refresh=args.refresh)}
        if args.command=='inspect':
            batch_id,batch = batch_for(source)
            return {'batch_id':batch_id,'source':source,'files':batch['files'],
                    'metadata':json.loads(artifact(batch,'metadata.json'))}
        if not args.pages: raise ValueError('extract requires --pages')
        return extract(source,args.pages)
    if args.command=='validate':
        result = database.validate_run(args.run)
        if result['errors']:
            print(json.dumps(result,ensure_ascii=False,indent=2)); raise ValueError('Run failed validation')
        return result
    if args.command=='review':
        if args.action=='export':
            for row in database.export_review(args.run): print(json.dumps(row,ensure_ascii=False))
            return None
        if args.file.stat().st_size > 64*1024*1024: raise ValueError('Review file exceeds size limit')
        rows = [json.loads(line) for line in args.file.read_text().splitlines() if line.strip()]
        return {'reviewed':database.import_review(rows)}
    if args.command=='publish': return publishing.publish(args.run,args.dry_run)
    if args.command=='rollback': return publishing.rollback(args.release)


def main():
    args = parser().parse_args()
    try:
        result = dispatch(args)
        if result is not None: print(json.dumps(result,ensure_ascii=False,indent=2,default=str))
    except Exception as error:
        # CLI failures are nonzero and preserve all committed source artifacts.
        # Do not print DSNs, database stack traces or secrets.
        if isinstance(error,(ValueError,FileNotFoundError)):
            message = str(error)
        else:
            message = f'{type(error).__name__}: operation failed; no partial transaction was published'
        print(message,file=sys.stderr)
        raise SystemExit(1)
