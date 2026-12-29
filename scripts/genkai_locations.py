"""Map the pinned index to likely NDL line starts for image inspection only.

No definition, reading or dictionary record is generated. An anchor must have
textual evidence and preserve order. Ambiguous assignments may be left blank.
"""
import json
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from kokusho_etl.langextract.corpus import load_profile, source_pages
from kokusho_etl.langextract.genkai_binding import load_catalog
from kokusho_etl.langextract.printed_layout import CONFIG, ordered_boxes, reviewed_boxes
from kokusho_etl.storage import digest, canonical


def tier(entry):
    locator=entry.get('printed_location',entry['row']['底本所在'])
    return int(locator[:-1])%2*3+'abc'.index(locator[-1])


def first_tier(leaves, order):
    """A volume opening may have only the odd-numbered (left) page."""
    if (order or {}).get('single_leaf') == 'left':
        if len(leaves) != 1:
            raise ValueError('Left-only layout requires one printed leaf')
        return 3
    return 0


def outer_column(regions, starts, edge, direction):
    """Recover one short column when it recurs in all three tiers."""
    # Scan 135 ends with えばり, the end of 海老色 and えびすね. No
    # individual line there is 300 pixels tall. A running head lies
    # farther out, so require the normal pitch and a common column axis.
    rows=[((r[2]+r[4])/2,r[3],r[5]) for r in regions
          if 48 < direction*((r[2]+r[4])/2-edge) <= 85]
    for x,_,_ in rows:
        column=[(top,end) for center,top,end in rows if abs(center-x)<=16]
        if (all(any(abs(top-start)<=70 for top,_ in column) for start in starts)
                and any(end-top>=200 for top,end in column)):
            return x
    return edge


