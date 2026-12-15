"""Validate curated explanation evidence against all seven immutable source volumes."""
import json
from pathlib import Path
from kokusho_etl.provisional import prepare_source,public_detail
from kokusho_etl.structured import ADAPTERS
from audit_dictionary_coverage import audit_volume,write_audit
volumes=[];drafts=[];coverage=[]
for pid in ADAPTERS:
 result,identity=prepare_source(pid)
 coverage.append(audit_volume(result,identity))
 entries=[e for e in result['entries'] if any(s.get('definition_modern') for s in e['senses'])]
 print(pid,'entries',len(entries),'senses',sum(len(e['senses']) for e in entries),'forms',sum(len(e.get('forms',[])) for e in entries),'artifact',identity,flush=True)
 volumes.append({'source_id':pid,'artifact_id':identity,'entries':len(result['entries']),'modern_entries':len(entries),'modern_senses':sum(len(e['senses']) for e in entries),'forms':sum(len(e.get('forms',[])) for e in entries)})
 for entry in entries:
  detail=public_detail(entry,{**result['source'],'id':pid},identity)
  drafts.append({'id':detail['id'],'key':entry['id'],'reading':entry['reading'],'forms':[f['text'] for f in entry.get('forms',[])],
   'senses':[{'modern':s['definition_modern'],'original':s['definition_original'],'url':s['citations'][0]['source_url'],'source_id':pid,'page':s['citations'][0]['page']} for s in detail['senses']]})
write_audit(coverage)
from kokusho_etl.genkai_headers import prepare_links
header_report, items = prepare_links()
for base, prior, detail in items:
 sense=detail['senses'][0]
 if not sense['definition_modern']:continue
 c=sense['citations'][0]
 assert c['quote']==sense['definition_original'] and c['source_id']=='992954'
 drafts.append({'id':detail['id'],'key':detail['extraction_id'],'reading':detail['reading'],'forms':[],
  'senses':[{'modern':sense['definition_modern'],'original':c['quote'],'url':c['source_url'],'source_id':c['source_id'],'page':c['page']}]})
from kokusho_etl.genkai_drafts import published_drafts
from kokusho_etl.genkai_joined_forms import published_forms
by_id = {d['id']: d for d in drafts}
assert len(by_id) == len(drafts)
for draft in published_drafts():
 if draft['id'] in by_id:
  raise ValueError('Repeated public draft ID')
 by_id[draft['id']] = draft
for entry, release in published_forms().items():
 draft=by_id[entry]
 assert not draft['forms'] and draft['key']==release['forms'][0]['derivation']['index_id']
 draft['forms']=[f['text'] for f in release['forms']]
# The original editorial TSV remains immutable. A recorded publication may
# carry the same explanation into a longer, image-backed dictionary entry.
for old in drafts:
 if old['senses'][0]['source_id'] != '992954':
  continue
 ledger = Path(f"docs/evidence/genkai-{old['senses'][0]['page']}-section.json")
 if not ledger.exists():
  continue
 current = json.loads(ledger.read_bytes())['publication'].get('redirects', {}).get(old['id'])
 if not current:
  continue
 target = by_id[current]
 if ('image_reference' not in target or old['reading'] != target['reading']
     or not set(old['forms']) <= set(target['forms'])
     or not all(new['modern'].startswith(prior['modern']) and new['url'] == prior['url']
                for new, prior in zip(target['senses'], old['senses'], strict=True))):
  raise ValueError('Archived OCR draft is missing from its published replacement')
 del by_id[old['id']]
drafts = list(by_id.values())
assert len({d['id'] for d in drafts})==len(drafts)
report={'scope':'AI drafts; exact OCR or image transcription quote/span validation, not human correction or scholarly evaluation',
 'header_links':header_report,
 'volumes':volumes,'modern_entries':len(drafts),'distinct_readings':len({d['reading'] for d in drafts}),'modern_senses':sum(len(d['senses']) for d in drafts),'attested_forms':sum(len(d['forms']) for d in drafts),'drafts':drafts}
Path('docs/evidence/modern-coverage.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
review=['# 現代語説明案と原辞書の根拠','',f"{report['modern_entries']}項目・{report['modern_senses']}語義、異なる読み{report['distinct_readings']}語。原辞書の用例・活用表から登録した語形{report['attested_forms']}件。",'',
 '全てAI説明案・未校正・未審査です。利用者の暫定公開許可に基づく公開で、人の校訂済みを意味しません。原文はNDLのOCRまたは原画像に基づくAI補正翻刻と照合しています。各項目の全ての語義を現代語化したものではありません。',
 '', '資料はNDLのPDM確認済み3辞書7巻です。[資料別の権利・利用条件](ocr-collection.md)と公開画面 `/sources` に一覧を掲載しています。','',
 '|読み|現代語の説明案|根拠原文|NDL出典|','|---|---|---|---|']
for draft in sorted(drafts,key=lambda d:(d['reading'],d['key'])):
 for sense in draft['senses']:
  source=f"[{sense['source_id']}・{sense['page']}コマ{'（AI補正翻刻）' if 'image_reference' in draft else ''}]({sense['url']})"
  if 'continuation' in sense:
   tail=sense['continuation']
   source+=f"・[続き {tail['page']}コマ]({tail['url']})"
  review.append('|'+ '|'.join([draft['reading'],sense['modern'].replace('|','｜'),sense['original'].replace('|','｜'),source])+'|')
Path('docs/reader-review.md').write_text('\n'.join(review)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('volumes','drafts')},ensure_ascii=False))
