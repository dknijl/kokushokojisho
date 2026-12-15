"""Operator CLI for source planning, extraction, validation and inspection."""
from .config import from_environment
from .corpus import load_profile, source_pages
from .runtime import ROOT, plan_run, execute, validate_run, statistics, visualize


def add_parser(commands, page_range):
    command = commands.add_parser('lx', help='Source-grounded LangExtract pipeline (uv environment)')
    actions = command.add_subparsers(dest='lx_action', required=True)
    extract = actions.add_parser('extract')
    extract.add_argument('--dictionary', required=True, choices=['ruiju', 'iroha', 'setsuyo', 'genkai', 'jirin'])
    extract.add_argument('--volume')
    extract.add_argument('--page', type=page_range)
    extract.add_argument('--limit', type=int)
    extract.add_argument('--provider', choices=['openai', 'openai-compatible', 'gemini', 'ollama','dialogue'])
    extract.add_argument('--model')
    extract.add_argument('--base-url')
    for name in ('workers', 'passes', 'max-char-buffer', 'overlap', 'retries'):
        extract.add_argument('--' + name, type=int)
    for name in ('requests-per-minute', 'timeout', 'input-usd-per-million', 'output-usd-per-million'):
        extract.add_argument('--' + name, type=float)
    extract.add_argument('--resume', action='store_true')
    extract.add_argument('--image-entry', metavar='GENKAI:NNNNNN',
                         help='Infer one inspected Genkai item from a spread selected by --page')
    extract.add_argument('--image-continuation', action='store_true',
                         help='Extract a verified entry spanning two adjacent Genkai scans')
    extract.add_argument('--split-failed',metavar='PARENT_RUN',
                         help='Retry a failed print run, bisecting only failed ranges')
    extract.add_argument('--split-pending',action='store_true',
                         help='Also bisect unprocessed long ranges during recovery')
    extract.add_argument('--retry-image',metavar='PARENT_RUN',
                         help='Retry incomplete passages in one audited Genkai spread')
    extract.add_argument('--rebind-boxes',action='store_true',
                         help='Revalidate unchanged Genkai responses after box corrections or numbered sense alignment, with --retry-image')
    extract.add_argument('--isolate-missing',action='store_true',
                         help='With --retry-image, submit unresolved image intervals separately')
    extract.add_argument('--resolve-image',action='store_true',
                         help='Genkai image sections only. Retry unmatched legible intervals in up to three stages')
    extract.add_argument('--retry-fragments',metavar='PARENT_RUN',
                         help='Retry pending printed Genkai fragments with explicit abstention')
    extract.add_argument('--dry-run', action='store_true')
    extract.add_argument('--printed-layout', action='store_true',
                         help='Use inspected three-tier spreads to restore the NDL reading order')
    extract.add_argument('--image-section',action='store_true',
                         help='Use an explicitly transcribed portion of a printed spread')
    for name in ('validate', 'visualize', 'stats', 'image-report'):
        p = actions.add_parser(name)
        p.add_argument('--run', required=True)
    template = actions.add_parser('gold-template', help='Prepare source-only pages for independent human annotation')
    origin = template.add_mutually_exclusive_group(required=True)
    origin.add_argument('--run')
    origin.add_argument('--dictionary', choices=['iroha', 'setsuyo', 'genkai', 'jirin'])
    template.add_argument('--volume')
    template.add_argument('--page', type=page_range)
    template.add_argument('--output', required=True)
    baseline = actions.add_parser('baseline', help='Export unchanged coordinate-parser predictions for comparison')
    origin = baseline.add_mutually_exclusive_group(required=True)
    origin.add_argument('--run')
    origin.add_argument('--dictionary', choices=['iroha', 'setsuyo', 'genkai', 'jirin'])
    baseline.add_argument('--volume')
    baseline.add_argument('--page', type=page_range)
    baseline.add_argument('--output', required=True)
    evaluate = actions.add_parser('evaluate', help='Compare a complete run with independent human-asserted gold')
    evaluate.add_argument('--run', required=True)
    evaluate.add_argument('--gold', required=True)
    evaluate.add_argument('--baseline', help='Independent parser predictions in the documented evaluation format')
    ingest = actions.add_parser('import', help='Import grounded evidence as canonical drafts')
    ingest.add_argument('--run', required=True)
    ingest.add_argument('--dry-run', action='store_true')
    ingest.add_argument('--publish', action='store_true', help='Publish grounded provisional records under the recorded policy')
    ingest.add_argument('--expect-preview', metavar='SHA256',
                        help='Abort public changes unless the locked plan matches this dry-run fingerprint')


