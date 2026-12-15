"""Printed numbering in 言海, including 打 (123) and 取 (443–444)."""
SENSE_NUMBERS = (*'一二三四五六七八九十', *('十'+n for n in '一二三四五六七八九'),
                 '二十', *('廿'+n for n in '一二三四五六'))
