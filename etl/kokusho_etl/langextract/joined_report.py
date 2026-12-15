"""Two independent facsimiles for one continuous Genkai definition."""
import json
from html import escape
from pathlib import Path

from ..storage import digest
from .image_page import verify_responses
from .genkai_continuation import prepare_joined, check_joined, READINGS
from .corpus import source_pages, load_profile
from .runtime import statistics, read_run
from .importer import evidence_record


def fragment(part):
    x,y,right,bottom=part['xyxy']
    n=part['page']
    x,y=max(0,x-20),max(0,y-20)
    return f"""<section><h2><a href="{escape(part['source_url'])}">{n}コマ ↗</a></h2>
    <canvas width="{right+20-x}" height="{bottom+20-y}" data-x="{x}" data-y="{y}"
        data-image="../{n}.jpg" aria-label="{n}コマの原画像"></canvas>
    <h3>NDL OCR</h3>{escape(part['ocr'])}
    <h3>画像からの補正翻刻</h3>{escape(part['text'])}
    <p>連結後の文字位置 [{part['start']}, {part['end']})</p></section>"""


def rejected_prediction(error):
    if error['reason']=='continuation_mismatch':
        return True
    # Empty headings fail schema validation before the continuation check.
    return (error['reason']=='invalid_attribute_shape:headword'
            and error.get('candidate',{}).get('attributes',{}).get('headword')=='')


def prior_attempts(root, pages, review):
    """Distinguish a revised transcription from rejected model responses."""
    seen=set()
    if fix:=review.get('opening_glyph'):
        run=fix['superseded_run']
        seen.add(run)
        original=read_run(run,root)['plan']
        verify_responses(original,root/run)
        first,last=original['pages']
        changed,tail=pages
        old_parts=first['lineage']['joined']['parts']
        new_parts=changed['lineage']['joined']['parts']
        path,=(root/run/'validation').glob('*.json')
        result=json.loads(path.read_bytes())
        entry,=result['entries']
        if (result['run_id']!=run or result['errors'] or result['status']!='image_check_passed'
                or digest(first['raw_text'].encode())!=fix['quote_sha256']
                or first['raw_text'].count(fix['prior'])!=1
                or first['raw_text'].replace(fix['prior'],fix['printed'])!=changed['raw_text']
                or last['raw_text']!=tail['raw_text']
                or [dict(old_parts[0],text=changed['raw_text']),old_parts[1]]!=new_parts):
            raise ValueError('Unrelated transcription before glyph correction')
        check_joined(entry,original['pages'])
        yield dict(run_id=run,reason=fix['note'],validation_sha256=digest(path.read_bytes()),
                   superseded_text=first['raw_text'],usage=statistics(run,root))
    for item in review.get('rejected_runs',[]):
        run=item['id']
        if run in seen or not item['reason'].strip():
            raise ValueError('Invalid rejected continuation attempt')
        seen.add(run)
        original=read_run(run,root)['plan']
        def source(p):
            return (p['source_id'],p['page'],p['raw_text'],p['lineage']['joined']['parts'])
        if list(map(source,original['pages']))!=list(map(source,pages)):
            raise ValueError('Rejected inference used different source fragments')
        verify_responses(original,root/run)
        path,=(root/run/'validation').glob('*.json')
        result=json.loads(path.read_bytes())
        if (result['run_id']!=run or result['entries'] or not result['errors']
                or not all(map(rejected_prediction,result['errors']))):
            raise ValueError('Not a rejected continuation')
        yield dict(run_id=run,reason=item['reason'],validation_sha256=digest(path.read_bytes()),
                   errors=result['errors'],usage=statistics(run,root))


def report(identity,root,plan,result):
    directory=root/identity
    verify_responses(plan,directory)
    profile=load_profile('genkai')
    nums=[p['page'] for p in plan['pages']]
    _,pages=prepare_joined(profile,source_pages(profile,nums),version=plan['profile']['version'])
    if pages!=plan['pages']:
        raise ValueError('Changed continuation source')
    entry,=result['entries']
    check_joined(entry,pages)
    entry=evidence_record(entry)
    joined=pages[0]['lineage']['joined']
    folder=root.parent/'genkai-992954'
    for part in joined['parts']:
        if digest((folder/f"{part['page']}.jpg").read_bytes())!=part['image_sha256']:
            raise ValueError('Image digest mismatch')
    target=folder/identity
    target.mkdir(exist_ok=True)
    name=f'genkai-{nums[0]}-{nums[1]}-joined'
    fields=''.join(f"<dt>{escape(k)}</dt><dd>{escape(value['text'])}</dd>"
                   for k,values in entry['fields'].items() for value in values)
    published=[p for path in (directory/'publication').glob('*.json')
               if (p:=json.loads(path.read_bytes())).get('status')=='published' and p.get('database_written') and not p.get('replayed')]
    status='未校正・未登録'
    if published:
        pub,=published
        audit=json.loads(Path(f'config/extraction/genkai-{nums[1]}-join.json').read_bytes())
        previous=audit.get('index_only_id') or audit['previous_id']
        if 'index_only_id' in audit and pub.get('redirects'):
            raise ValueError('Unexpected redirect for an index-only entry')
        destination=previous
        if audit.get('redirect_unindexed'):
            destination=pub['redirects'][previous]
            if destination==previous or len(pub['redirects'])!=1:
                raise ValueError('Invalid continuation redirect')
        if (pub['run_id']!=identity or pub['entry_ids']!=[destination]
                or audit['record_sha256']!=entry['record_sha256'] or pub['errors']):
            raise ValueError('Publication evidence mismatch')
        status='未校正・暫定公開　'+destination
        evidence=dict(run_id=identity,joined={**joined,'status':'provisional'},audit=audit,
                      extraction=entry,usage=statistics(identity,root),publication=pub)
        review=json.loads(READINGS.read_bytes())[str(nums[1])]
        rejected=list(prior_attempts(root,pages,review))
        if rejected:
            evidence['rejected_attempts']=rejected
            evidence['cumulative_usage']={key:sum(row['usage'][key] for row in [evidence,*rejected])
                for key in ('successful_requests','request_seconds','input_tokens_measured','output_tokens_measured')}
            status+='　再推論前の不採用理由　'+'、'.join(escape(r['reason']) for r in rejected)
        Path('docs/evidence',name+'.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
    html=f"""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>言海　コマをまたぐ語義</title>
<style>body{{margin:2rem auto;padding:0 4%;max-width:55rem;background:#faf9f5;color:#20383f;font:16px/1.65 system-ui}}
main{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5%}}
canvas{{height:42vh;max-width:100%;object-fit:contain}} h3,dt{{font-size:.9rem;color:#496366;margin-bottom:.2rem}}
a{{color:#10595c}}dd{{margin:0}}h1,h2{{font-family:serif}}</style>
<h1>言海　{escape(joined['headword'])}</h1>{escape(status)}
<main>{''.join(map(fragment,joined['parts']))}</main>
<p>{escape(joined['note'])}</p><h2>モデル抽出と補正翻刻の一致</h2>
<p>{escape(entry['raw_text'])}</p><dl>{fields}</dl>
<a href="../../langextract/{identity}/visualization/index.html">LangExtract 出力</a>
<script>for(const canvas of document.querySelectorAll('canvas')){{
 const img=new Image();img.onload=()=>canvas.getContext('2d').drawImage(img,-canvas.dataset.x,-canvas.dataset.y);
 img.src=canvas.dataset.image;
}}</script></html>"""
    (target/'index.html').write_text(html)
    return dict(report=str(target/'index.html'),pages=nums,eligible=1)
