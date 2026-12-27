# 辞書の校訂・登録の分担台帳

2026年12月26日 JST。OCR取得は7辞書・5,532コマで完了。

| 担当 | 対象 | コマ範囲・母数 | 状態 |
|---|---|---|---|
| Dot | 辞林の原画像校訂と見出しの拾い直し | 863016・80コマ右中段から順次。引き継ぎ時の残り30,986候補 | 処理中 |
| Codex | 言海の既存校訂記録の検証と隔離DB登録 | 992954・70〜632コマのうち語義未照合だった索引9,012件 | 600〜602コマまでの今回分を照合。次は603〜605コマ |
| Codex | 育徳財団本節用集の既存校訂記録の検証と隔離DB登録 | 3439535・3〜106コマの保留朱点7,752件。別途登録済みの101コマは除く | 57〜60コマまでの今回分を照合。次は61〜62コマ |

辞林の原画像校訂はDotの記録を集計元とする。担当と範囲を移すときはこの表を更新する。言海は索引ID、節用集はコマと朱点の座標、辞林は候補IDと原画像上の位置で同じ候補を照合する。改訂した記録は元の候補と同じ一件として集計する。

毎時の共有では、7辞書ごとに原画像照合・検索登録・保留・残件を示す。確定できる候補総数を分母とし、指定版の見出し総数が不明な辞書はその旨を記載する。検索登録の件数は公開DBと隔離DBを明示する。[資料別の公開登録状況](dictionary-status.md)

節用集52コマの候補 `3439535_52_marker_3660_892_48_28` は原字を再保留し、隔離DBから取り下げた。初回v90の公開反映に含まれた公開ID `1106844260779776126` はDotが取り下げ、匿名APIの検索・詳細応答で反映を確認した。「木槿」直後の「槿」`402934345573832961` は登録を維持する。取り下げ対象の詳細SHA-256は `3563e75dad379aedf373634f2c75dbf4c7689dcef9b27e529b916afe793bd49f`。隔離側は対象の詳細・検索文書・検索語形を保存した。 [再保留の原画像範囲と初回判定](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-setsuyo-glyph-reopened-v90-fix.json) [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-setsuyo-52-withdrawal-v91.json) [隔離DBの取り下げ記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-applied-v90-fix.json)

## 2026年12月27日 18:52 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,499／9,012 | 3,278 | 5,513 |
| 育徳財団本節用集 | 5,804／7,752 | 5,722 | 1,054 |

v140で言海595〜599コマの33項目36語義と節用集53〜56コマの10見出しを隔離登録し、28候補を保留した。節用集の「右兵衛尉」は、原表記「―尉」と親見出し「右兵衛」の両方を出典に結んだ。匿名検索49照会と詳細10,448件を検証した。[出典と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v140.json)

v141で言海600〜602コマの31項目32語義と節用集57〜60コマの「暖簾」「廻廊」「茱萸」「掛落」「誤」を隔離登録し、37候補を保留した。`scripts/verify-editorial 141 --since 140` で匿名検索47照会と詳細10,484件を確認した。前版の10,448件はすべて一致し、辞書画面の表示エラーは0件だった。[登録と検索の検証記録](evidence/editorial-registration-20261226.json)

## 2026年12月27日 18:33 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,435／9,012 | 3,278 | 5,577 |
| 育徳財団本節用集 | 5,789／7,752 | 5,722 | 1,069 |

v138で言海28項目31語義、節用集4見出しを隔離登録した。言海の保留「百」「百箇」「文籍」は、語義番号・用例の終端・本文を拡大原画像で確認した。節用集52コマの「工部」「尚書」の2枠は、既存「木工頭」の注記と一致したため独立見出しの対象から除外した。26候補は字形などの理由で保留した。匿名検索39照会と全10,384件の詳細を検証し、前版10,352件は一致した。 [v138の出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v138.json)

v139で言海591〜595コマの旧OCR7件を14項目18語義に分けた。「休」は自動詞と他動詞を区別し、「彌帆」と「八百」は同音の別項とした。「山瀨」に紛れた「バウフウ」は「山芹」の防風の傍訓として保持した。旧引用42箇所、旧語義8件、検索文書・語形を旧IDとともに保存し、出典と転送先を確認した。匿名検索22照会、詳細10,405件、前版との一致10,384件。画面表示の失敗は0件。 [旧引用と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v139.json) [公開反映用の7組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v139.json)

## 2026年12月27日 18:16 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,393／9,012 | 3,278 | 5,619 |
| 育徳財団本節用集 | 5,785／7,752 | 5,722 | 1,075 |

v137で言海31項目34語義、節用集6見出しを原画像座標付きで追加し、27候補の保留理由を記録した。言海「屋久杉」は590コマ末の「幹、」から591コマ冒頭の「葉、」へ続き、サツマスギを挙げる本文末まで両コマの出典を保存した。節用集は「輔車」「銅」「継」「攫」「鴉」「憫」を確認した。

`scripts/verify-editorial 137 --since 136` で匿名検索48照会と全10,352件の詳細を確認した。前版の10,315件は一致し、辞書画面の表示エラーは0件。 [出典と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v137.json)

辞林は262コマ左頁まで7,788／32,639候補を原画像と照合した。262コマ左頁の訂正6件を元記録と照合し、うち新たに保留になった4件を一回ずつ数えた。Dotが公開した15見出しの出典・匿名検索を確認した。訂正対象6件は今回の公開15見出しに含まれない。 [辞林の公開照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-15-headings-confirmed-20261227-1810.json) [訂正記録の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-jirin-262-amendments-audit-20261227.json)

## 2026年12月27日 18:09 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,362／9,012 | 3,278 | 5,650 |
| 育徳財団本節用集 | 5,779／7,752 | 5,722 | 1,081 |

v136で言海585〜588コマの22項目23語義を隔離登録した。「股」と「百」は同じ読みの別項で、「百」は語義番号と用例の境界を保留した。「物忘」の遺忘・健忘を原画像の各列に結び、「百日」は日数と祝いの二義を分けた。節用集44〜45コマでは「唆」「賊」「蜆」「聳」を原画像座標付きで追加した。言海と節用集の29候補は保留理由を記録した。

`scripts/verify-editorial 136 --since 135` で匿名検索37照会と全10,315件の詳細を9秒で照合した。前版の10,289件は一致し、辞書画面の表示エラーは0件。 [原文・出典・検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v136.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v136.json)

## 2026年12月27日 18:00 JST

7辞書の照合済み・公開登録・保留・残件を集計した。辞林は261コマ左まで7,778／32,639候補を照合済み。言海・節用集の隔離DBはv135までの検証を反映。 [18時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1800.md)

## 2026年12月27日 17:58 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,340／9,012 | 3,278 | 5,672 |
| 育徳財団本節用集 | 5,775／7,752 | 5,722 | 1,085 |

v134で言海582〜584コマの18項目20語義を隔離登録した。「夢想」と「元金」の二義を分け、「望潮」の用例を閉じ括弧まで出典に結んだ。「木犀」「本立」は本文または用例の未確定字を保留。匿名検索22照会と全10,281件の詳細を確認した。 [言海の原文語義・検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v134.json)

v135で節用集40〜43コマの「手繦」「醬」「大槩」「摺」「爛」「碎」「剽」「續隨子」を隔離登録し、残る33候補の保留理由を記録した。 `scripts/verify-editorial 135 --since 134` は匿名検索8照会と全10,289件の詳細を検証し、前版の10,281件は一致した。v134とv135とも画面表示の失敗0件。 [節用集の出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v135.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v135.json)

v128以降の累計は言海62項目69語義、節用集43見出し。v127の詳細10,182件はすべてv135と一致した。旧2 IDは匿名APIと辞書画面から確認した。 [v128〜135の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-progress-v128-v135-20261227.json)

## 2026年12月27日 17:50 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,322／9,012 | 3,278 | 5,690 |
| 育徳財団本節用集 | 5,767／7,752 | 5,722 | 1,093 |

v132で言海579〜581コマの20項目21語義を隔離登録した。「召物」「食物」の併記を両方の出典で保持し、貴人の飲食衣服と衣服の敬称の二義を分けた。「目安方」は隣列に続く本文末まで出典をつないだ。残る4候補は字形や語源注の範囲を保留した。 `scripts/verify-editorial 132 --since 131` で匿名検索27照会と全10,253件の詳細を検証した。前版の10,233件は一致。 [言海の原文・出典・検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v132.json)

v133で節用集35〜37コマの「紙」「兜」「間絹」「嚼」「嚙」「奸」「旁」「拷」「餝」「葉」を隔離登録した。35〜39コマの残る46候補には保留理由を記録した。 `scripts/verify-editorial 133 --since 132` は匿名検索10照会と全10,263件の詳細を検証し、前版の10,253件は一致。v132とv133は画面表示の失敗0件。 [節用集の出典と検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v133.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v133.json)

辞林は260コマ左頁まで7,767／32,639候補を原画像と照合し、照合残は24,872件。公開側で新規25見出しの出典と検索を確認し、その25見出しに含まれる5項目への原文語義追補を照合した。語義追補は見出しの増分に含めていない。 [25見出しの公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-25-headings-confirmed-20261227-1737.json) [5語義の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-5-senses-confirmed-20261227-1746.json)

