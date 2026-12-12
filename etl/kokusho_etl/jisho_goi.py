"""Direct import of pinned public Jisho-goi tables, without OCR or model calls."""
import json
import re
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from .storage import canonical,digest,save_immutable

LOCK=Path('data/jisho-goi-20261211.json')
VERSION='jisho-goi-table-v1'
BASE='https://jisho-goi.kojisho.com'
LICENSE={'label':'CC BY 4.0','url':'https://creativecommons.org/licenses/by/4.0/'}
CHANGES='公開検索結果を構造化して収録。原表記・朱書き・補読記号を保持。検索用に表示記号を除いた語形と平仮名表記を別途追加。語義の補完・OCR・AI抽出は行っていません。'
HEADERS={
 'jiruisho':['','見出し語','声点','所属篇','所属部','前田本所在','前田本画像URL','黒川本所在','黒川本画像URL','音訓','語形','注文','作成者注'],
 'bunmei':['','NDLリンク','語頭記号','見出し語原表記','語形原表記','声点','左傍訓','注','項目種別','部','門'],
}


class TableParser(HTMLParser):
    """Capture a single public table and raw HTML cell/record locations."""
    def __init__(self,text):
        super().__init__(convert_charrefs=True)
        self.offsets=[0]+[m.end() for m in re.finditer('\n',text)]
        self.tables=0;self.in_table=False;self.rows=[];self.row=None;self.cell=None

    def position(self):
        line,column=self.getpos()
        return self.offsets[line-1]+column

    def handle_starttag(self,tag,attrs):
        pos=self.position()
        if tag=='table':
            self.tables+=1
            if self.tables!=1:raise ValueError('Expected one public result table')
            self.in_table=True
        if not self.in_table:return
        if tag=='tr':
            if self.row is not None:raise ValueError('Nested result row')
            self.row={'cells':[],'html_start':pos}
        if tag in ('td','th') and self.row is not None:
            if self.cell is not None:raise ValueError('Nested result cell')
            self.cell={'text':'','links':[],'html_start':pos+len(self.get_starttag_text())}
        if tag=='a' and self.cell is not None:
            href=dict(attrs).get('href')
            if href is not None:self.cell['links'].append(href)
        if tag=='br' and self.cell is not None:self.cell['text']+='\n'

    def handle_data(self,text):
        if self.cell is not None:self.cell['text']+=text

    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:
            self.cell['html_end']=self.position()
            self.row['cells'].append(self.cell);self.cell=None
        if tag=='tr' and self.row is not None:
            if self.cell is not None:raise ValueError('Unclosed cell')
            self.row['html_end']=self.position()+len('</tr>')
            self.rows.append(self.row);self.row=None
        if tag=='table':self.in_table=False


def parse_table(html):
    """Retain raw HTML separately; produce a labelled visible-text projection."""
    parser=TableParser(html);parser.feed(html);parser.close()
    if parser.tables!=1 or len(parser.rows)<2 or parser.in_table or parser.row is not None:
        raise ValueError('Missing or incomplete public table')
    headers=[c['text'] for c in parser.rows[0]['cells']]
    fragments=[];position=0
    for row in parser.rows[1:]:
        if len(row['cells'])!=len(headers):raise ValueError('Public table column count changed')
        row['start']=position
        for i,cell in enumerate(row['cells']):
            if i:fragments.append('\t');position+=1
            cell['start']=position;fragments.append(cell['text']);position+=len(cell['text']);cell['end']=position
        row['end']=position;fragments.append('\n');position+=1
    text=''.join(fragments)
    return {'headers':headers,'rows':parser.rows[1:],'text':text,'text_sha256':digest(text.encode())}


def ndl_location(url,label):
    match=re.fullmatch(r'https://dl.ndl.go.jp/(?:pid/([0-9]+)/1/([0-9]+)|info:ndljp/pid/([0-9]+)/([0-9]+))',url)
    if not match:raise ValueError('Invalid public NDL link')
    pid,page=(match[1],match[2]) if match[1] else (match[3],match[4])
    if int(page)<1:raise ValueError('Invalid NDL page')
    return {'pid':pid,'page':int(page),'label':label,'url':f'https://dl.ndl.go.jp/pid/{pid}/1/{int(page)}','original_url':url}


def source_readings(dataset,cells):
    """Separate the source's explicit left-margin alternatives without inferring words."""
    index=10 if dataset=='jiruisho' else 4
    cell=cells[index];values=[]
    if cell['text'] not in ('','-','ー'):
        values.append({'kind':'headword_reading','label':cells[9]['text'] if dataset=='jiruisho' else '右傍語形',
                       'original':cell['text'],'start':cell['start'],'end':cell['end'],'character_position':None})
    if dataset=='bunmei':
        cell=cells[6];offset=0
        for position,group in enumerate(cell['text'].split('、'),1):
            alternative_offset=0
            for value in group.split('・'):
                if value not in ('','-','ー'):
                    start=cell['start']+offset+alternative_offset
                    values.append({'kind':'character_reading','label':'左傍音訓','original':value,
                                   'start':start,'end':start+len(value),'character_position':position})
                alternative_offset+=len(value)+1
            offset+=len(group)+1
    return values


