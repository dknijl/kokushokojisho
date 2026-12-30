"""Build broad review sheets while the corresponding original is open."""
import json
from pathlib import Path

from PIL import Image, ImageDraw

from kokusho_etl.storage import digest


def review_window(card, size):
    x,y,w,h = card['source']['bbox']
    _,t,_,b = card['region']
    return (max(0,int(x)-575), max(0,min(t-10,int(y)-440)),
            min(size[0],int(x+w)+115), min(size[1],max(int(y+h)+330,min(b,int(y)+475))))


def review_tile(card, fragments, tile):
    x,y,_,h = card['source']['bbox']
    _,t,_,b = card['region']
    lines = []
    for f in fragments:
        left,top,_,_ = f['bbox']
        if x-460<=left<=x+80 and t-25<=top<=b and (top<=y+h+180 or top-y<410):
            lines.append(f"{f['i']}({left:.0f},{top:.0f}) {f['text']}")
    label = f"{card['slot']} {card['heading']} {card['source_id']} {card['page']} x={x:.0f}/y={y:.0f}"
    tile.thumbnail((370,420))
    return tile, label+'\n'+'\n'.join(lines)+'\n'


def write_review(work, cards, tiles):
    outputs = []

    def output(name):
        path = work / name
        outputs.append(path)
        return path

    for i in range(0,len(cards),12):
        group = tiles[i:i+12]
        sheet = Image.new('RGB',(1500,445*((len(group)+3)//4)),'white')
        draw = ImageDraw.Draw(sheet)
        for offset,(tile,_) in enumerate(group):
            y,x = divmod(offset,4)
            draw.text((x*375+5,y*445+3),str(i+offset+1),fill='black')
            sheet.paste(tile,(x*375,y*445+20))
        sheet.save(output(f'sheet-{i+1}.jpg'),quality=94)
        output(f'lines-{i+1}.txt').write_text('\n'.join(text for _,text in group))

    fields = ('slot','id','key','heading','source_id','page')
    scope = [{k:r[k] for k in fields} for r in cards]
    output('scope.json').write_text(json.dumps(scope,ensure_ascii=False,indent=2)+'\n')
    ids = ','.join(str(int(r['id'])) for r in cards)
    output('live.sql').write_text('SELECT detail FROM published.entry_details WHERE lexeme_id IN ('+
                                  ids+') ORDER BY lexeme_id;\n')
    outputs.append(work/'packet.json')
    return {path.name:digest(path.read_bytes()) for path in outputs}


def ready(work):
    """Skip only a complete sheet set backed by the same verified inputs."""
    try:
        hashes = json.loads((work/'summary.json').read_bytes()).get('review_sha256')
        if not hashes:
            return False
        raw = (work/'packet.json').read_bytes()
        if digest(raw) != hashes['packet.json']:
            return False
        cards = json.loads(raw)
        names = ['scope.json','live.sql']
        for start in range(1,len(cards)+1,12):
            names.extend([f'sheet-{start}.jpg', f'lines-{start}.txt'])
        if any(digest((work/name).read_bytes()) != hashes[name] for name in names):
            return False
        scans = {}
        for card in cards:
            path = Path(card['scan'])
            if path not in scans:
                receipt = json.loads(path.with_suffix('.iiif.json').read_bytes())
                sha = digest(path.read_bytes())
                if sha != receipt['sha256']:
                    return False
                scans[path] = sha,receipt['canvas'],receipt['ocr_sha256']
            if scans[path] != (card['original_sha256'],card['source']['canvas_id'],card['ocr_sha256']):
                return False
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False