def dispatch(args):
    if args.lx_action=='image-report':
        from .runtime import read_run
        if read_run(args.run)['plan']['profile'].get('input_kind') == 'ordered_ocr':
            from .printed_report import report
        else:
            from .image_report import report
        return report(args.run)
    if args.lx_action == 'baseline':
        from .baseline import export_baseline
        return export_baseline(args.output, identity=args.run, dictionary=args.dictionary,
                               volume=args.volume, selected=args.page)
    if args.lx_action in ('gold-template', 'evaluate'):
        from .evaluation import gold_template, evaluate_run
        if args.lx_action == 'gold-template':
            return gold_template(args.output, identity=args.run, dictionary=args.dictionary,
                                 volume=args.volume, selected=args.page)
        return evaluate_run(args.run, args.gold, baseline_path=args.baseline)
    if args.lx_action == 'import':
        from .importer import import_run
        return import_run(args.run, dry_run=args.dry_run, publish=args.publish,
                          expect_preview=getattr(args,'expect_preview',None))
    if args.lx_action == 'validate': return validate_run(args.run)
    if args.lx_action == 'visualize': return visualize(args.run)
    if args.lx_action == 'stats': return statistics(args.run)
    profile = load_profile(args.dictionary, args.volume)
    pages = source_pages(profile, args.page, args.limit)
    from .image_page import prepare,source_groups
    settings = from_environment(args)
    retry=getattr(args,'retry_fragments',None)
    resolve=getattr(args,'resolve_image',False)
    rebind=getattr(args,'rebind_boxes',False)
    if rebind and (not getattr(args,'retry_image',None) or resolve or args.isolate_missing):
        raise ValueError('--rebind-boxes requires --retry-image without inference retries')
    if resolve and (not args.image_section or args.dictionary!='genkai' or args.isolate_missing):
        raise ValueError('--resolve-image requires Genkai --image-section without --isolate-missing')
    if retry and (not args.printed_layout or args.split_failed):
        raise ValueError('--retry-fragments requires --printed-layout and no --split-failed')
    if getattr(args,'split_pending',False) and not args.split_failed:
        raise ValueError('--split-pending requires --split-failed')
    if getattr(args,'isolate_missing',False) and not getattr(args,'retry_image',None):
        raise ValueError('--isolate-missing requires --retry-image')
    if getattr(args,'retry_image',None) and not args.image_section:
        raise ValueError('--retry-image requires --image-section')
    if getattr(args,'image_entry',None):
        if (not args.page or len(pages)!=1 or len(args.page)!=1 or args.image_section or args.printed_layout
                or args.image_continuation or args.split_failed or args.dictionary!='genkai'):
            raise ValueError('Select one Genkai page and one image entry')
        from .image_page import prepare_entry
        return run_group(args,settings,*prepare_entry(profile,pages,args.image_entry))
    if getattr(args,'image_continuation',False):
        if args.image_section or args.printed_layout or args.split_failed or not args.page:
            raise ValueError('Select a continuation alone with --page START-END')
        from .genkai_continuation import prepare_joined
        return run_group(args,settings,*prepare_joined(profile,pages))
    if getattr(args,'image_section',False):
        if args.printed_layout or args.split_failed:
            raise ValueError('Choose one image input type')
        from .image_page import prepare_section
        # Validate the entire page selection before spending tokens. Per-page
        # profiles still produce the same checkpoints as standalone runs.
        inputs=[prepare_section(profile,[page]) for page in pages]
        if not inputs:
            raise ValueError('No image sections selected')
        if resolve and any('numbered_senses' not in p or not group[0]['lineage'].get('slots')
                           for p,group in inputs):
            raise ValueError('Image resolution requires reviewed Genkai intervals with examples')
        if getattr(args,'retry_image',None):
            from .recovery import retry_image,resolve_image
            if len(inputs)!=1: raise ValueError('Select one reviewed spread')
            if resolve:
                return resolve_image(args.retry_image,*inputs[0],settings,resume=args.resume,dry_run=args.dry_run)
            return retry_image(args.retry_image,*inputs[0],settings,dry_run=args.dry_run,resume=args.resume,
                               isolate=getattr(args,'isolate_missing',False),rebind=rebind)
        return run_groups(args,settings,profile,inputs)
    if getattr(args,'printed_layout',False):
        from .printed_layout import prepare as order_printed
        profile,pages=order_printed(profile,pages)
        if args.split_failed or retry:
            from .runtime import read_run
            from .recovery import recover
            parent=read_run(args.split_failed or retry)['plan']
            if parent['pages']!=pages or parent['profile']!=profile:
                raise ValueError('Select the same printed pages and profile as the failed run')
            return recover(args.split_failed or retry,settings,dry_run=args.dry_run,resume=args.resume,
                           revise_prompt=bool(retry),
                           split_pending=args.split_pending)
        return run_group(args,settings,profile,pages)
    if getattr(args,'split_failed',None):
        raise ValueError('--split-failed requires --printed-layout')
    groups = list(source_groups(pages))
    if not groups:
        raise ValueError('No input pages selected')
    # Verify every source and image before the first billable call.
    inputs = [prepare(profile, group) for group in groups]
    return run_groups(args,settings,profile,inputs)


def run_groups(args,settings,profile,inputs):
    results = [run_group(args, settings, approved, selected) for approved,selected in inputs]
    if len(results)==1:
        return results[0]
    return {'dictionary':profile['dictionary'], 'volume':profile['volume'],
            'status':'planned_only' if args.dry_run else 'grouped', 'runs':results}


def run_group(args, settings, profile, pages):
    run = plan_run(profile, pages, settings)
    if getattr(args,'resolve_image',False):
        from .recovery import resolve_image,retry_budget
        if args.dry_run:
            return dict(run_id=run['id'],chunks=len(run['plan']['windows']),status='planned_only',
                        model_called=False,**retry_budget(profile,pages[0],0))
        execute(run,settings,args.resume)
        return resolve_image(run['id'],profile,pages,settings,resume=args.resume)
    if args.dry_run:
        return {'run_id': run['id'], 'dictionary': profile['dictionary'], 'volume': profile['volume'],
                'pages': [p['page'] for p in pages], 'chunks': len(run['plan']['windows']),
                'source_characters': sum(len(p['raw_text']) for p in pages), 'settings': settings.public(),
                'status': 'planned_only', 'model_called': False, 'output': str(ROOT / run['id'])}
    result = execute(run, settings, args.resume)
    return {**result, 'usage': statistics(run['id'])}
