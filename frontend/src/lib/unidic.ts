// Browser reader for the historical UniDic files prepared by scripts/unidic.py.
export interface Edition {
  name: string;
  title: string;
  bytes: number;
  expanded: number;
  entries: number;
}

export interface Morph {
  surface: string;
  base: string;
  lemma: string;
  kana: string;
  pos: string;
  type: string;
  form: string;
}

interface Header {
  format: number;
  name: string;
  unknown: [number, number, number][][];
  grammar: [string, string, string][];
  trie: number;
  tokens: number;
  matrix: number;
}

interface Path {
  right: number;
  cost: number;
  start: number;
  token: number;
  prev?: Path;
}

const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", {fatal:true});
const graphemes = new Intl.Segmenter("ja", {granularity:"grapheme"});

export function openDictionary(buffer: ArrayBuffer, name: string) {
  const length = new DataView(buffer).getUint32(0, true);
  const header: Header = JSON.parse(decoder.decode(new Uint8Array(buffer, 4, length)));
  if (header.format !== 1 || header.name !== name) throw Error("Unexpected dictionary");
  const categories = new Uint32Array(buffer, 4 + length, 65535);
  const trie = new Int32Array(buffer, categories.byteOffset + categories.byteLength, header.trie / 4);
  const tokens = new DataView(buffer, trie.byteOffset + header.trie, header.tokens);
  const matrix = new Int16Array(buffer, tokens.byteOffset + header.tokens, header.matrix / 2);
  const strings = new Uint8Array(buffer, matrix.byteOffset + header.matrix);

  function field(address: number) {
    const offset = tokens.getUint32(address, true);
    const value = decoder.decode(strings.subarray(offset, strings.indexOf(0, offset)));
    return value === "*" ? "" : value;
  }

  function describe(surface: string, token: number): Morph {
    if (token < 0) return {surface, pos:"未知語", base:"", lemma:"", kana:"", type:"", form:""};
    const [pos, type, form] = header.grammar[tokens.getUint16(token + 6, true)];
    return {surface, pos, type:type === "*" ? "" : type, form:form === "*" ? "" : form,
      base:field(token+8), lemma:field(token+12), kana:field(token+16)};
  }

  function sentence(text: string) {
    const units = Array.from(graphemes.segment(text), s => s.segment);
    const bytes = units.map(s => encoder.encode(s.normalize("NFC")));
    const classes = units.map(s => categories[s.codePointAt(0)!] ?? categories[0]);
    const ends = Array.from({length:units.length+1}, () => new Map<number,Path>());
    ends[0].set(0, {right:0, cost:0, token:-1, start:0});

    // Viterbi: two paths ending at the same boundary with the same right
    // context have identical future costs. Only retain the cheaper one.
    function connect(start:number, end:number, token:number, left:number, right:number, cost:number) {
      const row = 2 + left * matrix[0];
      let best = ends[end].get(right)?.cost ?? Infinity;
      let prev: Path | undefined;
      for (const path of ends[start].values()) {
        const total = path.cost + matrix[row + path.right] + cost;
        if (total < best) {
          best = total;
          prev = path;
        }
      }
      if (prev) ends[end].set(right, {start, right, token, cost:best, prev});
    }

    for (let start=0; start<units.length; start++) {
      if (!ends[start].size) continue;
      let found = false;
      let base = trie[0];
      // The MeCab double-array terminal encodes the first token and count.
      search: for (let i=start; i<units.length; i++) {
        for (const byte of bytes[i]) {
          const slot = (base + byte + 1) * 2;
          if (trie[slot+1] !== base) break search;
          base = trie[slot];
        }
        if (trie[base*2+1] !== base || trie[base*2] >= 0) continue;
        const value = -trie[base*2]-1;
        found = true;
        for (let j=0; j<(value & 255); j++) {
          const token = ((value >>> 8) + j)*20;
          connect(start, i+1, token, tokens.getUint16(token,true),
            tokens.getUint16(token+2,true), tokens.getInt16(token+4,true));
        }
      }
      const info = classes[start];
      if (found && !(info >>> 31)) continue;
      const category = (info >>> 18) & 255;
      const limit = (info >>> 26) & 15;
      let end = start+1;
      while (end < units.length && (classes[end] & classes[end-1] & 0x3ffff)) end++;
      const lengths = new Set<number>();
      if ((info >>> 30) & 1 && end-start <= 24) lengths.add(end);
      for (let j=start+1; j<=Math.min(start+limit,end); j++) lengths.add(j);
      if (!lengths.size) lengths.add(start+1);
      for (const stop of lengths) {
        for (const [left,right,cost] of header.unknown[category]) connect(start,stop,-1,left,right,cost);
      }
    }
    let best = Infinity;
    let node: Path | undefined;
    for (const path of ends[units.length].values()) {
      const total = path.cost + matrix[2+path.right];
      if (total < best) {
        best = total;
        node = path;
      }
    }
    if (!node) throw Error("Incomplete analysis");
    const result: Morph[] = [];
    let end = units.length;
    while (node?.prev) {
      result.push(describe(units.slice(node.start,end).join(""), node.token));
      end = node.start;
      node = node.prev;
    }
    return result.reverse();
  }

  return (text: string) => {
    if (Array.from(text).length > 1024) throw Error("Text exceeds 1024 characters");
    return Array.from(text.matchAll(/\S+/gu), match => sentence(match[0])).flat();
  };
}