## 2026年12月27日 17:38 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,302／9,012 | 3,278 | 5,710 |
| 育徳財団本節用集 | 5,757／7,752 | 5,722 | 1,103 |

v130で言海577〜578コマの21項目25語義を隔離登録した。器具と判断を表す二つの「めがね」は別IDで収録し、「名匠」「命數」「名簿」「妻子」はそれぞれ二義を分けた。「目方」の別表記は一字を保留。 `scripts/verify-editorial 130 --since 129` は匿名検索28照会と全10,217件の詳細を検証し、前版の10,196件は一致した。 [原文と検索の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v130.json)

v131で節用集30〜34コマの16見出しを隔離登録した。33コマの「―助」「―允」は「掃部助」「掃部允」で引け、原表記・親見出し「掃部」・朱点の座標が残ることを確認した。朱引きの扱いや字形を決められない54候補を保留した。 `scripts/verify-editorial 131 --since 130` で匿名検索16照会と全10,233件の詳細を検証し、前版の10,217件は一致した。v130、v131とも画面表示の失敗は0件。公開反映待ちは言海24項目と節用集35見出し。 [原表記と匿名検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v131.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v131.json)

辞林は259コマ左頁まで7,724／32,639候補を原画像と照合した。Dotが追補した「後架」「口氣」「工錢」「公選」「公德」「紅暾」の6語義は、版面の根拠となる原OCRの位置、既存語形、匿名検索を照合した。 [辞林の6語義の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-6-senses-confirmed-20261227-1727.json)

## 2026年12月27日 17:26 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,281／9,012 | 3,278 | 5,731 |
| 育徳財団本節用集 | 5,741／7,752 | 5,722 | 1,119 |

v129で言海560コマの「御鬮」「御首」「御髮」を隔離登録した。「御鬮」に混入していた「首」「頭」の傍訓を「御首」に戻し、二つの「みぐし」は語義と用例の範囲を分けた。旧2 IDの詳細・検索文書・語形を保存し、旧引用11箇所と旧IDからの検索先を照合した。公開側の旧記録も照合済みで、公開反映の際は傍訓を共有する2組をまとめて扱う。 `scripts/verify-editorial 129 --since 128` で全10,196件の詳細と匿名検索6照会を検証した。前版の10,191件は一致し、画面表示の失敗は0件。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v128-genkai-p560-20261227.json) [旧引用と検索の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v129.json) [公開反映用の引き継ぎ](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v129.json)

辞林は258コマ左頁まで7,694／32,639候補を原画像と照合した。公開34,196見出しに含まれるDotの新規48見出しと、既存項目に追補された短い原文語義44件・語義抜粋33件を、公開側の詳細・原OCRの位置・匿名権限の検索で照合した。図版だけで保留した候補や後続の語義・用例は引き続き校訂する。 [辞林の公開検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-jirin-125-confirmed-20261227-1717.json)

## 2026年12月27日 17:18 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,278／9,012 | 3,278 | 5,734 |
| 育徳財団本節用集 | 5,741／7,752 | 5,722 | 1,119 |

v128で節用集24〜29コマから「輪補繪」「莞」「拔」「墥」「嗚呼物」「杖」「進膳折敷」「頷」「覆」を原画像の朱点と座標付きで隔離登録した。34候補は原字、朱引きの扱い、注記との境界などの理由を記録して保留した。 `scripts/verify-editorial 128 --since 127` で9見出しを匿名検索し、全10,191件の詳細を確認した。前版の10,182件は一致し、画面表示の失敗は0件。公開DBの登録済み9,000項目と前項32件は隔離側と一致し、節用集19見出しが公開反映待ち。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v127-setsuyo-p24-p29-20261227.json) [登録後の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v128.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v128.json)

## 2026年12月27日 17:04 JST

| 対象 | 隔離DBの登録済み／対象 | 公開反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,278／9,012 | 3,278 | 5,734 |
| 育徳財団本節用集 | 5,732／7,752 | 5,722 | 1,128 |

v127で節用集19〜22コマの「問」「螳」「嘉魚」「得替」「獨吟」「共惠行」「轟」「透」「聽叫」「別金」を隔離DBに登録した。19〜23コマの保留9候補は原字や見出し境界を保留した。 `scripts/verify-editorial 127 --since 126` は14秒で匿名検索10照会と詳細10,182件を検証し、前版の詳細10,172件は一致した。画面表示の失敗は0件。公開側ではv126までの9,000項目と前項32件が隔離側の詳細と一致した。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v126-setsuyo-p19-p23-20261227.json) [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v127.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v127.json)

## 2026年12月27日 17:00 JST

7辞書の照合済み・公開登録・保留・残件を集計した。辞林は255コマ左頁まで7,671／32,639候補を照合し、公開登録は34,148見出し。17時集計は隔離DBでv126まで再照合した時点の数値。[17時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1700.md)

## 2026年12月27日 16:58 JST

v126までの言海3,278項目・原文3,835語義と節用集5,722見出しを公開DBで照合した。隔離DBからの反映待ちは0件。言海は原文・境界5,699件と保留35件が残る。節用集は保留・境界・取り下げ計1,138件が残り、別に892件が見出し対象外。

Codexがv123とv124の追補で旧OCR204件を退避して旧IDから参照できるようにし、言海242項目に289語義を登録した。前項32件の境界と節用集57件の注記・語義も反映した。v125・126で言海28項目と節用集14見出しを追加。v126の15項目は抜粋全文と原画像の読みを照合したAI校訂で、人手未確認。匿名権限で登録9,000件、前項32件、旧ID1,140件を検証し、直近42件は匿名HTTPで見出しと該当する原文語義を検索した。[公開検証の記録](evidence/editorial-public-v126.json)

## 2026年12月27日 16:55 JST

| 対象 | v125の隔離DB登録済み／対象 | 公開反映を確認した内数 | v125の隔離DB登録残 |
|---|---:|---:|---:|
| 言海 | 3,263／9,012 | 3,250 | 5,749 |
| 育徳財団本節用集 | 5,722／7,752 | 5,708 | 1,138 |

v125で言海575〜577コマの13項目13語義と、節用集14〜18コマの14見出しを隔離DBに登録した。節用集は「北倶盧洲」「發露涕泣」「豹尾計都」「睥睨」などの大字と朱点を確認した。保留8候補の理由も記録した。 `scripts/verify-editorial 125 --since 124` は13秒で詳細10,157件と匿名検索30照会を検証し、前版の詳細10,130件は一致した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v124-20261227.json) [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v125.json)

公開側で言海の200分割組と補正対象を含む旧204 ID、退避した旧246語義を照合した。「見切」の旧IDは公開済みの新IDに解決し、「昔」は570・571コマの出典を持つ名詞として副詞と別に引ける。節用集57件の注記の反映も確認した。辞林の追加205見出しは、出典と匿名検索を照合した。語義は未抽出であり、見出しと読みの公開数に含めた。 [公開側の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-reconciled-v125-20261227.json)

## 2026年12月27日 16:41 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,250／9,012 | 3,007 | 5,762 |
| 育徳財団本節用集 | 5,708／7,752 | 5,708 | 1,152 |

v124で言海「昔」の名詞2語義を登録した。570コマ末から571コマ頭に続く第一義と、十年・十二年を指す第二義を別にし、隣の副詞「昔」と別のIDで引けることを確認した。旧校訂に次のコマの引用がなかった場合も、登録前にそのコマの画像ハッシュと座標を照合できるよう修正した。校訂用の回帰テストは20件、登録検証のテストは18件合格。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v123-cross-page-20261227.json) [両コマと別IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v124.json)

`scripts/verify-editorial 124 --since 123` は匿名検索1照会と詳細10,130件を18秒で検証した。前版の詳細10,129件は一致し、画面表示の失敗は0件。公開側ではv122とv123の計26項目の詳細と検索が一致した。辞林は254コマ右頁まで7,667／32,639候補、照合残24,972候補。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v124.json) [v122公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v122-20261227.json) [v123公開確認](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v123-20261227.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v124.html)

## 2026年12月27日 16:35 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,249／9,012 | 2,983 | 5,763 |
| 育徳財団本節用集 | 5,708／7,752 | 5,706 | 1,152 |

v123で言海567〜574コマの16項目17語義を隔離DBに登録した。歴史系UniDicとの一致を候補の抽出に使い、原画像で見出し・本文・境界を確認した。「身持」は行跡と妊娠を指す二つの見出しを別々に登録し、「民事」の二義と用例を分けた。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v122-genkai-first-20261227.json) [原文語義検索](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v123.json)

`scripts/verify-editorial 123 --since 122` は匿名検索20照会と詳細10,129件を12秒で検証した。前版の詳細10,113件は一致し、画面表示の失敗は0件。公開確認済みはv121の18項目まで。辞林は253コマ右頁まで7,634／32,639候補、照合残25,005候補。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v123.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v123.html)

## 2026年12月27日 16:29 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,233／9,012 | 2,983 | 5,779 |
| 育徳財団本節用集 | 5,708／7,752 | 5,706 | 1,152 |

