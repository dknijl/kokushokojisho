import type { Mode, SearchTarget } from "./api";

// Group the NDL witnesses; one dictionary may span several editions or volumes.
export const dictionaries = [
  {key:"kwrs",name:"和名類聚抄",ids:["2606770"]},
  {key:"ruiju",name:"類聚名義抄",ids:Array.from({length:10},(_,i)=>String(2586891+i))},
  {key:"iroha",name:"色葉字類抄",ids:["1182105","1182119","3438233","3438234","3438235"]},
  {key:"kagakushu",name:"下學集",ids:["2538644"]},
  {key:"setsuyo",name:"節用集",ids:["1286982","3439535"]},
  {key:"jirin",name:"辞林",ids:["863016"]},
  {key:"genkai",name:"言海",ids:["992954"]},
  {key:"dai",name:"大日本国語辞典",ids:["1870620","1870644","1870670","1870700","1870727"]},
  {key:"wlsp",name:"分類語彙表",ids:["9000000001"]},
  {key:"unidic",name:"歴史系 UniDic",ids:["9000000002"]},
];

export function readLocation(url: URL) {
  const rawPage = Number(url.searchParams.get("page") ?? 0);
  const kind = url.searchParams.get("target");
  const target: SearchTarget = url.pathname.startsWith("/ocr") ? "ocr"
    : kind === "fuzzy" || kind === "senses" || kind === "emotion" ? kind : "entries";
  return {
    target,
    sense: url.searchParams.get("sense") ?? "",
    path: url.pathname,
    q: url.searchParams.get("q") ?? "",
    dictionary: dictionaries.find(d=>d.key===url.searchParams.get("dictionary"))?.key ?? "",
    source: url.searchParams.get("source") ?? "",
    mode: ((target === "entries" || target === "ocr") && url.searchParams.get("mode") === "query"
      ? "query"
      : "literal") as Mode,
    page:
      Number.isInteger(rawPage) && rawPage >= 0 && rawPage <= 100 ? rawPage : 0,
  };
}
export function ocrUrl(q: string, mode: Mode, page = 0, source = "") {
  const params = new URLSearchParams({ q, mode });
  if (page) params.set("page", String(page));
  if (source) params.set("source", source);
  return `/ocr?${params}`;
}
export function searchUrl(q: string, mode: Mode, page = 0, dictionary = "", target: SearchTarget = "entries") {
  const params = new URLSearchParams({ q, mode });
  if (page) params.set("page", String(page));
  if (target !== "entries") params.set("target", target);
  if (dictionary) params.set("dictionary", dictionary);
  return `/search?${params}`;
}
