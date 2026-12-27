import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  entrySchema,
  getEntry,
  searchEntries,
  sourceUrl,
  machineExtractionSchema,
  indexBindingSchema,
} from "../src/lib/api";
import { senseExcerpt, highlightParts as renderExcerpt } from "../src/lib/highlight";
import { readLocation, searchUrl } from "../src/lib/navigation";
import { createDictionaryClient } from "../../packages/dictionary-client/src/index";

afterEach(() => vi.unstubAllGlobals());
describe('grounded extraction contract',()=>{
 it('requires two distinct image positions and the corresponding Genkai index ID',()=>{
  const first={index_id:'GENKAI:002833',boxes:[235,236,237],quote_sha256:'a'.repeat(64)};
  const second={index_id:'GENKAI:002834',boxes:[238,239,240],quote_sha256:'b'.repeat(64)};
  const pair={entry_id:first.index_id,version:'202510',tsv_sha256:'c'.repeat(64),
    policy:'same_tier_image_order_pair_v1',page:108,matched_headword:'いぬる',
    matched_reading:'いぬる',matched_part_of_speech:'動',
    ordered_pair:{note:'左頁上段',parts:[first,second]}};
  expect(indexBindingSchema.safeParse(pair).success).toBe(true);
  expect(indexBindingSchema.safeParse({...pair,entry_id:second.index_id}).success).toBe(true);
  expect(indexBindingSchema.safeParse({...pair,entry_id:'GENKAI:002835'}).success).toBe(false);
  expect(indexBindingSchema.safeParse({...pair,ordered_pair:undefined}).success).toBe(false);
  expect(indexBindingSchema.safeParse({...pair,ordered_pair:{note:'左頁上段',
    parts:[first,{...second,boxes:[237,238]}]}}).success).toBe(false);
 });
 it('requires explicit missing-definition status and exact cited fields',()=>{
  const cite={id:'1',source_id:'863016',title:'辞林',edition_label:'1907',page:50,quote:'いでゆ',span_start:0,span_end:3,
   source_url:'https://dl.ndl.go.jp/pid/863016/1/50',canvas_id:'https://dl.ndl.go.jp/api/iiif/863016/canvas/50',rights:{label:'PDM',url:'https://creativecommons.org/publicdomain/mark/1.0/'}};
  const extraction={source_entry_key:'lx:test',record_sha256:'a',run_id:'b',import_id:'c',engine:'LangExtract',engine_version:'1.7.2',provider:'fixture',model:'fixture',model_versions:[],prompt_version:'test',
   review_status:'provisional',definition_status:'not_extracted',raw_text:'いでゆ',citations:[cite],fields:[{name:'reading',values:[{text:'いでゆ',citations:[cite]}]}]};
  const entry={id:'1',headword:'溫泉',reading:'いでゆ',part_of_speech:'名',forms:[],senses:[],examples:[],machine_extraction:extraction};
  expect(entrySchema.safeParse(entry).success).toBe(true);
  expect(entrySchema.safeParse({...entry,machine_extraction:{...extraction,definition_status:'extracted'}}).success).toBe(false);
  expect(machineExtractionSchema.safeParse({...extraction,fields:[{name:'reading',values:[{text:'いでゆ',citations:[]}]}]}).success).toBe(false);
 });
 it('preserves the original page and image bounds of an annotation on the following page',()=>{
  const cite={id:'1',source_id:'3439535',title:'節用集',edition_label:'1937',page:71,quote:'五音',
   source_url:'https://dl.ndl.go.jp/pid/3439535/1/71',canvas_id:'https://dl.ndl.go.jp/api/iiif/3439535/canvas/71',
   rights:{label:'PDM',url:'https://creativecommons.org/publicdomain/mark/1.0/'}};
  const note={...cite,id:'2',page:72,quote:'宮土',bbox:[3925,506,150,177],
   source_url:'https://dl.ndl.go.jp/pid/3439535/1/72',canvas_id:'https://dl.ndl.go.jp/api/iiif/3439535/canvas/72'};
  const parsed=machineExtractionSchema.parse({source_entry_key:'test',record_sha256:'a',run_id:'b',import_id:'c',
   engine:'NDL-coordinate',engine_version:'1',provider:'fixture',model:'fixture',model_versions:[],prompt_version:'test',
   review_status:'provisional',definition_status:'not_extracted',raw_text:'五音',citations:[cite,note],
   fields:[{name:'annotations',values:[{text:'宮土',citations:[note]}]}]});
  expect(parsed.citations[0]).toMatchObject({page:71});
  expect(parsed.citations[0].bbox).toBeUndefined();
  expect(parsed.fields[0].values[0].citations[0]).toMatchObject({page:72,bbox:[3925,506,150,177]});
 });
});
describe("public search contract", () => {
  it.each([0, 1, 2])("resolves a Genkai reference only with one match (%i)", async (count) => {
    const key = "GENKAI:001687";
    const row = { id: "667681531275774356", headword: "仰", reading: "あをむく",
      part_of_speech: "自動・規・一", summary: "上ヘ向ク。", source_count: 1, exact_rank: 1, score: 0 };
    const matches = [row, { ...row, id: "150833670363788153", part_of_speech: "他動・規・二" }].slice(0, count);
    const fetcher = vi.fn()
      .mockResolvedValueOnce(Response.json(matches))
      .mockResolvedValueOnce(Response.json(null));
    vi.stubGlobal("fetch", fetcher);

    await expect(getEntry(key)).resolves.toBeNull();
    const [endpoint, options] = fetcher.mock.calls[0];
    expect(endpoint).toBe("/api/rpc/search_entries");
    expect(JSON.parse(options.body)).toMatchObject({ q: key, query_mode: "literal", source_ids: ["992954"] });
    expect(fetcher).toHaveBeenCalledTimes(count === 1 ? 2 : 1);
    if (count === 1) {
      const [detailEndpoint, detailOptions] = fetcher.mock.calls[1];
      expect(detailEndpoint).toBe("/api/rpc/get_entry");
      expect(JSON.parse(detailOptions.body).entry_id).toBe(row.id);
    }
  });

  it("preserves an optional NDL page in the app and public client", async () => {
    const url = "https://dl.ndl.go.jp/pid/2586891/1/6";
    const row = {
      id: "726613374725259298", headword: "人", reading: null, part_of_speech: null,
      summary: "KRM", source_count: 1, exact_rank: 1, score: 0,
    };
    const rows = [{ ...row, ndl_page_url: url }, { ...row, ndl_page_url: null }, row];
    vi.stubGlobal("fetch", async () => Response.json(rows));
    const client = createDictionaryClient({ baseUrl: "https://example.org/api/v1" });
    for (const result of [(await searchEntries("人", "literal", 0)).rows, await client.searchEntries("人")]) {
      expect(result.map(hit => hit.ndl_page_url)).toEqual([url, null, undefined]);
    }
  });
  it.each([0, 50, 51, 100, 101])(
    "handles %i API rows without exposing the sentinel",
    async (count) => {
      const rows = Array.from({ length: count }, (_, i) => ({
        id: String(9007199254740993n + BigInt(i)),
        headword: "試験",
        reading: null,
        part_of_speech: null,
        summary: "fixture only",
        source_count: 1,
        exact_rank: 0,
        score: 0,
      }));
      const fetcher = vi
        .fn()
        .mockResolvedValue(new Response(JSON.stringify(rows)));
      vi.stubGlobal("fetch", fetcher);
      const result = await searchEntries("A OR B", "literal", 0);
      expect(result.rows).toHaveLength(Math.min(count, 50));
      expect(result.hasMore).toBe(count > 50);
      expect(JSON.parse(fetcher.mock.calls[0][1].body).query_mode).toBe(
        "literal",
      );
      if (count) expect(result.rows[0].id).toBe("9007199254740993");
    },
  );
  it("rejects numeric identifiers instead of losing precision", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify([{ id: 1 }]))),
    );
    await expect(searchEntries("A", "query", 0)).rejects.toMatchObject({
      kind: "contract",
    });
  });
  it.each([
    [429, "", "busy"],
    [500, "57014", "timeout"],
    [400, "22023", "query"],
    [500, "XX000", "server"],
  ])("classifies HTTP %i / %s", async (status, code, kind) => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response(JSON.stringify({ code }), { status: Number(status) }),
        ),
    );
    await expect(searchEntries("A", "query", 0)).rejects.toMatchObject({
      kind,
    });
  });
  it("preserves network failure as an error rather than an empty result", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    await expect(searchEntries("A", "literal", 0)).rejects.toBeInstanceOf(
      ApiError,
    );
  });
  it("rejects unsafe source URLs", () => {
    expect(sourceUrl("https://dl.ndl.go.jp/pid/992954/74")).toBe(true);
    for (const url of [
      "javascript:alert(1)",
      "https://evil.test/",
      "https://dl.ndl.go.jp.evil.test/",
      "https://user@dl.ndl.go.jp/",
    ])
      expect(sourceUrl(url)).toBe(false);
  });
  it("does not render an unsupported sense without citations", () => {
    expect(
      entrySchema.safeParse({
        id: "1",
        headword: "x",
        reading: null,
        part_of_speech: null,
        forms: [],
        senses: [{ citations: [] }],
        examples: [],
      }).success,
    ).toBe(false);
  });
  it("round trips literal search text and bounds pagination", () => {
    const url = new URL(
      searchUrl("あはれ & A", "query", 2),
      "https://example.test",
    );
    expect(readLocation(url)).toMatchObject({
      q: "あはれ & A",
      mode: "query",
      page: 2,
    });
    expect(
      readLocation(new URL("https://example.test/search?page=-1")).page,
    ).toBe(0);
    expect(
      readLocation(new URL("https://example.test/search?page=101")).page,
    ).toBe(0);
  });
});

