# NDL 992954 scans 353 and 354 both show printed pages 558–559.
# The pinned index uses scan 354. Raw OCR retains both physical scans.
def previous_spread(page):
    return 352 if page == 354 else page - 1


def next_spread(page):
    return 354 if page == 352 else page + 1
