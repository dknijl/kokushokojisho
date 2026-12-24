<script lang="ts">
  import type {Entry} from "./lib/api";
  import {source, titles} from "./lib/unidicCatalog";
  import {searchUrl} from "./lib/navigation";

  let {data, query}: {data:NonNullable<Entry["unidic"]>; query:string} = $props();
  let selected = $state("");
  let limit = $state(50);
  function fold(value:string) {
    return value.normalize("NFKC").replace(/[ァ-ヶ]/g, c => String.fromCharCode(c.charCodeAt(0)-96));
  }
  const names = $derived([...new Set(data.groups.flatMap(group=>group.editions))]);
  const rows = $derived.by(()=>{
    const q = fold(query.trim());
    const items = data.groups.filter(group=>!selected || group.editions.includes(selected))
      .flatMap(group=>group.variants.map(fields=>{
        const [type, form, base, baseKana, surface, kana, pronunciation] = fields;
        const match = q ? Math.max(...fields.map(s=>fold(s)===q ? 2 : fold(s).includes(q) ? 1 : 0)) : 0;
        return {type, form, base, baseKana, surface, kana, pronunciation, editions:group.editions, match};
      }));
    return items.sort((a,b)=>b.match-a.match || a.base.localeCompare(b.base,"ja"));
  });
</script>

<section aria-label="UniDicの語形と活用">
  <p><span class="tag">歴史系 UniDic</span> {data.version}版 · 語彙素ID {data.lemma_id}</p>
  <h2>語形と活用</h2>
  <p>表記を押すと、すべての辞書からその語を探せます。UniDicの項目には語義がありません。</p>
  <label>収録辞書
    <select bind:value={selected} onchange={()=>limit=50}>
      <option value="">すべて（{names.length}辞書）</option>
      {#each names as name}<option value={name}>{titles[name]}</option>{/each}
    </select>
  </label>
  <span>語形 {rows.length.toLocaleString()}件</span>
  <table>
    <thead><tr><th>表記・読み</th><th>原形・読み</th><th>活用型・活用形</th></tr></thead>
    <tbody>
      {#each rows.slice(0,limit) as row}
        <tr class:matched={row.match>0}>
          <th scope="row">
            <a href={searchUrl(row.surface,'literal')}>{row.surface}</a>
            <small>{row.kana}</small>
            {#if row.pronunciation && row.pronunciation!==row.kana}<small>発音 {row.pronunciation}</small>{/if}
          </th>
          <td>{row.base || '—'}<small>{row.baseKana}</small></td>
          <td>{row.type || '—'}<small>{row.form}</small></td>
        </tr>
        <tr class="editions"><td colspan="3">
          {#each row.editions as name,i}{i ? '、' : ''}<a href={source(name)} target="_blank" rel="noopener noreferrer">{titles[name]}</a>{/each}
        </td></tr>
      {/each}
    </tbody>
  </table>
  {#if rows.length>limit}<button class="secondary" onclick={()=>limit+=50}>さらに{Math.min(rows.length-limit,50)}件を表示</button>{/if}
  <p class="processing">{data.credit} · <a href={data.url}>UniDic</a> ·
    <a href={data.license.url}>{data.license.label}</a>（表示・非営利・継承）<br />{data.changes}</p>
</section>

<style>
  section { overflow-wrap:anywhere; }
  select { font:inherit; max-width:100%; padding:.3rem; margin:0 .7rem .5rem 0; color:inherit; }
  table { margin:.6rem 0 1rem; width:100%; border-collapse:collapse; table-layout:fixed; }
  th,td { text-align:left; padding:.5rem; font-weight:400; vertical-align:top; }
  thead { color:white; background:var(--teal); }
  .matched { background:#f2e6d3; }
  small { display:block; color:var(--muted); }
  .editions td { font-size:.8rem; border-bottom:1px solid var(--line); padding-top:.25rem; }
  @media(max-width:600px) { table {font-size:.9rem} th,td {padding:.5rem .25rem} }
</style>
