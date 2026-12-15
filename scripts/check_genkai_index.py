"""Real NINJAL index coverage, exact TSV locations, API and legacy preservation."""
import argparse
import json
import csv
from collections import defaultdict
import urllib.request
from pathlib import Path
from kokusho_etl.database import connect
from kokusho_etl.genkai_index import prepare_index,LICENSE
from kokusho_etl.genkai_headers import prepare_links
from kokusho_etl.genkai_header_import import stage_links,verify_current
from kokusho_etl.provisional import public_detail
from kokusho_etl.langextract.corpus import load_profile,source_pages
from kokusho_etl.langextract.publication import reading_key
from kokusho_etl.langextract.image_page import prepare_section
from kokusho_etl.langextract.genkai_binding import printed_reading,image_spellings,index_spelling,physical,printed_headwords,printed_pos
from kokusho_etl.langextract.genkai_extension import verify_extension
from kokusho_etl.langextract.genkai_reconciliation import review_spec,legacy_ranges
from kokusho_etl.storage import digest,canonical as encode
from kokusho_etl.genkai_drafts import image_drafts, inflections
from kokusho_etl.genkai_joined_drafts import RECEIPT, published_joins
from kokusho_etl.genkai_joined_forms import published_forms, verify_forms, verify_detail
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--data-only',action='store_true',help='Check the dictionary in PostgreSQL without PostgREST')
args=parser.parse_args()
lock,files,entries,bindings,legacy,report=prepare_index()


def expected_legacy(entry):
    detail=public_detail(entry,{**legacy['source'],'id':'992954'},report['ocr_artifact'])
    # The original release was enriched with the NDL Canvas and rights URL.
    for sense in detail['senses']:
        for citation in sense['citations']:
            citation['canvas_id']=f"https://dl.ndl.go.jp/api/iiif/992954/canvas/{citation['page']}"
            citation['rights']=dict(label=citation['rights'],url='https://lab.ndl.go.jp/service/tsugidigi/')
    return detail


def frozen_detail(n, key):
    snapshot = Path(f'data/processed/genkai-992954/{n}-before.json')
    row, = [r for r in json.loads(snapshot.read_bytes()) if r['id']==key]
    return row


def redirect_rows(conn):
    # Each row includes both the entire old OCR record and its replacement
    # with image citations. Bound the result buffer even when checking all IDs.
    with conn.cursor(name='verify_genkai_redirects') as cursor:
        cursor.itersize=32
        cursor.execute("""SELECT a.*, d.detail FROM published.entry_redirects a
            JOIN published.entry_details d ON a.current_id=d.lexeme_id""")
        yield from cursor


def column_ids_by_run(conn, runs):
    """Scan all published rows once, including rows missing an index binding."""
    grouped = defaultdict(list)
    for row in conn.execute("""SELECT lexeme_id, detail->'machine_extraction'->>'run_id' AS run_id
        FROM published.entry_details
        WHERE detail->'machine_extraction'->>'run_id'=ANY(%s::text[])""", (sorted(runs),)):
        grouped[row['run_id']].append(row['lexeme_id'])
    assert grouped.keys() == runs
    return grouped


def check_columns(conn, run, redirects, ids):
    """Replay the complete spread audit against published citations and IDs."""
    from kokusho_etl.langextract.importer import prepare_import
    from kokusho_etl.langextract.genkai_reflow import checked_columns
    snapshot=prepare_import(run)
    page,=snapshot['pages']
    spec=review_spec(page['page'])
    previous={o['id']:o for o in json.loads(
        Path(f"data/processed/genkai-992954/{page['page']}-before.json").read_bytes())}
    records={r['record_sha256']:r for r in snapshot['records']}
    targets={p['index_id']:records[p['record_sha256']] for g in spec['columns'] for p in g['parts']}
    pins=checked_columns(page,spec,previous,targets)
    # Fetch full citations for just one spread at a time by primary key.
    rows=conn.execute("""SELECT detail FROM published.entry_details
        WHERE lexeme_id=ANY(%s::bigint[]) AND detail->'machine_extraction'->>'run_id'=%s""",
        (ids, run)).fetchall()
    assert len(rows) == len(ids)
    checked=set()
    for row in rows:
        d=row['detail']
        key=d['headword_index']['entry_id']
        if key not in pins:
            continue
        assert key not in checked
        checked.add(key)
        machine=d['machine_extraction']
        audit=machine['image_correction']
        assert audit['column']==pins[key] and audit['audit_sha256']==digest(encode(spec))
        assert machine['record_sha256']==pins[key]['record_sha256']
        assert machine['citations'][0]['ocr_ranges']==targets[key]['source_segments'][0]['ocr_ranges']
        old=pins[key].get('previous_id')
        if old:
            assert audit['previous_id']==old and audit['previous_sha256']==digest(encode(previous[old]))
            if 'headword_index' in previous[old]:
                assert old==d['id'] and machine['previous_ocr_senses']==previous[old]['senses']
            else:
                assert redirects[old]==d['id']
    assert checked==pins.keys()
    return sorted(checked)