v122で言海560〜563コマの8項目9語義と、節用集11〜12コマの「匣」「道人」を隔離DBに登録した。「白魚」は拡大原画像で「蒲鋒」を確認して保留を解消した。「御廚」は二義を分け、場所を指す「砌」の本文と用例も確認した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v121-final-20261227.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v122.html)

`scripts/verify-editorial 122 --since 121` は匿名検索11照会と詳細10,113件を17秒で検証した。前版の詳細10,103件は一致し、画面表示の失敗は0件。公開側はv121の言海18項目20語義と旧1 IDを確認した。「右」は公開済みで、「見切」と旧ID 58902181295202048 は公開反映待ち。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v122.json) [v121公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v121-20261227.json) [公開待ちの6組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-partition-handoff-v122.json)

辞林は252コマ左頁までに再撮影分を除いて7,628／32,639候補を照合し、残りは25,011候補。公開済みの646見出しは原文語義が入るまで語義の完成件数に含めない。

## 2026年12月27日 16:22 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,225／9,012 | 2,965 | 5,787 |
| 育徳財団本節用集 | 5,706／7,752 | 5,706 | 1,154 |

v121で言海560〜563コマの19項目21語義を隔離DBに登録した。560コマの旧OCRを「見切」と「右」に分け、時間を表す「砌」の旧項目を訂正した。旧2 IDの詳細・検索文書・語形を保存し、11引用と旧IDからの匿名詳細を照合した。「御首」「御髮」の2候補は隣接する旧引用の確認が必要なため保留した。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v120-ready-20261227.json) [旧IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v121.json)

`scripts/verify-editorial 121 --since 120` は匿名検索27照会と詳細10,103件を17秒で検証した。前版の詳細10,082件は一致し、画面表示の失敗は0件。言海の分割200組は旧詳細・検索文書・語形を公開側と照合した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v121.json) [公開待ちの6組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-partition-handoff-v121.json)

公開側でv120の言海15項目と節用集7見出しが隔離DBの詳細・匿名検索と一致した。Dotが公開した辞林646見出しは、全件の詳細・検索・出典が登録記録と一致した。辞林の公開登録は33,943件。この646件は見出しと読みが入り、語義は未登録。辞林の原画像照合は252コマ右頁まで7,617／32,639候補、残25,022候補。 [v120公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v120-20261227.json) [辞林の照合結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-cohort-v121.json)

## 2026年12月27日 16:12 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,206／9,012 | 2,950 | 5,806 |
| 育徳財団本節用集 | 5,706／7,752 | 5,699 | 1,154 |

v120で言海561〜562コマ、節用集8〜10コマの31候補を判定した。言海は15項目19語義、節用集は7見出しを隔離DBに登録し、9候補を保留した。「御臺」は三つの語義と二つの用例を分け、「見世棚」は語源注・本文・異表記を分けた。節用集は「錄」「民」「法眷」「鴨」「蛔」「馬上盞」「錢」の朱点と原字を確認した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v119-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v119-20261227/review-notes.json)

`scripts/verify-editorial 120 --since 119` は匿名検索29照会と詳細10,082件を14秒で検証した。前版の詳細10,060件は一致し、画面表示の失敗は0件。公開側はv119までの確認値。辞林は251コマ左頁まで進み、再撮影分を除いて7,614／32,639候補、照合残25,025候補。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v120.json) [原文語義と出典座標の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v120.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v120.html)

## 2026年12月27日 16:00 JST

7辞書の照合・公開登録・保留・残件を更新した。辞林は250コマ左頁まで7,603／32,639候補を照合。言海は隔離登録3,191項目、節用集は5,699見出し。 [16時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1600.md)

## 2026年12月27日 15:59 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,191／9,012 | 2,950 | 5,821 |
| 育徳財団本節用集 | 5,699／7,752 | 5,699 | 1,161 |

v119で15候補を原画像と照合し、「迷兒」「御影」「御影堂」「見隱」「御溝水」「御匣殿」「御輿」など13項目14語義を隔離DBに登録した。「御影堂」は建物と扇子の語義を分け、「御輿」は用例と異表記を分けた。「磨砂」「三笠山」の末尾の原字は保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v118-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v118-20261227/review-notes.json)

`scripts/verify-editorial 119 --since 118` は匿名検索14照会と全詳細10,060件を15秒で検証した。前版の詳細10,047件は一致し、画面表示の失敗は0件。16:03 JSTに、公開側で13項目の詳細と原文語義14件の検索が一致し、言海の語義付き索引は33,347件となった。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v119.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v119-20261227.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v119.html)

公開待ちの「爪」「氷柱」「眉」「眉畫」「鞠・毬」は、対応する旧5 IDの詳細・検索文書・語形が隔離DBの退避記録と一致した。「詰」「繭」「魔除」「鋺・椀」は各組の公開済み見出しとして照合した。 [公開待ちの5組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-partition-handoff-v119.json)

## 2026年12月27日 15:56 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,178／9,012 | 2,937 | 5,834 |
| 育徳財団本節用集 | 5,699／7,752 | 5,699 | 1,161 |

v118で35候補を原画像と照合し、言海10項目10語義と節用集16見出しを隔離DBに登録した。旧OCRがまとめていた「眉畫」「魔除」と、同音の「鞠・毬」「鋺・椀」を別見出しに戻した。分割した2組を含む旧8 IDの詳細・検索文書・語形を保存した。未確定の9件は保留。 [原画像の判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v117-20261227.json) [旧IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v118.json)

`scripts/verify-editorial 118 --since 117` は匿名検索32照会と詳細10,047件を13秒で検証し、前版の詳細10,013件はすべて一致した。画面表示の失敗は0件。公開側では言海8項目、節用集16見出し、旧6 IDが一致した。「眉畫」と「鞠・毬」、各組の旧IDは公開反映待ち。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v118.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v118-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v117-20261227/review-notes.json)

辞林は249コマ左頁まで進み、再撮影分を除いて7,596／32,639候補、照合残25,043候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v118.html)

## 2026年12月27日 15:43 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,168／9,012 | 2,929 | 5,844 |
| 育徳財団本節用集 | 5,683／7,752 | 5,683 | 1,177 |

v117で節用集3〜5コマを照合し、「硯」「一伇」「鵙」「苧」「鵤」「櫟」「藺」「桴」の8見出しを隔離DBへ登録した。異体字や朱点の帰属が未確定の9件は根拠を記録して保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v116-setsuyo-first-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v116-setsuyo-first-20261227/review-notes.json)

`scripts/verify-editorial 117 --since 116` は匿名検索8照会と詳細10,013件を14秒で検証した。前版の詳細10,005件は一致し、新規8見出しの出典座標と画面表示も確認した。公開反映後に、8見出しすべての匿名検索と詳細が一致した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v117.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v117-20261227.json) [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v117.html)

公開待ちの「爪」「氷柱」「眉」と対応する旧3 IDを再照合した。旧3件の詳細・検索文書・語形は隔離DBの退避記録と一致し、関連する「詰」「繭」は公開済み。 [公開待ちの3組](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-partition-handoff-v117.json)

## 2026年12月27日 15:37 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,168／9,012 | 2,929 | 5,844 |
| 育徳財団本節用集 | 5,675／7,752 | 5,675 | 1,185 |

v116で「慢氣」「滿願」「滿水」「漫筆」「まんべんなし」「幔幕」「眉」「繭」の8項目9語義を隔離DBに登録した。旧OCRが一件にまとめた「眉」と「繭」は別見出しに戻した。旧7 IDの詳細・検索文書・語形を保存し、うち「眉」「繭」にまたがる旧IDの引用範囲12箇所を照合した。 [原画像に基づく判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v115-archives-20261227.json) [旧IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v116.json)

`scripts/verify-editorial 116 --since 115` は匿名検索12照会と詳細10,005件を14秒で検証した。前版の詳細9,990件はすべて一致し、同じ「まゆ」の検索から「眉」と「繭」の両方を引けることも確認した。15:43 JST、公開側で「繭」など7項目と旧6 IDの応答を確認した。「眉」と「眉」「繭」にまたがる旧1 IDは公開反映待ち。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v116.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v116-20261227.json)

辞林は247コマ左頁まで進み、再撮影分を除いて7,577／32,639候補、照合残25,062候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v116.html)

## 2026年12月27日 15:33 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,160／9,012 | 2,922 | 5,852 |
| 育徳財団本節用集 | 5,675／7,752 | 5,675 | 1,185 |

v115で26候補を照合し、「滿月」「滿足」「曼陀羅」「繭玉」「丸木橋」など言海12項目14語義と、節用集6見出しを登録した。「兵部少輔」は原表記「―少輔」と同じコマの親見出し「兵部」を別々の出典枠に保存した。展開形で検索でき、画面では原表記と親見出しの両方を確認できる。未確定の8件は保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v114-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v114-final-20261227/review-notes.json)

`scripts/verify-editorial 115 --since 114` は匿名検索23照会と詳細9,990件を15秒で検証し、前版の詳細9,972件はすべて一致した。公開側では全18項目の詳細と、原文語義14件・節用集6見出しの検索を確認した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v115.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v115-20261227.json)

