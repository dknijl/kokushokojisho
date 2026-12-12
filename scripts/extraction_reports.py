"""Link local image reviews to their model evidence and raw LX visualizations."""
from html import escape
from pathlib import Path
import json

def genkai_reports():
    for sheet in sorted(Path('docs/evidence').glob('genkai-*-section.json'),
                        key=lambda p:int(p.stem.split('-')[1])):
        n=int(sheet.stem.split('-')[1])
        if n<=100:
            continue
        name=f'genkai-{n}-section'
        evidence=json.loads(sheet.read_bytes())
        rows=evidence['summary']['index_rows']
        extra=evidence['summary'].get('supplemental_rows',0)
        if (len(evidence['rows'])!=rows+extra or sum(bool(r.get('supplement')) for r in evidence['rows'])!=extra
                or evidence['source_url']!=f'https://dl.ndl.go.jp/pid/992954/1/{n}'):
            raise ValueError(f'Invalid ledger for {name}')
        suffix=f'・索引外{extra}件' if extra else ''
        yield (f'言海　{n}コマ・索引{rows}件{suffix}',name,'genkai-992954')


def iroha_release():
    ledgers = Path('docs/evidence').glob('iroha-middle-3-v*.json')
    for ledger in sorted(ledgers, key=lambda f:int(f.stem.rsplit('v',1)[1]), reverse=True):
        if json.loads(ledger.read_bytes()).get('released'):
            return ledger.stem
    raise ValueError('Missing Iroha publication ledger')


REPORTS = [
    ('色葉字類抄　中巻 3コマ',iroha_release(),'iroha-3438234-3'),
    ('節用集　101コマ','setsuyo-101','setsuyo-3439535'),
    ('言海　98コマ・右頁上段の一部','genkai-98-section','genkai-992954'),
    ('言海　99コマ・左頁中段の一部','genkai-99-section','genkai-992954'),
    ('言海　100コマ・見開き6段の一部','genkai-100-section','genkai-992954'),
    *genkai_reports(),
    *((f"言海　{path.stem.split('-')[1]}コマ・再判定 " +
       json.loads(path.read_bytes())['rows'][0]['index_reading'],path.stem,'genkai-992954')
      for path in sorted(Path('docs/evidence').glob('genkai-*-entry-*.json'))),
    *((f"言海　{path.stem.split('-')[1]}〜{path.stem.split('-')[2]}コマ・"
       + json.loads(path.read_bytes())['joined']['headword'],path.stem,'genkai-992954')
      for path in sorted(Path('docs/evidence').glob('genkai-*-joined.json'))),
    ('辞林　52コマ・左頁下段の一部','jirin-52-section','jirin-863016'),
    ('辞林　51〜52コマ','jirin-51-52','jirin-863016'),
    ('言海　98〜99コマ','genkai-98-99','genkai-992954'),
]


def summary_table(data):
    names={'iroha':'色葉字類抄','setsuyo':'節用集','genkai':'言海','jirin':'辞林'}
    def fraction(pair):
        a,b=pair
        return f'{a:,}/{b:,}' if b else '―'
    lines=[]
    for key,name in names.items():
        m=data['dictionaries'].get(key)
        if not m:
            continue
        u=m['usage']
        heads=m['clear_headwords']
        first=m['first_pass']
        missing=f"（{first['unavailable']}件計測なし）" if first['unavailable'] else ''
        lines.append(f"""<tr><th>{name}</th><td>{m['published']}</td>
        <td>{fraction(first['intervals_exact'])}{missing}</td>
        <td>{fraction(first['head_reading_pairs'])}</td>
        <td>{heads['matches']}/{heads['references']}</td>
        <td>{fraction(m['head_reading_pairs'])}</td><td>{fraction(m['definition_lists_exact'])}</td>
        <td>{fraction(m['variant_lists_exact'])}</td><td>{fraction(m['intervals_exact'])}</td><td>{m['assisted_intervals']}</td>
        <td>{u['successful_requests']}</td><td>{u['request_seconds']:,.1f}</td></tr>""")
    return """<div style="overflow-x:auto"><table><caption>補正翻刻と抽出結果の一致</caption>
    <thead><tr><th>辞書</th><th>公開</th><th>初回の引用範囲</th><th>初回の見出しと読み</th>
    <th>見出し</th><th>見出しと読み</th><th>語義</th>
    <th>見出しと異表記</th><th>引用範囲</th><th>範囲指定</th><th>推論回数</th><th>応答秒数</th></tr></thead>
    <tbody>"""+''.join(lines)+"""</tbody></table></div>
    <p>見出し・読み・語義は判読できた対象、引用範囲は保留を含む全枠での一致数です。― は対象なし。
    初回は各検証の最初の推論で、計測できなかった資料は初回の分母から除きます。ほかの列は再推論を含む結果です。
    異表記は別表記を判読した項目で、見出しと異表記の並びが全て一致した件数です。
    コマをまたぐ語義の連結、段組を復元したOCRの別実験、TSVから直接取り込んだ類聚名義抄はこの表の集計外です。</p>"""


