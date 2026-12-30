<script lang="ts">
  import UniDicSources from './UniDicSources.svelte';
  import UniDicEntry from './UniDicEntry.svelte';
  import PublicTranscription from './PublicTranscription.svelte';
  import MachineExtraction from './MachineExtraction.svelte';
 import HeadwordIndex from './HeadwordIndex.svelte';
 import Transcription from './Transcription.svelte';
  import { onMount, tick } from "svelte";
  import {
    ApiError,
    getEntry,
    getRelease,
    getSources,
    getOcrSources,
    type OcrSource,
    searchEntries,
    type Entry,
    type Mode,
    type Release,
    type SearchRow,
    type SearchTarget,
    type Source,
  } from "./lib/api";
  import { dictionaries, readLocation, searchUrl, ocrUrl } from "./lib/navigation";
  import OcrCollection from "./OcrCollection.svelte";
  import { senseExcerpt } from "./lib/highlight";
  import Highlight from "./Highlight.svelte";

  const initialLocation = readLocation(new URL(window.location.href));
  let location = $state(initialLocation);
  let dictionary = $state(initialLocation.dictionary);
  let input = $state(initialLocation.q);
  let mode = $state<Mode>(initialLocation.mode);
  let composing = false;
  let loading = $state(false);
  let error = $state("");
  let rows = $state<SearchRow[]>([]);
  let hasMore = $state(false);
  let entry = $state<Entry | null>(null);
  let sources = $state<Source[]>([]);
  let ocrSources = $state<OcrSource[]>([]);
  let target = $state<SearchTarget>(initialLocation.target);
  const searchLabels = {
    fuzzy: "あいまい検索", senses: "語義検索", emotion: "エモ検索",
    entries: "見出し語・語義・意味分類（暫定公開を含む）", ocr: "資料の全文（未校正OCR）",
  };
  const matchLabels = {
    exact: "完全一致", variant: "異体字・仮名など", voicing: "濁点・半濁点の違い",
    fuzzy: "近い表記・読み", classification: "同じ感情分類", emotion: "関連する語義", sense: "語義",
  };
  const examples = {
    fuzzy: ["うらざびし", "おもひぬ"],
    senses: ["別れ 心 残る", "風 波 静まらない", "いとしい"],
    emotion: ["会えない人を思い出すと心が温まる", "寂しい", "快・喜び", "苦悩・悲哀", "好悪・愛憎"],
  };
  function resultsUrl(page = location.page) {
    return searchUrl(location.q, location.mode, page, location.dictionary, location.target);
  }
  function entryUrl(row: SearchRow) {
    const params = new URLSearchParams(resultsUrl().split("?")[1]);
    if (row.sense_id) params.set("sense", row.sense_id);
    return `/entry/${row.id}?${params}`;
  }
  let release = $state<Release | null>(null);
  let controller: AbortController | undefined;
  let generation = 0;
  let main: HTMLElement;

  async function loadRoute(route: ReturnType<typeof readLocation>, signal: AbortSignal) {
    if (route.path === "/search" && route.q.trim()) {
      const result = await searchEntries(
        route.q,
        route.mode,
        route.page,
        signal,
        dictionaries.find(d => d.key === route.dictionary)?.ids,
        route.target,
      );
      return { kind: "search", ...result } as const;
    }
    if (/^\/(?:entry|entries)\/[^/]+$/.test(route.path)) {
      const detail = await getEntry(route.path.split("/")[2], signal, route.q, route.mode);
      return { kind: "entry", detail } as const;
    }
    if (route.path === "/sources") {
      const [structured, ocr] = await Promise.all([getSources(signal), getOcrSources(signal)]);
      return { kind: "sources", structured, ocr } as const;
    }
    return null;
  }

  async function load() {
    controller?.abort();
    const request = new AbortController();
    controller = request;
    const current = ++generation;
    const signal = request.signal;
    loading = true;
    error = "";
    rows = [];
    entry = null;
    hasMore = false;
    try {
      const [info, result] = await Promise.all([
        getRelease(signal),
        loadRoute(location, signal),
      ]);
      if (current !== generation) return;
      release = info;
      if (result?.kind === "search") {
        rows = result.rows;
        hasMore = result.hasMore;
      } else if (result?.kind === "entry") {
        entry = result.detail;
      } else if (result?.kind === "sources") {
        sources = result.structured;
        ocrSources = result.ocr;
      }
    } catch (cause) {
      if (current === generation && !signal.aborted) {
        request.abort();
        error =
          cause instanceof ApiError
            ? cause.message
            : "読み込みに失敗しました。再試行してください。";
      }
    } finally {
      if (current === generation) loading = false;
    }
  }

  async function navigate(url: string, focus = true) {
    history.pushState({}, "", url);
    location = readLocation(new URL(window.location.href));
    dictionary = location.dictionary;
    input = location.q;
    mode = location.mode;
    target = location.target;
    await load();
    if (focus && window.location.pathname + window.location.search === url) {
      await tick();
      main?.focus();
      const selected = main?.querySelector(".matched-sense");
      if (selected) selected.scrollIntoView({ block: "start" });
      else window.scrollTo({ top: 0 });
    }
  }
  function follow(event: MouseEvent) {
    const target = event.target;
    if (
      !(target instanceof Element) ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    )
      return;
    const link = target.closest("a");
    if (
      !link ||
      link.origin !== window.location.origin ||
      link.pathname.startsWith("/docs/") ||
      link.target ||
      link.hash
    )
      return;
    event.preventDefault();
    void navigate(link.pathname + link.search);
  }
  function submit(event: SubmitEvent) {
    event.preventDefault();
    if (composing || !input.trim()) return;
    const text = input.trim();
    const field = (event.currentTarget as HTMLFormElement).querySelector("input");
    const message = target === "fuzzy" && (/\s/u.test(text) || Array.from(text).length > 64)
      ? "空白を含まない64文字以内のことばを入力してください。"
      : (target === "senses" || target === "emotion") && text.split(/\s+/u).length > 16
        ? "空白で区切ることばは16個までです。" : "";
    if (message && field) {
      field.setCustomValidity(message);
      field.reportValidity();
      field.setCustomValidity("");
      return;
    }
    const url = target === "ocr"
      ? ocrUrl(text, mode, 0, location.source)
      : searchUrl(text, target === "entries" ? mode : "literal", 0, dictionary, target);
    void navigate(url, false);
  }
  onMount(() => {
    void load();
    const pop = () => {
      location = readLocation(new URL(window.location.href));
      dictionary = location.dictionary;
      input = location.q;
      mode = location.mode;
      target = location.target;
      void load();
    };
    window.addEventListener("popstate", pop);
    document.addEventListener("click", follow);
    return () => {
      controller?.abort();
      window.removeEventListener("popstate", pop);
      document.removeEventListener("click", follow);
    };
  });