def estimate(regions):
    # Central binding and horizontal rules vary with the position of the book.
    main=[r for r in regions if 37<=r[4]-r[2]<=90 and r[5]-r[3]>=90]
    xs=sorted((r[2]+r[4])/2 for r in main)
    gaps=[(b-a,(a+b)/2) for a,b in zip(xs,xs[1:]) if 1950<=a<=2750]
    middle=max(gaps)[1] if gaps else 2450
    result=[]
    for left,right in [(middle,4700),(250,middle)]:
        leaf=[r for r in main if left<=(r[2]+r[4])/2<right]
        starts=[]
        for y in (400,1240,2090):
            tops=sorted(r[3] for r in leaf if y-135<r[3]<y+165)
            starts.append(tops[len(tops)//5]-14 if len(tops)>=5 else y)
        # Keep the page margins outside the body. The centres of body columns
        # recur across tiers; isolated running heads need not define a column.
        body=sorted((r[2]+r[4])/2 for r in leaf if r[5]-r[3]>=300)
        if len(body)>30 and body[-2]-body[1]>1450:
            left=max(left,outer_column(leaf,starts,body[1],-1)-48)
            right=min(right,outer_column(leaf,starts,body[-2],1)+48)
        result.append([left,right,*starts,starts[-1]+starts[2]-starts[1],0,0])
    return result


def edit_row(kana, seen):
    """Levenshtein distances to every prefix of the observed text."""
    prev=list(range(len(seen)+1))
    for i,a in enumerate(kana,1):
        row=[i]
        for j,b in enumerate(seen,1):
            row.append(min(row[-1]+1,prev[j]+1,prev[j-1]+(a!=b)))
        prev=row
    return prev


def similarity(kana,seen,*,whole=False):
    # Small edit distance on the search key only. Do not alter the stored OCR.
    if seen==kana or (not whole and seen.startswith(kana)):
        return 1.0
    if len(kana)<3 or not seen:
        return 0
    if not whole:
        seen=seen[:len(kana)+1]
    prev=edit_row(kana, seen)
    if whole:
        return 1-prev[-1]/max(len(kana),len(seen))
    return 1-min(prev[min(len(seen),len(kana)-1):])/len(kana)


def score(entry,candidate):
    form=entry['reading']
    # A legible (名) closes the kana heading. Comparing only its prefix
    # can assign a long corrupted heading to a shorter neighbouring noun.
    before, _, tail = candidate['text'].partition('(')
    marker, end, body = tail.partition(')')
    # The POS glyph itself may be an OCR error, e.g. (行) in 109.
    closed_noun = bool(end and len(marker)==1 and entry.get('part_of_speech')=='名'
                       and all('ぁ'<=c<='ゖ' or 'ァ'<=c<='ヶ' for c in candidate['key'])
                       and before.translate(str.maketrans('', '', '-ー·・{、'))==candidate['key'])
    kana=similarity(form,candidate['key'],whole=closed_noun)
    # 158: both dakuten dropped in ががいも. Require the repeated
    # kana, the entire suffix, and a closed heading before scoring it
    # above a shorter prefix such as かかい.
    key=candidate['key']
    # 164: かさ(名)風一風ノ轉 is かざ, following six nouns read かさ.
    # Require the framed spelling and the repeated etymon before allowing
    # a missing final dakuten in a short noun. Keep the OCR quote intact.
    if (closed_noun and marker=='名' and len(key)==len(form)==2
            and unicodedata.normalize('NFC',key+'\u3099')==form
            and any(len(h)==1 and '一'<=h<='鿿' and body.startswith(h+'一'+h+'ノ轉')
                    for h in entry['headwords'])):
        kana=max(kana,0.9)
    if (closed_noun and len(form)>=4 and len(key)==len(form) and form[0]==form[1]
            and key[0]==key[1] and key[2:]==form[2:]
            and unicodedata.normalize('NFC',key[0]+'\u3099')==form[0]):
        kana=max(kana,0.9)
    # In 123 an OCR divider appears as 」 inside the kana of 内藏寮.
    # Require the entire heading up to 名 to agree, and never join a quote.
    if entry.get('part_of_speech')=='名' and candidate['key'] and '」' in candidate['text']:
        heading, noun, _ = candidate['text'].partition('名')
        prefix, divider, suffix = heading.partition('」')
        if (noun and divider and suffix and all('ぁ'<=c<='ゖ' for c in suffix)
                and prefix.lstrip('{').replace('-','')==candidate['key']
                and candidate['key']+suffix==form):
            kana=max(kana,0.9)
    # In Genkai 111 the provider reads the two printed kana of 家 as いヘ.
    # Require the complete noun heading and keep it below an exact match.
    if (marker=='名' and end and entry.get('part_of_speech')=='名'
            and 'ヘ' in candidate['key'] and candidate['key'].replace('ヘ','へ')==form
            and before.translate(str.maketrans('','','-ー·・{、'))==candidate['key']):
        kana=max(kana,0.9)
    after=candidate['text'][max(1,len(form)-1):len(form)+11]
    # In 133 the kana-only うろこ has 名〔鱗ノ義…〕. The etymology
    # mentions the preceding homonym, not a framed spelling of this entry.
    after=after.partition('〔')[0]
    # A cross-reference is not a printed spelling of the candidate.
    heads=[h for h in entry['headwords'] if h!=form and h in after
           and not (closed_noun and body.startswith((h+'ニ同ジ',h+'ノ條ヲ見ヨ')))]
    written=max(map(len,heads),default=0)
    # On 471, the noun のき appears as のさ, while the next column
    # starts with のきを. Both ends of the four-character heading survive.
    # Require their printed order, the complete frame width, and the
    # opening annotation. This only scores a location, never a new reading.
    variants = entry['headwords']
    if (closed_noun and marker == '名' and len(form) == len(key) == 2
            and form[0] == key[0] and len(variants) >= 3
            and all(len(h) == 1 and '一' <= h <= '鿿' for h in variants)
            and body.startswith(variants[0]) and body[len(variants)-1:].startswith(variants[-1]+'〔')):
        kana = max(kana, 0.7)
        written = max(written, 2)
    # 156: あつらく(名)香具. A clear compound after the printed noun
    # marker is stronger than a short, partial kana match one column away.
    # Keep this below an exact kana match and exclude cross-references.
    if (closed_noun and marker=='名' and kana<0.6 and len(candidate['key'])>=2
            and any(len(h)>=2 and body.startswith(h) and all('一'<=c<='鿿' for c in h)
                    for h in heads)):
        kana=max(kana,0.3)
    # A damaged noun marker can still be followed by the complete
    # printed compound. Compare the strong-form glyph in the key only.
    if (entry.get('part_of_speech')=='名' and end and marker.isdigit()
            and len(marker)<=2 and len(key)>=3 and before==key and kana>=0.45
            and any('強' in h and body.startswith(h.replace('強','强'))
                    and len(h)>=2 and not body[len(h):].startswith(('ニ同ジ','ノ條ヲ見ヨ'))
                    for h in entry['headwords'])):
        written=max(written,2)
    # 129: うままれら〓右馬〓. The POS and final kanji are illegible.
    # Require the two intact leading kanji immediately after the marker
    # and compare the entire kana, not the prefix shared with うまれ.
    if (not written and entry.get('part_of_speech')=='名'
            and len(key)==len(form)+1 and all('ぁ'<=c<='ゖ' for c in key)
            and candidate['text'].startswith(key+'〓')
            and any(len(h)>=3 and all('一'<=c<='鿿' for c in h)
                    and candidate['text'].startswith(key+'〓'+h[:-1]+'〓')
                    for h in entry['headwords'])):
        whole=similarity(form,key,whole=True)
        if whole>=0.6:
            kana=whole
            written=2
    if kana<0.6 and not (written>=2 or (written and kana>=0.45)):
        return 0
    # Inflection columns can start with a complete shorter homophone.
    # Use an explicit printed POS marker to distinguish the two, without
    # supplying any missing kana from the index.
    pos=(entry.get('part_of_speech') or '').partition('・')[0]
    if marker and end:
        for separator in ('.','・',',','、','·'):
            marker=marker.partition(separator)[0]
        if pos and marker in ('副','名','形','自動','他動','代','接','感') and marker!=pos:
            return 0
    # A one-kana particle often also starts a column of examples. On 470
    # the two POS marks are misread as ひ and 番, but the grammatical
    # classification directly follows the mark and optional framed head.
    if (pos == '辭' and len(form) == 1 and candidate['text'].startswith(form)
            and any(candidate['text'][2:].startswith(('' if h == form else h) + '第一類ノ天爾波')
                    for h in entry['headwords'])):
        # Outrank even an exact key with two matching kanji (17 + 6).
        return 24
    # A complete kana sequence beats a shorter prefix of the next entry.
    return round(kana*10)+min(written,2)*3+int(kana==1)*2+int(candidate['key']==form)*5


def align(entries,candidates):
    """Return pairs in every optimal monotone path. Skips are always legal."""
    n,m=len(entries),len(candidates)
    scores=[[score(e,c) for c in candidates] for e in entries]
    # A damaged POS tag can leave a compound's prefix scoring as an
    # exact match. Require both its full printed spelling and a near
    # match of the entire kana heading before excluding the shorter word.
    for i,(short,long) in enumerate(zip(entries,entries[1:])):
        prefix,word=short['reading'],long['reading']
        if len(word)<=len(prefix) or not word.startswith(prefix):
            continue
        for j,c in enumerate(candidates):
            if not scores[i][j] or not scores[i+1][j]:
                continue
            heading,_,rest=c['text'].partition('(')
            kana=heading.translate(str.maketrans('', '', '-ー·・{、'))
            marker,closed,body=rest.partition(')')
            # 193: きおりうな / そ / 鯛ニ似テ... is the fish entry,
            # not 樵. The isolated corrupt POS must not make the short
            # prefix win over a complete, separately boxed compound.
            if (short.get('part_of_speech')==long.get('part_of_speech')=='名'
                    and len(prefix)>=3 and len(word)>=len(prefix)+2
                    and long['headwords']==[word] and prefix not in short['headwords']
                    and len(c['key'])==len(word)+1 and c.get('heading_box')==c['key'][:-1]
                    and c['key'][0]==word[0] and not c['key'].startswith(prefix)
                    and c['key'][len(prefix)]==word[len(prefix)]
                    and similarity(word,c['heading_box'],whole=True)>=0.6):
                scores[i][j]=0
                continue
            # 150: および·おし(イ〓及腰. The OCR lost the closing
            # bracket as well as the POS. Require the full compound
            # spelling immediately after the damaged marker.
            if not closed and len(rest)>2 and 'ァ'<=rest[0]<='ヶ' and rest[1]=='〓':
                body=rest[2:]
                closed=True
            # In 121 the provider prints {うすべ-とり〓 for うすべどり.
            # The explicit divider, loss of a single dakuten immediately
            # after it, and the end of the kana distinguish it from うすべ.
            suffix = c['key'][len(prefix):]
            # 157: {かうべ-なめぐらす-うた(45. The first divider
            # follows the shorter head, but the OCR also captured the
            # remainder of a longer reading and a damaged POS marker.
            if (not closed and rest[:2].isascii() and rest[:2].isdigit()
                    and len(suffix)>=4 and heading.lstrip('{').startswith(prefix+'-')
                    and kana==c['key'] and len(kana)==len(word)
                    and sum(a!=b for a,b in zip(kana,word))==1):
                scores[i][j]=0
                continue
            if (suffix and len(c['key'])==len(word)
                    and heading.lstrip('{').startswith(prefix+'-'+suffix+'〓')
                    and unicodedata.normalize('NFC', suffix[0]+'\u3099')+suffix[1:]==word[len(prefix):]):
                scores[i][j]=0
                continue
            # A damaged POS can itself be kana. In 120 the OCR gives
            # うしろあし(イン)後從. The exact full kana preceding the
            # parentheses outweigh a prefix and one shared kanji.
            if (closed and 1 <= len(marker) <= 3 and kana == word
                    and c['key'] == kana+marker
                    and all('ァ' <= char <= 'ヶ' for char in marker)):
                scores[i][j]=0
                continue
            if (closed and len(kana)==len(word) and kana.startswith(prefix)
                    and sum(a!=b for a,b in zip(kana,word))<=1
                    and any(len(h)>=2 and h!=word and body.startswith(h)
                            and not body.startswith((h+'ニ同ジ',h+'ノ條ヲ見ヨ'))
                            for h in long['headwords'])):
                # Exclude all adjacent homonyms of the prefix. Otherwise
                # another および can still claim the same compound.
                k=i
                while k>=0 and entries[k]['reading']==prefix:
                    scores[k][j]=0
                    k-=1
    def matrix(rows):
        dp=[[0]*(m+1)]
        for row in rows:
            prev=dp[-1]
            curr=[0]
            for j,s in enumerate(row):
                curr.append(max(curr[-1],prev[j+1],prev[j]+s))
            dp.append(curr)
        return dp
    before=matrix(scores)
    after=matrix([row[::-1] for row in scores[::-1]])
    total=before[n][m]
    for i,row in enumerate(scores):
        options=[j for j,s in enumerate(row) if s and before[i][j]+s+after[n-i-1][m-j-1]==total]
        if not options:
            yield None,'missing'
        elif len(options)>1 or any(before[i][j]+after[n-i-1][m-j]==total for j in range(m+1)):
            yield None,'ambiguous'
        else:
            j=options[0]
            yield candidates[j],('literal' if candidates[j]['key'].startswith(entries[i]['reading']) else 'approximate')


def locate(page,entries,leaves,order=None):
    regions=page['line_regions']
    text=page['raw_text']
    bands,_=reviewed_boxes(page,leaves,order)
    offset=first_tier(leaves,order)
    if len(leaves)==1 and any(tier(e)//3 != offset//3 for e in entries):
        raise ValueError('Index references a different printed leaf')
    for band,boxes in enumerate(bands):
        base=leaves[band//3][2+band%3]
        group=[e for e in entries if tier(e)==band+offset]
        seen=set()
        candidates=[]
        for i,k in enumerate(boxes):
            a,b,x,y,r,bottom=regions[k]
            if y>base+104 or r-x<32 or (text[a:b],x,y,r,bottom) in seen:
                continue
            seen.add((text[a:b],x,y,r,bottom))
            # Stop before the neighbouring column. Its headword is never
            # evidence for this candidate even if the current line is short.
            parts=[]
            for z in boxes[i:i+6]:
                s,t,l,top,right,_=regions[z]
                # Short ruby to the right of the heading can interrupt
                # the column before its POS (e.g. ゴ and コ in 158).
                if (parts and right-l<32 and l>=r-12 and l<=r+12
                        and top>=y and t-s==1 and 'ァ'<=text[s:t]<='ヶ'):
                    continue
                if abs((l+right)-(x+r))>58 or top<y-10:
                    break
                parts.append(text[s:t])
            sample=''.join(parts)[:32]
            key=''
            for char in sample:
                if 'ぁ'<=char<='ゖ' or 'ァ'<=char<='ヶ' or char in 'ゝゞ':
                    key+=char
                elif char not in '-ー·・{(、':
                    break
            if key or any(pos in sample[:10] for pos in ('名','形','動','副','代')):
                candidate=dict(box=k,start=a,end=b,xyxy=[x,y,r,bottom],key=key,text=sample)
                if (len(parts)>=3 and len(parts[1])==1 and 'ぁ'<=parts[1]<='ゖ'
                        and '一'<=parts[2][0]<='鿿' and key==parts[0]+parts[1]):
                    candidate['heading_box']=parts[0]
                candidates.append(candidate)
        for entry,(c,status) in zip(group,align(group,candidates),strict=True):
            result=dict(index_id=entry['key'],tier=band,status=status)
            if 'index_page' in entry:
                result['index_page']=entry['index_page']
            if c:
                result.update({k:c[k] for k in ('box','start','end','xyxy')})
                result['quote']=text[c['start']:c['end']]
            yield result


def measure(rows,regions):
    counts=Counter()
    for row in rows:
        counts['references']+=1
        if 'box' not in row:
            continue
        counts['located']+=1
        # Compare the original provider box against the reviewed OCR interval,
        # not the rectangle enclosing several text columns.
        if row['box'] in regions[row['index_id']]:
            counts['inside_reference']+=1
        else:
            counts['wrong_item']+=1
    return dict(counts)


def build():
    from kokusho_etl.langextract.image_page import prepare_section
    profile=load_profile('genkai')
    catalog=load_catalog(profile)
    groups=defaultdict(list)
    for e in catalog['entries']:
        groups[e['page']].append(e)
    root=Path('data/processed/genkai-index')
    root.mkdir(exist_ok=True,parents=True)
    layout=json.loads(CONFIG.read_bytes())['992954']
    inspected=layout['spreads']
    totals=Counter()
    samples={}
    dest=root/'locations.jsonl'
    with dest.with_suffix('.tmp').open('wb') as out:
        for p in source_pages(profile,sorted(groups)):
            n=p['page']
            checked=str(n) in inspected
            leaves=inspected[str(n)] if checked else estimate(p['line_regions'])
            rows=list(locate(p,groups[n],leaves,layout.get('box_order',{}).get(str(n))))
            assert [r['index_id'] for r in rows]==[e['key'] for e in groups[n]]
            totals.update(r['status'] for r in rows)
            out.write(canonical(dict(page=n,url=p['source_url'],ocr_sha256=p['input_sha256'],
                geometry='inspected' if checked else 'estimated',leaves=leaves,rows=rows))+b'\n')
            if checked and Path('config/extraction/transcriptions',f'992954-{n}.txt').is_file():
                _,(review,)=prepare_section(profile,[p])
                boxes={s['index_id']:s['ocr_boxes'] for s in review['lineage']['slots']}
                samples[n]=dict(inspected=measure(rows,boxes),
                    estimated=measure(locate(p,groups[n],estimate(p['line_regions'])),boxes))
    assert sum(totals.values())==len(catalog['entries'])
    dest.with_suffix('.tmp').replace(dest)
    result=dict(index_sha256=catalog['sha256'],spreads=len(groups),entries=sum(totals.values()),
        counts=dict(totals),file=str(dest),sha256=digest(dest.read_bytes()),development_samples=samples,
        model_called=False,published=0,purpose='OCR location suggestions only, not extracted entries or verified boundaries')
    Path('docs/evidence/genkai-locations.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    build()