it('allows empty senses only for a cited and explicitly unlinked headword index',()=>{
 const base={id:'1',headword:'哀',reading:'あはれ',part_of_speech:'名',forms:[],senses:[],examples:[]};
 expect(entrySchema.safeParse(base).success).toBe(false);
 const license={label:'CC BY 4.0',url:'https://creativecommons.org/licenses/by/4.0/'};
 const index={entry_id:'GENKAI:000868',version:'202510',url:'https://www2.ninjal.ac.jp/textdb_dataset/genk/',license,credit:'国立国語研究所',changes:'TSVを結合',definition_status:'unlinked',location:'0024c',fields:{見出し語:'あはれ'},citations:[{id:'1',source_id:'992954',title:'言海',edition_label:'第1–4冊',page:82,quote:'あはれ',source_url:'https://dl.ndl.go.jp/pid/992954/1/82',canvas_id:null,rights:license}]};
 expect(entrySchema.safeParse({...base,headword_index:index}).success).toBe(true);
 expect(entrySchema.safeParse({...base,headword_index:{...index,definition_status:'linked_ocr'}}).success).toBe(false);
 expect(entrySchema.safeParse({...base,headword_index:{...index,citations:[]}}).success).toBe(false);
});

it('accepts source transcription with absent notes only when source metadata says so',()=>{
 const license={label:'CC BY 4.0',url:'https://creativecommons.org/licenses/by/4.0/'};
 const source={entry_id:'JIRUISHO:2',dataset:'jiruisho',title:'色葉字類抄',version:'v2023-02',snapshot_date:'2026-12-11',url:'https://jisho-goi.kojisho.com/jiruisho',entry_url:'https://jisho-goi.kojisho.com/jiruisho/2',license,credit:'辞書語彙データベース',creator:'作業者',changes:'公開表を取り込み',note_status:'not_in_dataset',readings:[],fields:[{label:'語形',value:'同（イヘ）'}],citations:[{id:'1',source_id:'3438233',title:'色葉字類抄',edition_label:'黒川本上巻',page:21,quote:'同（イヘ）',source_url:'https://dl.ndl.go.jp/pid/3438233/1/21',canvas_id:null,rights:license}]};
 const entry={id:'1',headword:'宅',reading:'同（イヘ）',part_of_speech:null,forms:[],senses:[],examples:[],source_transcription:source};
 expect(entrySchema.safeParse(entry).success).toBe(true);
 expect(entrySchema.safeParse({...entry,source_transcription:{...source,note_status:'present'}}).success).toBe(false);
 expect(entrySchema.safeParse({...entry,source_transcription:{...source,citations:[]}}).success).toBe(false);
});