def check_transfer(r,image_pages,transfers):
    prior=r['previous_detail']
    d=r['detail']
    m=d['machine_extraction']
    citation,=m['citations']
    n=citation['page']
    spec=review_spec(n)
    ref=image_pages[n,m['prompt_version']]['lineage']
    key=d['headword_index']['entry_id']
    move=r['audit']['transfer']
    audit=r['audit']
    assert move in spec['transfers']
    actual={(z['char_start'],z['char_end']) for z in citation['ocr_ranges']}
    if 'parts' in audit:
        split=json.loads(Path(f'config/extraction/genkai-{n}-partitions.json').read_bytes())
        assert audit['audit_sha256']==digest(encode(split)) and audit['transfer_sha256']==digest(encode(spec))
        check=split['groups'][prior['id']]
        if 'split_tier' in check:
            from kokusho_etl.langextract.genkai_reconciliation import split_tier_transfer
            assert move['keys']==check['split_tier'] and key==audit['parts'][0] and key in move['keys']
            donating=key==move['keys'][0]
            assert audit['parts']==move['donor_parts' if donating else 'recipient_parts']
            assert split_tier_transfer(spec,ref,move,prior,donor=donating)
        elif 'donates_box' in check:
            assert check['donates_box']==move['box'] and move['keys'][0]==key==audit['parts'][0]
            assert move['donor_parts']==audit['parts']
            ids=[s['index_id'] for s in ref['slots']]
            assert ids[ids.index(key):ids.index(move['keys'][1])]==audit['parts']
            assert all(move['box'] not in p['boxes'] for p in check['parts'])
        else:
            assert check['receives_box']==move['box'] and move['keys'][1]==key==audit['parts'][0]
            target, = [part for part in check['parts'] if part['index_id']==move.get('recipient_part',key)]
            assert move['box'] in target['boxes']
        assert [p['index_id'] for p in check['parts']]==audit['parts']
        assert check['parts'][0]['quote_sha256']==digest(m['raw_text'].encode())
        for part in check['parts'][1:]:
            slot,=[s for s in ref['slots'] if s['index_id']==part['index_id']]
            assert part['boxes']==slot['ocr_boxes']
            more={(z['char_start'],z['char_end']) for z in slot['ocr_ranges']}
            assert more and actual.isdisjoint(more)
            actual.update(more)
    else:
        assert audit['audit_sha256']==digest(encode(spec))
        check=spec['checks'][key]
        assert check['previous_id']==prior['id']
        assert check['quote_sha256']==digest(m['raw_text'].encode())
    expected=legacy_ranges(prior,ref,spec)
    assert expected
    donor,recipient=move['keys']
    for margin in check.get('margin',[]):
        # Either column may touch a running head. A recipient with a
        # margin must be a single, independently cited entry (e.g. 卿).
        assert (key==donor or (key==recipient and 'parts' not in audit and not move.get('donor_parts'))
                or ('split_tier' in check and key==recipient and (n,margin['box']) in {
                    (333,17),(336,236),(343,53),(438,302)}))
        assert margin['box'] in ref['excluded'] and margin['note'].strip()
        a,b,*rect=ref['ocr_regions'][margin['box']]
        assert rect==margin['xyxy'] and ref['ocr'][a:b]==margin['quote']
        assert (a,b) not in actual
        expected.remove((a,b))
    assert expected
    for fragment in [move,*move.get('companions',[])]:
        assert fragment['box'] not in ref['excluded'] and fragment['note']
        a,b,*rect=ref['ocr_regions'][fragment['box']]
        assert rect==fragment['xyxy'] and ref['ocr'][a:b]==fragment['quote']
        if key==donor:
            expected.remove((a,b))
        else:
            assert key==recipient and (a,b) not in expected
            expected.add((a,b))
    for extra in check.get('additional_boxes',[]):
        x,y,*box=ref['ocr_regions'][extra['box']]
        assert box==extra['xyxy'] and ref['ocr'][x:y]==extra['quote']
        assert (x,y) not in expected
        expected.add((x,y))
    assert expected==actual
    members=transfers.setdefault((n,donor,recipient),{})
    assert key not in members
    members[key]=prior['id']


def page_coverage(entries,published,index_only):
    """Account for each index identity once, including previous OCR links."""
    by_id={r['entry_id']:r for r in published}
    assert len(by_id)==len(entries)==len(published)
    assert set(by_id)=={e['key'] for e in entries}
    by_page=defaultdict(list)
    for entry in entries:
        by_page[physical(entry)['page']].append(entry)
    path=Path('docs/evidence/genkai-page-coverage.tsv')
    total=0
    with path.with_suffix('.tmp').open('w',encoding='utf-8',newline='') as stream:
        output=csv.writer(stream,delimiter='\t',lineterminator='\n')
        output.writerow(['コマ','原画像','先頭の読み','末尾の読み','索引','語義あり','うちLangExtract照合','索引のみ','語義数'])
        for page,group in sorted(by_page.items()):
            rows=[by_id[e['key']] for e in group]
            linked=sum(bool(r['sense_count']) for r in rows)
            machine=[r for r in rows if r['machine_index_id']]
            assert all(r['machine_index_id']==r['entry_id'] and r['sense_count']>0 for r in machine)
            total+=len(group)-linked
            output.writerow([page,f'https://dl.ndl.go.jp/pid/992954/1/{page}',group[0]['reading'],
                             group[-1]['reading'],len(group),linked,len(machine),len(group)-linked,
                             sum(r['sense_count'] for r in rows)])
    assert total==index_only
    path.with_suffix('.tmp').replace(path)
    return dict(file=str(path),sha256=digest(path.read_bytes()),pages=len(by_page),without_meaning=total)


with connect() as conn:
    # Read the two keyed sets separately. A five-table join can choose a
    # 39,409 x 39,409 nested loop when edition statistics are sparse.
    citations=conn.execute("""SELECT c.edition_id,c.span_start,c.span_end,c.quote FROM dict.citations c
      JOIN dict.editions d ON d.id=c.edition_id JOIN ingest.pages p ON p.id=c.page_id
      WHERE d.provider='ninjal' AND d.external_id='992954' AND p.asset_id=d.asset_id AND p.provider_page_key=%s""",(lock['table'],)).fetchall()
    expected=conn.execute("""SELECT e.source_entry_key,e.edition_id,(a.payload->'row'->'_provenance'->>'start')::int AS span_start
      FROM dict.source_entries e JOIN dict.editions d ON d.id=e.edition_id
      JOIN ingest.candidates a ON a.id=e.candidate_id WHERE d.provider='ninjal' AND d.external_id='992954'""").fetchall()
    assert len(expected)==39409
    assert {(r['source_entry_key'],r['span_start']) for r in expected}=={(e['key'],e['row']['_provenance']['start']) for e in entries}
    assert {(r['edition_id'],r['span_start']) for r in expected}=={(r['edition_id'],r['span_start']) for r in citations}
    raw=conn.execute("SELECT p.raw_text FROM ingest.pages p JOIN ingest.source_assets a ON a.id=p.asset_id WHERE a.provider='ninjal' AND a.external_id='genkai' AND p.provider_page_key=%s",(lock['table'],)).fetchone()['raw_text']
    assert raw==files[lock['table']]
    counts={'entries':len(citations),'exact_rows':sum(raw[c['span_start']:c['span_end']]==c['quote'] for c in citations)}
    assert counts=={'entries':39409,'exact_rows':39409},counts
    del citations,expected
    assert conn.execute("SELECT count(*) AS n FROM dict.source_senses s JOIN dict.source_entries e ON e.id=s.source_entry_id JOIN dict.editions d ON d.id=e.edition_id WHERE d.provider='ninjal' AND d.external_id='992954'").fetchone()['n']==0
