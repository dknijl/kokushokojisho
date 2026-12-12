import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from kokusho_etl.langextract.genkai_reconciliation import finalize_partitions,partition_member
from kokusho_etl.langextract.genkai_reconciliation import finalize_transfers,transferred_box
from kokusho_etl.langextract.publication import check_replay
from kokusho_etl.langextract.recovery import slot_windows
from kokusho_etl.langextract.genkai_binding import disambiguate_partitions
from kokusho_etl.storage import canonical,digest


class HomonymTests(unittest.TestCase):
    def test_homonym_needs_a_separate_verified_destination(self):
        def detail(index,word):
            return dict(headword_index=dict(entry_id=index),headword=word)
        split=dict(detail=detail('2661','いと'),record={},disjoint_homonyms=['old'])
        moved=dict(detail=detail('2660','絲'),redirect=dict(previous_id='old'))
        def check(other):
            errors=[]
            result=disambiguate_partitions([dict(split),*other],lambda *e:errors.append(e))
            return len(result)-len(other),len(errors)
        self.assertEqual(check([moved]),(1,0))
        self.assertEqual(check([]),(0,1))
        self.assertEqual(check([dict(moved,detail=detail('2661','絲'))]),(0,1))
        self.assertEqual(check([dict(moved,detail=detail('2660','いと'))]),(0,1))
        self.assertEqual(check([dict(moved,redirect=dict(previous_id='old',transfer={}))]),(0,1))
        self.assertEqual(check([moved,moved]),(0,1))
        conditional=dict(moved,record={},disjoint_homonyms=['missing'])
        errors=[]
        self.assertFalse(disambiguate_partitions([dict(split),conditional],lambda *e:errors.append(e)))
        self.assertEqual(len(errors),2)


class MarginalReadingTests(unittest.TestCase):
    def setUp(self):
        self.spec=json.loads(Path('config/extraction/genkai-104-reconciliation.json').read_bytes())
        self.move,=self.spec['transfers']
        self.keys=self.move['keys']

    def test_only_the_scanned_box_can_move(self):
        ref=dict(slots=[dict(index_id=k) for k in self.keys],
                 ocr_regions=[None]*292+[[2255,2261,1995,1875,2038,2017]],
                 ocr=' '*2255+'マルイチチン')
        left,right=self.keys
        def move(key,a,b):
            return transferred_box(self.spec,ref,key,{},a,b)
        first={(2217,2224),(2224,2242),(2242,2255)}
        second={(2261,2269),(2269,2271),(2271,2280),(2280,2287)}
        ruby={(2255,2261)}
        self.assertEqual(move(left,first|ruby,first),self.move)
        self.assertEqual(move(right,second,second|ruby),self.move)
        self.assertIsNone(move(left,first|ruby|second,first))
        self.assertIsNone(move(left,first,first|ruby))
        ref['ocr_regions'][292][-1]+=1
        self.assertIsNone(move(right,second,second|ruby))

    def test_no_singleton_or_third_overlap(self):
        items=[dict(record={},detail=dict(headword_index=dict(entry_id=k)),
                    redirect=dict(transfer=self.move,audit_sha256='same',previous_id=self.spec['checks'][k]['previous_id']))
               for k in self.keys]
        items[1]['overlaps']=[items[0]['redirect']['previous_id']]
        hold=lambda *_:None
        self.assertEqual(finalize_transfers(items,hold),items)
        for item in items:
            self.assertEqual(finalize_transfers([item],hold),[])
        items[1]['overlaps'].append('third')
        self.assertEqual(finalize_transfers(items,hold),[])

    def test_transfer_rejects_unreviewed_additional_boxes(self):
        data=json.loads(Path('config/extraction/genkai-105-reconciliation.json').read_bytes())
        move=data['transfers'][0]
        left,right=move['keys']
        ref=dict(slots=[dict(index_id=k) for k in (left,right)],ocr_regions=[None]*65,
                 ocr=' '*394+'シロ'+' '*90+'ヨモスガラ')
        ref['ocr_regions'][53]=[394,395,3528,477,3557,526]
        ref['ocr_regions'][54]=[395,396,3528,864,3557,916]
        ref['ocr_regions'][64]=[486,491,3390,957,3430,1074]
        before={(396,402),(486,491)}
        after={(394,395),(395,396),(396,402)}
        self.assertEqual(transferred_box(data,ref,left,{},before,after),move)
        self.assertIsNone(transferred_box(data,ref,left,{},before,after|{(491,494)}))
        ref['ocr_regions'][54][-1]+=1
        self.assertIsNone(transferred_box(data,ref,left,{},before,after))