辞林は247コマ右頁まで進み、再撮影分を除いて7,575／32,639候補、照合残25,064候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v115.html)

## 2026年12月27日 15:21 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,148／9,012 | 2,910 | 5,864 |
| 育徳財団本節用集 | 5,669／7,752 | 5,669 | 1,191 |

v114で言海の「つれもなし」「引敷」「樋口」「雹」「風鳥」を隔離DBに登録した。「つれもなし」の二義と改頁を照合し、旧OCRの引用範囲8箇所と検索語形を旧IDの履歴に保存した。「風鳥」は中段末から下段に続く大小の説明と、二つの別表記を確認した。 [原画像に基づく判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v113-20261227.json)

`scripts/verify-editorial 114 --since 113` は匿名検索10照会と詳細9,972件を18秒で検証した。前版の詳細9,966件は一致し、原文語義6件、旧IDの応答、画面表示も確認した。Dotの公開反映後、匿名APIで5項目6語義と旧「つれもなし」の詳細が一致した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v114.json) [旧IDと検索情報の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v114.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v114-20261227.json)

辞林は245コマ左頁まで進み、再撮影分を除いて7,567／32,639候補、照合残25,072候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v114.html)

## 2026年12月27日 15:14 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,143／9,012 | 2,905 | 5,869 |
| 育徳財団本節用集 | 5,669／7,752 | 5,669 | 1,191 |

v113で29候補を原画像と照合した。言海は「口琴」「鵯」「比例」「扶桑」「舞蹈」など9項目12語義、節用集は「卓」「精」「資緣」「白鷺」「邪鬼」「食耻」の6見出しを隔離DBに登録した。四民の列挙に含まれる「士」の小朱点を除外し、字形などが未確定の13件を保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v112-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v112-final-20261227/review-notes.json)

登録試験で匿名SQL検索を確認し、その判定表が全件再生成とバイト単位で一致した。`scripts/verify-editorial 113 --since 112` は匿名検索19照会と詳細9,966件を16秒で検証し、前版の詳細9,951件はすべて一致した。画面表示の失敗は0件。Dotの公開反映後に、匿名APIで全15項目の詳細と原文語義12件、節用集6見出しの検索が一致した。 [登録試験](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-preview-v113.json) [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v113.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v113-20261227.json)

辞林は245コマ右頁まで進み、再撮影分を除いて7,549／32,639候補、照合残25,090候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v113.html)

## 2026年12月27日 15:00 JST

7辞書の定時集計を更新した。辞林は243コマ左頁まで7,489／32,639候補を照合。言海は隔離登録3,134項目、節用集は5,663見出し。公開DBの資料別登録数と各辞書の保留・残件は報告に記録した。 [15時の7辞書進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1500.md)

## 2026年12月27日 14:59 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,134／9,012 | 2,896 | 5,878 |
| 育徳財団本節用集 | 5,663／7,752 | 5,663 | 1,198 |

v112で節用集88〜91コマの18候補を原画像と照合した。「深」「徑」「宦」「擾」「滴」「紫竹」「歯朶」の7見出しを隔離DBに登録し、残る11件は判定の根拠を記録して保留した。 [判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v111-setsuyo-first-20261227.json) [保留の根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v111-setsuyo-first-20261227/review-notes.json)

`scripts/verify-editorial 112 --since 111` は匿名検索7照会と詳細9,951件を17秒で検証した。前版の詳細9,944件はすべて一致し、新規7見出しの出典座標と画面表示を確認した。Dotの公開反映後、15:03 JSTに匿名APIで7見出しすべての検索と詳細が一致した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v112.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v112-20261227.json)

辞林は243コマ左頁まで進み、再撮影分を除いて7,489／32,639候補、照合残25,150候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v112.html)

## 2026年12月27日 14:54 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,134／9,012 | 2,896 | 5,878 |
| 育徳財団本節用集 | 5,656／7,752 | 5,656 | 1,205 |

v111で言海6項目10語義を隔離DBに登録した。「爪」と「詰」は416コマの見出しと語義境界で分離し、「氷」と「氷柱」は417コマの別見出しに戻した。「とかげ」は431コマ右頁末の「其條ヲ」を左頁冒頭の「見ヨ。」につないだ。糠星の本文と別表記も確認した。 [原画像に基づく判定](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-review-v110-genkai-expanded-20261227.json)

`scripts/verify-editorial 111 --since 110` は匿名検索12照会と詳細9,944件を29秒で検証した。前版の詳細9,935件はすべて一致した。旧3 IDの詳細・検索文書・語形は退避先で一致し、匿名APIの旧URLと同音見出しも確認した。公開側では「詰」「氷」「とかげ」「糠星」の原文語義6件と、旧1 IDの匿名応答を確認した。「爪」「氷柱」と対応する旧2 IDは公開反映待ち。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v111.json) [旧IDの照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-archive-audit-v111.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v111-20261227.json)

辞林は243コマ右頁まで進み、再撮影分を除いて7,458／32,639候補、照合残25,181候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v111.html)

## 2026年12月27日 14:43 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,128／9,012 | 2,892 | 5,884 |
| 育徳財団本節用集 | 5,656／7,752 | 5,656 | 1,205 |

v110で32候補を確認し、言海の「獨繭」「瓶」「備後表」など6項目と、節用集の「蟭螟」「接」「匕」「揔」など8見出しを隔離DBに登録した。言海の「瓶」は原文の二義を分けた。細字「元朝」の朱線上の点は独立見出しから除外し、原字や朱線の扱いが未確定の17件を保留した。 [判定と根拠](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v109-20261227/review-notes.json)

`scripts/verify-editorial 110 --since 109` は差分14項目の匿名検索15照会と全詳細9,935件を15秒で検証した。前版の詳細9,921件は一致し、言海の原文語義7件の検索、節用集の見出し8件の出典座標、画面表示も確認した。Dotの公開反映後に、匿名APIで差分14項目の詳細、言海の原文語義7件、節用集の見出し8件が一致した。 [一括検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-combined-verification-v110.json) [公開側の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v110-20261227.json)

辞林は241コマ左頁まで進み、再撮影分を除いて7,444／32,639候補、照合残25,195候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v110.html)

## 2026年12月27日 14:31 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,122／9,012 | 2,886 | 5,890 |
| 育徳財団本節用集 | 5,648／7,752 | 5,648 | 1,214 |

42候補を目視校訂の一括手順で処理した。言海の「泥」「としみ」「二十四孝」と、節用集の「闡」「昭堂」「石竹」など16見出しを追加した。言海の「泥」は二義を分け、「としみ」は語義と用例を区切った。細字の注記など18件を独立見出しの対象から除いた。「とかげ」の続き、別表記の原字など5件は画像と理由を記録して保留した。 [保留の判定記録](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/codex-check-v108-20261227/review-notes.json)

`scripts/verify-editorial 109 --since 108` は追加19項目の匿名検索19件と詳細9,921件を12秒で照合した。画面検証の失敗は0件。公開側でも語義4件、節用集の見出し16件、匿名詳細19件が一致した。言海の出典枠の前回訂正は公開反映待ち。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v109-20261227.json)

辞林は240コマ左頁まで原画像を照合し、再撮影分を除いて7,428／32,639候補、照合残25,211候補。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v109.html)

## 2026年12月27日 14:18 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,119／9,012 | 2,883 | 5,893 |
| 育徳財団本節用集 | 5,632／7,752 | 5,632 | 1,248 |

目視校訂の32判定を一括処理した。言海の「蔓紫」「でくはす」「團栗」「苗代苺」と節用集の7見出しを追加し、節用集の細字など21件を独立見出しの対象から除いた。隔離プレビューの競合は0件。公開側で追加11項目を匿名検索と詳細で照合した。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v108-20261227.json)

言海の既存4項目で、語義・見出し・注記の出典枠26箇所を隔離DBで訂正した。検索文書・検索語形・旧IDの履歴が訂正前と一致することを確認した。公開側では3項目に訂正前の出典枠が残り、「定府」は索引のみ。 [出典枠の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-frame-audit-v108.json) [公開反映用の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-citation-frame-handoff-v108.json)

`scripts/verify-editorial 108 --since 107` は追加・訂正15項目の匿名検索30件と詳細9,902件を20秒で照合した。画面の検証失敗は0件。Metalのキャッシュを再利用して最新版の目視校訂一覧を生成した。この生成で縮小画像の再描画は0件だった。 [目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v108.html)

辞林の原画像照合は239コマ右頁まで。再撮影分を除いて7,359／32,639候補、照合残25,280候補。

## 2026年12月27日 14:02 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,115／9,012 | 2,879 | 5,897 |
| 育徳財団本節用集 | 5,625／7,752 | 5,625 | 1,276 |

目視校訂一覧で判定した26候補を一括検査し、言海の「飛火」「濁醪」「鳥襷」と節用集の8見出しを隔離登録した。「飛火」は火片と瘡の二義を分けた。節用集の細字など15件は独立見出しの対象から除いた。元の判定ファイル、プレビュー、正式な判定表を照合した。 [次の目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v107.html)