with connect(publisher=True) as conn:
    # Index coverage needs identifiers and counts, not 39,409 complete details.
    published=conn.execute("""SELECT lexeme_id, detail->'headword_index'->>'entry_id' AS entry_id,
      jsonb_array_length(detail->'senses') AS sense_count,
      detail->'machine_extraction'->'index_binding'->>'entry_id' AS machine_index_id,
      detail->'machine_extraction'->>'run_id' AS run_id,
      detail->'headword_index'->'header_binding'->>'artifact_id' AS header_id
      FROM published.entry_details
      WHERE detail->'headword_index'->>'version'='202510'""").fetchall()
    assert len(published)==39409
    linked={d['entry_id'] for d in published if d['sense_count']>0}
    assert set(bindings)<=linked
    additional=linked-set(bindings)
    headers={d['entry_id'] for d in published if d['header_id']}
    assert headers<=additional
    assert all(d['machine_index_id']==d['entry_id'] for d in published if d['entry_id'] in additional-headers)
    release=conn.execute("SELECT detail FROM published.provisional_releases WHERE source_id='genkai-headers'").fetchone()
    if headers or release:
        header_report,items=prepare_links((lock,files,entries,bindings,legacy,report))
        assert release and release['detail']==header_report
        assert headers=={base['extraction_id'] for base,_,_ in items}
        stage_links(conn,items)
        del items
        verify_current(conn,True)
        source=conn.execute('SELECT detail FROM published.sources WHERE id=992954').fetchone()['detail']
        assert source['index_linked_count']==len(linked) and source['index_only_count']==len(published)-len(linked)
        report['header_links']=header_report
    assert sum(d['sense_count']==0 for d in published)==37329-len(additional)
    assert {d['entry_id'] for d in published}=={e['key'] for e in entries}
    # Additional LX meanings require their exact canonical record and source
    # positions. Do not weaken the frozen OCR or TSV assertions to admit them.
    joined_reports={r['source_id']:r['detail'] for r in conn.execute(
        "SELECT source_id,detail FROM published.provisional_releases WHERE source_id LIKE 'genkai-joined-%'")}
    assert joined_reports=={p.stem:json.loads(p.read_bytes())
                            for p in RECEIPT.parent.glob('genkai-joined-*.json')}
    joined_entries={key:v for report in joined_reports.values() for key,v in report['entries'].items()}
    joined_drafts={r['id']:r for r in published_joins()}
    assert joined_entries.keys()==joined_drafts.keys()
    ending_rows=published_forms()
    assert ending_rows.keys() <= joined_drafts.keys()
    ending_reports={r['source_id']:r for r in conn.execute(
        "SELECT source_id,detail,artifact_id FROM published.provisional_releases WHERE source_id LIKE 'genkai-endings-%'")}
    assert ending_reports.keys()=={p.stem for p in RECEIPT.parent.glob('genkai-endings-*.json')}
    for name,release in ending_reports.items():
        receipt=json.loads((RECEIPT.parent/(name+'.json')).read_bytes())
        assert release['detail']==receipt and release['artifact_id']==digest(encode(receipt))
        verify_forms(conn,receipt)
    checked_joins=set()
    column_runs=set()
    machine_rows=[d for d in published if d['machine_index_id']]
    if machine_rows:
        canonical={(r['key'],r['sha']) for r in conn.execute("""SELECT c.payload->>'source_entry_key' AS key,
          c.payload->>'record_sha256' AS sha FROM dict.source_entries e JOIN ingest.candidates c ON c.id=e.candidate_id
          JOIN dict.editions d ON d.id=e.edition_id WHERE d.provider='ndl' AND d.external_id='992954'
          AND e.source_entry_key LIKE 'lx:%%'""").fetchall()}
        by_key={e['key']:physical(e) for e in entries}
        selected=sorted({by_key[d['entry_id']]['page'] for d in machine_rows})
        ocr_pages={p['page']:p for p in source_pages(load_profile('genkai'),selected)}
        image_pages={}
        extensions={r['detail']['entry_id']:r['detail'] for r in conn.execute(
            "SELECT detail FROM published.provisional_releases WHERE source_id LIKE 'genkai-extension:%'")}
        with conn.cursor(name='verify_genkai_machine') as cursor:
            cursor.itersize=32
            cursor.execute("SELECT detail FROM published.entry_details WHERE detail->'machine_extraction'?'index_binding'")
            for row in cursor:
                # Validate the full joined definition before replaying the opening run.
                current=row['detail']
                receipt=extensions.pop(current['id'],None)
                assert ('image_continuation' in current)==(receipt is not None)
                if receipt:
                    assert digest(encode(current))==receipt['detail_sha256']
                    assert current['senses'][-1]['citations']==receipt['citations']
                d=verify_extension(row['detail'])
                if receipt:
                    assert digest(encode(d))==receipt['previous_detail_sha256']
                m=d['machine_extraction'];b=m['index_binding'];e=by_key[b['entry_id']]
                if 'column' in m.get('image_correction',{}):
                    column_runs.add(m['run_id'])
                assert (m['source_entry_key'],m['record_sha256']) in canonical
                assert b['tsv_sha256']==lock['files'][lock['table']]['sha256'] and b['version']=='202510'
                assert d['headword_index']['fields']=={k:v for k,v in e['row'].items() if k!='_provenance'}
                fields={f['name']:f['values'] for f in m['fields']}
                assert len(fields['headword'])==1
                head=reading_key(fields['headword'][0]['text'],'genkai')
                if 'printed_headwords' in b or head not in e['headwords']:
                    ref=m['image_reference']
                    if m['prompt_version'].startswith('genkai-joined-'):
                        opening, continuation_part = ref['parts']
                        assert opening['page']==e['page'] and continuation_part['page']>opening['page']
                        heading_image=opening['image_sha256']
                    else:
                        heading_image=ref['image_sha256']
                if 'printed_headwords' in b:
                    spellings=[f['text'] for name in ('headword','variants') for f in fields.get(name,[])]
                    assert spellings==b['printed_headwords']==printed_headwords(e,heading_image)
                if head not in e['headwords']:
                    assert b['policy']=='reviewed_image_spelling_v1'
                    assert b['image_sha256']==heading_image
                    assert b['matched_headword']==head and b['index_spelling'] in e['headwords']
                    assert head in image_spellings(e,b['image_sha256'])
                    assert any(f['text']==head for f in d['forms'])
                assert all(c['page']==e['page'] for c in fields['headword'][0]['citations'])
                readings={reading_key(v['text'],'genkai') for name in ('reading','historical_reading') for v in fields.get(name,[])}
                if b['policy']=='reviewed_image_reading_v1':
                    assert b['image_sha256']==m['image_reference']['image_sha256']
                    assert b['matched_reading']==d['reading']==e['reading']
                    assert b['printed_reading']==printed_reading(e,b['image_sha256'])!=e['reading']
                    assert readings=={b['printed_reading']}
                    assert any(f['text']==b['printed_reading'] and f['type']=='reading' for f in d['forms'])
                else:
                    assert readings=={e['reading']}
                pos = printed_pos(e, (m.get('image_reference') or {}).get('image_sha256'))
                if pos != e['part_of_speech']:
                    assert b['policy']=='reviewed_image_pos_v1'
                    assert b['image_sha256']==m['image_reference']['image_sha256']
                    assert b['printed_part_of_speech']==pos
                    assert b['matched_part_of_speech']==e['part_of_speech']
                else:
                    assert 'printed_part_of_speech' not in b and b['policy']!='reviewed_image_pos_v1'
                assert [v['text'] for v in fields.get('part_of_speech',[])]==([] if pos is None else [pos])
                citations=m['citations']+[c for values in fields.values() for v in values for c in v['citations']]
                for c in citations:
                    p=ocr_pages.get(c['page'])
                    if p is None:
                        p=source_pages(load_profile('genkai'),[c['page']])[0];ocr_pages[c['page']]=p
                    if c.get('evidence_kind')=='image_transcription_unreviewed':
                        key=(c['page'],m['prompt_version'])
                        ref=m['image_reference']
                        if m['prompt_version'].startswith('genkai-joined-'):
                            ns=[v['page'] for v in m['citations']]
                            if key not in image_pages:
                                profile=load_profile('genkai')
                                _,segments=prepare_section(profile,source_pages(profile,ns),version=m['prompt_version'])
                                for segment in segments:
                                    image_pages[segment['page'],m['prompt_version']]=segment
                            p=image_pages[key]
                            joint=p['lineage']['joined']
                            assert joint['parts']==ref['parts'] and joint['index_id']==b['entry_id']
                            assert joint['reading_sha256']==ref['transcription_sha256']==digest(m['raw_text'].encode())
                            assert m['raw_text']==''.join(v['text'] for v in ref['parts'])
                            for part,span in zip(ref['parts'],m['citations'],strict=True):
                                assert part['page']==span['page'] and span['quote']==part['text']
                                assert span['ocr_ranges']==part['ocr_ranges']
                        else:
                            if key not in image_pages:
                                _,(image_pages[key],)=prepare_section(load_profile('genkai'),[p],version=m['prompt_version'])
                            assert p['input_sha256']==ref['ocr_sha256']
                            p=image_pages[key]
                            assert ref['image_sha256']==p['lineage']['image_sha256']
                            assert p['input_sha256']==ref['transcription_sha256']
                            if 'printed_headwords' in b:
                                assert any(s['index_id']==b['entry_id'] and s['ocr_boxes']==ref['ocr_boxes']
                                           and not s['hold'] for s in p['lineage']['slots'])
                            assert any(s['start']<=c['span_start']<c['span_end']<=s['end'] and not s['hold']
                                       and s['ocr_boxes']==ref['ocr_boxes'] and s.get('ocr_ranges')==m['citations'][0].get('ocr_ranges')
                                       for s in p['lineage']['slots'])
                    assert c['source_id']=='992954' and p['raw_text'][c['span_start']:c['span_end']]==c['quote']
                    assert c['source_url']==p['source_url'] and c['canvas_id']==p['iiif_canvas_id']
                assert all(image_pages.get((h['page'],m['prompt_version']),ocr_pages[h['page']])['input_sha256']==h['sha256']
                           for h in m['input_hashes'])
                if d['id'] in joined_drafts:
                    draft=joined_drafts[d['id']]
                    assert m['prompt_version'].startswith('genkai-joined-')
                    assert digest(encode(d))==joined_entries[d['id']]['detail_sha256']
                    if d['id'] in ending_rows:
                        verify_detail(d,ending_rows[d['id']])
                    assert d['editorial_draft']==draft['image_reference'] and draft['key']==e['key']
                    for sense,note in zip(d['senses'],draft['senses'],strict=True):
                        assert sense['definition_original']==note['original']==''.join(c['quote'] for c in sense['citations'])
                        assert sense['definition_modern']==note['modern'] and sense['modernization_status']=='ai_draft'
                        assert sense['review_status']=='provisional'
                    checked_joins.add(d['id'])
                elif 'editorial_draft' in d:
                    aid=d['editorial_draft']
                    assert aid['index_id']==e['key'] and aid['page']==e['page']
                    draft=image_drafts(aid['page'])['entries'][e['key']]
                    assert digest(encode(draft))==aid['draft_sha256'] and draft['quote']==m['raw_text']
                    for sense,note in zip(d['senses'],draft['senses'],strict=True):
                        assert sense['definition_original']==note['original']==sense['citations'][0]['quote']
                        assert sense['definition_modern']==note['modern'] and sense['modernization_status']=='ai_draft'
                        assert sense['review_status']=='provisional'
                    assert all(f in d['forms'] for f in inflections(draft,d['reading'],aid))
                if e['key'] in additional or 'previous_ocr_senses' in m:
                    assert [s['definition_original'] for s in d['senses']]==[v['text'] for v in fields['definition']]
        assert not extensions
    assert checked_joins==set(joined_drafts)
    # Account separately for held OCR joins and image-verified resegmentation.
    legacy_by_key={e['id']:e for e in legacy['entries']};seen=set()
    held=set();resegmented=set()
    redirects={}
    transfers={}
    for r in redirect_rows(conn):
        prior=r['previous_detail']; key=prior['extraction_id']
        if not key.startswith('992954_'): continue
        assert expected_legacy(legacy_by_key[key])==prior
        assert str(r['previous_id'])==prior['id']==str(r['previous_document']['lexeme_id'])
        assert r['audit']['previous_sha256']==digest(encode(prior))
        machine = r['detail']['machine_extraction']
        correction = machine['image_correction']
        group = correction.get('misbinding', {})
        if 'displaced_tail' in group or 'whole_donor' in group:
            # The target retains its own indexed OCR as well as the
            # unindexed donor. Check both histories against the same run.
            from kokusho_etl.langextract.genkai_misbindings import check_group, parts
            from kokusho_etl.langextract.importer import prepare_import
            n = machine['index_binding']['page']
            spec = review_spec(n)
            assert group in spec['misbindings'] and group['previous_id'] == str(r['current_id'])
            base = dict(misbinding=group, review_status=spec['status'], audit_sha256=digest(encode(spec)))
            donor = group['whole_donor'] if 'whole_donor' in group else group['displaced_tail']['donor']
            assert r['audit'] == {**base, **donor}
            assert correction == {**base, **group['assigned'], 'previous_id':group['previous_id'],
                                  'previous_sha256':group['previous_sha256']}
            assert prior == frozen_detail(n, prior['id'])
            originals = {prior['id']:prior, group['previous_id']:frozen_detail(n, group['previous_id'])}
            snapshot = prepare_import(machine['run_id'])
            by_hash = {v['record_sha256']:v for v in snapshot['records']}
            candidates = {pin['index_id']:by_hash[pin['record_sha256']] for pin in parts(group)}
            assert machine['record_sha256'] == group['assigned']['record_sha256']
            assert check_group(image_pages[n,machine['prompt_version']], spec, group, originals, candidates)
        else:
            assert r['audit'] == correction
        if 'held_suffix' in correction:
            from kokusho_etl.langextract.genkai_reconciliation import reviewed_overlap
            from kokusho_etl.langextract.importer import prepare_import
            n = machine['index_binding']['page']
            snapshot = prepare_import(machine['run_id'])
            record, = [v for v in snapshot['records'] if v['record_sha256'] == machine['record_sha256']]
            page = image_pages[n, machine['prompt_version']]
            index_key = machine['index_binding']['entry_id']
            assert prior == frozen_detail(n, prior['id'])
            assert reviewed_overlap(prior, record, {'key': index_key}, page) == correction
        if 'transfer' in r['audit']:
            check_transfer(r,image_pages,transfers)
        if 'end_margins' in r['audit']:
            from kokusho_etl.langextract.genkai_reconciliation import end_margins_match
            n = machine['index_binding']['page']
            idx = machine['index_binding']['entry_id']
            spec = review_spec(n)
            pin = spec['checks'][idx]
            assert pin['index_only_id'] == str(r['current_id'])
            assert r['audit'] == dict(pin, audit_sha256=digest(encode(spec)), review_status=spec['status'])
            assert end_margins_match(prior, image_pages[n,machine['prompt_version']], spec, idx)
        if 'next_opening' in r['audit']:
            from kokusho_etl.langextract.genkai_reconciliation import margin_spec,next_opening_matches
            m = r['detail']['machine_extraction']
            n = m['index_binding']['page']
            idx = m['index_binding']['entry_id']
            spec = margin_spec(n,idx)
            pin = spec['checks'][idx]
            assert m['run_id']==spec['run_id'] and pin['record_sha256']==m['record_sha256']
            assert pin['index_only_id']==str(r['current_id'])
            assert digest(encode(spec))==r['audit']['audit_sha256']
            assert next_opening_matches(prior,image_pages[n,m['prompt_version']],spec,idx)
        if 'joined' in r['audit']:
            from kokusho_etl.langextract.genkai_continuation import verify_legacy
            m = r['detail']['machine_extraction']
            pair = [image_pages[c['page'],m['prompt_version']] for c in m['citations']]
            n = pair[-1]['page']
            spec = json.loads(Path(f'config/extraction/genkai-{n}-join.json').read_bytes())
            assert spec['redirect_unindexed'] and spec == r['audit']['joined']
            assert digest(encode(spec)) == r['audit']['audit_sha256']
            assert spec['record_sha256'] == m['record_sha256']
            # A join published before review of the second scan has already
            # moved the original row. Verify the redirect before using scan one.
            snapshot_page = pair[0]['page'] if 'missing_tail' in spec else n
            if snapshot_page == n:
                path = Path(f'data/processed/genkai-992954/{n}-before.json')
                if not any(row['id'] == prior['id'] for row in json.loads(path.read_bytes())):
                    receipt = Path(f'docs/evidence/genkai-{pair[0]["page"]}-{n}-joined.json')
                    ledger = json.loads(receipt.read_bytes())
                    pub = ledger['publication']
                    assert ledger['audit'] == spec and pub['status'] == 'published'
                    assert pub['database_written'] and pub['run_id'] == m['run_id']
                    assert pub['import_id'] == m['import_id']
                    assert pub['redirects'][prior['id']] == str(r['current_id'])
                    snapshot_page = pair[0]['page']
            assert prior == frozen_detail(snapshot_page,prior['id'])
            verify_legacy(prior,pair,spec)
        from kokusho_etl.langextract.genkai_reconciliation import verified_legacy_forms
        assert verified_legacy_forms(prior, r['previous_forms'], r['detail'], r['audit'])
        assert key not in held
        held.add(key)
        redirects[prior['id']]=str(r['current_id'])
    report['redirects']=redirects
    if column_runs:
        column_ids = column_ids_by_run(conn, column_runs)
        report['checked_columns']={run:check_columns(conn,run,redirects,column_ids[run]) for run in sorted(column_runs)}
    for path in Path('config/extraction').glob('genkai-*-hold.json'):
        review=json.loads(path.read_bytes())
        release=conn.execute("SELECT artifact_id FROM published.provisional_releases WHERE source_id=%s",
                             ('hold:'+review['extraction_id'],)).fetchone()
        if not release: continue
        archive=(Path('data/processed/held-ocr')/(release['artifact_id']+'.json')).read_bytes()
        assert digest(archive)==release['artifact_id']
        original=json.loads(archive)
        assert original['review']==review
        expected=expected_legacy(legacy_by_key[review['extraction_id']])
        assert original['detail']==expected
        for target,head in review['replacements'].items():
            replacement=conn.execute('SELECT detail FROM published.entry_details WHERE lexeme_id=%s',(int(target),)).fetchone()['detail']
            assert replacement['headword']==head and replacement['machine_extraction']['run_id']==review['run_id']
        held.add(review['extraction_id'])
    # A server cursor bounds memory while still comparing every complete record.
    with conn.cursor(name='verify_genkai_legacy') as cursor:
        cursor.itersize=64
        cursor.execute("SELECT detail FROM published.entry_details WHERE detail->>'artifact_id'=%s",(report['ocr_artifact'],))
        for row in cursor:
            got=row['detail'];key=got['extraction_id']
            assert key not in seen;seen.add(key)
            e=legacy_by_key[key]
            expected=expected_legacy(e)
            assert got['id']==expected['id']
            machine = got.get('machine_extraction', {})
            correction = machine.get('image_correction', {})
            if 'supplement' in correction:
                assert 'headword_index' not in got and 'index_binding' not in machine
                assert machine['previous_ocr_text']==expected['original_text']
                assert machine['previous_ocr_headword']==expected['headword']
                assert machine['previous_ocr_pos']==expected['part_of_speech']
                assert machine['previous_ocr_senses']==expected['senses']
                assert got['original_text']==machine['raw_text']
                citation,=machine['citations']
                spec=review_spec(citation['page'])
                assert correction['audit_sha256']==digest(encode(spec))
                assert spec['checks'][correction['supplement']]['previous_sha256']==digest(encode(expected))
                assert (machine['source_entry_key'],machine['record_sha256']) in canonical
                assert not any(e['page']==citation['page'] and e['reading']==got['reading']
                    and got['headword'] in e['headwords'] and e['part_of_speech']==got['part_of_speech']
                    for e in entries)
            elif 'joined' in correction:
                from kokusho_etl.langextract.genkai_continuation import verify_legacy
                pair=[image_pages[c['page'],machine['prompt_version']] for c in machine['citations']]
                n=pair[-1]['page']
                spec=json.loads(Path(f'config/extraction/genkai-{n}-join.json').read_bytes())
                assert spec==correction['joined'] and digest(encode(spec))==correction['audit_sha256']
                assert spec['record_sha256']==machine['record_sha256']
                # Preflight excludes published continuations from the second
                # scan even for a single sense. The opening scan owns the ID.
                original = frozen_detail(pair[0]['page'], got['id'])
                verify_legacy(original, pair, spec)
                # Older imports also captured the uncorrected row on scan two.
                closing = Path(f'data/processed/genkai-992954/{n}-before.json')
                if closing.exists():
                    copies = [r for r in json.loads(closing.read_bytes()) if r['id'] == got['id']]
                    assert not copies or copies == [original]
                assert machine['previous_ocr_text']==expected['original_text']
                assert got['original_text']==machine['raw_text']
            elif 'misbinding' in correction:
                from kokusho_etl.langextract.genkai_misbindings import parts,held_ranges
                group = correction['misbinding']
                spec = review_spec(machine['index_binding']['page'])
                if 'margin' in group and not group.get('indexed_split'):
                    from kokusho_etl.langextract.genkai_misbindings import check_group
                    from kokusho_etl.langextract.importer import prepare_import
                    n = machine['index_binding']['page']
                    page = image_pages[n, machine['prompt_version']]
                    prior = frozen_detail(n, got['id'])
                    snapshot = prepare_import(machine['run_id'])
                    by_hash = {v['record_sha256']: v for v in snapshot['records']}
                    pair = {p['index_id']: by_hash[p['record_sha256']] for p in parts(group)}
                    assert machine['record_sha256'] == group['assigned']['record_sha256']
                    assert check_group(page, spec, group, {prior['id']: prior}, pair)
                if group.get('indexed_split'):
                    from kokusho_etl.langextract.genkai_split import split_spec
                    from kokusho_etl.langextract.genkai_reconciliation import checked_additions
                    n = machine['index_binding']['page']
                    if group not in spec.get('misbindings', []):
                        spec = split_spec(n, got['id'])
                        assert machine['run_id'] == spec['run_id']
                    elif 'run_id' in spec:
                        assert machine['run_id'] == spec['run_id']
                    else:
                        # A split checked during initial publication predates the
                        # run receipt. Verify both outputs against that receipt.
                        receipt = json.loads(Path(f'docs/evidence/genkai-{n}-section.json').read_bytes())
                        assert machine['run_id'] == receipt['run_id']
                        for part in parts(group):
                            item, = [row for row in receipt['rows'] if row['index_id'] == part['index_id']]
                            assert item['status'] == 'provisional' and item['boxes'] == part['boxes']
                            assert item['record_sha256'] == part['record_sha256']
                    assert machine['record_sha256'] == group['assigned']['record_sha256']
                    ref = image_pages[n, machine['prompt_version']]['lineage']
                    slots = [s['index_id'] for s in ref['slots']]
                    keys = [p['index_id'] for p in parts(group)]
                    start = slots.index(keys[0])
                    assert slots[start:start+len(keys)] == keys
                    spans = [{tuple(ref['ocr_regions'][i][:2]) for i in p['boxes']} for p in parts(group)]
                    combined = set().union(*spans)
                    assert len(combined) == sum(map(len,spans))
                    extras = checked_additions(group, ref, combined)
                    assert group['previous_sha256'] == digest(encode(frozen_detail(n, got['id'])))
                    assert extras is not None and all(s - extras for s in spans)
                    before = legacy_ranges(expected, ref, spec)
                    margin = group.get('margin', [])
                    assert before and all(m['box'] in ref['excluded'] for m in margin)
                    removed = checked_additions({'additional_boxes': margin}, ref, before)
                    assert removed is not None and not removed & combined
                    if 'misfiled_pair' in group:
                        # The fabric name had no text in the former citation.
                        # Verify both actual owners and every original interval.
                        assert group['misfiled_pair'] is True and not margin
                        assert n == 232 and keys == ['GENKAI:011880', 'GENKAI:011881', 'GENKAI:011882']
                        assert not spans[0] & (before | extras)
                        assert [s['headword'] for s in ref['slots'][start:start+3]] == ['けふ', '今日', '烟']
                        combined = spans[1] | spans[2]
                    assert combined - extras == before - removed
                assert group in spec['misbindings'] and correction['audit_sha256']==digest(encode(spec))
                assert group['assigned']['index_id']==got['headword_index']['entry_id']
                assert group['previous_id']==got['id'] and machine['previous_ocr_senses']==expected['senses']
                assert machine['previous_ocr_text']==expected['original_text']
                assert got['original_text']==machine['raw_text']
                assert machine['image_reference']['ocr_boxes']==group['assigned']['boxes']
                if 'held_source' in group:
                    from kokusho_etl.langextract.genkai_reconciliation import checked_additions
                    page = image_pages[(machine['index_binding']['page'], machine['prompt_version'])]
                    ranges = held_ranges(page, group)
                    assert ranges and group['previous_sha256']==digest(encode(frozen_detail(page['page'],got['id'])))
                    before = legacy_ranges(expected, page['lineage'], spec)
                    extras = checked_additions(group, page['lineage'], ranges)
                    assert before and extras is not None and ranges - extras == before
                    assert not any(r['entry_id']==group['actual']['index_id'] and r['run_id']==machine['run_id']
                                   for r in machine_rows)
                for part in parts(group):
                    if part['index_id'] == group['assigned']['index_id']:
                        continue
                    partner, = [r for r in machine_rows if r['entry_id']==part['index_id']]
                    # Reuse the primary key from the complete index pass. Keep the
                    # source ID check without scanning all dictionaries per split.
                    other = conn.execute("""SELECT detail->'machine_extraction' AS m
                        FROM published.entry_details WHERE lexeme_id=%s
                        AND detail->'headword_index'->>'entry_id'=%s""",
                        (partner['lexeme_id'], partner['entry_id'])).fetchone()['m']
                    assert other['run_id']==machine['run_id'] and other['image_reference']['ocr_boxes']==part['boxes']
                    if group.get('indexed_split') or 'displaced_tail' in group or 'whole_donor' in group or 'margin' in group:
                        assert other['record_sha256'] == part['record_sha256']
                    assert digest(other['raw_text'].encode())==part['quote_sha256']
            else:
                assert got['original_text']==expected['original_text']
            assert all(f in got['forms'] for f in expected['forms'])
            old=got.get('machine_extraction',{}).get('previous_ocr_senses')
            if old:
                assert old==expected['senses']
                correction=got['machine_extraction'].get('image_correction')
                if correction:
                    assert correction['previous_id']==got['id']
                    if 'end_margins' in correction or 'next_opening' in correction:
                        from kokusho_etl.langextract.genkai_reconciliation import end_margins_match,margin_spec,next_opening_matches
                        n=machine['index_binding']['page']
                        page=image_pages[n,machine['prompt_version']]
                        key=got['headword_index']['entry_id']
                        spec=margin_spec(n,key)
                        assert machine['run_id']==spec['run_id'] and machine['record_sha256']==spec['checks'][key]['record_sha256']
                        assert correction['audit_sha256']==digest(encode(spec))
                        kind='next_opening' if 'next_opening' in correction else 'end_margins'
                        assert correction[kind]==spec['checks'][key][kind]
                        validate=next_opening_matches if kind=='next_opening' else end_margins_match
                        assert validate(frozen_detail(n,got['id']),page,spec,key)
                    if 'transfer' in correction:
                        prior=frozen_detail(machine['index_binding']['page'],got['id'])
                        assert correction['previous_sha256']==digest(encode(prior))
                        assert prior['senses']==old and prior['id']==got['id']
                        check_transfer(dict(previous_detail=prior,detail=got,audit=correction),image_pages,transfers)
                    assert correction['quote_sha256']==digest(got['machine_extraction']['raw_text'].encode())
                    if 'supplement' not in correction:
                        matched = machine['index_binding']['matched_headword']
                        if 'joined' in correction and correction['headword'] != matched:
                            # Joined corrections retain the prior index spelling.
                            # Only a kana-only printed separator may differ.
                            assert machine['raw_text'].startswith(matched + '(')
                            assert correction['headword'] == expected['headword'] == got['headword']
                            assert reading_key(matched, 'genkai') == got['headword'] == got['reading']
                            assert machine['index_binding']['matched_reading'] == got['reading']
                        else:
                            assert correction['headword'] == matched
                    printed = reading_key(correction['headword'], 'genkai')
                    if printed != got['headword']:
                        # An existing OCR entry may retain the TSV spelling (攻撃)
                        # while the corrected quotation uses the printed form (攻擊).
                        binding = machine['index_binding']
                        assert binding['policy'] == 'reviewed_image_spelling_v1'
                        assert binding['entry_id'] == got['headword_index']['entry_id']
                        assert binding['image_sha256'] == machine['image_reference']['image_sha256']
                        assert index_spelling(by_key[binding['entry_id']], binding['image_sha256'], printed) == (
                            binding['index_spelling']) == got['headword'] == expected['headword']
                        assert any(f['text'] == printed for f in got['forms'])
                    assert got['senses'] and all(s['review_status']=='provisional' for s in got['senses'])
                else:
                    assert len(old)==len(got['senses'])==1
                    assert old[0]['definition_original']==got['headword']+got['senses'][0]['definition_original']
                assert not any(s['definition_modern'] for s in old)
                if got['id'] in checked_joins:
                    assert digest(encode(got))==joined_entries[got['id']]['detail_sha256']
                elif 'editorial_draft' in got:
                    from kokusho_etl.genkai_drafts import image_drafts
                    aid=got['editorial_draft']
                    if correction and 'supplement' in correction:
                        assert aid['supplement']==correction['supplement'] and 'index_id' not in aid
                        target=aid['supplement']
                    else:
                        target=got['headword_index']['entry_id']
                        assert aid['index_id']==target==machine['index_binding']['entry_id']
                    draft=image_drafts(aid['page'])['entries'][target]
                    assert digest(encode(draft))==aid['draft_sha256'] and draft['quote']==machine['raw_text']
                    for s,note in zip(got['senses'],draft['senses'],strict=True):
                        assert s['definition_original']==note['original']==s['citations'][0]['quote']
                        assert s['definition_modern']==note['modern'] and s['modernization_status']=='ai_draft'
                else:
                    assert not any(s['definition_modern'] for s in got['senses'])
                resegmented.add(key)
            else:
                assert [(s['definition_original'],s['definition_modern']) for s in got['senses']]==[(s['definition_original'],s['definition_modern']) for s in expected['senses']]
    for (_,donor,recipient),members in transfers.items():
        assert set(members)=={donor,recipient}
    report['checked_annotation_transfers']=list(transfers.values())
    assert not seen & held and seen|held==set(legacy_by_key)
    report.update(legacy_archived=sorted(held),legacy_resegmented=sorted(resegmented))

