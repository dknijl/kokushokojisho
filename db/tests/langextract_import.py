"""Real retained NDL OCR -> fixture model -> LX -> isolated PostgreSQL drafts.

Fixture responses exercise storage and grounding, not real model accuracy.
The integration harness supplies a disposable database, never the public DB.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from psycopg.types.json import Jsonb
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from langextract.core.types import ScoredOutput
from kokusho_etl.database import connect
from kokusho_etl.ocr import load_ocr
from kokusho_etl.langextract.publication import public_detail, publish_snapshot
from kokusho_etl.storage import canonical, digest, save_immutable
from kokusho_etl.langextract.config import Settings
from kokusho_etl.langextract.corpus import enclosing_region, load_profile, source_pages
from kokusho_etl.langextract.runtime import plan_run, execute
from kokusho_etl.langextract.importer import import_run, prepare_import, stage_import

assert '/kokusho_test_' in os.environ['DATABASE_URL'], 'Disposable test DB required'
assert '/kokusho_test_' in os.environ['PUBLISH_DATABASE_URL'], 'Disposable publication DB required'
profile = load_profile('jirin', '1907'); pages = source_pages(profile, [50])
answers = [copy.deepcopy(x) for e in profile['examples'] for x in e['extractions']]
answers.append({'extraction_text':'いでゆ「溫泉」(名)土中より自然にわき出づる湯、卽ち、地中を流動する水の地熱を受けて湧出するもの。をんせん。',
                'attributes':{'headword':'溫泉','reading':['いでゆ'],'part_of_speech':['名'],'definition':[]}})
assert answers[-1]['extraction_text'] in pages[0]['raw_text']
answers.sort(key=lambda x: pages[0]['raw_text'].index(x['extraction_text']))
for x in answers:
    if x['attributes']['headword'] == '最':
        x['attributes']['definition'] = ['甚しく。', 'きはめて。', 'もっとも。']
    if x['attributes']['headword'] == '出座':
        x['attributes']['examples'] = ['天皇のみゆき。']
answer = {'extractions': [{'entry': x['extraction_text'], 'entry_attributes': x['attributes']} for x in answers]}
settings = Settings('openai', 'EXPLICIT-FIXTURE-NOT-A-REAL-MODEL', api_key='fixture', requests_per_minute=60000)


def provider(settings, report):
    class FixtureModel:
        def infer(self, prompts, **kwargs):
            for prompt in prompts:
                report({'input_tokens': 1, 'output_tokens': 1, 'model_version': 'fixture-only'})
                yield [ScoredOutput(score=1, output=json.dumps(answer, ensure_ascii=False))]
    return FixtureModel()


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp); run = plan_run(profile, pages, settings)
    extracted = execute(run, settings, root=root, provider_factory=provider)
    assert extracted['entries'] == 4
    planned = import_run(run['id'], dry_run=True, root=root)
    assert planned['entries'] == 4 and not planned['database_written']
    imported = import_run(run['id'], root=root)
    assert imported['canonical_added'] == 4 and not imported['published']
    replayed = import_run(run['id'], root=root)
    assert replayed['replayed'] and replayed['import_id'] == imported['import_id']
    workspace = root / 'cli-workspace'
    (workspace / 'data' / 'processed').mkdir(parents=True)
    (workspace / 'data' / 'processed' / 'langextract').symlink_to(root)
    (workspace / 'data' / 'raw').symlink_to(Path('data/raw').resolve())
    (workspace / 'data' / 'editorial').symlink_to(Path('data/editorial').resolve())
    (workspace / 'data' / 'sources.yml').symlink_to(Path('data/sources.yml').resolve())
    (workspace / 'config').symlink_to(Path('config').resolve())
    command = [sys.executable, '-m', 'kokusho_etl', 'lx', 'import', '--run', run['id']]
    cli = subprocess.run(command, cwd=workspace, capture_output=True, text=True, check=True)
    assert json.loads(cli.stdout)['replayed']
    with connect() as conn:
        rows = conn.execute('''SELECT e.id,e.headword_original,e.original_text,l.status,c.payload,c.review_status
          FROM dict.source_entries e JOIN dict.lexemes l ON l.id=e.lexeme_id JOIN ingest.candidates c ON c.id=e.candidate_id
          WHERE c.run_id=%s ORDER BY e.id''', (imported['import_id'],)).fetchall()
        assert {r['headword_original'] for r in rows} == {'出座', '最', '絲入', '溫泉'}
        assert all(r['status'] == 'draft' and r['review_status'] == 'pending' for r in rows)
        for row in rows:
            assert row['original_text'] in pages[0]['raw_text']
            for values in row['payload']['fields'].values():
                for value in values:
                    for span in value['source_segments']:
                        assert pages[0]['raw_text'][span['char_start']:span['char_end']] == span['raw_text']
        senses = conn.execute('''SELECT s.definition_original FROM dict.source_senses s
          JOIN dict.source_entries e ON e.id=s.source_entry_id JOIN ingest.candidates c ON c.id=e.candidate_id
          WHERE c.run_id=%s ORDER BY e.id,s.ordinal''', (imported['import_id'],)).fetchall()
        assert len(senses) == 5
        assert {'甚しく。', 'きはめて。', 'もっとも。'} <= {s['definition_original'] for s in senses}
        citations = conn.execute('''SELECT c.*,p.raw_text FROM dict.citations c JOIN ingest.pages p ON p.id=c.page_id
          WHERE p.provider_page_key='863016_50' ''').fetchall()
        assert citations and all(c['raw_text'][c['span_start']:c['span_end']] == c['quote'] for c in citations)
        assert all(c['bbox'] and c['bbox']==enclosing_region(pages[0],c['span_start'],c['span_end']) for c in citations)
        assert all(c['source_url'] == 'https://dl.ndl.go.jp/pid/863016/1/50' and not c['verified'] for c in citations)
        examples = conn.execute('''SELECT x.quote FROM dict.examples x JOIN dict.lexemes l ON l.id=x.lexeme_id
          WHERE l.stable_key LIKE 'lx:%%' ''').fetchall()
        assert [e['quote'] for e in examples] == ['天皇のみゆき。']
        assert conn.execute('SELECT count(*) n FROM ingest.extraction_errors WHERE run_id=%s', (imported['import_id'],)).fetchone()['n'] > 0
    with connect(publisher=True) as conn:
        assert not conn.execute("SELECT 1 FROM published.entry_details WHERE detail->>'extraction_id' LIKE 'lx:%'").fetchone()
    # A different model with identical source facts must reuse canonical IDs.
    changed = replace(settings, model='SECOND-FIXTURE-NOT-A-REAL-MODEL')
    other = plan_run(profile, pages, changed)
    execute(other, changed, root=root, provider_factory=provider)
    again = import_run(other['id'], root=root)
    assert again['canonical_added'] == 0 and again['canonical_unchanged'] == 4
    # A conflicting answer is retained, but cannot replace the earlier evidence.
    for item in answer['extractions']:
        if item['entry_attributes']['headword'] == '最': item['entry_attributes']['definition'] = ['甚しく。']
    changed = replace(settings, model='CONFLICT-FIXTURE-NOT-A-REAL-MODEL')
    conflict = plan_run(profile, pages, changed)
    execute(conflict, changed, root=root, provider_factory=provider)
    conflict_result = import_run(conflict['id'], root=root)
    assert conflict_result['canonical_conflicts'] == 1 and conflict_result['canonical_added'] == 0
    with connect() as conn:
        assert conn.execute("SELECT count(*) n FROM dict.lexemes WHERE stable_key LIKE 'lx:%%'").fetchone()['n'] == 4
        error = conn.execute("SELECT payload FROM ingest.extraction_errors WHERE run_id=%s AND reason='existing_canonical_conflict'", (conflict_result['import_id'],)).fetchone()
        assert error['payload']['candidate']['fields']['definition'][0]['text'] == '甚しく。'
    # Crash after COPY of candidates must roll back run, pages and canonical facts.
    changed = replace(settings, model='ROLLBACK-FIXTURE-NOT-A-REAL-MODEL')
    rollback = plan_run(profile, pages, changed)
    execute(rollback, changed, root=root, provider_factory=provider)
    snapshot = prepare_import(rollback['id'], root)
    with patch('kokusho_etl.langextract.importer.insert_drafts', side_effect=RuntimeError('injected transaction failure')):
        try: stage_import(snapshot)
        except RuntimeError: pass
        else: raise AssertionError('Failure did not propagate')
    with connect() as conn:
        assert not conn.execute('SELECT 1 FROM ingest.extraction_runs WHERE id=%s', (snapshot['id'],)).fetchone()
        assert not conn.execute('SELECT 1 FROM ingest.candidates WHERE run_id=%s', (snapshot['id'],)).fetchone()
    assert import_run(rollback['id'], root=root)['canonical_conflicts'] == 1
    # An incomplete job cannot sneak its partial results into canonical tables.
    pending = plan_run(profile, pages, replace(settings, model='UNFINISHED-FIXTURE'))
    save_immutable(root / pending['id'] / 'plan.json', canonical(pending))
    try: import_run(pending['id'], root=root)
    except ValueError as error: assert 'incomplete' in str(error)
    else: raise AssertionError('Incomplete run was imported')
    # Recomputing a local plan hash cannot authorize altered source text.
    corrupted_pages = copy.deepcopy(pages)
    corrupted_pages[0]['raw_text'] += '原資料にない追記'
    corrupted_pages[0]['input_sha256'] = digest(corrupted_pages[0]['raw_text'].encode())
    corrupted = plan_run(profile, corrupted_pages, settings)
    save_immutable(root / corrupted['id'] / 'plan.json', canonical(corrupted))
    try: import_run(corrupted['id'], root=root)
    except ValueError as error: assert 'retained source' in str(error)
    else: raise AssertionError('Altered source was imported')

    # Publish only into this disposable database. The source really is retained
    # NDL OCR, while every model answer remains an explicit protocol fixture.
    load_ocr(pages[0]['source'])
    original = prepare_import(run['id'], root)
    old_record = next(r for r in original['records'] if r['fields']['headword'][0]['text']=='出座')
    old_detail = public_detail(old_record, original)
    old_detail.pop('machine_extraction'); old_detail['id']='80000001'; old_detail['extraction_id']='fixture-legacy'
    old_detail['examples']=[]
    old_detail['senses'][0]['definition_modern']='既存説明の保存確認用フィクスチャ'
    with connect(publisher=True) as conn:
        conn.execute("INSERT INTO published.entry_documents VALUES(80000001,'出座','いで-まし','名',ARRAY['出座','いで-まし'],'existing fixture','出座 いで-まし fixture-only','いで-まし',1)")
        conn.execute('INSERT INTO published.entry_details VALUES(80000001,%s)',(Jsonb(old_detail),))
        conn.execute("INSERT INTO published.lookup_forms VALUES(80000001,'いで-まし',published.word_key('いで-まし'),'inflected','preserve-fixture','{}')")
        source_card=conn.execute("SELECT detail FROM published.ocr_sources WHERE id='863016'").fetchone()['detail']
        source_card.update(quality=None,entry_count=1,modern_entry_count=1)
        conn.execute('INSERT INTO published.sources VALUES(863016,%s)',(Jsonb(source_card),))
    # A fresh pending copy from another model must not bypass a rejection of
    # the same source facts. Withdrawal of the canonical lexeme also wins.
    keys={r['fields']['headword'][0]['text']:r['source_entry_key'] for r in original['records']}
    with connect() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(724019)')
        conn.execute("UPDATE ingest.candidates SET review_status='rejected' WHERE run_id=%s AND source_entry_key=%s",
                     (imported['import_id'],keys['最']))
        conn.execute("UPDATE ingest.candidates SET review_status='rejected' WHERE run_id=%s AND source_entry_key=%s",
                     (again['import_id'],keys['溫泉']))
        conn.execute("UPDATE dict.lexemes SET status='withdrawn' WHERE stable_key=%s",(keys['絲入'],))
    held_preview=import_run(run['id'],root=root,publish=True,dry_run=True)
    assert held_preview['entries']==1, 'Rejected or withdrawn source facts entered the publication plan'
    assert {e['reason'] for e in held_preview['errors']}=={'review_rejected','canonical_withdrawn'}
    assert {e['source_entry_key'] for e in held_preview['errors']}=={keys['最'],keys['溫泉'],keys['絲入']}
    other_preview=import_run(other['id'],root=root,publish=True,dry_run=True)
    assert other_preview['entries']==1 and len(other_preview['errors'])==3
    unstaged=copy.deepcopy(original);unstaged['id']=digest((original['id']+'unimported-preview').encode())
    assert publish_snapshot(unstaged,dry_run=True)['entries']==1
    with connect() as conn:
        conn.execute("UPDATE ingest.candidates SET review_status='rejected' WHERE run_id=%s AND source_entry_key=%s",
                     (imported['import_id'],keys['出座']))
    held=import_run(run['id'],root=root,publish=True)
    assert held['status']=='publication_held' and not held['database_written'] and held['entries']==0
    assert Path(held['report_path']).is_file()
    with connect(publisher=True) as conn:
        assert not conn.execute("SELECT 1 FROM published.provisional_releases WHERE source_id LIKE 'lx:%'").fetchone()
        assert conn.execute("SELECT detail FROM published.entry_details WHERE lexeme_id=80000001").fetchone()['detail']==old_detail
        assert conn.execute("SELECT detail FROM published.sources WHERE id=863016").fetchone()['detail']['entry_count']==1
    # Restore only this disposable fixture's review states, then verify the
    # authorized pending/provisional path still publishes all four records.
    with connect() as conn:
        conn.execute("UPDATE ingest.candidates SET review_status='pending' WHERE run_id=ANY(%s)",
                     ([imported['import_id'],again['import_id']],))
        conn.execute("UPDATE dict.lexemes SET status='draft' WHERE stable_key=%s",(keys['絲入'],))
    preview=import_run(run['id'],root=root,publish=True,dry_run=True)
    assert preview['entries']==4 and preview['new_entries']==3 and preview['bound_entries']==1
    with patch('kokusho_etl.langextract.publication.write_publication',side_effect=RuntimeError('publication rollback')):
        try:import_run(run['id'],root=root,publish=True)
        except RuntimeError:pass
        else:raise AssertionError('Publication failure did not propagate')
    with connect(publisher=True) as conn:
        assert conn.execute("SELECT detail FROM published.entry_details WHERE lexeme_id=80000001").fetchone()['detail']==old_detail
    cli=subprocess.run(command+['--publish'],cwd=workspace,capture_output=True,text=True,check=True)
    release=json.loads(cli.stdout)
    assert release['entries']==4 and release['bound_entries']==1 and not release['errors']
    replay=import_run(run['id'],root=root,publish=True)
    assert replay['replayed'] and replay['entry_ids']==release['entry_ids']
    with connect() as conn:
        conn.execute("UPDATE ingest.candidates SET review_status='rejected' WHERE run_id=%s AND source_entry_key=%s",
                     (imported['import_id'],keys['最']))
    try: import_run(run['id'],root=root,publish=True)
    except ValueError as error: assert 'replay conflicts' in str(error)
    else: raise AssertionError('Previous release bypassed the current rejection')
    with connect() as conn:
        conn.execute("UPDATE ingest.candidates SET review_status='pending' WHERE run_id=%s AND source_entry_key=%s",
                     (imported['import_id'],keys['最']))
    assert import_run(run['id'],root=root,publish=True)['replayed']
    def rpc(name,body):
        request=urllib.request.Request(os.environ['TEST_API_URL']+'/rpc/'+name,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(request,timeout=8) as response:return json.load(response)
    details={}
    for key in release['entry_ids']:
        detail=rpc('get_entry',{'entry_id':key,'q':'甚しく'})
        details[detail['headword']]=detail
        assert detail['machine_extraction']['review_status']=='provisional'
        for field in detail['machine_extraction']['fields']:
            for value in field['values']:
                for cite in value['citations']:
                    assert pages[0]['raw_text'][cite['span_start']:cite['span_end']]==cite['quote']
                    assert cite['bbox'] and cite['bbox']==enclosing_region(pages[0],cite['span_start'],cite['span_end'])
    assert details['出座']['id']=='80000001'
    assert details['出座']['senses']==old_detail['senses'] or details['出座']['senses'][0]['definition_modern']==old_detail['senses'][0]['definition_modern']
    assert details['溫泉']['senses']==[]
    assert details['溫泉']['machine_extraction']['definition_status']=='not_extracted'
    assert [s['definition_original'] for s in details['最']['senses']]==['甚しく。','きはめて。','もっとも。']
    definition=next(f for f in details['最']['machine_extraction']['fields'] if f['name']=='definition')['values'][0]
    assert definition['highlights']==[[0,3]]
    assert rpc('search_entries',{'q':'甚しく','query_mode':'literal'})[0]['id']==details['最']['id']
    word=rpc('lookup_word',{'q':'いでゆ'})
    assert word['candidates'][0]['machine_extraction']['definition_status']=='not_extracted'
    assert rpc('lookup_text',{'q':'いでゆへ行く'})['matches'][0]['surface']=='いでゆ'
    assert rpc('lookup_word',{'q':'いでまし'})['candidates'][0]['entry_id']=='80000001'
    assert rpc('search_examples',{'q':'天皇','query_mode':'literal'})[0]['lexeme_id']=='80000001'
    with connect(publisher=True) as conn:
        assert conn.execute("SELECT count(*) n FROM published.lookup_forms WHERE lexeme_id=80000001 AND conjugation='preserve-fixture'").fetchone()['n']==1
        assert conn.execute("SELECT detail FROM published.sources WHERE id=863016").fetchone()['detail']['entry_count']==4
    evidence={'status':'passed','scope':'real NDL OCR, explicit fixture responses, isolated DB/API only; no production fixture publication',
              'entries':4,'original_senses':5,'bound_existing_entry':1,'checks':['exact field spans','publication replay','preserved modern explanation and conjugation','empty-definition lookup','individual definition highlights','example search','publication rollback','rejected identical facts blocked across runs','withdrawn canonical lexeme blocked','all-held publication preserves existing data'],
              'model_called':False,'real_model_quality':'not_evaluated'}
    Path('docs/evidence/langextract-publication.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
print('NDL 863016/50 + explicit fixture responses: 4 canonical entries, 5 individual original senses, exact evidence, replay/conflict/rollback, HTTP search/lookup/highlights and preservation of existing explanations passed. Isolated test DB only; no real model called.')
