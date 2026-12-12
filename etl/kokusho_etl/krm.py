"""Pinned KRM TSV ingestion. No OCR, model calls, or inferred readings."""
import csv
import io
import json
import re
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path
from .storage import canonical,digest,save_immutable

LOCK = Path('data/krm-v1.2.7.json')
TABLES = ('krm_main.tsv','krm_notes.tsv','krm_wakun.tsv','krm_ndl.tsv',
          'krm_headword_chars.tsv','krm_pronunciations.tsv')
VERSION = 'krm-tsv-v1'
LICENSE = {'label':'CC BY-SA 4.0','url':'https://creativecommons.org/licenses/by-sa/4.0/'}
CREDIT = 'Ikeda, Shoju. KRM: Database of the Kanchi-in Manuscript of Ruiju Myōgishō. v1.2.7. Zenodo. https://doi.org/10.5281/zenodo.22164768'
CHANGES = 'KRM v1.2.7のTSVを結合し、見出し・和訓検索とNDLリンクを追加。原データの表記・注記は保持。この加工データもCC BY-SA 4.0で提供。'


def fetch_krm():
    """Fetch only the checksum-pinned archive; never follow a latest release."""
    lock=json.loads(LOCK.read_bytes());root=Path('data/raw/objects')
    archive_path=root/lock['archive_sha256']
    if not archive_path.exists():
        request=urllib.request.Request(lock['archive']['links']['self'],headers={'User-Agent':'KokushoDictionary/0.1'})
        with urllib.request.urlopen(request,timeout=60) as response:
            raw=response.read(lock['archive']['size']+1)
        if len(raw)!=lock['archive']['size'] or digest(raw)!=lock['archive_sha256']:
            raise ValueError('KRM archive checksum mismatch')
        save_immutable(archive_path,raw)
    raw=archive_path.read_bytes()
    if digest(raw)!=lock['archive_sha256']:raise ValueError('KRM archive checksum mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for name,record in lock['files'].items():
            info=archive.getinfo(record['archive_path'])
            if info.file_size!=record['bytes']:raise ValueError('KRM member size mismatch: '+name)
            content=archive.read(info)
            if digest(content)!=record['sha256']:raise ValueError('KRM member checksum mismatch: '+name)
            save_immutable(root/record['sha256'],content)
    return {'version':lock['version'],'archive_sha256':lock['archive_sha256']}


def parse_tsv(text, tracked_fields=None):
    """Parse standard quoted TSV while retaining raw record/cell positions."""
    physical=text.splitlines(keepends=True);offsets=[];offset=0
    for line in physical:offsets.append(offset);offset+=len(line)
    first=next((i for i,l in enumerate(physical) if l.strip() and not l.startswith('#')),None)
    if first is None:raise ValueError('Empty TSV')
    reader=csv.reader(physical[first:],delimiter='\t',strict=True)
    headers=next(reader)
    if len(set(headers))!=len(headers):raise ValueError('Duplicate TSV headers')
    previous=reader.line_num;rows=[]
    for values in reader:
        begin=first+previous;end=first+reader.line_num;previous=reader.line_num
        if not values:continue
        if len(values)!=len(headers):raise ValueError(f'TSV column mismatch at line {begin+1}')
        record=''.join(physical[begin:end]).rstrip('\r\n');base=offsets[begin]
        # Quote-aware raw cell spans; decoded values remain separate from TSV syntax.
        spans=[];start=0;quoted=False;i=0
        while i<len(record):
            char=record[i]
            if char=='"':
                if quoted and i+1<len(record) and record[i+1]=='"':i+=2;continue
                if quoted or i==start:quoted=not quoted
            if char=='\t' and not quoted:spans.append((start,i));start=i+1
            i+=1
        spans.append((start,len(record)))
        if len(spans)!=len(headers):raise ValueError('TSV cell boundary mismatch')
        row=dict(zip(headers,values));cells={}
        for name,(a,b) in zip(headers,spans):
            if tracked_fields is None or name in tracked_fields:
                cells[name]={'start':base+a,'end':base+b}
        row['_provenance']={'line':begin+1,'start':base,'end':base+len(record),'cells':cells}
        rows.append(row)
    return rows


def unique_index(rows,key):
    result={}
    for row in rows:
        if not row.get(key) or row[key] in result:raise ValueError('Missing or duplicate KRM ID: '+key)
        result[row[key]]=row
    return result


def ndl_location(row,mapping):
    location=row['kazama_location']
    if not re.fullmatch(r'K\d{8}',location):raise ValueError('invalid_kazama_location')
    candidates=mapping.get((row['volume_name'],str(int(location[3:6]))),set())
    if len(candidates)!=1:raise ValueError('ambiguous_or_missing_ndl_mapping')
    url=next(iter(candidates))
    match=re.fullmatch(r'https://dl.ndl.go.jp/info:ndljp/pid/(25868(?:9[1-9])|2586900)/(\d+)',url)
    if not match:raise ValueError('invalid_ndl_link')
    pid,page=match.group(1),int(match.group(2))
    if page<1:raise ValueError('invalid_ndl_page')
    return pid,page,f'https://dl.ndl.go.jp/pid/{pid}/1/{page}'


def build_entries(tables):
    """Join explicit foreign keys only; mapping failures retain the full record."""
    mains=unique_index(tables['krm_main.tsv'],'entry_id')
    notes=unique_index(tables['krm_notes.tsv'],'definition_seq_id')
    for name,key in [('krm_wakun.tsv','wakun_id'),('krm_headword_chars.tsv','hanzi_id'),
                     ('krm_pronunciations.tsv','pronunciation_id')]:unique_index(tables[name],key)
    children={name:defaultdict(list) for name in ('notes','readings','characters','pronunciations')}
    exceptions=[]
    for note in notes.values():
        if note['entry_id'] not in mains:raise ValueError('Orphan KRM note')
        children['notes'][note['entry_id']].append(note)
    for table,name in [('krm_wakun.tsv','readings'),('krm_pronunciations.tsv','pronunciations')]:
        for row in tables[table]:
            note=notes.get(row['definition_seq_id'])
            if note is None:raise ValueError('Orphan KRM '+name)
            children[name][note['entry_id']].append(row)
    for row in tables['krm_headword_chars.tsv']:
        if row['entry_id']=='〔抹消〕':
            exceptions.append({'reason':'source_marks_deleted_character','row':row});continue
        if row['entry_id'] not in mains:raise ValueError('Orphan KRM character')
        children['characters'][row['entry_id']].append(row)
    mapping=defaultdict(set)
    for row in tables['krm_ndl.tsv']:mapping[(row['Book'],row['Kazama'])].add(row['NDL_url'])
    entries=[]
    for key,row in mains.items():
        try:pid,page,url=ndl_location(row,mapping)
        except ValueError as error:
            exceptions.append({'entry_id':key,'reason':str(error),'row':row});continue
        entries.append({'entry_id':key,'headword':row['hanzi_entry'],'main':row,
                        'source_id':pid,'page':page,'source_url':url,
                        **{name:group[key] for name,group in children.items()}})
    return entries,exceptions


def prepare_krm():
    lock=json.loads(LOCK.read_bytes());tables={};raw_files={}
    if lock['version']!='v1.2.7' or lock['record']!='22164768':raise ValueError('Unpinned KRM release')
    for name in TABLES:
        record=lock['files'][name];raw=(Path('data/raw/objects')/record['sha256']).read_bytes()
        if digest(raw)!=record['sha256']:raise ValueError('KRM TSV checksum mismatch: '+name)
        text=raw.decode('utf-8');raw_files[name]=text
        tables[name]=parse_tsv(text,{'hanzi_entry','definition','definition_elements','wakun_form',
                                    'constituent_char','kana_notes','NDL_url'})
    entries,exceptions=build_entries(tables)
    identity=digest(canonical({'lock':lock,'parser_version':VERSION,
        'code':{name:digest(Path(__file__).with_name(name).read_bytes()) for name in ('krm.py','krm_import.py')}}))
    counts={name:len(rows) for name,rows in tables.items()}
    report={'version':lock['version'],'artifact_id':identity,'entries':len(entries),
            'tables':counts,'volumes':dict(__import__('collections').Counter(e['main']['volume_name'] for e in entries)),
            'exceptions':exceptions,'license':LICENSE,'attribution':CREDIT,'changes':CHANGES}
    save_immutable(Path('data/processed/krm')/(identity+'.json'),canonical(report))
    return lock,raw_files,entries,report


def public_entry(entry,canvases,identity):
    """Keep classifications and all readings; never relabel notes as modern glosses."""
    key=entry['entry_id'];pid=entry['source_id'];main=entry['main']
    identifier=str(int(digest(('krm:'+key).encode())[:15],16))
    attribution={'title':'KRM 観智院本類聚名義抄','version':'v1.2.7','entry_id':key,
                 'creator':'Ikeda, Shoju','url':'https://zenodo.org/records/22164768',
                 'doi':'https://doi.org/10.5281/zenodo.22164768','license':LICENSE,
                 'credit':CREDIT,'changes':CHANGES}
    citation={'id':'1','source_id':pid,'title':'類聚名義抄','edition_label':main['volume_name'],
              'page':entry['page'],'quote':main['definition'],'source_url':entry['source_url'],
              'canvas_id':canvases[(pid,entry['page'])],'bbox':None,'rights':LICENSE,
              'attribution':attribution,'evidence_kind':'published_transcription',
              'transcription_location':{'file':'krm_main.tsv','entry_id':key,
                 'kazama_location':main['kazama_location'],'tenri_location':main['tenri_location'],
                 **main.get('_provenance',{})},
              'image_rights':{'label':'PDM','url':'https://creativecommons.org/publicdomain/mark/1.0/'}}
    forms=[{'text':main['hanzi_entry'],'type':'headword'},{'text':key,'type':'source_entry_id'}]
    forms += [{'text':c['constituent_char'],'type':'headword_character'} for c in entry['characters']]
    for w in entry['readings']:
        # Slash is KRM's explicit alternative-form separator, never an inferred inflection.
        forms += [{'text':text,'type':'historical_kana','evidence':{'wakun_id':w['wakun_id'],'value':w['wakun_form']}}
                  for text in w['wakun_form'].split('／') if text and '…' not in text]
    forms=list({(f['text'],f['type']):f for f in forms}.values())
    return {'id':identifier,'headword':main['hanzi_entry'],
            'reading':entry['readings'][0]['wakun_form'] if entry['readings'] else None,
            'part_of_speech':None,'forms':forms,'senses':[{
                'id':'1','definition_original':main['definition'],'definition_modern':'',
                'source_label':'注文（KRM翻刻）','ocr_status':'not_applicable',
                'review_status':'source_transcription','modernization_status':'not_created',
                'extraction_status':'structured_import','citations':[citation]}],
            'examples':[],'original_text':main['definition'],'extraction_id':'krm:'+key,
            'artifact_id':identity,'publication_status':'source_transcription',
            'transcription':{**attribution,'original_entry':main['original_entry'],
                 'radical':main['radical_name'],'volume':main['volume_name'],
                 'readings':entry['readings'],'notes':entry['notes'],
                 'characters':entry['characters'],'pronunciations':entry['pronunciations']}}
