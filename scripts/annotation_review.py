"""Build source-only offline annotation sheets or check a reviewer's JSON."""
import argparse
from html import escape
import json
from pathlib import Path

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.evaluation import check_dataset, independent_pages, page_identity
from kokusho_etl.langextract.runtime import read_run

# Fixed independent samples also used by the baseline/evaluation instructions.
SAMPLES = (
    ('genkai','1-4',98,'言海　第1–4冊'),
    ('jirin','1907',51,'辞林　明治40年版'),
    ('iroha','上',52,'色葉字類抄　巻上'),
    ('iroha','中',35,'色葉字類抄　巻中'),
    ('iroha','下',76,'色葉字類抄　巻下'),
    ('setsuyo','本文',101,'節用集　育徳財団版'),
)
ROOT = Path('data/reviews/independent')


def sample(dictionary,volume,start):
    profile=load_profile(dictionary,volume)
    pages=source_pages(profile,[start,start+1])
    independent_pages(profile,pages)
    if [p['page'] for p in pages] != [start,start+1]:
        raise ValueError('The full source sample is required')
    return {'profile':profile,'pages':pages}


def sheet(plan,title):
    # Do not embed profile examples, old annotations, model output or predictions.
    data=dict(title=title,dictionary=plan['profile']['dictionary'],source_id=plan['profile']['source_id'],
              pages=page_identity(plan['pages']),
              originals=[{k:p[k] for k in ('id','page','source_url','raw_text')} for p in plan['pages']])
    template=Path(__file__).with_name('annotation_review.html').read_text()
    if plan['profile'].get('input_kind')=='image_transcription':
        template=template.replace('未校正OCR','画像に基づくAI補正翻刻（未校正）')
    if plan['profile'].get('input_kind')=='ordered_ocr':
        template=template.replace('未校正OCR','段組の読み順を復元したOCR（未校正）')
    return template.replace('<!--TITLE-->',escape(title)).replace('<!--SOURCE-->',
            json.dumps(data,ensure_ascii=False).replace('<',r'\u003c'))


def build():
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    items=[]
    for dictionary,volume,start,title in SAMPLES:
        plan=sample(dictionary,volume,start)
        path=ROOT/(plan['profile']['source_id']+'.html')
        path.write_text(sheet(plan,title))
        items.append(f'<li><a href="{path.name}">{escape(title)}　{start}–{start+1}コマ</a></li>')
    index=ROOT/'index.html'
    index.write_text("""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>国書古辞書　原文の確認</title>
<style>body{margin:7vh auto;padding:1rem;max-width:38rem;font:17px/1.9 sans-serif;
background:#fbfaf5;color:#243940}a{display:block;padding:.7rem 0;color:#135b60}
li{border-top:1px solid #ced9d4}ul{list-style:none;padding:0}</style>
<h1>原文の確認</h1><p>見出し、読み、語義を原文から選んで記録します。
各資料は2コマです。下書きと確認結果は端末に保存してください。公開辞書には送信されません。</p>
<ul>"""+''.join(items)+'</ul><p>国立国会図書館デジタルコレクションの未校正OCR（PDM）を使用しています。</p></html>')
    print(index)


def review_run(identity,check=None):
    plan=read_run(identity)['plan']
    independent_pages(plan['profile'],plan['pages'])
    if check:
        entries=check_dataset(json.loads(check.read_bytes()),plan,gold=True)
        if not entries: raise ValueError('Empty review')
        print(json.dumps({'run':identity,'entries':len(entries),'status':'review_format_and_source_spans_checked'}))
        return
    first=plan['pages'][0]
    title=f"{first['source']['title']}　{first['volume']}　{first['page']}コマから"
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    target=ROOT/(identity+'.html')
    target.write_text(sheet(plan,title))
    print(target)


def verify(path):
    dataset=json.loads(path.read_bytes())
    if not isinstance(dataset,dict):
        raise ValueError('A review must be a JSON object')
    for dictionary,volume,start,_ in SAMPLES:
        if dataset.get('dictionary') != dictionary:
            continue
        plan=sample(dictionary,volume,start)
        if dataset.get('source_id')!=plan['profile']['source_id']:
            continue
        entries=check_dataset(dataset,plan,gold=True)
        if not entries:
            raise ValueError('Empty review of nonempty dictionary pages')
        print(json.dumps({'source_id':dataset['source_id'],'pages':len(plan['pages']),
                          'entries':len(entries),'status':'review_format_and_source_spans_checked'}))
        return
    raise ValueError('Unknown evaluation sample')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',type=Path)
    parser.add_argument('--run',help='Use the exact input transcript of an extraction run')
    args=parser.parse_args()
    try:
        if args.run:
            review_run(args.run,args.check)
        elif args.check:
            verify(args.check)
        else:
            build()
    except (ValueError, OSError) as problem:
        parser.error(str(problem))
