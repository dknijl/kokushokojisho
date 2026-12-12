"""Printed sense numbers, including the switch to 廿一 in 992954/123 打."""
SENSE_NUMBERS = (*'一二三四五六七八九十', *('十'+n for n in '一二三四五六七八九'),
                 '二十', '廿一', '廿二')