`scripts/verify-editorial 107 --since 106` は追加11項目の匿名検索12件と詳細9,891件を18秒で照合した。画面の検証失敗は0件で、前回の詳細9,880件は値が一致した。

14:00 JSTに7辞書の照合済み・公開登録・保留・残件を集計した。辞林は236コマ右頁まで、再撮影分を除いて7,301／32,639候補、照合残25,338候補。 [14時の7辞書の進捗](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1400.md)

14:05 JSTに11項目すべての公開反映を確認した。言海の原文語義4件と節用集の8見出しを匿名検索で照合し、詳細11件は隔離側と一致した。公開DBは623,818件。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v107-20261227.json)

## 2026年12月27日 13:56 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,112／9,012 | 2,876 | 5,900 |
| 育徳財団本節用集 | 5,617／7,752 | 5,617 | 1,299 |

言海390〜413コマの16項目と原文の語義24件を隔離登録した。391コマの「茅」の別名と398コマの「定府」の括弧内の説明は段をまたぐ末尾までつないだ。407コマで「都合」の名詞・副詞を分け、411コマの「傳ふ」は自動詞・他動詞の旧現代語訳と「つたへ」「つたひ」を保持した。 [段をまたぐ出典の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-folded-citations-v106.json)

節用集92〜95コマの12見出しを隔離登録した。「修理亮」「修理進」「式部丞」の縦符号と補った文字の原画像座標を保持した。小字など17件を独立見出しの対象から除き、累計836件。

`scripts/verify-editorial 106 --since 105` は追加28項目の匿名検索49件と詳細9,880件を16秒で照合した。画面検証の失敗は0件で、前回の詳細9,837件は値が一致した。旧ID15件の詳細・検索文書・語形も一致した。言海4項目で細分した出典枠が文字を切る箇所を原画像で見直し、訂正座標を記録した。該当範囲の登録後の座標訂正は保留。 [座標の訂正記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-citation-frame-review-v106.json)

`docs/scan-review.md` の手順で、隔離DBの重複判定を含む[目視校訂一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/scan-review/v106.html)を作成した。次の言海・節用集の26判定を同手順で検査した。

辞林の最新集計は、再撮影分を除いて7,299／32,639候補、残り25,340候補。

13:59 JSTに言海13項目と節用集12見出しの公開反映を確認した。旧ID12件の履歴と匿名詳細37件が隔離側と一致し、「つたへ」「つたひ」も公開検索で確認できた。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v106-20261227.json)

## 2026年12月27日 13:40 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,096／9,012 | 2,863 | 5,916 |
| 育徳財団本節用集 | 5,605／7,752 | 5,605 | 1,328 |

言海331・361〜389コマから21項目、原文の語義と参照記述25件を登録した。331コマの「シルリング」は、別の旧OCRに混じった「錢九厘。」を本文末に戻し、旧ID2件の出典を保持した。386コマでは二つの「給ふ」の語義を分け、既存の現代語訳と「たまは」「たまひ」「たまへ」の検索語形を保持した。388コマ末の「溜」と389コマ頭の「徒目」を分け、見出しと語義の出典を各コマに戻した。 [分割前後の出典の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-shared-legacy-citations-v105.json)

節用集89〜91コマの「民部少輔」「柵木」「薯蕷」を登録した。「民部少輔」は原表記「―少輔」と「民部」の座標で縦符号の補いを確認した。小字の注記など24件を独立見出しの対象から除き、累計819件。登録残1,328件の内訳は校訂段階の保留1,299件、見出し・境界23件、登録後の再保留6件。

`scripts/verify-editorial 105 --since 104` は追加24項目の匿名検索49件と詳細9,837件を13秒で照合した。画面検証の失敗は0件で、前回の詳細9,795件は値が一致した。旧ID18件の詳細・検索文書・語形が公開側の旧記録と一致した。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

Dotが公開反映した言海17項目と節用集3見出しを、匿名詳細34件・旧ID14件とともに照合した。「給ふ」の二項と活用三形を公開検索で確認した。公開DBは623,810件。言海の今回の分割4組は公開反映待ちで、隔離DBと比較した公開未反映の言海候補は233件。 [公開側の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v105-20261227.json) [分割の公開反映待ち一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v105.json)

辞林はDotが234コマ右頁まで原画像を照合した。再撮影分を除いて7,276／32,639候補、残り25,363候補。

## 2026年12月27日 13:20 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,075／9,012 | 2,846 | 5,937 |
| 育徳財団本節用集 | 5,602／7,752 | 5,602 | 1,355 |

言海333〜356コマから38項目・原文の語義と参照記述48件を登録した。334コマの二つの「すがら」は、語義と用例をそれぞれの見出しに結び、旧引用に混じった「數珠」の傍訓は登録済みの「すがり」の出典に結んだ。335コマでは「透綾」の見出しと本文末を同じ項目に戻し、旧OCR二件は両方の詳細と検索語形を保存した。「賺」は333コマ末と334コマ冒頭の出典をつないだ。 [分割した旧引用と照合した出典](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-shared-legacy-citations-v104.json)

節用集85〜89コマから「寄羅美」「讓」「眠藏」「綿蠻」「面展」「明鑒」「珍敷」「且月」「明孔」「三尋木」を追加した。「讓」の「ユヅル」と「眠藏」の「メンザウ」は傍訓でも引ける。細字の注記など12件を独立見出しの対象から除き、累計795件。登録残1,355件の内訳は校訂段階の保留1,326件、見出し・境界23件、登録後の再保留6件。

`scripts/verify-editorial 104 --since 103` で追加48項目の匿名検索82件と詳細9,795件を照合した。辞書画面の読込検証は失敗0件で、前回の詳細9,718件は値が一致した。旧ID29件の詳細・検索文書・語形を公開側の旧記録と照合した。照合時の隔離DBは623,441件、公開DBは623,834件。 [登録と検索の検証記録](evidence/editorial-registration-20261226.json) [公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v104.json)

辞林はDotが232コマ両頁まで原画像を照合した。再撮影分を除いて7,261／32,639候補、残り25,378候補。

13:22 JSTに公開側の言海32項目と節用集10見出しを照合した。旧ID23件の保存内容と匿名の詳細65件が隔離側の記録と一致した。「透綾」の本文末と「賺」の333・334コマの出典を公開側でも確認し、節用集の傍訓「ユヅル」「メンザウ」も検索できた。公開DBは623,821件。 [公開側の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v104-20261227.json)

## 2026年12月27日 13:00 JST

7辞書の公開登録・隔離登録・保留・残件を集計した。辞林は230コマ右頁までの照合で7,240／32,639候補、残り25,399候補。公開には言海33,211索引の語義と節用集6,353件を収録している。 [13時の進捗報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1300.md)

## 2026年12月27日 12:56 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,037／9,012 | 2,814 | 5,975 |
| 育徳財団本節用集 | 5,592／7,752 | 5,592 | 1,377 |

言海310〜332コマから33項目・原文の語義と参照記述48件を登録した。315コマの「省」と「性」を分け、「性」の四義を確認した。同コマの「唱歌」「しやうが」「生薑」も見出しと語義を区切った。「しやうが」の本文「唱歌ニ同ジ。」は登録し、索引の参照先は保留した。320コマでは「鯱」の三義、続く「社長」「社中」を分けた。331コマの「シルリング」は旧引用の帰属を保留した。 [三つの旧OCRの分割記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-three-legacy-groups-v103.json) [保留資料](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v103.json)

節用集82〜85コマから「捧」「叫」「城殿扇」「金鴨」「競殿」「灸治」を追加した。81〜86コマの小字の注記など19件を独立見出しの対象から除き、累計783件。登録残1,377件の内訳は校訂段階の保留1,348件、見出し・境界23件、登録後の再保留6件。

