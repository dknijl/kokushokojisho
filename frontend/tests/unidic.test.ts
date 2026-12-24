import {existsSync, readFileSync} from "node:fs";
import {gunzipSync} from "node:zlib";
import {expect, it} from "vitest";
import {openDictionary, type Edition} from "../src/lib/unidic";
import {titles,credit,license,stem} from "../src/lib/unidicCatalog";
import {entrySchema} from "../src/lib/api";
import {readLocation,searchUrl} from "../src/lib/navigation";

const index = "unidic/index.json";
const installed:Edition[] = existsSync(index) ? JSON.parse(readFileSync(index,"utf8")) : [];

it("rejects malformed dictionary headers", () => {
  expect(() => openDictionary(new ArrayBuffer(16),"chuko")).toThrow();
});

for (const edition of installed) {
  it("reads the pinned historical dictionary and preserves graphemes: " + edition.name, () => {
    const prefix = "unidic/" + stem(edition.name);
    const notice = readFileSync(prefix + ".txt","utf8");
    expect(notice).toContain("CC BY-NC-SA 4.0");
    expect(notice).toContain("小木曽智信");
    const bytes = gunzipSync(readFileSync(prefix + "-1.gz"));
    expect(bytes.length).toBe(edition.expanded);
    expect(() => openDictionary(bytes.buffer,"different")).toThrow();
    const analyze = openDictionary(bytes.buffer,edition.name);
    const line = "いとをかしきものなり。";
    const words = analyze(line);
    expect(words.map(w=>w.surface).join("")).toBe(line);
    expect(words.some(w=>w.pos!=="未知語")).toBe(true);
    if (edition.name === "chuko") {
      expect(words[1]).toEqual({surface:"をかしき",base:"をかし",lemma:"可笑しい",
        kana:"ヲカシキ",pos:"形容詞-一般",type:"文語形容詞-シク",form:"連体形-一般"});
      expect(analyze("か\u3099　𠮷\n春").map(w=>w.surface)).toEqual(["か\u3099","𠮷","春"]);
      expect(analyze("𠮷")[0].pos).toBe("未知語");
      expect(analyze(" ")).toEqual([]);
      expect(()=>analyze("春".repeat(1025))).toThrow();
    }
  });
}

it("requires licensed edition and variant provenance for an entry without senses",()=>{
  const pins=JSON.parse(readFileSync("../data/unidic-202612.json","utf8"));
  for (const [key,title] of Object.entries(titles)) expect(pins[key].title).toEqual(title);
  expect(Object.keys(titles)).toHaveLength(Object.keys(pins).length);
  const entry={id:"1",headword:"春",reading:"ハル",part_of_speech:"名詞",forms:[],examples:[],senses:[]};
  const data={source_id:"9000000002",lemma_id:"30256",credit,version:"2026.12",changes:"検索用に抽出",
    url:"https://unidic.ninjal.ac.jp/",license:{label:"CC BY-NC-SA 4.0",url:license},
    groups:[{editions:["chuko"],variants:[["","","春","ハル","春","ハル","ハル"]]}]};
  const valid=(unidic:unknown)=>entrySchema.safeParse({...entry,unidic}).success;
  expect(valid(data)).toBe(true);
  expect(valid(undefined)).toBe(false);
  expect(valid({...data,groups:[]})).toBe(false);
  expect(valid({...data,license:{...data.license,label:"MIT"}})).toBe(false);
  expect(valid({...data,groups:[{...data.groups[0],editions:["invalid"]}]})).toBe(false);
  const url = new URL(searchUrl("春","literal",1,"unidic"),"http://localhost");
  expect(readLocation(url)).toMatchObject({q:"春",dictionary:"unidic",page:1});
});
