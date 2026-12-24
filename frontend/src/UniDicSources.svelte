<script lang="ts">
  import {credit, editions, license, notice, source, titles} from "./lib/unidicCatalog";
  let {indexed}:{indexed:boolean} = $props();
</script>

{#await editions() then installed}
  {@const names = indexed ? Object.keys(titles) : installed.map(row=>row.name)}
  {#if names.length}
    <tr>
      <th scope="row">歴史系 UniDic<br /><small>2026年12月版・{names.length}辞書</small></th>
      <td><a href={license}>CC BY-NC-SA 4.0</a><br />表示・非営利・継承<br />{credit}</td>
      <td>
        <a href="https://unidic.ninjal.ac.jp/license">国立国語研究所の利用条件</a><br />
        国書古辞書が語彙・活用情報を抽出し、重複をまとめて検索用に索引化。解析用の辞書はブラウザ向けに再構成・圧縮。加工版も同じライセンスで提供します。
        <details>
          <summary>辞書ごとの出典と著作権表示</summary>
          {#each names as name}
            <div><a href={source(name)}>{titles[name]} UniDic</a>{#if installed.some(row=>row.name===name)} ·
              <a href={notice(name)} target="_blank" rel="noopener noreferrer">{titles[name]}の権利表示</a>{/if}</div>
          {/each}
        </details>
      </td>
      <td>2026-12-24</td>
    </tr>
  {/if}
{:catch}
  <tr><th scope="row">歴史系 UniDic</th><td><a href={license}>CC BY-NC-SA 4.0</a></td>
    <td colspan="2">{credit} · 辞書一覧を取得できませんでした。</td></tr>
{/await}
