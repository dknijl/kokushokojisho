"""Pinned NINJAL headword index; never invent definitions or fuzzy OCR links."""
import io
import json
import re
import urllib.request
import zipfile
from collections import defaultdict, Counter
from pathlib import Path
from .krm import parse_tsv
from .storage import canonical, digest, save_immutable
from .provisional import retained_source, public_detail

LOCK=Path('data/genkai-index-202510.json')
VERSION='ninjal-genkai-index-v1'
LICENSE={'label':'CC BY 4.0','url':'https://creativecommons.org/licenses/by/4.0/'}
URL='https://www2.ninjal.ac.jp/textdb_dataset/genk/'
CREDIT='国立国語研究所『言海』見出しデータベース Ver.202510'
CHANGES='公開TSVを検索用に取り込み、NDLコマ・見出し・読み・品詞が相互に一意に一致する既存OCR項目を結合。原表記は保持。'


def fetch_index():
    lock=json.loads(LOCK.read_bytes());root=Path('data/raw/objects');a=lock['archive'];path=root/a['sha256']
    if not path.exists():
        request=urllib.request.Request(a['url'],headers={'User-Agent':'KokushoDictionary/0.1'})
        with urllib.request.urlopen(request,timeout=60) as response:raw=response.read(a['bytes']+1)
        if len(raw)!=a['bytes'] or digest(raw)!=a['sha256']:raise ValueError('NINJAL archive checksum mismatch')
        save_immutable(path,raw)
    raw=path.read_bytes()
    if digest(raw)!=a['sha256']:raise ValueError('NINJAL archive checksum mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for name,record in lock['files'].items():
            if archive.getinfo(name).file_size!=record['bytes']:raise ValueError('NINJAL member size mismatch')
            content=archive.read(name)
            if digest(content)!=record['sha256']:raise ValueError('NINJAL member checksum mismatch')
            save_immutable(root/record['sha256'],content)
    return {'version':lock['version'],'archive_sha256':a['sha256']}


def parse_index(text):
    # Keep BOM in the retained raw file and compensate every code-point offset.
    bom=int(text.startswith('\ufeff'));rows=parse_tsv(text[bom:]);entries=[];seen=set()
    required={'整理番号','見出し語','見出し語（漢字表記）','語種','品詞','位相注記','和ノ通用字・和漢通用字','漢ノ通用字','底本所在','底本画像','日国ID','_provenance'}
    for row in rows:
        if set(row)!=required:raise ValueError('NINJAL TSV schema changed')
        number=row['整理番号']
        if not re.fullmatch('[1-9][0-9]{0,5}',number) or number in seen:raise ValueError('Invalid or duplicate NINJAL ID')
        seen.add(number)
        match=re.fullmatch(r'https://dl.ndl.go.jp/pid/992954/1/([1-9][0-9]*)',row['底本画像'])
        if not match or not re.fullmatch('[0-9]{4}[abc]',row['底本所在']) or not row['見出し語']:raise ValueError('Invalid NINJAL source location')
        p=row['_provenance'];p['start']+=bom;p['end']+=bom
        for span in p['cells'].values():span['start']+=bom;span['end']+=bom
        entries.append({'key':f'GENKAI:{int(number):06d}','page':int(match[1]),'reading':row['見出し語'],
                        'headwords':row['見出し語（漢字表記）'].split(';') if row['見出し語（漢字表記）'] else [row['見出し語']],
                        'part_of_speech':row['品詞'] or None,'row':row})
    return entries


def bind_entries(entries,legacy):
    """Return only reciprocal one-to-one matches, preserving legacy public IDs."""
    index=defaultdict(set)
    for e in entries:
        for h in e['headwords']:index[(e['page'],e['reading'],h,e['part_of_speech'])].add(e['key'])
    candidates={e['id']:index[(e['page'],e['reading'],e['headword'],e['part_of_speech'] or None)] for e in legacy}
    counts=Counter(key for keys in candidates.values() for key in keys)
    return {next(iter(keys)):old for old,keys in candidates.items() if len(keys)==1 and counts[next(iter(keys))]==1}


def prepare_index():
    lock=json.loads(LOCK.read_bytes());files={}
    for name,record in lock['files'].items():
        raw=(Path('data/raw/objects')/record['sha256']).read_bytes()
        if digest(raw)!=record['sha256'] or len(raw)!=record['bytes']:raise ValueError('NINJAL checksum mismatch')
        files[name]=raw.decode('utf-8')
    text=files[lock['table']];entries=parse_index(text)
    if len(entries)!=lock['rows'] or len({e['page'] for e in entries})!=559:raise ValueError('Incomplete pinned index')
    legacy,legacy_id=retained_source('992954',lock['binding_artifact'])
    bindings=bind_entries(entries,legacy['entries'])
    identity=digest(canonical({'lock':lock,'version':VERSION,'code':{n:digest(Path(__file__).with_name(n).read_bytes()) for n in ('genkai_index.py','genkai_index_import.py')}}))
    report={'artifact_id':identity,'version':lock['version'],'indexed_heads':len(entries),'matched_ocr':len(bindings),
            'index_only':len(entries)-len(bindings),'unlinked_ocr':len(legacy['entries'])-len(bindings),
            'published_records':len(legacy['entries'])+len(entries)-len(bindings),'ocr_artifact':legacy_id,
            'license':LICENSE,'attribution':CREDIT,'changes':CHANGES}
    save_immutable(Path('data/processed/genkai-index')/(identity+'.json'),canonical(report))
    return lock,files,entries,bindings,legacy,report


def index_detail(entry,canvas,text,identity,legacy_detail=None):
    row=entry['row'];p=row['_provenance'];quote=text[p['start']:p['end']]
    attribution={'title':CREDIT,'version':'202510','creator':'国立国語研究所','url':URL,'license':LICENSE,'credit':CREDIT,'changes':CHANGES}
    citation={'id':'1','source_id':'992954','title':'言海','edition_label':'日本辞書 第1–4冊','page':entry['page'],
              'quote':quote,'source_url':row['底本画像'],'canvas_id':canvas,'rights':LICENSE,
              'image_rights':{'label':'PDM','url':'https://creativecommons.org/publicdomain/mark/1.0/'},
              'attribution':attribution,'evidence_kind':'published_headword_index','index_location':p}
    index={'entry_id':entry['key'],'version':'202510','url':URL,'license':LICENSE,'credit':CREDIT,'changes':CHANGES,
           'definition_status':'linked_ocr' if legacy_detail else 'unlinked','location':row['底本所在'],
           'fields':{k:v for k,v in row.items() if k!='_provenance'},'citations':[citation]}
    forms=[{'text':entry['key'],'type':'source_entry_id'},{'text':entry['reading'],'type':'historical_kana'}]
    forms += [{'text':h,'type':'headword' if i==0 else 'variant'} for i,h in enumerate(entry['headwords'])]
    if legacy_detail:
        return {**legacy_detail,'headword_index':index,'forms':legacy_detail['forms']+forms}
    return {'id':str(int(digest(('ninjal:'+entry['key']).encode())[:15],16)),
            'headword':entry['headwords'][0],'reading':entry['reading'],'part_of_speech':entry['part_of_speech'],
            'forms':forms,'senses':[],'examples':[],'original_text':quote,'headword_index':index,
            'artifact_id':identity,'extraction_id':entry['key'],'publication_status':'source_index'}
