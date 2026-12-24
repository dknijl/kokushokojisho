import csv
import io
import json
import unittest

from scripts.unidic_search import grouped, projected, public_row


class UniDicSearchTest(unittest.TestCase):
    def test_csv_columns(self):
        fields = ["*"] * 29
        fields[:11] = ["形容詞", "一般", "*", "*", "文語形容詞-シク", "連体形-一般", "オカシイ",
                       "可笑しい", "をかしき", "オカシキ", "をかし"]
        fields[20:22] = ["ヲカシキ", "ヲカシ"]
        fields[24], fields[28] = "1,0", "4732"
        for lemma in ["可笑しい", "a,b"]:
            fields[7] = lemma
            buf = io.StringIO()
            csv.writer(buf).writerow(fields)
            result = [x.decode() for x in projected(buf.getvalue().strip().encode())]
            self.assertEqual(result, ["4732", lemma, "オカシイ", "形容詞-一般", "文語形容詞-シク",
                                      "連体形-一般", "をかし", "ヲカシ", "をかしき", "ヲカシキ", "オカシキ"])

    def test_variant_membership_and_search_fields(self):
        data = "4732\t可笑しい\tオカシイ\t形容詞-一般\t文語形容詞-シク\t連体形-一般\tをかし\tヲカシ\tをかしき\tヲカシキ\tオカシキ\t"
        lines = [data+"0", data+"1", data+"0", data.replace("をかしき", "可笑しき")+"1",
                 data.replace("4732", "4733")+"1"]
        bucket = [(line+"\n").encode() for line in lines]
        a, b = grouped(bucket, ["chuko", "waka"])
        uid, raw, forms, _, search = public_row(*a, "test")
        self.assertNotEqual(uid, public_row(*b, "test")[0])
        self.assertEqual(uid, public_row(*a, "test")[0])
        detail = json.loads(raw)
        self.assertEqual(detail["senses"], [])
        self.assertEqual(detail["unidic"]["license"]["label"], "CC BY-NC-SA 4.0")
        self.assertEqual({v[4]:g["editions"] for g in detail["unidic"]["groups"] for v in g["variants"]},
                         {"をかしき":["chuko", "waka"], "可笑しき":["waka"]})
        self.assertIn("ヲカシキ", forms)
        for term in ("可笑しい", "をかし", "ヲカシキ", "オカシキ", "形容詞-一般", "文語形容詞-シク", "連体形-一般"):
            self.assertIn(term, search.splitlines())
