<script lang="ts">
  import {onMount} from "svelte";
  import {credit, editions, license, notice, source} from "./lib/unidicCatalog";
  import type {Edition, Morph} from "./lib/unidic";

  let {text, busy, tooLong, lookup}: {
    text:string; busy:boolean; tooLong:boolean; lookup:(word:string)=>void;
  } = $props();
  let installed = $state<Edition[]>([]);
  let selected = $state("");
  const edition = $derived(installed.find(row => row.name === selected));
  let running = $state(false);
  let words = $state.raw<Morph[]>([]);
  let error = $state("");
  let worker:Worker | undefined;
  let request = 0;

  onMount(() => {
    editions().then(rows => {
      installed = rows;
      selected = rows[0]?.name ?? "";
    }).catch(() => { error = "UniDicの辞書一覧を取得できませんでした。"; });
  });

  function stop() {
    worker?.terminate();
    worker = undefined;
    running = false;
    request++;
  }
  $effect(() => {
    // Invalidate results when the original passage changes.
    void text;
    request++;
    words = [];
    running = false;
    if (selected) error = "";
  });
  $effect(() => {
    void selected;
    return stop;
  });

  function failed() {
    stop();
    error = "UniDicで解析できませんでした。再試行するか、上の辞書検索をお使いください。";
  }
  function analyze() {
    if (!edition || tooLong || !text.trim()) return;
    error = "";
    running = true;
    try {
      worker ??= new Worker(new URL('./lib/unidic.worker.ts', import.meta.url), {type:'module'});
      worker.onerror = failed;
      worker.onmessage = ({data}) => {
        if (data.id !== request) return;
        if (data.error) return failed();
        running = false;
        words = data.words;
      };
      worker.postMessage({edition:$state.snapshot(edition), text, id:++request});
    } catch {
      failed();
    }
  }
</script>

{#if edition}
  <section aria-label="UniDicによる形態素解析" class="analysis">
    <div class="controls">
      <label for="unidic-edition">解析用辞書</label>
      <select id="unidic-edition" bind:value={selected}>
        {#each installed as row}
          <option value={row.name}>{row.title} UniDic</option>
        {/each}
      </select>
      {#if running}
        <button class="secondary" onclick={stop}>中止</button>
        <span role="status">辞書を読み込んで解析しています…</span>
      {:else}
        <button class="secondary" disabled={!text.trim() || tooLong} onclick={analyze}>UniDicで解析</button>
      {/if}
    </div>
    <p class="processing">ブラウザ内で解析します。初回は辞書を約{Math.ceil(edition.bytes/1e6)} MB読み込みます。本文は送信しません。</p>
    {#if words.length}
      <h2>{edition.title} UniDicの解析結果</h2>
      <p>表記や原形を押すと、その語を古辞書で引けます。品詞や活用は推定です。</p>
      <div class="morphs">
        <table>
          <thead><tr><th>表記・読み</th><th>原形・語彙素</th><th>品詞</th><th>活用型・活用形</th></tr></thead>
          <tbody>
            {#each words as word}
              <tr>
                <th scope="row">
                  {#if /[\p{L}\p{N}]/u.test(word.surface) && Array.from(word.surface).length <= 32}
                    <button class="word" disabled={busy} onclick={()=>lookup(word.surface)}>{word.surface}</button>
                  {:else}{word.surface}{/if}
                  <small>{word.kana}</small>
                </th>
                <td>
                  {#if word.base && word.base !== word.surface}
                    <button class="word" disabled={busy} onclick={()=>lookup(word.base)}>{word.base}</button>
                  {:else}{word.base || '—'}{/if}
                  {#if word.lemma && word.lemma !== word.base}<small>{word.lemma}</small>{/if}
                </td>
                <td>{word.pos}</td>
                <td>{word.type || '—'}<small>{word.form}</small></td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
    <p class="processing"><a href={source(selected)} target="_blank" rel="noopener noreferrer">{edition.title} UniDic 2026年12月版</a> · {credit}
      · <a href={license} target="_blank" rel="noopener noreferrer">CC BY-NC-SA 4.0</a>（表示・非営利・継承）
      · <a href={notice(selected)} target="_blank" rel="noopener noreferrer">出典・加工内容</a></p>
  </section>
{/if}
{#if error}<p class="error" role="alert">{error}</p>{/if}

<style>
  .analysis { margin-top:1.2rem; padding:1rem 0 .5rem; border-block:1px solid var(--line); }
  .controls { display:flex; align-items:center; gap:.6rem; flex-wrap:wrap; }
  select { max-width:100%; border:1px solid #817e72; padding:.5rem; border-radius:.35rem; color:inherit; background:white; font:inherit; }
  .secondary:disabled { cursor:default; }
  .morphs { max-height:26rem; overflow:auto; margin-bottom:1rem; }
  table { border-collapse:collapse; width:100%; text-align:left; }
  td, th { padding:.5rem; border-bottom:1px solid var(--line); overflow-wrap:anywhere; font-weight:400; }
  thead th { position:sticky; top:0; color:white; background:var(--teal); }
  small { display:block; color:var(--muted); }
  @media(max-width:600px) {
    table { font-size:.86rem; table-layout:fixed; }
    td, th { padding:.35rem .2rem; }
  }
</style>