def build_entries(dataset,table):
    """Keep explicit source identities; quarantine missing positions, never guess."""
    if dataset not in HEADERS or table['headers']!=HEADERS[dataset]:raise ValueError('Public table schema changed')
    entries=[];errors=[];seen=set()
    for row in table['rows']:
        cells=row['cells'];head=1 if dataset=='jiruisho' else 3
        links=cells[head]['links']
        if dataset=='bunmei' and links==['/bunmei#N/A'] and not cells[1]['links']:
            errors.append({'reason':'missing_source_location','row':row});continue
        if len(links)!=1:raise ValueError('Missing or ambiguous entry link')
        match=re.fullmatch(r'/'+dataset+r'/([0-9]+(?:_[0-9]+){0,2})',links[0])
        if not match:raise ValueError('Invalid public entry identity: '+links[0])
        key=dataset.upper()+':'+match[1]
        if key in seen:raise ValueError('Duplicate public entry identity')
        seen.add(key)
        locations=[]
        for index,loc in ([(6,5),(8,7)] if dataset=='jiruisho' else [(1,0)]):
            if len(cells[index]['links'])>1:raise ValueError('Ambiguous NDL location')
            if cells[index]['links'] and cells[index]['links'][0]:locations.append(ndl_location(cells[index]['links'][0],cells[loc]['text']))
        if not locations or not cells[head]['text']:
            errors.append({'reason':'missing_source_location_or_headword','row':row});continue
        reading=10 if dataset=='jiruisho' else 4;note=11 if dataset=='jiruisho' else 7
        entries.append({'key':key,'dataset':dataset,'entry_url':BASE+links[0],'headword':cells[head]['text'],
                        'reading':cells[reading]['text'],'readings':source_readings(dataset,cells),'note':cells[note]['text'],'note_span':{'start':cells[note]['start'],'end':cells[note]['end']},
                        'fields':[{'label':label or '所在／行番号','value':c['text'],'start':c['start'],'end':c['end'],'html_start':c['html_start'],'html_end':c['html_end']} for label,c in zip(table['headers'],cells)],
                        'locations':locations,'row':row})
    return entries,errors


def projected_spelling(value):
    # Red ink and supplied letters are explicitly marked by the source editors.
    value=re.sub(r'(?:ー|同)(?=（)', '',value)
    return value.translate(str.maketrans('','','《》（）'))


def search_forms(entry):
    """Derive lookup spellings only from supplied letters; retain originals."""
    forms=[{'text':entry['headword'],'type':'headword'},{'text':entry['key'],'type':'source_entry_id'}]
    written=projected_spelling(entry['headword'])
    if written!=entry['headword'] and written:forms.append({'text':written,'type':'variant'})
    reading=projected_spelling(entry['reading'])
    if re.fullmatch('[ぁ-ゖァ-ヺーゝゞヽヾ]+',reading or ''):
        hira=''.join(chr(ord(c)-0x60) if 0x30a1<=ord(c)<=0x30f6 else c for c in reading)
        forms += [{'text':reading,'type':'historical_kana'},{'text':hira,'type':'historical_kana'}]
    return list({(f['text'],f['type']):f for f in forms}.values())


def fetch_public_tables():
    """Fetch exact pinned snapshots only. A changed upstream page needs a new lock."""
    lock=json.loads(LOCK.read_bytes());records=[]
    for d in lock['datasets'].values():
        records.extend([(d['results_url'],d['sha256']),(d['url'],d['rights_page_sha256'])])
    records.extend((r['url'],r['sha256']) for r in lock['manifests'].values())
    for url,sha in records:
        path=Path('data/raw/objects')/sha
        if path.exists():
            if digest(path.read_bytes())!=sha:raise ValueError('Stored public snapshot checksum mismatch')
            continue
        req=urllib.request.Request(url,headers={'User-Agent':'KokushoDictionary/0.1'})
        with urllib.request.urlopen(req,timeout=60) as response:raw=response.read(25000001)
        if len(raw)>25000000 or digest(raw)!=sha:raise ValueError('Upstream snapshot changed; retain the old lock and review a new version')
        save_immutable(path,raw)
    return {'snapshot_date':lock['snapshot_date'],'objects':len(records)}


def load_object(sha):
    raw=(Path('data/raw/objects')/sha).read_bytes()
    if digest(raw)!=sha:raise ValueError('Public snapshot checksum mismatch')
    return raw


