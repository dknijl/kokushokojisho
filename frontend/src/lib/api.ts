import { z } from "zod";
import {titles} from "./unidicCatalog";

export const PAGE_SIZE = 50;
export type SearchTarget = "entries" | "ocr" | "fuzzy" | "senses" | "emotion";
export type Mode = "literal" | "query";
export const identifier = z.string().regex(/^[1-9][0-9]{0,18}$/);
export function sourceUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return (
      url.protocol === "https:" &&
      !url.username &&
      !url.password &&
      !url.port &&
      ((url.hostname === "github.com" && /^\/masayu-a\/WLSP(?:\/blob\/[a-f0-9]{40}\/bunruidb\.txt)?$/.test(url.pathname)) || [
        "dl.ndl.go.jp",
        "ndlsearch.ndl.go.jp",
        "lab.ndl.go.jp",
        "kokusho.nijl.ac.jp",
        "zenodo.org",
        "www2.ninjal.ac.jp",
        "unidic.ninjal.ac.jp",
        "clrd.ninjal.ac.jp",
        "jisho-goi.kojisho.com",
        "doi.org",
        "creativecommons.org",
      ].includes(url.hostname))
    );
  } catch {
    return false;
  }
}
const positions = z.array(z.array(z.number())).default([]);
const externalUrl = z.string().refine(sourceUrl);
const rights = z.object({ label: z.string(), url: externalUrl });
const citation = z.object({
  id: identifier,
  source_id: identifier,
  title: z.string(),
  edition_label: z.string(),
  page: z.number().int().positive(),
  quote: z.string(),
  source_url: externalUrl,
  canvas_id: externalUrl.nullable(),
  bbox: z.tuple([z.number(), z.number(), z.number(), z.number()]).nullish(),
  rights,
  span_start: z.number().int().nonnegative().optional(),
  span_end: z.number().int().positive().optional(),
  ocr_ranges: z.array(z.object({
    box: z.number().int().nonnegative(),
    char_start: z.number().int().nonnegative(),
    char_end: z.number().int().positive(),
  })).optional(),
  iiif_manifest_url: externalUrl.optional(),
});
const indexKey = z.string().regex(/^GENKAI:[0-9]{6}$/);
const binding = z.object({
  entry_id:indexKey,version:z.literal('202510'),tsv_sha256:z.string().regex(/^[0-9a-f]{64}$/),
  matched_headword:z.string(),matched_reading:z.string(),matched_part_of_speech:z.string(),
  page:z.number().int().positive(),
});
const pairedPart = z.object({
  index_id:indexKey, boxes:z.array(z.number().int().nonnegative()).min(1),
  quote_sha256:z.string().regex(/^[0-9a-f]{64}$/),
});
export const indexBindingSchema = z.discriminatedUnion('policy',[
  binding.extend({policy:z.literal('same_head_page_headword_reading_pos_reciprocal_v1')}),
  binding.extend({policy:z.literal('same_tier_image_order_pair_v1'),
    ordered_pair:z.object({note:z.string().min(1),parts:z.tuple([pairedPart,pairedPart])})}),
]).refine(value=>{
  if(value.policy!=='same_tier_image_order_pair_v1') return true;
  const [a,b]=value.ordered_pair.parts;
  return [a.index_id,b.index_id].includes(value.entry_id) && a.index_id<b.index_id
    && a.quote_sha256!==b.quote_sha256 && !a.boxes.some(box=>b.boxes.includes(box));
});
const machineEvidenceSchema = z.object({
  image_correction:z.object({
    targets:z.array(z.object({id:identifier,headword:z.string(),reading:z.string(),
      part_of_speech:z.string().nullable()})).optional(),
  }).optional(),
  print_reference: z.object({review_status:z.literal('ai_unreviewed'),
    alignment:z.enum(['langextract','unique_verbatim_quote'])}).optional(),
  image_reference:z.object({category:z.string(),ocr_boxes:z.array(z.number().int()),review_status:z.literal('ai_unreviewed'),
    deferred_field:z.enum(['reading','annotations','side_note']).optional()}).optional(),
  source_entry_key:z.string(),record_sha256:z.string(),run_id:z.string(),import_id:z.string(),
  review_status:z.literal('provisional'),
  definition_status:z.enum(['extracted','not_extracted']),raw_text:z.string(),raw_highlights:positions,
  citations:z.array(citation).min(1),
  index_binding:indexBindingSchema.optional(),
  fields:z.array(z.object({name:z.enum(['headword','reading','historical_reading','definition','part_of_speech','variants','onyomi','kunyomi','examples','citations','category','annotations','printed_context']),
    values:z.array(z.object({text:z.string(),highlights:positions,citations:z.array(citation).min(1)}))})),
});
export const machineExtractionSchema = z.discriminatedUnion('engine', [
  machineEvidenceSchema.extend({
    engine:z.enum(['LangExtract','NDL-coordinate']),engine_version:z.string(),provider:z.string(),model:z.string(),
    model_versions:z.array(z.string()),prompt_version:z.string(),
  }),
  machineEvidenceSchema.extend({
    engine:z.literal('editorial-registration'),
    editorial_receipt:z.object({
      receipt:z.string().min(1),receipt_ordinal:z.number().int().nonnegative(),
      receipt_sha256:z.string().regex(/^[0-9a-f]{64}$/),
      image_note:z.string().optional(),scan_transcription_heading:z.array(citation).min(1).optional(),
      reference_target_heading:z.array(citation).min(1).optional(),
      indexed_reference:z.object({
        index_id:indexKey,word:z.string().min(1),part_of_speech:z.string().nullable(),
      }).optional(),
    }),
  }),
]);
const example = z.object({
  id: identifier,
  lexeme_id: identifier,
  sense_id: identifier.nullable(),
  quote: z.string(),
  source_url: externalUrl,
});
export const headwordIndexSchema = z.object({
 entry_id:z.string().regex(/^GENKAI:[0-9]{6}$/),version:z.literal('202510'),url:externalUrl,
 license:rights,credit:z.string(),changes:z.string(),definition_status:z.enum(['linked_ocr','unlinked']),
 location:z.string(),fields:z.record(z.string(),z.string()),citations:z.array(citation).min(1),
});
export const sourceTranscriptionSchema = z.object({
 entry_id:z.string(),dataset:z.enum(['jiruisho','bunmei','kwrs','wlsp']),title:z.string(),version:z.string(),snapshot_date:z.string(),
 url:externalUrl,entry_url:externalUrl,license:rights,credit:z.string(),creator:z.string(),changes:z.string(),
 readings:z.array(z.object({kind:z.enum(['headword_reading','character_reading']),label:z.string(),original:z.string(),character_position:z.number().int().positive().nullable()})),
 classification_code:z.string().regex(/^[1-4]\.[0-9]{4}$/).optional(),
 derived_headword:z.boolean().optional(),note_status:z.enum(['present','not_in_dataset']),fields:z.array(z.object({label:z.string(),value:z.string()})),
 citations:z.array(citation).min(1),
});
const unidicSchema = z.object({
  source_id:z.literal("9000000002"), lemma_id:z.string().regex(/^\d+$/),
  version:z.literal("2026.12"), credit:z.string().min(1), changes:z.string().min(1),
  url:z.literal("https://unidic.ninjal.ac.jp/"),
  license:z.object({label:z.literal("CC BY-NC-SA 4.0"), url:z.literal("https://creativecommons.org/licenses/by-nc-sa/4.0/deed.ja")}),
  groups:z.array(z.object({
    editions:z.array(z.string().refine(key=>Object.hasOwn(titles,key))).min(1),
    variants:z.array(z.tuple([z.string(),z.string(),z.string(),z.string(),z.string(),z.string(),z.string()])).min(1),
  })).min(1),
});
export const entrySchema = z.object({
  unidic: unidicSchema.optional(),
  id: identifier,
  previous_entry_id: identifier.optional(),
  headword: z.string(),
  reading: z.string().nullable(),
  part_of_speech: z.string().nullable(),
  original_text: z.string().optional(),
  headword_index: headwordIndexSchema.optional(),
  source_transcription: sourceTranscriptionSchema.optional(),
  machine_extraction: machineExtractionSchema.optional(),
  transcription: z.object({
    entry_id: z.string(), version: z.string(), creator: z.string(),
    url: externalUrl, doi: externalUrl, license: rights, credit: z.string(), changes: z.string(),
    original_entry: z.string(), radical: z.string(), volume: z.string(),
    readings: z.array(z.object({wakun_id:z.string(),wakun_form:z.string(),wakun_elements:z.string()})),
    notes: z.array(z.object({definition_seq_id:z.string(),definition_elements:z.string(),definition_type_name:z.string(),remarks:z.string()})),
  }).optional(),
  forms: z.array(z.object({ text: z.string(), type: z.string() })),
  senses: z
    .array(
      z.object({
        id: identifier,
        definition_modern: z.string(),
        definition_original: z.string(),
        original_highlights: positions, modern_highlights: positions,
        source_label: z.string().nullable(),
        ocr_status: z.enum(["uncorrected", "corrected", "human_verified", "not_applicable", "image_transcription_unreviewed"]),
        review_status: z.enum(["human_verified", "provisional", "source_transcription"]),
        modernization_status: z.enum(["reviewed", "ai_draft", "not_created"]),
        extraction_status: z.enum(["machine_extracted", "structured_import"]),
        citations: z.array(citation).min(1),
      }),
    ),
  examples: z.array(example),
}).superRefine((entry,ctx)=>{
 const match=entry.machine_extraction?.index_binding;
 if(match?.policy==='same_tier_image_order_pair_v1'){
  const part=match.ordered_pair.parts.find(p=>p.index_id===entry.headword_index?.entry_id);
  const boxes=entry.machine_extraction?.image_reference?.ocr_boxes;
  if(!part || match.entry_id!==part.index_id || !boxes || boxes.length!==part.boxes.length || boxes.some((v,i)=>v!==part.boxes[i]))
   ctx.addIssue({code:'custom',message:'Ordered homograph does not match the cited index and image boxes'});
 }
 if(!entry.senses.length && !entry.unidic && entry.headword_index?.definition_status!=='unlinked' && entry.source_transcription?.note_status!=='not_in_dataset' && entry.machine_extraction?.definition_status!=='not_extracted')
  ctx.addIssue({code:'custom',message:'Empty senses require cited source metadata that explicitly identifies missing notes or an unlinked index'});
});
export type Entry = z.infer<typeof entrySchema>;
export const searchRow = z.object({
  match_kind: z.enum(["exact", "variant", "voicing", "fuzzy", "sense", "emotion", "classification"]).optional(),
  sense_id: identifier.nullish(),
  sense_number: z.number().int().positive().nullish(),
  sense_status: z.string().nullish(),
  classification_code: z.string().nullish(),
  id: identifier,
  ndl_page_url: z.string().regex(/^https:\/\/dl\.ndl\.go\.jp\/pid\/[1-9]\d*\/1\/[1-9]\d*$/).nullish(),
  headword: z.string(),
  reading: z.string().nullable(),
  part_of_speech: z.string().nullable(),
  summary: z.string(),
  source_count: z.number().int().positive(),
  exact_rank: z.number().int(),
  headword_highlights: positions, reading_highlights: positions, summary_highlights: positions,
  score: z.number(),
});
export type SearchRow = z.infer<typeof searchRow>;
export const sourceSchema = z.object({
  id: identifier,
  entry_count: z.number().int().nonnegative().optional(),
  modern_entry_count: z.number().int().nonnegative().optional(),
  title: z.string(),
  author: z.string().nullable(),
  edition_label: z.string(),
  provider: z.string(),
  external_id: z.string(),
  source_url: externalUrl,
  catalog_url: externalUrl,
  iiif_manifest_url: externalUrl.nullable(),
  rights,
  processing_notice: z.string(),
  snapshot_date: z.string().optional(),
  transcription_version: z.string().optional(),
  attribution: z.string().optional(),
  dataset_url: externalUrl.optional(),
  quality: z.object({
    gold_pages: z.number(),
    reviewed_senses: z.number(),
    cer: z.number(),
    reviewer: z.string(),
  }).nullable(),
});
export type Source = z.infer<typeof sourceSchema>;
export const releaseSchema = z.object({
  version: z.string(),
  entry_count: z.number().int().nonnegative(),
  sense_count: z.number().int().nonnegative(),
  example_count: z.number().int().nonnegative(),
  published_at: z.string().nullable(),
  schema_version: z.number(),
  sources: z.array(z.string()),
  ocr_source_count: z.number().int().nonnegative().default(0),
  ocr_page_count: z.number().int().nonnegative().default(0),
});
export type Release = z.infer<typeof releaseSchema>;

