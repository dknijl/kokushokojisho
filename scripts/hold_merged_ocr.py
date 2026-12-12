"""Quarantine a documented legacy OCR merge after its replacements go live."""
import argparse
import json
from pathlib import Path
from psycopg.types.json import Jsonb

from kokusho_etl.database import connect
from kokusho_etl.storage import canonical,digest,save_immutable


def hold(spec, apply):
    old=int(spec['lexeme_id'])
    pid=spec['source_id']
    key='hold:'+spec['extraction_id']
    with connect(publisher=True) as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        replay=conn.execute('SELECT artifact_id FROM published.provisional_releases WHERE source_id=%s',(key,)).fetchone()
        folder=Path('data/processed/held-ocr')
        if replay:
            archive=folder/(replay['artifact_id']+'.json')
            if digest(archive.read_bytes())!=replay['artifact_id'] or json.loads(archive.read_bytes())['review']!=spec:
                raise ValueError('Quarantine archive mismatch')
            return dict(held=str(old),replayed=True,archive=str(archive))
        row=conn.execute("""SELECT detail,to_jsonb(d) AS document FROM published.entry_details e
          JOIN published.entry_documents d USING(lexeme_id) WHERE lexeme_id=%s FOR UPDATE""",(old,)).fetchone()
        detail=row['detail']
        if (any(detail.get(k)!=spec[k] for k in ('extraction_id','artifact_id','headword','reading','original_text'))
                or detail.get('publication_status')!='provisional' or detail.get('examples')
                or any(k in detail for k in ('headword_index','source_transcription','machine_extraction'))
                or len(detail['senses'])!=1):
            raise ValueError('Only a pinned, unrevised legacy record may be held')
        sense=detail['senses'][0]
        if (sense.get('review_status')!='provisional' or sense.get('definition_modern')
                or sense.get('ocr_status')!='uncorrected' or not sense['citations']
                or any(c['source_id']!=pid or c['page']!=spec['page'] for c in sense['citations'])):
            raise ValueError('Existing editorial work or inconsistent source')
        boxes={tuple(c['bbox']) for c in sense['citations']}
        if not spec['replacements'] or (len(spec['replacements']) == 1 and not spec.get('index_id')):
            raise ValueError('A single replacement needs an authoritative index identity')
        for target,head in spec['replacements'].items():
            new=conn.execute('SELECT detail FROM published.entry_details WHERE lexeme_id=%s',(int(target),)).fetchone()['detail']
            machine=new['machine_extraction']
            if spec.get('index_id') and (machine['index_binding']['entry_id']!=spec['index_id']
                    or new['reading']!=detail['reading']):
                raise ValueError('Index ID or reading mismatch')
            cite=machine['citations'][0]
            x,y,w,h=cite['bbox']
            if (new['headword']!=head or machine['run_id']!=spec['run_id'] or not new['senses']
                    or cite['source_id']!=pid or cite['page']!=spec['page']
                    or not any(x<=a+c/2<x+w and y<=b+d/2<y+h for a,b,c,d in boxes)):
                raise ValueError('Replacement has no matching image evidence')
        forms=conn.execute("""SELECT * FROM published.lookup_forms WHERE lexeme_id=%s
            ORDER BY surface,form_type,conjugation""",(old,)).fetchall()
        data=canonical(dict(review=spec,forms=forms,**row))
        sha=digest(data)
        archive=folder/(sha+'.json')
        result=dict(held=str(old),replacements=list(spec['replacements']),archive=str(archive),written=apply)
        if not apply:
            return result
        save_immutable(archive,data)
        conn.execute('DELETE FROM published.entry_documents WHERE lexeme_id=%s',(old,))
        conn.execute('INSERT INTO published.provisional_releases VALUES (%s,%s,%s)',(key,sha,Jsonb(result)))
        conn.execute("""UPDATE published.sources SET detail=detail||jsonb_build_object('entry_count',
           (SELECT count(*) FROM published.entry_rank WHERE sources ? %s)) WHERE id=%s""",(pid,int(pid)))
        versions=conn.execute('SELECT source_id,artifact_id FROM published.provisional_releases ORDER BY source_id').fetchall()
        conn.execute("""UPDATE published.release_info SET detail=detail||jsonb_build_object(
           'version',%s::text,'published_at',now(),'entry_count',(SELECT count(*) FROM published.entry_details),
           'sense_count',(SELECT sum(jsonb_array_length(detail->'senses')) FROM published.entry_details)) WHERE singleton""",
           (digest(canonical(versions)),))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--record',choices=['98','99-2156','99-2159'],default='98')
    args=parser.parse_args()
    path=Path(f'config/extraction/genkai-{args.record}-hold.json')
    print(json.dumps(hold(json.loads(path.read_bytes()),args.apply)))