def build():
    root=Path('data/processed')
    rows=[]
    expected={}
    for title,name,folder in REPORTS:
        evidence=Path('docs/evidence')/(name+'.json')
        data=json.loads(evidence.read_bytes())
        run=data['run_id']
        url=f'{folder}/{run}/index.html'
        lx=f'langextract/{run}/visualization/index.html'
        if not all((root/link).is_file() for link in (url,lx)):
            raise FileNotFoundError('Run lx visualize for '+run)
        publication=data.get('publication') or {}
        if 'metrics' in data:
            expected[name]=run
            m=data['metrics']
            stats=f"補正翻刻 {m['slots']}枠　引用範囲の一致 {m['aligned']}　全属性の一致 {m['field_matches']}　今回の抽出で不採用 {m['held']}枠"
            assisted=data.get('summary',{}).get('assisted_intervals',0)
            if assisted:
                stats+=f"　うち画像で境界を指定して再推論 {assisted}枠"
            if 'released' in data:
                stats+=f"　前版から{data['retained_entries']}件を維持、今回の新規公開{publication['entries']}件、未公開{m['slots']-len(data['released'])}枠"
            if data.get('same_input_trials'):
                first=data['same_input_trials'][0]['metrics']
                stats+=(f"　同じ翻刻の初回から今回までの読みの誤付与 {first['spurious_readings']}件 → {m['spurious_readings']}件"
                        f"　照合を通過した項目 {first['eligible']}件 → {m['eligible']}件")
            elif publication.get('errors'):
                stats+=f"　公開時の保留 {len(publication['errors'])}"
            for prior in data.get('parents',[]):
                if prior.get('interrupted'):
                    stats+=f"　初回中断後に{prior['reused']}区間を引き継ぎ、未完了の{prior['unfinished']}区間を再推論（失敗した出力は不採用）"
            usage=data.get('cumulative_usage',data['usage'])
        elif 'joined' in data:
            stats='コマをまたぐ1項目を連結し、両方の原画像と照合。単独コマの集計外。'
            usage=data.get('cumulative_usage',data['usage'])
            if data.get('rejected_attempts'):
                stats+=f" 不採用の応答{len(data['rejected_attempts'])}件を含む計{usage['successful_requests']}回の推論。"
        else:
            m=data['image_checks']
            stats=f"段組復元後のOCR　原文照合を通った候補 {m['output_candidates']}　画像確認箇所 {m['image_checks']}　候補の保留 {m['held']}"
            usage=data['totals']
        a,b=usage['input_tokens_measured'],usage['output_tokens_measured']
        token_label=f'入力 {a:,} ／ 出力 {b:,} トークン'
        if dialogue:=data.get('dialogue'):
            token_label=(f"{escape(dialogue['model'])}（対話） {dialogue['requests']}件の応答　"
                         f"経過 {dialogue['wall_seconds']:.1f}秒　トークン数と費用は未計測")
        rows.append(f"""<article><h2><a href="{url}">{escape(title)}</a></h2>
        <strong>公開 {publication.get('entries',0)+data.get('retained_entries',0)}件</strong>
        <p>{stats}</p>
        <p>{token_label}</p>
        <a href="{lx}">LangExtract 出力</a>　<a href="../../{evidence}">判定と使用量</a></article>""")
    doc="""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>国書古辞書　原画像と抽出結果</title>
<style>
body{margin:2rem auto;padding:0 5%;max-width:62rem;background:#faf9f5;color:#20383f;font:16px/1.7 system-ui}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
caption{text-align:left;font-weight:600}td,th{text-align:right;padding:.4rem;white-space:nowrap;border-bottom:1px solid #ccd7d2}
th:first-child{text-align:left}
h1,h2{font-family:serif}h2{display:inline-block;margin:.3rem 0;font-size:1.25rem}a{color:#10595c;text-underline-offset:.25em}
article{border-top:1px solid #ccd7d2;padding:1rem 0}article p{margin:.2rem 0;color:#40565b}strong{display:inline-block;margin-left:1rem;color:#923d2e}
</style><h1>国書古辞書　原画像と抽出結果</h1>
<p>資料名を開き、項目を選ぶと画像とモデル出力を照合できます。すべて未校正です。公開件数には既存の項目に紐付けたものを含みます。</p>
<p>枠は画像から改段を復元した範囲です。保留には未照合の候補も含みます。人による全件評価は未実施です。</p>"""
    comparison=Path('docs/evidence/image-sample-comparison.json')
    if comparison.is_file():
        table=json.loads(comparison.read_bytes())
        if 'dictionaries' in table:
            if {k:v['run_id'] for k,v in table['samples'].items()}!=expected:
                raise ValueError('Rebuild image comparison before generating reports')
            doc+=summary_table(table)
        doc+='<p><a href="../../docs/evidence/image-sample-comparison.json">AI判読との一致・従来のOCR解析との比較</a>　判読できた枠での開発時の比較です。</p>'
    doc+=''.join(rows)+"""<p>実行環境はローカルのOllama。外部推論APIの利用料なし。電力費は未計測です。補正翻刻の再試行は継承元も含めて集計、段組復元後のOCRは分割前の親実行を含む実測です。HTTPエラーで報告されなかった使用量は含みません。</p></html>"""
    (root/'extraction-reports.html').write_text(doc)


if __name__=='__main__':
    build()
