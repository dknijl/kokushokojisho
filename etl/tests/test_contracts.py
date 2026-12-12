import copy
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch
from kokusho_etl.cli import page_range
from kokusho_etl.parsers import parse_layout, extract_genkai
from kokusho_etl.providers import safe_url, check_rights, Downloader
from kokusho_etl.storage import save_immutable, digest
from kokusho_etl.validation import validate_candidate
from kokusho_etl.publishing import check_quality

# Synthetic layout: it is never shipped as a published dictionary.
XML = b'''<OCRDATASET><PAGE WIDTH="1000" HEIGHT="1000"><TEXTBLOCK>
<LINE X="800" Y="200" WIDTH="20" HEIGHT="100" STRING="HEAD"/>
<LINE X="760" Y="200" WIDTH="20" HEIGHT="100" STRING="BODY"/>
</TEXTBLOCK></PAGE></OCRDATASET>'''


def page(text1='あく(名) 説明。',text2='続き。',seq=1):
    xml = XML.replace(b'HEAD',text1.encode()).replace(b'BODY',text2.encode())
    return parse_layout(xml,f'fixture_{seq}',seq,None)


class ExtractionTests(unittest.TestCase):
    def test_wrong_real_source_page_identity_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'identity'):
            parse_layout(XML,'992954_74',74,None)

    def test_empty_numbered_sense_retains_unresolved_source(self):
        p=page('あく(名) (一)説明。(二)','あけ(名) 次。')
        candidate=extract_genkai([p])[0]
        self.assertEqual(len(candidate['senses']),1)
        self.assertEqual(candidate['senses'][0]['definition_original'],'あく(名) (一)説明。(二)')
        self.assertTrue(candidate['requires_review'])
        validate_candidate(candidate,{'fixture_1':p})

    def test_multiline_entry_and_page_continuation(self):
        p1,p2 = page(),page('続き二。','あけ(名) 別項目。',2)
        candidates = extract_genkai([p1,p2])
        self.assertEqual(len(candidates),2)
        first = candidates[0]
        self.assertEqual(first['original_text'],'あく(名) 説明。\n続き。\n続き二。')
        self.assertEqual([s['page_key'] for s in first['segments']],['fixture_1','fixture_1','fixture_2'])
        self.assertTrue(first['boundary_complete'])
        self.assertFalse(candidates[1]['boundary_complete'])
        self.assertTrue(all(c['requires_review'] for c in candidates))
        validate_candidate(first,{p['page_key']:p for p in (p1,p2)})

    def test_geometry_reorders_interleaved_tiers(self):
        xml = '''<OCRDATASET><PAGE WIDTH="1000" HEIGHT="1000">
          <LINE X="800" Y="200" WIDTH="20" HEIGHT="100" STRING="あく(名) 一段目。"/>
          <LINE X="800" Y="500" WIDTH="20" HEIGHT="100" STRING="二段目。"/>
          <LINE X="760" Y="200" WIDTH="20" HEIGHT="100" STRING="一段目の続き。"/>
          <LINE X="760" Y="500" WIDTH="20" HEIGHT="100" STRING="あけ(名) 次。"/>
        </PAGE></OCRDATASET>'''.encode()
        p = parse_layout(xml,'fixture_1',1,None)
        c = extract_genkai([p])[0]
        self.assertEqual(c['original_text'],'あく(名) 一段目。\n一段目の続き。\n二段目。')
        validate_candidate(c,{'fixture_1':p})

    def test_evidence_tampering_is_rejected(self):
        p = page(); c = extract_genkai([p])[0]
        c['senses'][0]['evidence'][0]['quote']='架空の引用'
        with self.assertRaises(ValueError):validate_candidate(c,{'fixture_1':p})

    def test_modernization_cannot_auto_approve(self):
        p = page(); c = extract_genkai([p])[0]
        c['senses'][0]['definition_modern']='試験の説明'
        with self.assertRaisesRegex(ValueError,'human verification'):validate_candidate(c,{'fixture_1':p},approved=True)

    def test_missing_page_rejected(self):
        p=page(); c=extract_genkai([p])[0]
        with self.assertRaises(ValueError):validate_candidate(c,{})

    def test_noncontiguous_pages_rejected(self):
        with self.assertRaises(ValueError):extract_genkai([page(),page(seq=3)])

    def test_xxe_rejected(self):
        xml=b'<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/passwd">]><OCRDATASET><PAGE WIDTH="1" HEIGHT="1">&x;</PAGE></OCRDATASET>'
        with self.assertRaises(Exception):parse_layout(xml,'fixture',1,None)

    def test_invalid_coordinate_rejected(self):
        with self.assertRaises(ValueError):parse_layout(XML.replace(b'X="800"',b'X="999"'),'fixture',1,None)

    def test_codepoint_spans_preserve_original(self):
        p=page('あく(名) 𠮷が髙。'); c=extract_genkai([p])[0]
        self.assertIn('𠮷が髙',c['original_text'])
        validate_candidate(c,{'fixture_1':p})


class BoundaryTests(unittest.TestCase):
    def test_404_is_not_retried(self):
        client=Downloader(interval=0)
        with patch.object(client.opener,'open',side_effect=urllib.error.HTTPError('https://lab.ndl.go.jp/',404,'missing',{},None)) as opened:
            with self.assertRaises(urllib.error.HTTPError):client.get('https://lab.ndl.go.jp/')
            self.assertEqual(opened.call_count,1)

    def test_retry_is_bounded_and_respects_retry_after(self):
        client=Downloader(interval=0)
        with patch.object(client.opener,'open',side_effect=urllib.error.HTTPError('https://lab.ndl.go.jp/',429,'busy',{'Retry-After':'2'},None)) as opened,patch('kokusho_etl.providers.time.sleep') as sleep:
            with self.assertRaises(urllib.error.HTTPError):client.get('https://lab.ndl.go.jp/')
            self.assertEqual(opened.call_count,4)
            self.assertEqual(sum(call.args==(2.0,) for call in sleep.call_args_list),3)

    def test_urls(self):
        self.assertEqual(safe_url('https://dl.ndl.go.jp/pid/992954'),'https://dl.ndl.go.jp/pid/992954')
        for url in ['http://dl.ndl.go.jp/','https://dl.ndl.go.jp.evil.test/','https://user@dl.ndl.go.jp/','file:///etc/passwd','https://127.0.0.1/','https://dl.ndl.go.jp:444/']:
            with self.subTest(url=url),self.assertRaises(ValueError):safe_url(url)

    def test_rights_fail_closed(self):
        with self.assertRaises(ValueError):check_rights({'rights_status':'approved'})

    def test_immutable_cache_replay_and_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'raw'
            save_immutable(p,b'original'); save_immutable(p,b'original')
            with self.assertRaises(ValueError):save_immutable(p,b'changed')
            self.assertEqual(p.read_bytes(),b'original')
            self.assertEqual(len(list(Path(directory).iterdir())),1)

    def test_missing_quality_blocks_publication(self):
        with tempfile.TemporaryDirectory() as directory,self.assertRaises(ValueError):
            check_quality({'provider':'ndl','external_id':'992954'},Path(directory))

    def test_page_range_bounds(self):
        self.assertEqual(page_range('71-100'),list(range(71,101)))
        for invalid in ['0','3-2','1-1002','../a','1,2']:
            with self.assertRaises(Exception):page_range(invalid)


if __name__=='__main__':unittest.main()