一括検証スクリプトで、隔離DBの再実行時の照合、追加39項目の匿名HTTP検索52件、匿名詳細9,718件の取得が7秒で完了した。辞書画面の読込検証は失敗0件で、前回の詳細9,651件は値が一致した。旧ID28件の詳細・検索文書・検索語形が公開側の旧記録と一致した。照合時の公開DBは623,853件、隔離DBは623,460件。 [公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v103.json) [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

12:59 JSTの公開側照合で、言海30項目と節用集6見出しの反映を確認した。公開DBは623,834件。旧ID25件の保存内容と匿名詳細61件を照合した。今回の公開検索で言海の原文語義4件と節用集の追加見出し6件を確認した。 [公開側の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v103-20261227.json)

## 2026年12月27日 12:39 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 3,004／9,012 | 2,784 | 6,008 |
| 育徳財団本節用集 | 5,586／7,752 | 5,586 | 1,402 |

言海301〜309コマから34項目・原文の語義と参照記述44件を登録した。306コマの「十二單」は装束と草の二義を確認し、「十七史」の旧OCRに混じった草の本文と「夏枯草」の出典を「十二單」に戻した。309コマでは「締まる」の四義を段の折り返しまで照合し、旧OCRに混じった降雪の用例末を「凍む」に戻した。「凍む」の参照記述は索引「こほる」に結んだ。301コマの旧引用が複数項にまたがる2候補は、校訂案と座標を記録して保留した。 [段をまたぐ出典の照合](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-folded-neighbour-citations-v102.json) [保留資料](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v102.json)

節用集80〜81コマから「山梁」「差圖」「簺」「差繩」「鰆」「差寄」「差支」を追加した。「サシヅ」「サイ」「サワラ」「サシヨリ」の傍訓を原画像座標付きで登録した。細字の注記など12件を独立見出しの対象から除外し、累計764件。登録残1,402件の内訳は校訂段階の保留1,373件、見出し・境界23件、登録後の再保留6件。

追加41項目を匿名HTTP検索55件で照合し、辞書画面の読込処理で詳細9,651件を検証した。前回の詳細9,582件は値が一致した。旧ID28件で旧詳細・検索文書・検索語形が公開側の記録と一致した。隔離DBは623,482件、照合時の公開DBは623,867件。隔離側で分割済みの178旧IDは公開反映待ちで、160件は分割先の一部が公開済み。 [公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v102.json) [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

辞林はDotが228コマ右頁まで照合した。再撮影分193候補を除いた照合は7,230／32,639候補、残り25,409候補。従来の候補IDでは7,423／32,832件。

12:43 JSTの公開側照合で、言海27項目と節用集7見出しの反映を確認した。公開DBは623,853件。旧ID21件と匿名詳細56件を照合し、「十二單」の草の語義と「鹽」の第一義で段をまたぐ出典が公開側にも残ることを確認した。節用集は四つの傍訓で検索を確認した。 [公開側の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v102-20261227.json)

## 2026年12月27日 12:15 JST

| 対象 | 隔離DBの登録済み／対象 | 公開DBへの反映を確認した内数 | 隔離DBの登録残 |
|---|---:|---:|---:|
| 言海 | 2,970／9,012 | 2,757 | 6,042 |
| 育徳財団本節用集 | 5,579／7,752 | 5,579 | 1,421 |

言海は268〜298コマで28項目・原文の語義と参照記述33件を登録した。284〜285コマの旧OCRを「曝る」「然る」「笊」に分け、欄外の見出しとページ番号の出典をそれぞれ保存した。276コマで「ざなり」と「鯖」、289コマで「終結」と「祝言」、「終始」と「修辭學」を分けた。旧引用の帰属や原字が残る8候補は、画像座標・旧ID・校訂案を保留資料に記録した。 [284〜285コマの照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-cross-page-partition-v101.json) [保留資料](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v101.json)

節用集79〜80コマで「五月男女」「蒼昊天」「左近衛大將」「左京」「雜熱」を登録した。「左近衛大將」は原画像の傍訓「サコンヱノタイシヤウ」でも検索できる。細字の注記など28件を独立見出しの対象から除き、除外は累計752件。登録残1,421件の内訳は校訂段階の保留1,392件、見出し・境界23件、登録後の再保留6件。

追加33項目を匿名HTTP検索49件で照合した。辞書画面の読込処理では詳細9,582件を検証し、前回の9,529件は値が一致した。保存した言海の旧詳細・検索文書・検索語形20件は公開側の旧データと一致した。隔離DBは623,503件、照合時の公開DBは623,877件。隔離側で分割済みの171旧IDは公開反映待ちで、150件は分割先の一部が公開済み。 [公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v101.json) [登録と検索の検証記録](evidence/editorial-registration-20261226.json)

辞林はDotが226コマ右頁まで照合した。再撮影分193候補を除いた照合は7,222／32,639候補、残り25,417候補。従来の候補IDでは7,415／32,832件。

12:28 JSTの公開側照合で、言海23項目と節用集5見出しの反映を確認した。公開DBは623,867件。旧ID15件の保存内容・公開詳細を照合し、公開検索で「祝言」の第三義、「笊」の本文、「左近衛大將」の傍訓を確認した。284〜285コマの分割先では「然る」と「笊」の語義が公開済み。 [公開側の検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v101-20261227.json)

## 2026年12月27日 12:00 JST

| 原本 | 照合済み／対象 | 公開DBの登録済み／見出し総数 | 保留・残件 |
|---|---|---|---|
| 大日本国語辞典 修訂版 | 画像照合件数は未集計／旧OCR保留15,513件 | 110,362／未確定 | 旧OCR再保留15,165件。見出しの網羅性は未確認 |
| 下學集 | 画像照合件数は未集計／保留1,431領域 | 661／未確定 | 保留1,431領域、小字などの帰属判定4,130領域 |
| 類聚名義抄 | KRMの全10巻の項目を固定版と照合 | 32,607／32,607 | 見出しの未登録0件。抹消4行は別記録 |
| 色葉字類抄 | 画像照合件数は未集計／保留6,742枠 | 191／未確定 | 保留6,742枠と中巻3コマの個別保留8枠。公開翻刻1,260行は別集計 |
| 育徳財団本節用集 | 一次校訂7,752／7,752候補 | 6,335／未確定 | 5,574見出し、傍訓676件、原文語義63件、注記77件を隔離登録。既存の「六親」「治部」「五音」に注記を別途追補。未解決候補は1,454件で、校訂段階の保留1,425件と登録後の再保留6件を含む。注記や重複検出の朱点724件を独立見出しの対象から除外した。文明本の公開翻刻は別版 |
| 辞林 | 224コマ右の抜粋まで。原画像照合7,213／32,639候補。94・134・205コマの再撮影分193件を含む旧候補IDの処理は7,406／32,832 | 33,297／未確定 | 照合残25,426件。26日13:21以降の原画像記録で旧候補778件に保留を含み、未紐付けの見出し候補7,498件中1,023件を保留。207〜208コマの「忘八屋」「愚弟」「細女」の公開登録を、出典と匿名検索で確認した |
| 言海 | 一次校訂9,012／9,012候補 | 索引39,409／39,409、語義付き33,131／39,409 | 校訂段階の保留35件。2,942項目に原文の語義・参照記述3,422件を隔離登録し、登録残は6,070件。隔離DBで既存引用との競合0件 |

隔離DBの追加41項目を匿名HTTP検索52件で確認した。登録済みの計8,516項目は匿名権限で詳細を一括取得した。今回の言海40語義と節用集の追加見出し7件を検索で確認し、合計9,529件と既存「六親」「治部」「五音」を辞書画面の読込処理に通した。前回の詳細9,471件は、ID・語義・出典を含めて値が一致した。公開側の言海2,734件と節用集5,574件は隔離登録の内数。公開側への反映待ちは言海208項目と、節用集の既存60項目への追補。再保留1件の取り下げは公開DBでも確認済み。公開DBは623,877件、隔離DBは623,518件。[隔離登録の検証記録](evidence/editorial-registration-20261226.json)

11:57 JSTに、今回の言海28項目と節用集7見出しの公開反映を照合した。言海の旧ID11件の保存内容と公開詳細を確認した。「幻術」は「妖術ニ同ジ。」で検索でき、「ざ」は259・260コマの出典が公開側にも残った。節用集は傍訓「アブラツキ」から「油盞」を引ける。 259〜260コマの分割先11項目のうち10項目が公開済みで、旧IDの分割反映は待機中。 [11:57の公開側検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v100-20261227.json)

11:31 JSTに、今回の言海23項目と節用集11見出しの公開反映を照合した。言海の旧ID9件の保存内容と公開詳細を確認した。「裾」は原文の「一丈二尺」で検索でき、「水鷄」と「菓子重」は両コマの出典が公開側にも残った。節用集の「テツキ」と「アザミ」でも対応する項目を検索できた。 [11:31の公開側検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v99-20261227.json)

11:05 JSTの追跡確認で、v98の言海23項目と節用集3見出しの公開側の詳細が隔離DBの記録と一致した。言海の旧ID17件で旧詳細・引用・検索語形を照合し、「極（きはむ）」を従来の活用形4件で引けることを確認した。節用集の「五音」の注記は公開反映待ち。 [11:05の公開側検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v98-20261227.json)

10:37 JSTの追跡確認で、v97で登録した言海41項目と節用集5見出しの公開側の詳細が隔離登録の記録と一致した。自動詞と他動詞の「叶」が公開側でも「かなへ」から引ける。公開側の旧ID36件と保存記録も照合した。 [10:37の公開側検証](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-public-confirm-v97-20261227.json)

10時の進捗記録は、公開DBの読み取り時点と辞林の画像照合位置を明記した。[2026年12月27日 10時 JSTの報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1000.md)

11時の進捗記録は、公開DBと隔離DBの登録数、辞林の照合位置を別掲した。[2026年12月27日 11時 JSTの報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1100.md)

12時の進捗記録は、公開DBの収録数と辞林224コマ右までの校訂を集計した。 [2026年12月27日 12時 JSTの報告](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-hourly-report-20261227-1200.md)

辞林216〜220コマでは、Dotが見出しと読みに基づいて結び付けた候補172件を原画像校訂記録と照合した。このうち新候補との対応は131件。同じ候補に重なった2記録は対応件数から除いた。新候補は語義・出典の照合待ちで、照合済みの母数や登録数には加えていない。 [候補の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-jirin-link-audit-v99.json)

Dotの画像記録では、94コマは93コマ、134コマは133コマ、205コマは204コマの再撮影。205コマは両頁の版面を原画像で照合し、付された58候補がすべて204コマの照合記録を参照することを確認した。再撮影分193件は原画像候補の分母と照合済みの件数から除外した。 [205コマの再撮影参照記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/jirin-205-duplicate-20261227.json)

辞林94コマの再撮影記録は、残存する93・94コマの原画像、画像位置の対応表、旧候補一覧と93コマの校訂記録から72件の参照を再作成した。元ファイルのチェックサムは検証記録に残した。 [94コマの再撮影参照記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/jirin-94-duplicate-reference-reconstructed-20261226.json)

節用集は、朱点を伴う既存OCR一致900件、後続の注を切り分けた69件、画像で誤認字を訂正した119件、朱点直下の原画像を典拠とした4,486件を隔離登録した。49〜51コマから「鮡魚」「輈」「準」「難澁」「粮物」など14見出しを朱点と大字の座標付きで追加した。49コマの「―卿」「―丞」「―尉」には、同じ欄の「中務」の出典座標を添えた。58〜60コマから「欵段」「草薙劔」「會紙」など12見出しを追加し、細字の注釈など27件を独立見出しの対象から除外した。58コマの「―允」は上に印刷された「内藏頭」の「内藏」を出典座標付きで補った。60〜63コマから「杵」「悋」「萁」「蒔畫」「瞙」「屎」の6見出しと傍訓4件を登録した。63〜67コマから「髁」「寔」「堅栗」「闕所」「渕」など13見出しと傍訓4件を登録した。67〜71コマから「副參」「物忌」「物詣」「庶幾」など9見出しと傍訓2件を登録した。70〜71コマから「昆元丹」「紺搔」「胡兒子」「射韝」「言便」の5見出しを座標付きで登録し、「五味」「五教」「五音」の細字列挙など35件を独立見出しの対象から除外した。72〜73コマの「莚」「叡覽」「蟬」を追加し、細字の注記など34件を独立見出しの対象から除いた。74〜76コマで「調渡懸」「嘲哢」「手著」「樗」「薊」など11見出しと傍訓「テツキ」「アザミ」を原画像座標付きで追加し、細字など16件を独立見出しの対象から除いた。77〜78コマで「油盞」「青鷺」「相拘」「亭」など7見出しと傍訓「アブラツキ」を追加し、細字の注記など19件を独立見出しの対象から除いた。52コマの「木槿」とその直後の「槿」は別の朱点・座標を確認し、梅の直後の字形は再保留した。54コマの「―亮」は同じ列の「右京」を出典座標付きで補った。12コマの「帶」には原表記「―皮」「―太刀」「―靴」を原画像座標付きで追補済み。見出しや境界の未確定23件、校訂段階の保留1,425件、登録後の再保留6件を合わせ、未解決候補は1,454件。

節用集43コマの既存「叢林」に「叢者聚也僧衆和合」「一木不作林一僧不作衆」を、「龍蹄」に「逸馬ノ異名」を追補した。それぞれ原本の細字列の座標を保持し、注記の原文で匿名検索できることを確認した。

節用集の既存「五音」に72コマ冒頭の「宮土商金角木徵火羽水」と「唇舌牙齒喉」を原本の二列に分けて追補した。71コマの見出し、既存ID、検索語形は保持し、72コマの出典座標を10箇所添えた。匿名検索で見出しと両列の原文を確認済み。 [原画像の証拠と座標](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-setsuyo-goon-canvas-proof-v98.json) [隔離検索の結果](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-setsuyo-goon-http-v98.json)

辞書画面の読み込みでも、出典座標を保持するようにした。「五音」の両列の原文、72コマへのリンク、10箇所の座標が読み込み後も保持されることを確認した。

節用集45コマの既存「津」に「濱」を、46コマの既存「圖書頭」に「秘書監」を追補した。注記の原文と細字列の座標を保持し、匿名検索で確認した。

節用集49コマの既存「内膳正」に細字「唐名尚食」を追補した。右列の「唐名」と左列の「尚食」の座標を保持し、注記の原文で匿名検索を確認した。

節用集49コマの既存「鮡魚」に細字「醫書用之」を、52コマの既存「木工頭」に「工部尚書」を追補した。どちらも右列と左列の座標を保持し、注記の原文で匿名検索できることを確認した。52コマで「助」「允」に続く朱点は、縦符号と細字の関係が確定するまで保留した。

節用集54コマの既存「胡馬」に「二字共唐音」を、「紅調粥」に「正月十五日赤豆粥也」を追補した。細字列の出典座標を保持し、注記の原文で匿名検索できることを確認した。

節用集59コマの既存「琥珀」に「松脂入地千年所化也」と「色如血也」の細字を追補した。原本の列順を照合し、三つの出典座標とともに保存した。注記の原文で匿名検索できることを確認した。

節用集58コマの既存「水雞」に「鳴聲如扣戸也」を追補した。「鳴聲如」と「扣戸也」の列ごとの座標と読む順を保持し、注記の原文で匿名検索できることを確認した。

節用集の既存「塔婆」「太山府君」「大根」に小字の注記を追補した。「塔婆」は「梵語也此翻方墳」までを登録し、「又云」に続く別称の末字を保留した。「大根」は二列の別称「又云芦菔」「又云蘿蔔」とも検索で確認した。

節用集32〜33コマの既存「考妣」「顔回」「金岡」に、原画像の列順と座標付きで注記を3件追補した。「金岡」は「一條院時人也」「姓巨勢氏官至大納言」を登録し、「日本畫工」に続く一字を保留した。

90コマの十二支の欄で「酉」を追加し、誤って「亥」を結び付けていた朱点は同じIDで「戌」に訂正した。以前の「亥」の詳細・引用・検索語形は履歴に保存した。本来の「亥」の朱点は一つ下にあり、既存候補群に対応するIDがないため画像範囲を記録して保留した。この朱点は既存候補7,752件の外数。

84コマの「金輻輪」には小字「太刀」、96コマの「四恩」には小字「國土恩」「父母恩」を注記として追補した。各項のIDと既存引用を保持した。

言海で旧OCR981件のID、詳細、引用、検索語形を保存した。12件は見出し・語義・位置が一致し、803件は原画像から訂正した。166件の旧記録では結合項目や欄外の引用を整理し、対応する372項目を隔離登録した。103コマの自動詞と他動詞の「出（いづ）」を分けた。他動詞から「いだす」へ原文の参照を結んだ。「一向宗」は103コマ末と104コマ冒頭の本文をつなぎ、両コマの出典座標を記録し、公開DBでも照合した。105コマでは「一錢切」と「一千度祓」を切り分け、中段冒頭に続いた補足を「一錢切」に戻した。名詞「いつはり」と自動詞「いつはる」は、同じ活字「僞」から両方を引ける。107コマの「犬狗（いぬ）」と自動詞「寢寐（いぬ）」は品詞と語義を分けた。112コマの「今」は名詞一義と副詞三義を区別した。113コマでは一つの旧OCRに結合されていた「印形」「隱居」「印矩」を個別の見出しに分けた。116コマの「色添」「色玉」「色付」と、119コマの三つの「動」も、見出しと語義を分けて登録した。121コマの「臼齒」と「薄刀」は同じ読み「うすば」から別々に引ける。125コマでは「埋」と「鶉」の境界を確認し、後者の三義を分けた。129コマで「生變」と「生故郷」、133コマで同じ「え」の「枝」「肢」「柄」、141コマで「机」「御舍利」「御職」、155コマで同じ読み「かう」の「香」「孝」「更」を区別した。137コマの「お」は中段冒頭の「ベシ）」まで参照文をつないだ。150〜151コマの「阿蘭陀鶩」は両コマの語義をつなぎ、前項の「叫」と切り分けた。173コマの「叶」は自動詞と他動詞の旧ID、五義の現代語訳と活用表を保持した。共通する活用形「かなへ」で両項を引ける。180コマの「構」は他動詞の規一・規二と名詞を分け、「紙」と「加味」では旧引用の末尾に混じった傍訓を「加味」に戻した。

187コマで「烏豆」「唐墨」「鱲」を個別に登録し、「カラすみ」で「唐墨」と「鱲」を引けることを確認した。188コマの「搦」「ガラム」「伽藍」、191コマの「黄瓜」「舊里」、193コマの「貴君」「菊銘石」も旧OCRから分けた。「ガラム」の参照文は原文を保存し、参照先リンクは保留。198コマの「極・窮・究（きはむ）」は旧現代語義、旧引用、活用形4件を保持した。旧OCRの引用が複数項にまたがる23候補は、校訂案と旧IDを残して保留した。 [旧引用の帰属が未確定の候補](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v98.json)

203コマでは、旧「共同」の引用に挟まれた「裾」の一節を原画像から特定し、「裾」の本文末までをつないだ。「凶年」には次欄の「凶歲。」を戻した。3項目を隔離登録し、関係する旧ID2件の旧詳細・検索文書・語形を保持した。前回の帰属保留23件のうち、この3件の帰属を確定した。 [旧IDと出典の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-reference-search-v99.json)

言海では214コマ末の「水鷄」と222コマ末の「菓子重」を次コマの本文末までつなぎ、両コマの出典座標を残した。224コマの「歡喜天」の傍訓を「歡喜團」の旧OCRから戻し、原本の参照文「聖天ニ同ジ。」を索引IDに結んだ。今回、旧引用の帰属が残った14候補は画像照合案と旧IDを保存した。 [帰属保留の内訳](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v99.json)

259〜260コマの一つの旧OCRを11項目に分けた。「ざ」の本文は260コマ冒頭まで出典をつなぎ、260コマに続く同音の「さ」8項目は品詞と語義ごとに区別した。総数11項目で最初の分割注記にあった同音見出しの数は検証記録で8項目に訂正した。行標と欄外の「さ」2箇所は履歴に保存した。 [分割先と出典の照合記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-phonetic-section-v100.json)

233コマの「けむくだつ」「賢君」「元勳」、238コマの「口碑」「後備」「咖啡」、252コマの囲碁の「劫」と佛經の「劫」を旧OCRから分けた。「幻術」は原本の「妖術ニ同ジ。」を「妖術」の索引IDに結んだ。言海の旧引用の帰属が残る4候補は校訂案と旧IDを保留資料に残した。 [旧引用の帰属保留](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-genkai-unresolved-boundaries-v100.json)

言海は原コマから再翻刻した2,666項目を隔離登録した。114コマ末の「刺蟲」は115コマ冒頭へ続く本文をつなぎ、両コマの出典を六つの座標で保存した。120コマの「うしろめたし」は原文の「見エヌ」を確かめ、旧ID・現代語義・検索語形「うしろめたく」を保持した。「色玉」の「石榴」は傍訓「ザクロ」に基づき参照先を結んだ。121コマの「うたてし」は旧IDと現代語義に加え、「うたてき」「うたてけれ」「うたてく」の検索語形と活用表の出典を保持した。123コマの「打解」、125コマの「うつろふ」、130コマの「敬」は各語義の対応を確認し、現代語訳5件、従来の検索語形8件、旧IDと旧引用を保持した。「うつろふ」の「移ル。」は原本の第一義に戻し、旧版の二義は原本の第二・第三義に移した。141コマの「遲（おそし）」は第一義「速カナラズ。」の句点を復元し、第二義に添う「遲鈍」を別表記として検索できることを確認した。旧版の現代語訳2件と引用4箇所を保持した。「覺（おぼゆ）」「重（おもし）」「限（かぎり）」では旧現代語訳8件と旧検索語形5件を引き継いだ。「雲水」と「奧寄」の旧引用に混じった傍訓は、原画像の列位置を照合してそれぞれ次項「うんぜんつつじ」「應援」に帰属を記録した。157コマの「糀」は「筵」「薦」を原本から確認した。186コマの「辛而」はOCRが落とした「ヤ」を補い、「ヤウヤウ」としたうえで旧現代語訳と旧引用を保持した。109コマの「岩梨」は中段末から下段右端へ続く本文の座標を四つ保存した。110コマの原文にある「いひくろむノ訛。」は「言黒（いひくろむ）」の索引IDに結んだ。95コマの「海髮」は中段末尾から下段冒頭へ続く語義を、四つの引用座標で記録した。「いつ」は副詞「何時」と数詞「五」の項を分け、段をまたぐ用例を副詞に戻した。「一人」は「いちじん」と「いちのひと」を語義で区別した。「粗砥」は語義と別表記を載せ、文様を記す一節の一字を保留した。508コマの「穭・稻孫」は語義と用例を登録し、由来説明の二字を保留した。参照先を確定した項目は累計340件。参照先を保留して原文を登録した項目は累計162件。

「優美」（455232517588955420）の公開側は段の位置を記す注記の訂正待ち。訂正後の注記、出典座標、旧IDの応答を照合した。[注記の訂正記録](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-supplemental-note-v83.json)

「案内状」は87コマ末尾と88コマ冒頭の引用から「事ヲ告ゲ知ラスル書狀。」をつなぎ、88コマの原表記「通牒」でも引ける。「足跡」は77コマの活字見出しの範囲を確認し、「足溜」は同じコマの上下二段に分かれた語義をつないだ。

言海の索引付き旧OCR32項目を原画像で再確認し、別の38項目へ語義を戻した。217コマは「雲形」と「蜘切丸」に分け、欄外の柱は旧引用の履歴に保存した。334コマは数珠の「すがり」と虫名「蜾蠃」を分け、「菅拔」に誤って付いた末尾を数珠の「すがり」に戻した。名前、旧ID、出典と原語義からの検索を隔離DBで確認した。

言海の隔離DBで既存引用との競合は0件。登録残6,070件の内訳は本文・語義境界の確認残6,035件と校訂段階の保留35件。隔離側で分割した166件の旧IDを公開DBで照合した。公開DBに旧IDが残る166件のうち、144件は分割先の一部が公開済み、22件は分割先も反映待ち。旧詳細・検索文書・検索語形は166件すべてで隔離側の保存記録と一致した。旧IDと分割先の一覧を共有する。[公開反映の残件一覧](/Users/dkc/Sites/Src/kojimaru/.runtime/dictionary-editorial-20261220/codex-registration-public-partition-queue-v100.json) 旧索引付きの「雲形」と数珠の「すがり」の訂正も反映待ち。

節用集の画像位置の未解決は0件。27コマでは一本の縦符号で「大藏」を繰り返す「―卿」「―大輔」「―少輔」を、原表記と補う二字の座標付きで登録した。22コマの既存「治部」には、独立した朱点がない「――卿」「――丞」を原画像の位置付きで追補した。両注記と「治部」での匿名検索を確認した。候補の登録済み件数は既存項目への追補分を含まない。

言海の公開側で、83コマの「あひどの」「無間」には新しい語義が入り、旧ID 693143885695263755 と 733092580270715527 は残っている。「あひでん」（885754110811375388）と「相共」（916763461776555524）は索引だけの状態。旧引用を両項目に配分した隔離側の検証記録に基づき、公開側で分割の残りを確認する。

公開側の言海「鹽竈」の第二義「みぢんこ」と「しほで」の注「鞖」は、Dotによる訂正後の詳細が隔離DBと一致することを匿名APIで確認した。

節用集8コマの既存「六親」（48869503935315645）には「父母兄弟」「妻子」を原本の列ごとの座標付きで追補した。「父母兄弟妻子」での匿名検索を確認した。小字に付く六つの朱点は前回の除外分に含まれる。公開側は追補待ち。「地獄」「畜生」の既存登録は、「六道」の列挙内にあることと両方の朱点・座標を確認し、対応を証拠に追記した。

## 隔離登録の再実行

Pillowを使える既存のOCR環境で `scripts.prepare_editorial_registration` を実行する。Dotの原画像切り出しの所在を `--dot`、判定表の保存先を `--output` で渡す。判定表には16,764候補それぞれの出典・保留理由を記録する。

`scripts.stage_editorial_registration` は辞書DBを複製したネットワーク隔離コンテナ内の `kojimaru_editorial_qa` に接続する。判定表と `--sha256` を渡して競合を確認し、`--apply` で登録と検証を1トランザクションで行う。追補には直前の登録・詳細のハッシュが必要で、傍訓のv31はv29、語義・注記のv32はv31までの隔離登録を前提とする。同じ判定表で再実行すると、登録済みの項目と出典を照合する。`scripts.check_editorial_registration_http` には判定表とDBの登録記録を渡し、同じコンテナのネットワーク内にあるPostgRESTへ匿名検索を実行する。今回の全件確認も `--workers 1` で実行した。

既存の「六親」「治部」「五音」の追補は、各項目の原画像証拠と対応する判定表を `scripts.stage_setsuyo_baseline_annotation` に渡して再実行できる。原本確認は Pillow のある環境で `--verify-images` を実行し、保存した確認結果のSHA-256を指定して隔離DBへ取り込む。「五音」の証拠には見出しと続きのコマの画像をそれぞれ指定し、細字の原文を原本の二列ごとに保持する。判定表の7,752候補とは別に既存IDの更新を照合する。

### 追補時の匿名検索を差分に絞る

隔離DBで前回の匿名検索が成功していれば、`--since` に前回の判定表とDBの登録記録を渡す。v99の追加43項目は、匿名検索68件で確認できた。

```sh
base=.runtime/dictionary-editorial-20261220/codex-registration
python -m scripts.check_editorial_registration_http \
  "$base-plan-v99.jsonl" "$base-replayed-v99.json" \
  --since "$base-plan-v98.jsonl" "$base-replayed-v98.json" --workers 1
```

新規登録、判定表や詳細が変わった項目、分割を共有する項目を照合し、新たな取り下げ・見出し対象外の候補が非表示かも確認する。出力の `scope` が `changes` のとき、`expected_entries` と `found_entries` は今回の検証対象だけを数える。`total_entries` は登録総数。変更のない項目の検索結果に生じた退行は検出できない。初回や検索仕様の変更後、全件の検証記録を作るときは `--since` を省く。

DB登録前後の照合では同一トランザクション内で PostgreSQL の行バージョンを比較する。対象外の既存行は同じ内容で上書きしても変更として扱う。