it("keeps the dictionary scope on subsequent result pages and sends the selected witnesses", async () => {
  const url=new URL(searchUrl("樓閣","literal",2,"iroha"),"https://example.test");
  expect(readLocation(url)).toMatchObject({dictionary:"iroha",page:2});
  const fetcher=vi.fn().mockResolvedValue(new Response("[]"));
  vi.stubGlobal("fetch",fetcher);
  await searchEntries("樓閣","literal",2,undefined,["3438233","3438234"]);
  expect(JSON.parse(fetcher.mock.calls[0][1].body)).toMatchObject({
    source_ids:["3438233","3438234"],page_offset:100,
  });
});

describe("discovery search", () => {
  it("keeps code point highlights after clipping long original quotations", () => {
    const excerpt = senseExcerpt("𠮷".repeat(290) + "名殘" + "波".repeat(180), [[290,2], [465,1]]);
    expect(Array.from(excerpt.text)).toHaveLength(202);
    expect(renderExcerpt(excerpt.text, excerpt.positions).filter(p => p.match))
      .toEqual([{text: "名殘", match: true}]);
  });
  for (const target of ["fuzzy", "senses", "emotion"] as const) {
    it(`keeps the ${target} filter and sends literal input to its own RPC`, async () => {
      const url = new URL(searchUrl("心 残る", "literal", 2, "genkai", target), "https://example.test");
      expect(readLocation(url)).toMatchObject({target, page: 2, dictionary: "genkai"});
      const request = vi.fn().mockResolvedValue(new Response("[]"));
      vi.stubGlobal("fetch", request);
      await searchEntries("寂しい", "query", 2, undefined, ["992954"], target);
      const [endpoint, options] = request.mock.calls[0];
      expect(endpoint).toBe(target === "fuzzy" ? "/api/rpc/search_fuzzy" : "/api/rpc/search_senses");
      expect(JSON.parse(options.body)).toEqual({
        q: "寂しい", page_offset: 100, page_size: 50, source_ids: ["992954"],
        ...(target === "fuzzy" ? {} : {emotion: target === "emotion"}),
      });
    });
  }
});