def prepare_public_tables(dataset):
    lock=json.loads(LOCK.read_bytes())
    if dataset not in lock['datasets']:raise ValueError('Unsupported public dictionary')
    source=lock['datasets'][dataset];html=load_object(source['sha256']).decode('utf-8')
    rights=load_object(source['rights_page_sha256']).decode('utf-8')
    if 'この作品は' not in rights or 'creativecommons.org/licenses/by/4.0' not in rights:
        raise ValueError('Missing work-specific CC BY 4.0 evidence')
    table=parse_table(html);entries,errors=build_entries(dataset,table)
    if len(table['rows'])!=source['rows'] or len(errors)!=source['expected_exceptions']:raise ValueError('Unexpected corpus coverage; inspect source exceptions')
    manifests={};canvases={}
    for pid in {c['pid'] for e in entries for c in e['locations']}:
        record=lock['manifests'].get(pid)
        if record is None:raise ValueError('Unapproved NDL edition')
        manifest=json.loads(load_object(record['sha256']))
        if manifest['@id']!=record['url'] or [m['value'] for m in manifest['metadata'] if m['label']=='Access Restrictions']!=['PDM']:
            raise ValueError('NDL manifest identity or PDM differs')
        manifests[pid]=manifest
        for c in manifest['sequences'][0]['canvases']:canvases[(pid,int(c['label']))]=c['@id']
    for e in entries:
        for c in e['locations']:
            if (c['pid'],c['page']) not in canvases:raise ValueError('Source position outside NDL manifest')
    identity=digest(canonical({'lock':lock,'dataset':dataset,'version':VERSION,'code':{name:digest(Path(__file__).with_name(name).read_bytes()) for name in ['jisho_goi.py','jisho_goi_import.py']}}))
    report={'artifact_id':identity,'dataset':dataset,'version':source['version'],'snapshot_date':lock['snapshot_date'],
            'source_rows':len(table['rows']),'entries':len(entries),'with_notes':sum(bool(e['note']) for e in entries),
            'without_notes':sum(not e['note'] for e in entries),'exceptions':errors,
            'edition_counts':dict(Counter(c['pid'] for e in entries for c in e['locations'])),
            'license':LICENSE,'creator':source['creator'],'changes':CHANGES}
    save_immutable(Path('data/processed/jisho-goi')/(identity+'.json'),canonical(report))
    return lock,html,table,entries,report,canvases


def public_entry(entry,source,lock,table,canvases,identity):
    """Expose original notes separately from absent notes and modern explanations."""
    key=entry['key'];row=entry['row'];raw_text=table['text'][row['start']:row['end']]
    span=entry['note_span'] if entry['note'] else {'start':row['start'],'end':row['end']}
    quote=table['text'][span['start']:span['end']]
    attribution={'title':source['title'],'version':source['version'],'entry_id':key,'creator':source['creator'],
                 'url':source['url'],'license':LICENSE,'credit':source['creator']+' '+source['title']+' '+source['version'],'changes':CHANGES}
    citations=[]
    for i,c in enumerate(entry['locations'],1):
        citations.append({'id':str(i),'source_id':c['pid'],'title':source['title'],'edition_label':lock['manifests'][c['pid']]['edition_label'],
                          'page':c['page'],'quote':quote,'span_start':span['start'],'span_end':span['end'],'source_url':c['url'],
                          'canvas_id':canvases[(c['pid'],c['page'])],'rights':LICENSE,'attribution':attribution,
                          'image_rights':{'label':'PDM','url':'https://creativecommons.org/publicdomain/mark/1.0/'},
                          'evidence_kind':'published_transcription','transcription_location':{'file':'visible-table-'+table['text_sha256']+'.txt','text_sha256':table['text_sha256'],'html_sha256':source['sha256'],
                          'html_start':row['html_start'],'html_end':row['html_end'],'original_ndl_url':c['original_url'],'location':c['label']}})
    notes=[]
    if entry['note']:
        notes=[{'id':'1','definition_original':entry['note'],'definition_modern':'','source_label':'注文（公開翻刻）',
                'ocr_status':'not_applicable','review_status':'source_transcription','modernization_status':'not_created',
                'extraction_status':'structured_import','citations':citations}]
    return {'id':str(int(digest(('jisho-goi:'+key).encode())[:15],16)),'headword':entry['headword'],
            'reading':entry['reading'] or None,'part_of_speech':None,'forms':search_forms(entry),'senses':notes,'examples':[],
            'original_text':raw_text,'extraction_id':key,'artifact_id':identity,'publication_status':'source_transcription',
            'source_transcription':{**attribution,'dataset':entry['dataset'],'snapshot_date':lock['snapshot_date'],'entry_url':entry['entry_url'],
                                    'note_status':'present' if notes else 'not_in_dataset','readings':entry['readings'],'fields':entry['fields'],'citations':citations}}