export class ApiError extends Error {
  constructor(
    public kind:
      | "query"
      | "busy"
      | "timeout"
      | "network"
      | "server"
      | "contract",
    message: string,
  ) {
    super(message);
  }
}

export async function rpc<T>(
  name: string,
  body: object,
  schema: z.ZodType<T>,
  signal?: AbortSignal,
): Promise<T> {
  let response: Response;
  const timeout = AbortSignal.timeout(8000);
  try {
    response = await fetch(`/api/rpc/${name}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    if (timeout.aborted)
      throw new ApiError(
        "timeout",
        "検索に時間がかかっています。ことばを絞って再試行してください。",
      );
    throw new ApiError(
      "network",
      "接続できません。通信状態を確認して、もう一度お試しください。",
    );
  }
  if (!response.ok) {
    let code = "";
    try {
      code = (await response.json()).code ?? "";
    } catch {
      /* Gateway errors may be non-JSON. */
    }
    if (response.status === 429)
      throw new ApiError(
        "busy",
        "アクセスが集中しています。少し待って再試行してください。",
      );
    if (code === "57014" || response.status === 504)
      throw new ApiError(
        "timeout",
        "検索の時間制限を超えました。検索語を絞ってください。",
      );
    if (response.status === 400 && code === "22023")
      throw new ApiError(
        "query",
        "検索条件を確認してください。引用符や括弧を閉じ、対応する構文を使ってください。",
      );
    throw new ApiError(
      "server",
      "サービスに接続できませんでした。時間をおいて再試行してください。",
    );
  }
  let value: unknown;
  try {
    value = await response.json();
  } catch {
    throw new ApiError(
      "contract",
      "検索結果を読み込めませんでした。再試行してください。",
    );
  }
  const parsed = schema.safeParse(value);
  if (!parsed.success)
    throw new ApiError(
      "contract",
      "典拠を含むデータを確認できませんでした。再試行してください。",
    );
  return parsed.data;
}

export async function searchEntries(
  q: string,
  mode: Mode,
  page: number,
  signal?: AbortSignal,
  sourceIds?: string[],
  target: SearchTarget = "entries",
) {
  const senses = target === "senses" || target === "emotion";
  const rows = await rpc(
    senses ? "search_senses" : target === "fuzzy" ? "search_fuzzy" : "search_entries",
    {
      q,
      source_ids: sourceIds,
      ...(senses ? { emotion: target === "emotion" } : target === "fuzzy" ? {} : { query_mode: mode }),
      page_size: PAGE_SIZE,
      page_offset: page * PAGE_SIZE,
    },
    z.array(searchRow).max(101),
    signal,
  );
  return { rows: rows.slice(0, PAGE_SIZE), hasMore: rows.length > PAGE_SIZE };
}
export async function getEntry(id: string, signal?: AbortSignal, q = "", mode: Mode = "literal") {
  const index = indexKey.safeParse(id);
  let entryId = id;
  if (index.success) {
    const { rows, hasMore } = await searchEntries(index.data, "literal", 0, signal, ["992954"]);
    if (hasMore || rows.length !== 1) return null;
    entryId = rows[0].id;
  }
  const entry = await rpc("get_entry", { entry_id: entryId, q, query_mode: mode }, entrySchema.nullable(), signal);
  if (index.success && entry?.headword_index?.entry_id !== index.data) return null;
  return entry;
}
export const getSources = (signal?: AbortSignal) =>
  rpc("get_sources", {}, z.array(sourceSchema), signal);
export const getRelease = (signal?: AbortSignal) =>
  rpc("get_release_info", {}, releaseSchema, signal);

export const ocrSourceSchema = sourceSchema.omit({ quality: true }).extend({
  page_count: z.number().int().positive(),
  text_page_count: z.number().int().nonnegative(),
  ocr_status: z.literal("uncorrected"),
  license_url: z.literal("https://creativecommons.org/publicdomain/mark/1.0/deed.ja"),
  rights_evidence_url: externalUrl,
  iiif_terms_url: externalUrl,
  rights_checked_at: z.string().min(1),
});
export type OcrSource = z.infer<typeof ocrSourceSchema>;
const ocrId = z.string().regex(/^[1-9][0-9]*_[1-9][0-9]*$/);
const ocrRowSchema = z.object({
  id: ocrId, source_id: identifier, title: z.string(), edition_label: z.string(),
  page: z.number().int().positive(), excerpt: z.string(), score: z.number(), highlights: z.array(z.array(z.number())).default([]),
});
export type OcrRow = z.infer<typeof ocrRowSchema>;
const ocrPageSchema = z.object({
  id: ocrId, source_id: identifier, page: z.number().int().positive(),
  raw_text: z.string(), source_url: externalUrl, canvas_id: externalUrl,
  source: ocrSourceSchema, ocr_status: z.literal("uncorrected"), highlights: z.array(z.array(z.number())).default([]),
});
export type OcrPage = z.infer<typeof ocrPageSchema>;
export const getOcrSources = (signal?: AbortSignal) =>
  rpc("get_ocr_sources", {}, z.array(ocrSourceSchema), signal);
export const getOcrPage = (id: string, signal?: AbortSignal, q = "", mode: Mode = "literal") =>
  rpc("get_ocr_page", { page_id: id, q, query_mode: mode }, ocrPageSchema.nullable(), signal);
export async function searchOcr(q: string, mode: Mode, page: number, source: string, signal?: AbortSignal) {
  const rows = await rpc("search_ocr", {
    q, query_mode: mode, page_size: PAGE_SIZE, page_offset: page * PAGE_SIZE,
    filter_source: source || null,
  }, z.array(ocrRowSchema).max(101), signal);
  return { rows: rows.slice(0, PAGE_SIZE), hasMore: rows.length > PAGE_SIZE };
}
