import type { TextMatch } from "../../../packages/dictionary-client/src/index";
import primary from "../../../data/editorial/reading-vocabulary.txt?raw";
import additional from "../../../data/editorial/reading-vocabulary-next.txt?raw";
import supplement from "../../../data/editorial/reading-vocabulary-round4.txt?raw";

export interface ReadingPart {
  start: number;
  end: number;
  text: string;
  word: boolean;
  match?: TextMatch;
}

// Only the exact API range is a dictionary hit. Local forms and grammatical
// words guide boundaries even when the response omits part of the passage.
declare const __READING_FORMS__: string;
const inflections = new Set(__READING_FORMS__.split(" "));
const grammar = `あり あら ある あれ なる なれ たり たる たれ ける けれ
  べき べく べけれ ざる ざり ざれ らる られ させ まじき まじく
  こそ なむ ばかり つつ ども より まで など まま よき よく`;
const vocabulary = new Set([primary, additional, supplement, grammar]
  .join(" ").split(/\s+/).filter(word => word.length >= 2));
// Extend a few productive historical endings for spelling variants absent
// from the printed tables. These hints cannot create a dictionary entry.
for (const word of vocabulary) {
  if (word.endsWith("なし")) {
    for (const ending of ["き", "く", "けれ"]) inflections.add(word.slice(0, -1) + ending);
  }
  if (word.endsWith("ふ")) inflections.add(word.slice(0, -1) + "ひ");
  if (word.endsWith("し") && (inflections.has(word + "き") || word.endsWith("ほし"))) {
    for (const ending of ["う", "き", "く", "けれ"]) inflections.add(word + ending);
  }
}
const maxLength = Math.max(...Array.from([...vocabulary, ...inflections], word => word.length));
const particles = /^[はがのをにへとてもぞやかばでどしなぬむず]$/;

function kana(text: string) {
  return text.normalize("NFC").replace(/[ァ-ヶ]/g, c => String.fromCharCode(c.charCodeAt(0) - 96));
}

const words = Intl.Segmenter && new Intl.Segmenter("ja", { granularity: "word" });
const graphemes = Intl.Segmenter && new Intl.Segmenter("ja", { granularity: "grapheme" });

export function segmentReading(text: string, matches: TextMatch[] = []): ReadingPart[] {
  const chars = Array.from(text);
  // Walk in code points to agree with the API, even for supplementary kanji.
  // Only grapheme boundaries can be endpoints (IVS and combining dakuten).
  const next = new Map<number, number>();
  const natural = new Map<number, number>();
  const folded: string[] = [];
  let offset = 0;
  const clusters = graphemes?.segment(text) ?? Array.from(text.matchAll(/.\p{M}*/gsu), m => ({ segment: m[0] }));
  for (const { segment } of clusters) {
    const end = offset + Array.from(segment).length;
    folded[offset] = kana(segment);
    next.set(offset, end);
    offset = end;
  }
  offset = 0;
  for (const { segment, isWordLike } of words?.segment(text) ?? []) {
    const end = offset + Array.from(segment).length;
    if (isWordLike) natural.set(offset, end);
    offset = end;
  }

  const hits = new Map<number, Map<number, TextMatch>>();
  for (const match of matches) {
    if (/[\s\p{P}]/u.test(match.surface)) continue;
    if (!hits.has(match.start)) hits.set(match.start, new Map());
    hits.get(match.start)!.set(match.end, match);
  }

  // Best path from each boundary to the end. A cost per word discourages
  // isolated kana. Prefer familiar classical forms and attested inflections
  // over accidental readings, while keeping native Japanese word boundaries
  // available for unknown words and truncated responses.
  const scores = new Float64Array(chars.length + 1);
  const ends = new Uint32Array(chars.length);
  for (let start = chars.length - 1; start >= 0; start--) {
    const first = next.get(start);
    if (!first) continue;
    const nativeEnd = natural.get(start);
    const options = hits.get(start);
    function consider(end: number, weight: number) {
      if (end !== chars.length && !next.has(end)) return;
      const score = weight + scores[end];
      if (score > scores[start] || (score === scores[start] && end > ends[start])) {
        scores[start] = score;
        ends[start] = end;
      }
    }
    consider(first, particles.test(folded[start]) ? 2 : 0);
    // Historical okurigana are often detached by modern word segmentation.
    if (/^\p{Script=Han}/u.test(chars[start]) && /^[ひふく]$/.test(folded[first])) {
      consider(next.get(first)!, 5);
    }
    if (nativeEnd) consider(nativeEnd, 3 * (nativeEnd - start) - 2);
    for (const [end, match] of options ?? []) {
      if (end === first) continue;
      const inflected = match.candidates.some(c => c.form_type === "inflected");
      const length = end - start;
      const bonus = inflected && length >= 3 ? 2 : 0;
      // A two-kana reading alone is weak evidence for breaking another word.
      if (length === 2 && /^[ぁ-ゖァ-ヶ]+$/.test(match.surface) &&
          match.candidates.every(c => c.form_type === "reading")) continue;
      consider(end, 4 * length - 5 + bonus);
    }
    let term = "";
    for (let end = start; end < chars.length && term.length < maxLength;) {
      const after = next.get(end)!;
      term += folded[end];
      if (inflections.has(term)) consider(after, 4 * (after - start));
      if (vocabulary.has(term)) consider(after, 5 * (after - start) - 3);
      end = after;
    }
  }

  const parts: ReadingPart[] = [];
  for (let start = 0; start < chars.length;) {
    const end = ends[start];
    const surface = chars.slice(start, end).join("");
    const match = hits.get(start)?.get(end);
    parts.push({ start, end, text: surface, word: !!match || /[\p{L}\p{N}]/u.test(surface), match });
    start = end;
  }
  return parts;
}

export function spacedReading(parts: ReadingPart[]) {
  return parts.map((part, index) =>
    (part.word && parts[index - 1]?.word ? " " : "") + part.text
  ).join("");
}