class ImagePartitionTests(unittest.TestCase):
    def setUp(self):
        # Two adjacent
        # columns in NDL 992954/102 (left leaf, 0065a).
        section=json.loads(Path('config/extraction/genkai-102-section.json').read_bytes())
        rows=[r for g in section['groups'] for r in g if r['index_id'] in ('GENKAI:002374','GENKAI:002375')]
        text=''.join(r['quote'] for r in rows)
        self.page=dict(id='test',page=102,raw_text=text,lineage=dict(ocr=text,slots=[],image_sha256='test',excluded=[]))
        self.old=dict(id='123',publication_status='provisional',senses=[dict(review_status='provisional',
            ocr_status='uncorrected',modernization_status='not_created',definition_modern='',citations=[])])
        self.group=dict(note='名詞と副詞',parts=[])
        self.records=[]
        a=0
        for r in rows:
            b=a+len(r['quote'])
            field=r['fields']['headword'][0]
            self.group['parts'].append(dict(index_id=r['index_id'],headword=field,quote_sha256=digest(r['quote'].encode())))
            self.old['senses'][0]['citations'].append(dict(span_start=a,span_end=b,quote=text[a:b],page=102,source_id='992954'))
            ranges=[dict(char_start=a,char_end=b)]
            self.page['lineage']['slots'].append(dict(index_id=r['index_id'],headword=field,start=a,end=b,hold='',ocr_ranges=ranges))
            self.records.append(dict(source_entry_key=r['index_id'],raw_text=text[a:b],
                fields=dict(headword=[dict(text=field)]),source_segments=[dict(source_id='992954',page=102,
                char_start=a,char_end=b,evidence_kind='image_transcription_unreviewed',ocr_ranges=ranges)]))
            a=b

    def member(self,record):
        self.group['previous_sha256']=digest(canonical(self.old))
        spec=dict(image_sha256='test',page=102,source_id='992954',status='ai_unreviewed',groups={'123':self.group})
        with patch('pathlib.Path.is_file',return_value=True),patch('pathlib.Path.read_bytes',return_value=canonical(spec)):
            return partition_member(self.old,record,dict(key=record['source_entry_key']),self.page)

    def test_whole_partition_or_hold_both(self):
        items=[]
        for i,record in enumerate(self.records):
            member=self.member(record)
            self.assertIsNotNone(member)
            items.append(dict(record=record,partition=member,detail=dict(id=str(i+1),headword='一同',reading='いちどう',
                part_of_speech=['名','副'][i],headword_index=dict(entry_id=record['source_entry_key']),machine_extraction={})))
        reasons=[]
        hold=lambda r,reason,ids:reasons.append(reason)
        self.assertEqual(finalize_partitions(items[1:],hold),[])
        self.assertEqual(reasons,['incomplete_ocr_partition'])
        final=finalize_partitions(items[::-1],hold)
        self.assertNotIn('redirect',final[0])
        self.assertEqual([t['id'] for t in final[1]['redirect']['targets']],['1','2'])
        self.assertEqual(final[0]['detail']['machine_extraction']['image_correction'],final[1]['redirect'])

    def test_no_partial_or_edited_legacy_entry(self):
        row=self.records[0]
        self.page['lineage']['slots'][1]['hold']='uncertain'
        self.assertIsNone(self.member(row))
        self.page['lineage']['slots'][1]['hold']=''
        self.old['senses'][0]['definition_modern']='protected'
        self.assertIsNone(self.member(row))
        self.old['senses'][0]['definition_modern']=''
        self.old['senses'][0]['citations'].pop()
        self.assertIsNone(self.member(row))

    def test_slot_retry_is_verbatim_and_cannot_include_held_slots(self):
        slot=self.page['lineage']['slots'][0]
        interval=[slot['start'],slot['end']]
        w,=slot_windows(self.page,[interval])
        self.assertEqual(w['text'],self.records[0]['raw_text'])
        self.assertNotIn('fields',w)
        framed,=slot_windows(self.page,[interval],framed=True)
        self.assertNotEqual(framed['id'],w['id'])
        self.assertEqual(framed['text'],w['text'])
        notes,=slot_windows(self.page,[interval],framed=True,notes=True)
        self.assertEqual(len({w['id'],framed['id'],notes['id']}),3)
        self.assertEqual(notes['text'],framed['text'])
        unframed=dict(self.page,raw_text=self.page['raw_text'].replace('【',' '))
        with self.assertRaises(ValueError):slot_windows(unframed,[interval],framed=True)
        for invalid in [[],[interval,interval],[[1,interval[1]]]]:
            with self.assertRaises(ValueError):slot_windows(self.page,invalid)
        slot['hold']='unclear'
        with self.assertRaises(ValueError):slot_windows(self.page,[interval])

    def test_replay_requires_same_prior_conflict_and_current_evidence(self):
        previous=dict(entry_ids=[],errors=[dict(source_entry_key='lx:k',reason='existing_publication_conflict')])
        record=dict(source_entry_key='lx:k',record_sha256='same')
        detail=dict(id='2',machine_extraction=dict(**record,index_binding=dict(entry_id='GENKAI:002374')))
        items=[dict(record=record,detail=detail)]
        current={'2':copy.deepcopy(detail)}
        check_replay(previous,items,current)
        current['2']['machine_extraction']['record_sha256']='different'
        with self.assertRaises(ValueError):check_replay(previous,items,current)

    def test_replay_retains_homonym_blocked_by_its_own_redirect(self):
        from kokusho_etl.langextract.publication import retain_redirect_holds
        error = dict(source_entry_key='いまき', reason='existing_publication_conflict', existing_ids=['old'])
        release = dict(entry_ids=['new'], redirects={'old':'new'}, errors=[error])
        accepted = dict(source_entry_key='今來')
        rows = [dict(source_entry_key='いまき'), accepted]
        self.assertEqual(retain_redirect_holds(release, rows), ([accepted], [error]))
        self.assertEqual(retain_redirect_holds(dict(release, redirects={}), rows), (rows, []))
