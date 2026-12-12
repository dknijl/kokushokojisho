# 外部サイトから利用する

公開用ドメイン・npmパッケージは未取得です。LANで動いている静的配布物を使えます。SDKはフレームワーク非依存、fetchを使い、Nodeのfetch環境でも利用できます。npmへ公開したという意味ではありません。

```js
import {createDictionaryClient} from 'http://192.168.0.200:9090/sdk/v1/dictionary-client.js';
const dictionary = createDictionaryClient({baseUrl:'http://192.168.0.200:9090/api/v1'});
const result = await dictionary.lookupWord('をかしき');
const at = await dictionary.lookupAt('いとをかしきものなり',3);
const text = await dictionary.lookupText('いとあはれなり。');
```

`lookupBatch`、`searchEntries`、`getEntry`、`getReleaseInfo` も同じクライアントにあります。各メソッドの最後の引数に `{signal:AbortSignal,maxCandidates:5}` を渡せます。検索は `{queryMode:"query",pageSize:20,pageOffset:0}`。`DictionaryError.kind` は input/network/timeout/rate_limit/server/contract を区別し、429には retryAfter 秒数が付きます。空候補はエラーではありません。

単語・位置結果はメモリだけに最大64件・15秒保持。応答またはgetReleaseInfoで版の変更を検知するとキャッシュを破棄します。版変更の即時pushはありません。選択・文書変更時はAbortControllerで中止し、古い応答を表示しないでください。文章・バッチをキャッシュしません。

UTF-16とコードポイントは `codePointOffset(text, utf16)` / `utf16Offset(text, position)` で変換できます。サロゲートペア途中の位置はRangeError。`lookupWindow(text, position)` は左右31文字を含む最大63コードポイントだけを切り出します。IVS等は書記素とコードポイントの違いに注意してください。

```html
<script type="module" src="http://192.168.0.200:9090/sdk/v1/kokusho-dictionary.js"></script>
<div id="text" tabindex="0" style="writing-mode:vertical-rl">いとをかしきものなり</div>
<kokusho-dictionary target="#text" api-base="http://192.168.0.200:9090/api/v1" mode="selection click"></kokusho-dictionary>
```

`target` で指定した領域だけが対象です。通常DOMは文字クリック・範囲選択、textarea/inputは選択してから辞書ボタン、どちらもAlt+Enterに対応します。クリック位置取得が未対応なら範囲選択かボタンを使ってください。原文DOMを書き換えません。ポップアップは候補を選べ、Escで閉じて元の操作位置へ戻ります。縦書き本文でもポップアップは横書きです。

`examples/vanilla/index.html` を別ポートの静的サーバーで開くと、独立オリジンで試せます。例のAPI URLは環境に合わせて変更してください。Svelteでは `frontend/src/Reader.svelte` が同じSDKを利用しています。墨景へのマージ・デプロイは行っていません。

スクリプトなしでは `/search?q=をかしき&mode=literal`、詳細は `/entries/<安定ID>`。URL再読み込み・履歴に対応しています。

`/sdk/v1/` 一式を自己ホストできます。型宣言は `types/`、ファイルのSHA-256は `SHA256SUMS`。v1 URLは互換版の更新を受けるため、厳密に固定する場合は一式をコピーしてチェックサムを照合してください。CSPには配布元をscript-src、APIをconnect-srcへ許可し、必要ならウィジェットのShadow DOM内styleを許可する方針を設定してください。HTTPSサイトからHTTPのLAN APIは混在コンテンツとして制限されます。本番利用には自分のHTTPS配信先が必要です。