</script>

<svelte:head
  ><title
    >{entry
      ? `${entry.headword} — `
      : location.path === "/search"
        ? `${location.q}の検索 — `
        : ""}国書古辞書</title
  ></svelte:head
>

<a class="skip" href="#main">本文へ移動</a>
<header class="site-header">
  <a href="/" class="brand" aria-label="国書古辞書 ホーム"
    ><span class="seal" aria-hidden="true">文</span><span
      >国書古辞書<small>KOKUSHO KOJISHO</small></span
    ></a
  >
  <nav aria-label="メインナビゲーション">
    <a href="/read" aria-current={location.path === "/read" ? "page" : undefined}>翻刻を読む</a>
    <a
      href="/"
      aria-current={location.path === "/" || location.path === "/search"
        ? "page"
        : undefined}>ことばを探す</a
    >
    <a
      href="/sources"
      aria-current={location.path === "/sources" ? "page" : undefined}
      >収録資料</a
    >
    <a
      href="/about"
      aria-current={location.path === "/about" ? "page" : undefined}
      >この辞書について</a
    >
  </nav>
</header>

<main id="main" bind:this={main} tabindex="-1">
  {#if location.path === "/" || location.path === "/search" || location.path === "/ocr"}
    <section class="search-section compact">
      {#if location.path === "/"}
        <h1 class="visually-hidden">ことばを探す</h1>
      {:else}<p class="eyebrow">辞書を引く</p>
        <h1 class="small-title">ことばを探す</h1>{/if}
      <form onsubmit={submit} class="search-form">
        <div class="search-target"><label>検索対象
          <select bind:value={target}>
            {#each ["entries", "fuzzy", "senses", "emotion", "ocr"] as key}
              <option value={key}>{searchLabels[key as SearchTarget]}</option>
            {/each}
          </select>
        </label>
        {#if target !== "ocr"}<label>辞書
          <select bind:value={dictionary}>
            <option value="">すべての辞書</option>
            {#each dictionaries as item}
              {#if !['wlsp','unidic'].includes(item.key) || !release || release.sources.includes(item.ids[0])}
                <option value={item.key}>{item.name}</option>
              {/if}
            {/each}
          </select>
        </label>{/if}</div>
        <label for="query">
          {#if target === "fuzzy"}見出し語・読み（1語）
          {:else if target === "senses"}ひとつの語義に含まれることば
          {:else if target === "emotion"}気持ち・情景・感情の分類
          {:else}見出し語・読み・意味{#if target==="entries" && release?.sources.includes("9000000002")}・品詞・活用形{/if}{/if}
        </label>
        <div class="search-box">
          <span aria-hidden="true" class="search-icon">⌕</span>
          <input
            id="query"
            type="search"
            bind:value={input}
            maxlength="512"
            required
            placeholder={target === "fuzzy" ? "うらざびし" : target === "senses" ? "別れ 心 残る" : target === "emotion" ? "寂しいけれど心が温まる" : "調べたいことばや意味を入力"}
            oncompositionstart={() => (composing = true)}
            oncompositionend={() => (composing = false)}
            onkeydown={(e) => {
              if (e.key === "Enter" && (e.isComposing || composing))
                e.preventDefault();
            }}
          />
          <button type="submit" disabled={loading}
            >検索 <span aria-hidden="true">→</span></button
          >
        </div>
        {#if target === "fuzzy" || target === "senses" || target === "emotion"}
          <div class="discovery-help">
            {#if target === "fuzzy"}
              濁点・半濁点や異体字の違いを含めて探します。3文字以上では誤字の候補も探します。
            {:else if target === "senses"}
              空白で区切ったすべての語を、同じ語義の現代語説明と原文から探します。
            {:else}
              感情に関わる表現を広げて、現代語の説明案と分類語彙表から探します。
            {/if}
            <div class="discovery-examples">
              {#each examples[target] as example}
                <a href={searchUrl(example, "literal", 0, dictionary, target)}>{example}</a>
              {/each}
            </div>
          </div>
        {:else}
        <div class="search-options">
          <label class="toggle"
            ><input
              type="checkbox"
              checked={mode === "query"}
              onchange={(e) =>
                (mode = e.currentTarget.checked ? "query" : "literal")}
            />詳細検索（検索式を使う）</label
          >
          <details>
            <summary>検索の使い方</summary>
            <div class="help">
              ローマ字・ひらがな・カタカナのどれでも検索できます。
              たとえば <code>yoroshi</code> と入力すると「よろし」「ヨロシ」「yoroshi」が見つかります。
              複数の語や検索式では、入力した表記を使います。
              {#if release?.sources.includes("9000000002")}
                歴史系 UniDic は「をかしき」「ヲカシキ」「形容詞」「連体形」でも検索できます。
              {/if}
              詳細検索は、空白でAND、<code
                >OR</code
              >でいずれか、<code>-</code
              >で除外、引用符でフレーズを指定できます。括弧は8段まで。例：<code
                >あはれ OR あわれ</code
              >。ANDは同じ見出しの複数語義にまたがって一致する場合があります。
            </div>
          </details>
        </div>
        {/if}
      </form>
    </section>
  {/if}

  <div class="status" role="status" aria-live="polite">
    {#if loading}<span class="loading-dot" aria-hidden="true"
      ></span>読み込んでいます…{/if}
  </div>
  {#if error}<div class="error" role="alert">
      <p>{error}</p>
      <button class="secondary" onclick={() => load()}>再試行</button>
    </div>{/if}

  {#if location.path === "/"}
    <section class="collection-strip" aria-label="公開状況">
      <span class="eyebrow">COLLECTION</span>
      {#if release}<span
          ><strong>{release.entry_count.toLocaleString()}</strong> 見出し語</span
        ><span><strong>{release.ocr_source_count}</strong> OCR収録資料</span><span><strong>{release.ocr_page_count.toLocaleString()}</strong> コマ</span><span
          class="release-state"
          >{release.ocr_page_count > 0 ? "資料の全文を検索できます" : release.version === "unpublished"
            ? "資料の審査・整備中"
            : "典拠を確認した語義を公開"}</span
        >
      {:else}<span>公開状況を確認しています</span>{/if}
    </section>
    {#if release?.version === "unpublished"}<aside class="notice">
        <span class="notice-label">資料の全文検索</span>
        <div>
          <h2>原辞書の記述を、そのまま探す。</h2>
          <p>
            取得した資料は全コマのOCR本文を検索・閲覧できます。OCRには誤読や読み順の乱れがあります。確認済みの語義は別の検索対象です。現代語の説明はまだ収録されていません。
          </p>
          <a href="/about"
            >資料の扱いと作成方針 <span aria-hidden="true">↗</span></a
          >
        </div>
      </aside>{/if}
  {:else if location.path === "/read"}
    {#await import("./Reader.svelte")}
      <p role="status">読解用の語彙を読み込んでいます…</p>
    {:then { default: Reader }}
      <Reader />
    {:catch}
      <p role="alert">読解画面を開けませんでした。ページを再読み込みしてください。</p>
    {/await}
  {:else if location.path === "/ocr" || location.path.startsWith("/ocr-page/")}
    <OcrCollection {location} />
  {:else if location.path === "/search"}
    <section class="results" aria-busy={loading} aria-label="検索結果">
      {#if !loading && !error}
        <div class="results-heading">
          <h2>「{location.q}」の検索結果</h2>
          <span
            >{rows.length
              ? `${location.page * 50 + 1}–${location.page * 50 + rows.length}件目`
              : "0件"}</span
          >
        </div>
        {#if location.target === "emotion" && location.dictionary === "wlsp"}
          <p class="discovery-help">同じ分類の語には、反対の感情を表すものもあります。</p>
        {/if}
        {#if rows.length === 0}<div class="empty">
            <span class="empty-mark" aria-hidden="true">文</span>
            <h3>該当することばは見つかりませんでした</h3>
            <p>
              {release?.entry_count === 0
                ? "現在、審査済みの語義を公開する準備を進めています。"
                : "読みや異表記で試すか、短いことばに変えて検索してください。"}
            </p>
            {#if location.dictionary && location.target !== "entries"}
              <a href={searchUrl(location.q, "literal", 0, "", location.target)}>すべての辞書で探す →</a>
            {/if}
            {#if location.target === "entries" && location.q && !/\s/u.test(location.q) && Array.from(location.q).length <= 64}
              <a href={searchUrl(location.q, "literal", 0, location.dictionary, "fuzzy")}>あいまい検索を試す →</a>　
            {/if}
            <a href="/sources">収録資料を確認する →</a>
          </div>
        {:else}<ol class="result-list" start={location.page * 50 + 1}>
            {#each rows as row (row.id + "/" + (row.sense_number ?? ""))}<li>
                <a href={entryUrl(row)} class="result-link"
                  ><div>
                    <span class="reading"><Highlight text={row.reading ?? ""} positions={row.reading_highlights} /></span>
                    <h3><Highlight text={row.headword} positions={row.headword_highlights} /></h3>
                  </div>
                  <div class="result-description">
                    {#if row.match_kind}
                      <span class="match-label">{matchLabels[row.match_kind]}{#if row.sense_number} {row.sense_number}{/if}</span>
                    {/if}
                    {#if row.part_of_speech}<span class="tag"
                        >{row.part_of_speech}</span
                      >{/if}
                    <p>
                      {#if row.sense_id}
                        <Highlight {...senseExcerpt(row.summary, row.summary_highlights)} />
                      {:else}
                        <Highlight text={row.summary} positions={row.summary_highlights} />
                      {/if}
                    </p>
                    <span class="source-count"
                      >{#if row.sense_status === "ai_draft"}AI説明案・未校正 · {/if}
                       {#if row.summary.startsWith('分類語彙表 · ')}国立国語研究所 · CC BY-NC-SA 3.0{:else if row.summary.startsWith('UniDic · ')}歴史系 UniDic · CC BY-NC-SA 4.0{:else}典拠 {row.source_count}資料{row.headword !== location.q
                        ? " · 原表記で表示"
                        : ""}{/if}</span
                    >
                  </div>
                  <span class="result-arrow" aria-hidden="true">↗</span></a
                >
              </li>{/each}
          </ol>
          <nav class="pagination" aria-label="検索結果のページ">
            {#if location.page > 0}<a
                class="secondary"
                href={resultsUrl(location.page - 1)}
                >← 前の50件</a
              >{/if}<span>{location.page + 1}ページ</span
            >{#if hasMore && location.page < 100}<a
                class="secondary"
                href={resultsUrl(location.page + 1)}
                >次の50件 →</a
              >{/if}
          </nav>
          {#if hasMore && location.page === 100}<p class="notice">
              これ以降の結果は、検索語を絞ってお探しください。
            </p>{/if}
        {/if}
      {/if}
    </section>
  {:else if (location.path.startsWith("/entry/") || location.path.startsWith("/entries/"))}
    {#if !loading && !error}
      {#if entry}
          {@const readings = entry.machine_extraction?.fields.find(field => field.name === "reading")?.values ?? []}
          {@const head = entry.machine_extraction?.fields.find(field => field.name === "headword")?.values[0]}
        <article class="entry-page">
          <a
            class="back"
            href={location.q ? resultsUrl() : "/"}
            >← ことばを探す</a
          >
          <header class="entry-header">
            <p class="reading dictionary-reading">
              {#if readings.length && readings[0].text === entry.reading}
                {#each readings as reading, i}{#if i}・{/if}<Highlight text={reading.text} positions={reading.highlights} />{/each}
              {:else}
                {entry.reading ?? "読み未登録"}
              {/if}
            </p>
            <h1><Highlight text={entry.headword} positions={head?.text === entry.headword ? head.highlights : []} /></h1>
            {#if entry.part_of_speech}<span class="tag"
                >{entry.part_of_speech}</span
              >{/if}
          </header>
          <div class="entry-layout">
            <div>
              {#if entry.unidic}
                {#key entry.id}<UniDicEntry data={entry.unidic} query={location.q} />{/key}
              {/if}
              {#if entry.source_transcription}<PublicTranscription transcription={entry.source_transcription} />{/if}
              {#if entry.machine_extraction}<MachineExtraction extraction={entry.machine_extraction} hasSenses={entry.senses.length>0} />{/if}
    {#if entry.headword_index}<HeadwordIndex index={entry.headword_index} machine={entry.machine_extraction} />{/if}
    {#if entry.transcription}<Transcription transcription={entry.transcription} />{/if}
              {#each entry.senses as sense, i}<section class="sense dictionary-senses" class:matched-sense={sense.id === location.sense}>
                  {#if sense.id === location.sense}<strong class="match-label">検索で一致した語義</strong>{/if}
                  <div class="sense-heading">
                    <span class="sense-number"
                      >{String(i + 1).padStart(2, "0")}</span
                    >
                    <h2>{sense.extraction_status === 'structured_import' ? '原辞書の注文（翻刻）' : '現代語の説明'}</h2>
                    <span class="tag">{sense.extraction_status === 'structured_import' ? (entry.transcription ? 'KRM翻刻' : '公開翻刻') : sense.review_status === "human_verified" ? "人手確認済み" : entry.machine_extraction?.engine === 'editorial-registration' ? '暫定登録' : "機械抽出・未校正"}</span>
                  </div>
                  {#if sense.extraction_status !== 'structured_import'}<p class="definition"><Highlight text={sense.definition_modern || "現代語の説明は未作成です。下の原辞書の語義をご覧ください。"} positions={sense.modern_highlights} /></p>
                  <p class="processing">
                    {sense.modernization_status === "reviewed" ? "人による審査済みの説明です。" : sense.modernization_status === "ai_draft" ? "AIによる現代語の説明案です。人による審査は未実施です。" : entry.machine_extraction?.engine === 'editorial-registration' ? "校訂記録と原本の出典を照合しています。" : entry.machine_extraction?.image_reference ? "原画像からのAI補正翻刻を機械抽出しました。未校正です。" : "見出し語と語義はOCRから機械抽出しています。読み順や項目の区切りに誤りを含む可能性があります。"}
                  </p>{/if}
                  <div class="original">
                    <h3>{sense.extraction_status === 'structured_import' ? sense.source_label : '原辞書の語義'}</h3>
                    <blockquote><Highlight text={sense.definition_original} positions={sense.original_highlights} /></blockquote>
                  </div>
                  <h3 class="evidence-title">{entry.source_transcription?.dataset==='kwrs' ? '翻字本文の出典' : sense.extraction_status === 'structured_import' ? 'この翻刻の原本' : 'この語義の典拠'}</h3>
                  {#each sense.citations as cite}<div class="citation">
                      <p class="citation-title">
                        {cite.title}
                        <span>{cite.edition_label}{#if entry.source_transcription?.dataset!=='kwrs'} · {cite.page}コマ{/if}</span>
                      </p>
                      <blockquote>{cite.quote}</blockquote>
                      <div class="citation-links">
                        <a
                          href={cite.source_url}
                          target="_blank"
                          rel="noopener noreferrer">{entry.source_transcription?.dataset==='kwrs'?'翻字本文を開く':'原本画像を開く'} ↗</a
                        >{#if sense.extraction_status !== 'structured_import'}<a href={`/ocr-page/${cite.source_url.split("/pid/")[1]?.split("/")[0]}_${cite.page}?q=${encodeURIComponent(entry.headword)}&mode=literal`}>出典のOCR本文</a>{/if}<a href={cite.rights.url} target="_blank" rel="noopener noreferrer">{cite.rights.label}</a><span>{sense.extraction_status === 'structured_import' ? '翻刻データ' : sense.review_status === "human_verified" ? "人手照合" : entry.machine_extraction?.image_reference ? "AI補正翻刻・未校正" : "未校正OCR"}</span>
                      </div>
                    </div>{/each}
                </section>{/each}
              {#if entry.original_text && !entry.machine_extraction?.image_reference && entry.senses.some(s=>s.definition_modern)}<details class="original"><summary>抽出した項目全体の原文（未校正OCR）</summary><blockquote>{entry.original_text}</blockquote></details>{/if}
              {#if entry.examples.length}<section class="sense">
                  <h2>用例</h2>
                  {#each entry.examples as example}<blockquote>
                      {example.quote}
                    </blockquote>
                    <a
                      href={example.source_url}
                      target="_blank"
                      rel="noopener noreferrer">用例の出典 ↗</a
                    >{/each}
                </section>{/if}
            </div>
            <aside class="entry-aside">
              <h2>語形・異表記</h2>
              <ul>
                {#each entry.forms as form}<li>
                    {form.text}<small
                      >{(
                        {
                          headword: "見出し",
                          reading: "読み",
                          historical_kana: "歴史的仮名",
                          source_entry_id: "項目ID",
                          onyomi: "音読み・字音",
                          kunyomi: "訓読み・和訓",
                          headword_character: "見出しの構成文字",
                          modern_kana: "現代仮名",
                          variant: "異表記",
                          inflected: "活用形",
                        } as Record<string, string>
                      )[form.type] ?? form.type}</small
                    >
                  </li>{/each}
              </ul>
              <h2>引用するには</h2>
              <p>
                {#if entry.unidic}
                  {entry.unidic.credit}、該当する辞書名、{entry.unidic.version}版、語彙素ID {entry.unidic.lemma_id}
                {:else if entry.source_transcription?.dataset==='wlsp'}
                  {entry.source_transcription.credit}、配布版 ver.{entry.source_transcription.version}、{entry.source_transcription.entry_id}
                {:else}
                  見出し語・語義とともに、出典辞書の版・所在、公開版の識別子を記載してください。
                {/if}
              </p>
              <small class="version">公開版：{release?.version}</small><a
                href={searchUrl(entry.headword, "literal")}
                >同じ表記の項目を探す →</a
              >
            </aside>
          </div>
        </article>
      {:else}<div class="empty">
          <h1>この項目は公開されていません</h1>
          <p>URLを確認するか、ことばを検索してください。</p>
          <a href="/">検索へ戻る</a>
        </div>{/if}
    {/if}
  {:else if location.path === "/sources"}
    <section class="document-page">
      <p class="eyebrow">SOURCES & PROVENANCE</p>
      <h1>収録資料</h1>
      <p class="intro">辞書データと原資料の版・利用条件。翻刻データの項目数と、OCRのコマ数を分けて表示しています。</p>
      {#if !loading && !error}
        <h2>ライセンス・利用条件一覧</h2>
        <p>原資料・OCRはNDLのPDM確認済み資料です。類聚名義抄の翻刻はKRM v1.2.7（CC BY-SA 4.0）を使用しています。言海の見出し索引（Ver.202510）と和名類聚抄の翻字本文（全20巻）は国立国語研究所の公開データ（CC BY 4.0）です。色葉字類抄・文明本節用集は辞書語彙データベースの公開翻刻（CC BY 4.0）を使用しています。{#if sources.some(s=>s.external_id==='wlsp')}分類語彙表は国立国語研究所の増補改訂版データベース（CC BY-NC-SA 3.0）を使用しています。{/if}各データのライセンスと、原本画像のPDM表示は別のものです。</p>
        <!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users need to scroll the wide table.) -->
        <div class="license-table" tabindex="0" role="region" aria-label="資料別ライセンス一覧">
          <table><thead><tr><th scope="col">資料・版巻</th><th scope="col">権利表示</th><th scope="col">出典・利用条件URL</th><th scope="col">確認日</th></tr></thead><tbody>
            <UniDicSources indexed={sources.some(s=>s.external_id==='unidic')} />
            {#each sources.filter(s=>s.external_id!=='unidic' && ['krm','ninjal','jisho_goi'].includes(s.provider)) as source}<tr>
              <th scope="row">{source.title}<br /><small>{source.edition_label}</small></th>
              <td>{source.rights.label}<br />{source.author}</td>
              <td><a href={source.catalog_url} target="_blank" rel="noopener noreferrer">{source.provider==='krm'?'KRM固定版':source.provider==='ninjal'?(source.external_id==='wlsp'?'国語研分類語彙表':source.external_id==='kwrs'?'国語研翻字本文':'国語研見出しデータ'):'辞書語彙データベース'}：{source.catalog_url}</a><br /><a href={source.rights.url} target="_blank" rel="noopener noreferrer">データ利用条件：{source.rights.url}</a><br />{source.processing_notice}</td>
              <td>{source.snapshot_date ?? (source.external_id==='kwrs'?'2026-12-15':'2026-12-11')}</td>
            </tr>{/each}
            {#each ocrSources as source}<tr>
              <th scope="row">{source.title}<br /><small>{source.edition_label}</small></th>
              <td>PDM（パブリックドメイン）<br /><a href={source.license_url} target="_blank" rel="noopener noreferrer">{source.license_url}</a></td>
              <td><a href={source.source_url} target="_blank" rel="noopener noreferrer">原資料：{source.source_url}</a><br /><a href={source.rights.url} target="_blank" rel="noopener noreferrer">OCR利用条件：{source.rights.url}</a><br /><a href={source.rights_evidence_url} target="_blank" rel="noopener noreferrer">PDM確認根拠：{source.rights_evidence_url}</a><br /><a href={source.iiif_terms_url} target="_blank" rel="noopener noreferrer">IIIF利用条件：{source.iiif_terms_url}</a></td>
              <td>{source.rights_checked_at.slice(0,10)}</td>
            </tr>{/each}
          </tbody></table>
        </div>
        {#each ocrSources as source}<article class="source-card">
          <span class="tag">未校正OCR · {source.rights.label}</span><h2>{source.title}</h2>
          <p>{source.author} · {source.edition_label}</p>
          <p><strong>OCR {source.page_count.toLocaleString()}コマ収録</strong>（本文あり {source.text_page_count.toLocaleString()}コマ）</p>
          <p>{source.processing_notice}</p>
          <div class="citation-links"><a href={`/ocr-page/${source.id}_1`}>本文を読む →</a><a href={source.catalog_url} target="_blank" rel="noopener noreferrer">書誌 ↗</a><a href={source.source_url} target="_blank" rel="noopener noreferrer">原本 ↗</a><a href={source.rights.url} target="_blank" rel="noopener noreferrer">利用条件 ↗</a></div>
        </article>{/each}
        <h2>構造化した辞書の典拠</h2>
        {#if !sources.length}<div class="notice">
            <p>
              審査を完了した収録資料はまだありません。資料の取得と、語義を公開するための審査は別々に行っています。
            </p>
          </div>{/if}{#each sources as source}<article class="source-card">
            <span class="tag">{source.rights.label}</span>
            <h2>{source.title}</h2>
            <p>{source.author} · {source.edition_label}</p>
            {#if source.entry_count !== undefined}<p>辞書項目 {source.entry_count.toLocaleString()}件 · 現代語説明 {(source.modern_entry_count ?? 0).toLocaleString()}件</p>{/if}
            <p>{source.processing_notice}</p>
            {#if source.quality}<p>
              評価対象 {source.quality.gold_pages}コマ · 審査 {source.quality
                .reviewed_senses}語義 · CER {source.quality.cer}
            </p>{:else if !['krm','ninjal','jisho_goi'].includes(source.provider)}<p class="processing">暫定公開・機械抽出のため未校正です。学術的な精度評価は未実施です。</p>{/if}
            <div class="citation-links">
              <a
                href={source.catalog_url}
                target="_blank"
                rel="noopener noreferrer">書誌 ↗</a
              ><a
                href={source.source_url}
                target="_blank"
                rel="noopener noreferrer">原本 ↗</a
              >{#if source.iiif_manifest_url}<a
                  href={source.iiif_manifest_url}
                  target="_blank"
                  rel="noopener noreferrer">IIIF manifest ↗</a
                >{/if}<a
                href={source.rights.url}
                target="_blank"
                rel="noopener noreferrer">利用条件 ↗</a
              >
            </div>
          </article>{/each}{/if}
    </section>
  {:else if location.path === "/about"}
    <section class="document-page about">
      <p class="eyebrow">ABOUT THIS DICTIONARY</p>
      <h1>ことばと根拠を、<br />切り離さないために。</h1>
      <p class="intro">
        国書古辞書は、古典籍を読むための辞書を目指す開発中のプロジェクトです。特定の機関の公式サービスではありません。
      </p>
      <h2>歴史的な記述と、現代語の説明</h2>
      <p>
        原辞書に書かれた語義と、編纂時に作成した現代語の説明を区別します。語義には必ず、出典辞書の版・巻・コマと、対応する原文を付けます。年代不明のことばに、推定の初出を補うことはありません。
      </p>
      <h2>OCR・機械抽出・人手確認</h2>
      <p>
        資料のOCRには誤読や読み順の乱れがあります。見出し語・読み・語義を機械抽出した項目は「機械抽出・未校正」と表示して暫定公開しています。一部の項目には原文に基づくAIの現代語説明案があり、人による審査済みの説明とは区別します。
      </p>
      <h2>原表記を残す検索</h2>
      <p>
        <a
          href="https://github.com/kokubunken/kokusho-itaiji-search"
          target="_blank"
          rel="noopener noreferrer">国書データベースの公開異体字マッピング</a>をもとに、漢字の異体字を検索時に吸収します。表示する見出しや原文は置き換えません。歴史的仮名遣いと現代仮名遣いは、典拠のある語形として個別に登録します。
      </p>
      <h2>資料の利用と加工表示</h2>
      <p>
        NDL由来のPDM資料は自由に二次利用できます。本サービスの構造化や現代語化はプロジェクトによる加工であり、原著者や国立国会図書館による編集ではありません。原資料ごとの利用条件は収録資料ページに表示します。
      </p>
      <h2>検索結果について</h2>
      <p>
        検索順位は文字の一致度等によるもので、学術的な確信度ではありません。翻刻の自動抽出は登録語との一致候補であり、文脈に合う語義を確定する機能ではありません。未収録語や項目境界を切り分けられなかった語は結果に現れません。
      </p>
      <a href="/sources">収録資料と利用条件を見る →</a>
      <h2 id="guides">APIと翻刻の取り扱い</h2>
      <nav class="guide-links" aria-labelledby="guides">
        <a href="/docs/api.html">API仕様</a>
        <a href="/docs/integration.html">外部サイトへの組み込み</a>
        <a href="/docs/privacy.html">翻刻の送信とログ</a>
      </nav>
    </section>
  {:else}<div class="empty">
      <h1>ページが見つかりません</h1>
      <a href="/">ホームへ戻る</a>
    </div>{/if}
</main>

<footer>
  <div>
    <span class="footer-brand">国書古辞書</span>
  </div>
  <div>
    <a href="/sources">出典・利用条件</a><a href="/about">作成方針</a><small
      >OCR {release?.ocr_page_count ?? "—"} コマ · {release?.entry_count ?? "—"} 見出し語（暫定公開を含む）</small
    >
  </div>
</footer>