def rpc(name,body):
    request=urllib.request.Request('http://api:3000/rpc/'+name,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=30) as response:return json.load(response)
if args.data_only:
    report["scope"]="PostgreSQL dictionary data and source evidence only"
else:
    corrected={}
    for e in map(physical,entries):
        if 'index_page' not in e:
            continue
        hit,=rpc('lookup_word',{'q':e['key']})['candidates']
        idx=hit['headword_index']
        assert idx==rpc('get_entry',{'entry_id':hit['entry_id']})['headword_index']
        assert idx['location']==e['printed_location'] and idx['location_review']['status']=='ai_unreviewed'
        assert idx['fields']=={k:v for k,v in e['row'].items() if k!='_provenance'}
        cite,=idx['citations']
        assert cite['page']==396 and cite['source_url']==e['image_url']
        assert cite['canvas_id']=='https://dl.ndl.go.jp/api/iiif/992954/canvas/396'
        pos=e['row']['_provenance']
        assert cite['quote']==raw[pos['start']:pos['end']]
        corrected[e['key']]=hit['entry_id']
    assert len(corrected)==44
    report['corrected_image_links']=corrected
    for old,new in redirects.items():
        detail=rpc('get_entry',{'entry_id':old})
        assert detail['id']==new and detail['previous_entry_id']==old
        audit=detail['machine_extraction']['image_correction']
        if 'targets' in audit:
            assert audit['targets'][0]['id']==new
            boxes=set()
            for target,key in zip(audit['targets'],audit['parts'],strict=True):
                child=rpc('get_entry',{'entry_id':target['id']})
                assert all(child[k]==v for k,v in target.items())
                assert child['machine_extraction']['image_correction']==audit
                assert child['headword_index']['entry_id']==key
                located=set(child['machine_extraction']['image_reference']['ocr_boxes'])
                assert located and not located&boxes
                boxes.update(located)
    for key in ['GENKAI:000868','GENKAI:000869','GENKAI:001994']:
        found=rpc('lookup_word',{'q':key})['candidates'];assert len(found)==1
        d=rpc('get_entry',{'entry_id':found[0]['entry_id'],'q':key})
        assert isinstance(d['senses'],list)
        index=d['headword_index'];assert index['license']==LICENSE and index['entry_id']==key
        assert index['citations'][0]['source_url'].startswith('https://dl.ndl.go.jp/pid/992954/1/')
        assert d['id'] in {x['id'] for x in rpc('search_entries',{'q':key,'query_mode':'literal'})}
        assert found[0]['headword_index']['license']==LICENSE
    assert rpc('lookup_word',{'q':'GENKAI:001994'})['candidates'][0]['senses'][0]['definition_kind']=='modern'
    if headers:
        sample=rpc('lookup_word',{'q':'GENKAI:009298'})['candidates'][0]
        assert sample['headword']=='極' and sample['senses'][0]['definition_kind']=='modern'
        d=rpc('get_entry',{'entry_id':sample['entry_id'],'q':'行き着くところ'})
        s=d['senses'][0]
        assert s['definition_original']=='極マル處。ハテ。ツマリ。' and s['modern_highlights']
        assert s['modernization_status']=='ai_draft' and s['review_status']=='provisional'
        assert s['citations'][0]['source_url']=='https://dl.ndl.go.jp/pid/992954/1/198'
        assert d['id'] in {r['id'] for r in rpc('search_entries',{'q':'行き着くところ','query_mode':'literal'})}
        report['header_example']=d['id']
        matches=rpc('lookup_text',{'q':'身共、蓬生にて先例を聞く。','max_candidates':5})['matches']
        modern={match['surface'] for match in matches for candidate in match['candidates']
                if candidate['senses'] and candidate['senses'][0]['definition_kind']=='modern'}
        assert {'身共','蓬生','先例'}<=modern
report.update(canonical_counts=counts,legacy_preserved=len(seen),langextract_additional_index_meanings=len(additional-headers),
              current_index_only=37329-len(additional),status='verified')
report['page_coverage']=page_coverage(entries,published,report['current_index_only'])
Path('docs/evidence/genkai-index-acceptance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
