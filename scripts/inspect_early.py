"""Review-only OCR box predictions. No model, API calls or dictionary writes."""
import html
import json
from collections import defaultdict
from pathlib import Path

from kokusho_etl.langextract import early
from kokusho_etl.langextract.baseline import project_predictions
from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.storage import canonical, digest, save_immutable

SAMPLES = [('iroha','上',[52,53]),('iroha','中',[35,36]),('iroha','下',[76,77]),
           ('setsuyo','本文',[101,102])]
ROOT = Path('data/processed/early-inspection')
NOTICE = ('<p>未校正のOCRから規則で拾った候補です。比較専用です。'
          'モデルの推論や人の校訂は行っていません。公開辞書への登録前です。</p>')
STYLE = """<style>body{font:17px/1.85 sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;
color:#233b40;background:#faf9f5}a{color:#115a60}h1{font-size:1.5rem}h2{font-size:1.2rem}
table{border-collapse:collapse;width:100%}td,th{text-align:left;border-bottom:1px solid #ccd7d5;padding:.3rem}
li{display:inline-block;margin:.4rem}pre{white-space:pre-wrap}summary{cursor:pointer}</style>"""


def header(title):
    return ('<!doctype html><html lang="ja"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)}</title>{STYLE}<body><h1>{html.escape(title)}</h1>')


def render(page,rows,issues,title):
    text=page['raw_text']
    table=[]
    for row in rows:
        start,end=row['citations'][0]['start'],row['citations'][-1]['end']
        table.append(f"<tr><td>{start}–{end}</td><td>{html.escape(row['headword'])}</td>"
                     f"<td>{html.escape(row['reading'] or '—')}</td></tr>")
    view='<pre>'+html.escape(text or 'OCR本文なし')+'</pre>'
    held=''.join('<p>'+html.escape(str(item.get('start',''))+' '+item.get('raw_text',item['reason']))+'</p>'
                 for item in issues)
    return (header(title)+f'<a href="index.html">一覧</a>　<a href="{html.escape(page["source_url"])}">'
            '国立国会図書館の原典（PDM）</a>'+NOTICE+view+
            '<table><tr><th>文字位置</th><th>見出し候補</th><th>読み候補</th></tr>'+
            ''.join(table)+'</table>'+f'<h2>位置の照合を保留した箇所　{len(issues)}件</h2>'+held+'</body></html>')


def inspect(dictionary,volume,sample):
    profile=load_profile(dictionary,volume)
    pages=source_pages(profile)
    rows,issues=early.predict(dictionary,pages)
    _,audit=project_predictions(rows,pages)
    assert not audit['unlocated_fields']
    blocked=early.excluded_pages(profile,None)
    training={e['page'] for e in profile['examples']}
    assert set(sample).isdisjoint(training|blocked)
    by_page=defaultdict(list)
    held=defaultdict(list)
    for row in rows:
        by_page[row['page']].append(row)
    for issue in issues:
        held[issue['page_id']].append(issue)
    title=pages[0]['source']['title']+'　'+volume
    links=[]
    for p in pages:
        n=p['page']
        if p['id']=='3438234_3':
            published=Path('docs/evidence/iroha-middle-3.json')
            if published.exists():
                identity=json.loads(published.read_bytes())['run_id']
                report=Path('data/processed/iroha-3438234-3')/identity/'index.html'
                if report.is_file():
                    target=f'../iroha-3438234-3/{identity}/index.html'
                    (ROOT/(p['id']+'.html')).write_text(header('中巻3コマ')+
                        f'<a href="{target}">原画像とLLM抽出結果の照合を開く</a></body></html>')
                    links.append(f'<li><a href="{target}">3コマ（画像とLLM抽出）</a></li>')
                    continue
        label='手本' if n in training else '評価用' if n in sample else ''
        path=ROOT/(p['id']+'.html')
        path.write_text(render(p,by_page[n],held[p['id']],f'{title}　{n}コマ'))
        links.append(f'<li><a href="{path.name}">{n}コマ</a>（{len(by_page[n])}件）{label}</li>')
    stored=canonical({'profile':profile,'batch_id':pages[0]['batch_id'],'rows':rows,'issues':issues,
                      'version':early.VERSION,'excluded':sorted(blocked),'audit':audit})
    save_immutable(ROOT/(digest(stored)+'.json'),stored)
    summary=dict(source_id=profile['source_id'],volume=volume,pages=len(pages),excluded=len(blocked),
                 pages_with_text=sum(bool(p['raw_text'].strip()) for p in pages),
                 candidates=len(rows),reading_candidates=sum(bool(r['reading']) for r in rows),
                 held=len(issues),unlocated_fields=audit['unlocated_fields'],artifact=digest(stored),
                 sample_pages=sample,example_pages=sorted(training))
    return summary, (f'<h2>{html.escape(title)}</h2><p>対象 {len(pages)}コマ　候補 {len(rows):,}件　'
                     f'保留 {len(issues)}件　翻刻のため除外 {len(blocked)}コマ</p><ul>'+''.join(links)+'</ul>')


if __name__=='__main__':
    ROOT.mkdir(parents=True,exist_ok=True)
    summaries,sections=zip(*(inspect(*s) for s in SAMPLES))
    body=header('色葉字類抄・節用集　原文照合')+NOTICE
    body+='<p>独立した正解データを作る場合には、予測が表示されない注釈用ファイルを使ってください。</p>'
    (ROOT/'index.html').write_text(body+''.join(sections)+'</body></html>')
    report={'parser':early.VERSION,'parser_sha256':digest(Path(early.__file__).read_bytes()),
            'model_called':False,'published':False,'accuracy':None,'volumes':summaries}
    Path('docs/evidence/early-ocr-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False))
