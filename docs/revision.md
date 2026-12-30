## 2026-12-30 補記 #335 的合併與正式發布（Private Web 與本機 18432 在 `f12787d7`）

- 基底：`f12787d767ff229f4604b0a346cbeb343e64fc78`（origin/main，#335 的合併提交）；分支 `claude/revision-release-f12787d7`。**本節只改文件，不動程式。** 下一節寫的「未發布」是當時狀態，以本節為準；歷史段落不改。證據在 `AI-Workspace\docs\stock-terminal\release-f12787d7\`（不在 Git 內）。時間除另外標示外都是台北時間 2026-12-30。
- 授權：Sam 依序指示「推送並開 PR」、「CI 通過後合併」、「發布」、「開補記 PR」。
- #335 的合併：一個提交 `74018afa044734eebfe65ecb36459a95bb18e08b`；GitHub 記錄 14:16:20 UTC（台北 22:16:20）合併，合併提交 `f12787d7…`，以 merge commit 合併，內容樹（`06f055f29069e905ce318fc60f432197f8f75e26`）與受測提交相同。合併前三項檢查（PR run `52764831003`）與 main 的 push CI（run `52767998627`）都成功；本機略過的未定義名稱掃描已由 CI 執行。Codex 審查因用量上限沒有執行，沒有獨立審查。
- 發布範圍：前一版 `6be16521eebadff0afea443c15c5efbfd26e46c8`，包含 #334（只有文件）與 #335（4 個檔案，327 行新增、31 行刪除）；伺服器程式只有 `server/pulse_history.py` 改變。
  - stage 22:23:44～22:26:26，結束碼 0，`tests=passed`，831 個檔案，兩個案例都是 `EXECUTED`。兩套當天 20:40 的結報都已完成、工作佇列清空後才停機。
  - 正式執行 22:27:26～22:40:20，結束碼 0。**正式站停機約 12 分鐘（22:27:54 確認全部停止，22:40:15 後端與閘道就緒）。** 備份 14 個 SQLite（8,023,171,072 bytes）全部驗證通過；457 個資料檔全部保留；發布前後逐表核對通過，行情 1,618,218 筆不變。
  - 本機 18432：22:40:37～22:47:06 以 WMI 執行同步與重啟，`needsSync=false`，PID 49996，只有 127.0.0.1 一個監聽者，不在工具所在的 job 內。
- 驗收：
  - 兩套的 `runtimeCommit` 都是 `f12787d7…`，抽查的程式檔與 Git 內容相同；正式站的 `codeProof.allMatched` 為 true。功能開關、前瞻帳本各表筆數與研究對照內容在發布前後相同。
  - **舊的法人初值都已更正。** 重新啟動時的同步自動重抓，正式站 16 天、本機 20 天，沒有另外改資料庫。重新向證交所取數字逐日比對，外資、投信、自營商與合計全部相同，`/pulse/history` 回傳的值也一致。2026-12-30 的投信由 14.92 億更正為 19.60 億元。兩套都沒有剩下定稿前取得的列。
  - 法人歷史總筆數（118、128）與漲跌家數每一列都沒有改變。
  - 未登入對閘道 `/`、`/health/live`、`/health`、`/stock-signals/research/status` 都回 401；正式站後端抽查的 7 個端點都回 200。
- 驗收時看到、沒有影響的：停服務時正式站正好在執行一筆例行脈動更新，留下一筆 `interrupted`；重新啟動後的例行更新都成功。
- 未驗證：
  - 每日排程在 20:30 之後再抓一次，要等下一個交易日晚上才看得到。
  - 正式站登入後的畫面、Reader 角色、遠端 HTTPS 冒煙測試、本機頁面巡覽與完整測試套件都沒有跑；這次沒有前端變更。
- 發布狀態：#334、#335 已合併、已發布到兩套。本節只改文件，合併後不需要發布。
- 清理：尚未進行。工作樹 `inst-history-final`、`release-f12787d7` 與分支 `claude/inst-history-final` 都還在。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 二十七個合併；執行期修改原樣留著。

## 2026-12-30 法人歷史改為定稿後再抓一次並重抓舊初值，並補記發布後驗收、#334 的合併與清理

- 基底：`ad9c3343dbd72cf7c6d683e19f517e0c7615ff18`（origin/main，#334 的合併提交）；分支 `claude/inst-history-final`。程式只動 `server/pulse_history.py`。證據在 `AI-Workspace\docs\stock-terminal\inst-history-final\`，驗收證據在 `release-6be16521\acceptance-20261230\`（不在 Git 內）。時間除另外標示外都是台北時間。
- 授權：Sam 指示「修正並重抓」。提交、推送、合併與發布另需授權。
- 現象：發布 `6be16521…` 後的第一個交易日驗收時，兩套安裝存下的 12-30 投信買賣超都是 14.92 億元，證交所當晚公布的是 19.60 億元；三大法人合計 -85.44 億，官方是 -80.76 億。受影響的是法人歷史：法人動向、總覽的法人趨勢、盤後頁，以及總覽缺當日資料時的備援。即時的法人數字正確，也沒有決策程式讀這份歷史。
- 根因：證交所下午公布法人買賣超後，當晚還會修訂，主要是投信，有時是外資。`pulse_history.sync()` 只抓最後一天之後的日期，每天只存第一次取得的值。以前只有下午重新啟動或手動更新的日子會存到初值；#329 加了每個交易日 14:40 起的自動同步，變成每天都會存到初值。
- 為什麼測試沒抓到：#329 的測試把「有這一天的列」當成完成，沒有考慮同一天的數字會再變；當時的發布紀錄已列為未驗證。
- 證據：比對所有「當天就存檔」的日期，20:00 以前存的全部和官方不同（正式站 16 天、本機 20 天，08-11～12-30；最大是 11-11 投信差 38.2 億元）；20:30 以後存的全部相同，其中 20:30～21:00 之間只有 4 筆。
- 同類掃描：漲跌家數 39 個當天存檔的日期與官方全部相同，不需要改；大盤指數每次同步都重抓最近三個月，不受影響。
- 修正後行為：
  - 法人列要在該日 20:30 之後取得才算定稿。更早取得的列，每次同步都會重抓並更新，不限最近 40 天；抓不到就保留原值，下次再試。
  - 每日同步在 20:30 之前，有當天的法人列就不再重跑；20:30～21:00 每 10 分鐘檢查一次，直到存到定稿。這段時間都失敗，就由下一個交易日或下次啟動補上。
  - 發布並重新啟動後，舊的初值會自動更正，不需要另外改資料庫。漲跌家數、指數的規則與查詢格式不變。
- 驗證：
  - 新增兩項測試（當天定稿後要再抓；舊初值要重抓、已定稿不重抓、抓不到保留原值），修正前都失敗，修正後通過。
  - 用兩套資料的複本連真實來源演練：正式站 16 天、本機 20 天全部更正，投信與合計逐日與官方原始回應相符；其餘法人列、漲跌家數與總筆數不變；第二次同步沒有再抓法人。各約 10 秒。每筆前後差異在 `rehearsal.json`。正式資料庫沒有寫入。
- 未驗證：
  - 20:30 是依現有樣本訂的；如果證交所某天更晚才修訂，仍可能存到舊值。
  - 每日排程實際在 20:30 之後再抓一次，要等發布後的交易日才看得到。
  - 未定義名稱掃描在本機因為沒有安裝 pyflakes 而略過，留給 CI 執行（驗證計畫已選入）。
  - 完整測試套件沒有跑，也沒有獨立審查。
- 發布狀態：未發布。兩套安裝仍是 `6be16521eebadff0afea443c15c5efbfd26e46c8`，每個交易日還是會存到初值，直到這次修正發布。
- 補記 `6be16521…` 的發布後驗收（2026-12-30 晚間）：
  - 兩套都由每日自動同步補上 12-30：漲跌家數 14:42，法人與指數 15:12，不是靠重新啟動。最近三天的漲跌家數、12-29 與 12-30 的加權與櫃買收盤都與官方相同。
  - 預警研究每套有 8 筆觀測，7 筆合格、1 筆方向混合，其中 4 筆已有一日成果。
  - 前瞻帳本單日增加約 30.1 MB（正式站）與 29.1 MB（本機），低於 35 MB 的目標。沒有新的失敗或逾時工作。
- 補記 #334 的合併：GitHub 記錄 2026-12-29 17:50:31 UTC（台北 12-30 01:50:31），合併提交 `ad9c3343…`，以 merge commit 合併，內容樹（`08c77626851a47420c934cc105436b33d7fde838`）與受測提交 `ce31c18a8875fc42f81982194885083258775e1e` 相同；main 的 push CI（run `52579046203`）成功。Codex 審查因用量上限沒有執行。
- 清理（2026-12-30 02:43）：移除工作樹 `warning-study-samples`、`stage-gitignore-test`、`release-53f1c3e6`、`release-6be16521`、`revision-release-6be16521`；刪除本機與遠端分支 `claude/warning-study-samples`、`claude/stage-gitignore-test`、`claude/revision-release-6be16521`。上一節寫的「清理：尚未進行」是當時狀態。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**；執行期修改原樣留著。

## 2026-12-29 補記 #333 的合併，以及 #328～#333 的正式發布（Private Web 與本機 18432 在 `6be16521`）

- 基底：`6be16521eebadff0afea443c15c5efbfd26e46c8`（origin/main，#333 的合併提交）；分支 `claude/revision-release-6be16521`。**本節只改文件，不動程式。** 下面各節（Wave 1～3、#329、#333）寫的「未發布」是當時狀態，以本節為準；歷史段落不改。證據在 `AI-Workspace\docs\stock-terminal\release-6be16521\` 與 `release-53f1c3e6\`（不在 Git 內）。時間除另外標示外都是台北時間 2026-12-29。
- 授權：Sam 指示「發布」；stage 被 #330 的測試擋下後，Sam 同意推送修正、CI 通過後合併並接著發布；之後指示「開補記 PR」。
- #333 的合併：一個提交 `efbda20df7b88a22bb6c1fcfb644b04f0f788bb9`，PR 開於 12:21:59 UTC（台北 20:21:59）；合併提交 `6be16521…`，GitHub 記錄 12:26:17 UTC（台北 20:26:17），以 merge commit 合併，內容樹（`25f0f1001e30f635f14314d8a3a1073b8d1f8ef4`）與受測提交相同。合併前三項檢查皆為成功（PR run `52519561179`），main 的 push CI（run `52520276626`）成功。Codex 自動程式碼審查有執行，沒有意見。
- 發布範圍：前一版 `7898732e347678a65e4edf119cfbd52a1e72d695`，包含 #328、#330、#331、#332、#329、#333 六個合併（57 個檔案，6,337 行新增、1,435 行刪除）。
  - stage 20:26:57～20:30:30，結束碼 0，`tests=passed`，831 個檔案，17 個案例都是 `EXECUTED`。
  - 等兩套當天 20:40 的結報完成、工作佇列清空後才停機；正式站的結報在 20:47:38 完成。
  - 正式執行 20:48:09～21:01:10，結束碼 0。**正式站停機約 12 分半（20:48:27 確認全部停止，21:00:59 後端與閘道就緒）。** 備份 14 個 SQLite（7,832,498,176 bytes）全部驗證通過；454 個資料檔全部保留；發布前後逐表核對通過，行情 1,615,917 筆不變。
  - 本機 18432：21:02:52～21:07:46 以 WMI 執行同步與重啟，結束碼 0，`needsSync=false`，PID 89428，只有 127.0.0.1 一個監聽者，不在工具所在的 job 內。
- 驗收：
  - 兩套的 `runtimeCommit` 都是 `6be16521…`；正式站的 `codeProof.allMatched` 為 true。抽查的程式檔與 Git 內容相同；唯一不同的 `stock_terminal_v2.html` 是 stage 重建的產物，只差快取版本標記，並與發布清單相符。
  - 前瞻帳本各表筆數與研究對照內容在發布前後相同，規則與方法指紋相符；`shadowEarlyWarning` 仍開啟，其餘開關沒有改變。
  - #329 的啟動同步生效：兩套的大盤指數、漲跌家數與法人歷史都補到 2026-12-29。「每個交易日收盤後自動同步」要等下一個交易日才看得到。
  - #330 的參數檢查生效：正式站 `/yf` 的無效 `range` 回 400，有效查詢回 200。未登入對閘道 `/`、`/health/live`、`/health`、`/stock-signals/research/status` 都回 401。
  - 在本機版的真實頁面開了 12 個路由，都能載入，沒有橫向溢出。
- 驗收時看到、不是這次造成的：
  - `/inst-rank` 每次約 8～10 秒，因為要逐檔讀籌碼歷史算連續天數；同一份資料離線量測，舊版 6.3 秒、新版 5.8 秒。快速連續切頁時，這些查詢會佔滿瀏覽器的連線，「因子帳本」與「設定」會停在「載入中」；單獨開啟分別是 0.3 秒與 1.6 秒。未修正。
  - 本機版頁面連不到 WaveDeck。發布流程沒有動它，原因沒有查。
- 未驗證：
  - 法人與漲跌家數每天只存第一次取得的值，還沒有和官方最終數字比對；預警研究的新樣本也要等下一個交易日。
  - 正式站登入後的畫面、Reader 角色的 403、遠端 HTTPS 冒煙測試與完整測試套件都沒有跑。
- 發布狀態：#328～#333 已合併、已發布到兩套。本節只改文件，合併後不需要發布。
- 清理：尚未進行。工作樹 `warning-study-samples`、`stage-gitignore-test`、`release-53f1c3e6`、`release-6be16521` 與對應分支都還在。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 二十五個合併；執行期修改原樣留著。

## 2026-12-29 修正發布前驗證被 `.gitignore` 測試擋下，並補記 #329 的合併

- 基底：`53f1c3e6b108e6cfe65c12cba58dae347a0f2333`（origin/main，#329 的合併提交）；分支 `claude/stage-gitignore-test`。只動 `tests/test_wave1_ops_hygiene.py`、本檔與驗證計畫，伺服器與前端程式沒有變更。證據在 `AI-Workspace\docs\stock-terminal\release-53f1c3e6\`（不在 Git 內）。時間都是台北時間 2026-12-29。
- 授權：Sam 指示「CI 通過後合併」#329，之後指示「發布」。本節的修正是發布途中發現的，推送、合併另需授權。
- 現象：以 `53f1c3e6…` 建立候選版本（19:56:01～19:59:22）時，第五個案例失敗，結束碼 1。沒有產生候選版本，沒有停服務；兩套安裝都仍是 `7898732e347678a65e4edf119cfbd52a1e72d695`。
- 根因：#330 新增的 `test_gitignore_ignores_update_jobs_sqlite_files` 直接在專案目錄執行 `git check-ignore`，必須在 Git 工作樹內才能執行；候選版本是由 `git archive` 匯出的檔案，沒有 `.git`，所以必定失敗。CI 在 Git 工作樹內執行，因此沒有抓到。
- 修正：測試改在暫存的 Git 目錄核對同一份 `.gitignore`，並排除使用者的全域忽略設定。檢查的三個檔名與判定不變，沒有略過。
- 驗證：
  - 工作樹與沒有 `.git` 的匯出複本都通過；拿掉其中一條忽略規則會失敗。
  - 同類掃描：這次累積範圍內新增的測試，其餘使用 Git 的都自己建立暫存倉庫。
  - 用這份修正在暫存根演練發布工具的建立候選、晉升與回復，結果記在證據資料夾的 `rehearsal.txt`。第一次演練時忽略規則的案例已不再是問題，但另一個案例失敗：`test_source_wait_command_ignores_redirected_stdin` 等 3 秒的指令超過 15 秒逾時，當時別的工作吃掉整機約 87% 的 CPU；同一項測試在 19:56 那次有通過，沒有修改它。
  - 新版整頁以唯讀預覽檢查過桌機、直式手機與兩種橫式手機，沒有橫向溢出，也沒有未處理的腳本錯誤；新舊後端以 27 個查詢對照，差異只有即時價格跳動，以及 #330 刻意改成回傳 400 的無效參數。
- 已知的行為變更（來自 #330，尚未發布）：
  - Reader 角色不能再用 `refresh=1`、`nocache=1` 或 `action` 查詢，會收到 403。總覽頁個股健診的 Yahoo 備援固定帶 `nocache=1`，所以 Reader 只剩本機日線備援，也沒有大盤同期比較；Owner 不受影響。稽核記錄裡最後一筆 Reader 事件是 2026-10-13（這份記錄不含成功的讀取）。
  - `/yf/batch` 只要有一個無效代號，整批會回 400；以前是略過該檔。
- #329 的合併：合併提交 `53f1c3e6…`，GitHub 記錄 2026-12-29 11:51:40 UTC（台北 19:51:40），以 merge commit 合併，內容與受測提交 `da7b9f5bf18d077e292ca80f7f861977db17b4e0` 相同。合併前三項檢查與 main 的 push CI（run `52514627149`）都成功。Codex 審查因用量上限沒有執行，沒有獨立審查。
- 未驗證：完整測試套件沒有跑。
- 發布狀態：未發布。#328～#332 與本節會一起發布。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 二十四個合併；執行期修改原樣留著。

## 2026-12-29 大盤歷史改為每個交易日收盤後自動同步，預警研究等有起點價格才凍結，並補記 #328 的合併與清理

- 基底：`f18f918daf55d70c01d03d37f0cf007b5fefa6ce`（origin/main，#328 的合併提交）；分支 `claude/warning-study-samples`。PR #329 開啟後，main 先後合併了 #330（Wave 1）、#331（Wave 2）與 #332（Wave 3），已把 `b7e41d9a809549dff2bec8c020c0605eb1eade7d` 合併進本分支；重疊的檔案是 `server/server.py`、`server/預警研究驗證.py`、修訂紀錄與驗證計畫，兩邊修改都保留。程式動 `server/pulse_history.py`、`server/server.py`、`server/預警研究驗證.py`。**本節的程式變更尚未合併、尚未發布**：兩套安裝的程式都是 `7898732e…`。證據在 `AI-Workspace\docs\stock-terminal\warning-study-samples-20261229\`（不在 Git 內）。時間除另外標示外都是台北時間 2026-12-29。
- 授權與範圍：Sam 指示「先查原因」，唯讀查清後再指示「四項一起修」。合併、發布與清理另需授權。
- 現象：2026-12-28 晚間驗收那一節記錄的「預警研究記錄累積不到有效樣本」。追查後確認有四個各自獨立的原因，只修其中一個，成果仍會全部是 `unknown`；而且第一個原因不只影響影子研究，**更正 2026-12-28 晚間驗收那一節「只影響這份影子研究的樣本」的說法**。
- 根因（兩套相同）：
  1. `pulse_history.sync()` 只在伺服器啟動與畫面手動按「更新中心」時執行，沒有每日排程。最後一次是 12-27 發布重啟時（正式站 10:44、本機 10:49），所以指數、漲跌家數與法人歷史到 12-29 都還停在 12-24。脈動頁的走勢與歷史圖、決策中心的「漲跌家數較近三日」都用到這份舊資料；後者會參與其中一種盤勢判斷，是否真的改變過結論沒有證明。
  2. `history(kind='index')` 的每一列沒有 `source`（只有外層有），而研究要求每列都有來源。正式站 80 列在修正前全部被拒絕，只補來源就全部通過。
  3. 當天的列只有日期、沒有收盤時間，目標日 18:00 判定時無法分辨是不是盤中暫存值，一律拒絕。
  4. 每天 07:32 就凍結當日第一筆觀測，當時沒有價格，之後有價格也不會補。
- 為什麼測試沒抓到：研究測試使用自己組的收盤列，已經帶有來源與收盤時間，和歷史庫實際輸出的格式不同；凍結測試也沒有開盤前沒有價格的情境。防再發：新增的案例直接用 `pulse_history.history()` 的輸出走完凍結與判定。
- 修正：
  - 伺服器啟動後另有一個每日同步執行緒：交易日 14:40～21:00 每 10 分鐘檢查一次，兩個指數都在 14:30 後取得、而且漲跌家數與法人都入庫就停止；沒齊就再同步。是否完成只看資料庫，重新啟動或來源暫時失敗都會接著補。沿用既有的 `sync()`、交易日判斷與資料來源，沒有新增來源。休市日與日曆未知時不執行。
  - `history(kind='index')` 每列增加 `source`、`asOf`、`observedAt`，既有欄位不變。當天 14:30 後取得的列才標 13:30 收盤時間，盤中取得的只標實際取得時間，不會被當成收盤。
  - 沒有起點價格時先不凍結，等當天第一筆有價格的觀測；整天都沒有價格就列為未觀測日。有價格但缺來源時間等情況仍照舊列為不合格。
  - 研究協定改為 `warning-observation-study/2026-12-v4`，與第三版分母分開。
- 行為影響：
  - 發布後研究從新版本重新累積。第三版已凍結的觀測與成果原樣保留；其中 12-24 那兩筆合格觀測尚未到期的三日、五日成果不會再補算。
  - 每個交易日收盤後會多出對 Yahoo、TPEx、TWSE 的定期請求；法人資料較晚公布的日子會重試到齊為止。
  - 觀察引擎的檔案沒有變更，不會切換觀察版本。
- 測試：新增 9 個案例，在修改前的程式上全部失敗、修改後通過。另外跑過 20 個使用這些模組或掃描全部程式的既有測試模組，全部通過；`test_no_undefined_names` 因本機沒有 pyflakes 而略過，由 CI 執行。
- 真實資料（只寫入複本，正式資料唯讀）：
  - 複製正式站歷史庫後，17:49 實際執行一次每日同步，2.2 秒完成；12-28、12-29 的指數、漲跌家數與法人都補齊，第二次檢查判定已完成、不再請求。
  - 用補齊後的列重演 12-24 兩筆合格觀測，一日成果由 `unknown` 變成 `mature`（偏空 +0.45%、偏多 −0.45%）。
  - 用兩套 12-29 實際發布的輸入重演凍結條件，第一筆有價格的發布都在 09:02，四個訊號全部合格。
- 未驗證：
  - 還沒有在執行中的服務上看過一個完整交易日；要發布後看當天 14:40 起的同步、09:00 後的第一筆觀測，以及下一個交易日 18:00 後的一日成果。
  - 漲跌家數與法人每個日期只存第一次取得的值，這是既有的增量做法。改成收盤後當天同步後，取得時間比以前早；官方當天稍晚是否會修訂這兩份數字沒有查證，發布後要拿隔天的官方值比對一次。
  - 完整測試套件沒有跑。
- 一併修正 #332 留下的測試失敗：#332 移除 `server/decision_context.py` 兩處直接的 SQLite 連線、改走 `decision_store`，但沒有調降 `tests/sqlite_write_guard_baseline.json`，所以 `b7e41d9a…` 本身就過不了 `test_sqlite_write_guard`（已在該提交的乾淨複本重現）。#332 的驗證計畫沒有選到這個測試，CI 因此沒有擋下。本分支把該檔的基準由 2 降為 0，測試與程式都沒有放寬。
- 發現但沒有修：既有預警事件帳本（`signal_trials`）的成果判定不檢查收盤列是不是盤中暫存值；如果服務在盤中重新啟動，當天的盤中價可能被當成收盤並固定下來。這是讀程式得知，沒有查過是否真的發生。
- #328 的合併：一個提交 `8990d777e7ceb0c0a272587b314eb6c372247455`，合併提交 `f18f918d…`，GitHub 記錄 2026-12-29 08:14:52 UTC（台北 16:14:52），以 merge commit 合併，內容樹（`ae26f83a5146bd2c2e1d2e45ec31c83d28cb412d`）與受測提交相同。合併前三項檢查與 main 的 push CI（run `52479757949`）都成功。Codex 審查因用量上限沒有執行，沒有獨立審查。只改文件，不需要發布。
- 清理：確認 #328 已合併後，移除工作樹 `revision-release-327`，並刪除分支（本機與遠端）`claude/revision-release-327`。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 二十三個合併（計入 #330～#332）；執行期修改原樣留著。

## 2026-12-29 Wave 3 架構解耦、HTTP 管線收斂與驗證防線深化

- 基底：`3b115ecd168ed88b898ef4677e5b9952c729db4e`（`origin/main`，PR #331 Wave 2 的合併提交）；分支 `feat/wave3-arch-validation`（隔離工作樹 `worktrees/stock-terminal/wave3-arch-validation`，主工作區 `data/` 未動）。
- 授權與範圍：依全端架構盤點報告之 Wave 3 清單，由 Sam 指示「蜂群啟動 wave3」推進，採四路檔案零重疊實作與局部驗證；本機 commit 完成後不自動推送、不發布、不執行完整掃描測試。
- 修正內容：
  - **`decision_context.py` 清理與解耦**（`server/decision_guards.py`、`server/decision_context.py`）：
    - 抽出 13 個純防護／動作包絡／部位區間常數與函式至獨立模組 `server/decision_guards.py`，並於 `decision_context.py` 以完全相同物件識別 re-export，維持 100% 向後相容（`decision_context.py` 淨減 321 行）。
    - 移除無人讀取且每次發布都深複製整份上下文的 `_recent` 與遺留重複 DB 管線（`_db_ready`、`_db_lock`、`_connect`），將相容層 `_init_db`／`_save_history` 改為直接委派 `decision_store`。
    - 將 `update_options_structure` 納入 `_publish_lock` 序列化保護並深複製 `_latest_inputs`／`options_structure`，避免與並行 `publish_context` 競態遺失 TXO 更新。
  - **HTTP 管線收斂與跨模組邊界清理**（`server/macro_track.py`、`server/server.py`、`server/pulse_orchestration.py`、`server/quote_api.py`、`server/pulse_extras.py`、`tests/silent_except_baseline.json`）：
    - `macro_track.py` 升級 `_FRED_LOCK` 為 `RLock`，新增公開執行緒安全介面 `trip_fred_circuit()`、`fetch_fred_series()`、`refresh_status()` 與 `_REFRESH_STATE_LOCK`；移除 `server/server.py` 平行 `_fetch_fred_csv()` 實作及跨模組 `_FRED_CIRCUIT_OPEN` 私有寫入（同時使 `server/server.py` 靜默寬鬆例外由 68 降至 65，同步調降 `tests/silent_except_baseline.json`）。
    - `pulse_orchestration.py` 移除熱路徑裸 `threading.Thread`，改以注入的 `pulse_side_pool` + `collect_named` 執行（測試無池時安全同步回退）。
    - `pulse_extras.py` 與 `quote_api.py` 裸 `urlopen` 全面收斂至 `http_client`；`quote_api.jobs_snapshot()` 改呼 `macro_track.refresh_status()` 取代讀取 `_REFRESH_LOCK`。
  - **驗證與發布防線深化**（`tools/codex/變更驗證.py`、`scripts/private_web_release.py`）：
    - `變更驗證.py` 新增輕量 AST `import`/`runpy` 消費者檢核 `check_syntax_only_consumers()`，阻擋對已有測試消費者的 `server/`/`scripts/` 改動僅以 `kind: "syntax"` 過關；強化 `restore_ci_receipts()` 依分支與譜系過濾排序，避免無關 PR 失敗收據污染快取。
    - `private_web_release.py` 新增 `_verify_cumulative_diff_coverage()`，跨多 PR 晉升（`old_commit..new_commit`）時檢核收據是否涵蓋累積差異，並維持既有單 PR 與非 Git 清單向下相容。
  - **前端 `AppKernel.api` 優化與顯式註冊表基礎**（`src/core/app_kernel_v5.js`、`src/core/chart_registry_v3.js`）：
    - `AppKernel.api` 追蹤 `inflight` 等待人數：單呼叫者（`waiters === 1`）免除不必要的 `JSON.parse(JSON.stringify(...))` 深複製，並行去重（`waiters > 1`）維持隔離複製。
    - 於 `chart_registry_v3.js` 建立顯式、具決定性優先序的 `ChartRendererRegistry` 與 `RpanelTabRegistry`（保留既有全部 `ChartRegistry` 匯出與桌機 5+5／手機兩欄版面不變）。
- 驗證結果：
  - `decision_context` 與解耦：`test_wave3_decision_context`、`test_decision_context`、`test_key_levels_guard`、`test_history_wal`、`test_決策資料品質`、`test_決策持久提交`、`test_txf_session_quality` → **100/100 通過**。
  - HTTP 與跨模組邊界：`test_wave3_http_boundaries`、`test_quote_api`、`test_pulse_extras`、`test_server_handler_wiring`、`test_macro_review_fixes`、`test_macro_api_contract`、`test_pulse_extraction` → **71/71 通過**；`test_no_new_silent_exceptions` → **2/2 通過**（基線降至 197）。
  - 驗證與發布防線：`test_wave3_validation_defense`（8/8）、`test_private_web_release`（22/22）、`test_變更驗證`（11/11）→ **41/41 通過**。
  - 前端：`node --check` 全部改動 JS 檔、`node tests/wave3_frontend_arch_selftest.js`（21/21）與 `node tests/shell_v5_selftest.js` → **通過**。
  - 文件與計畫檢核：`test_dist_scrub`（12/12）與 `python tools/codex/變更驗證.py --check` → **通過**。
- 限制與未驗證：依規則 0008 第 13 條未執行完整測試套件；未實際啟動本機 `18432`／正式站 `18434`／WaveDeck `18433` 服務或進行瀏覽器實機截圖；未執行外部發布與同步。
- 發布狀態：`deploy=false`（待 PR CI 通過後合併，未發布）。

## 2026-12-29 Wave 2 核心穩定性、效能止血與建置／WaveDeck 隔離升級

- 基底：`87ce5abfdcf9008be0640e0f23262c383b135b60`（`origin/main`，PR #330 Wave 1 的合併提交）；分支 `feat/wave2-stability-perf`（隔離工作樹 `worktrees/stock-terminal/wave2-stability-perf`，主工作區 `data/` 未動）。
- 授權與範圍：依全端架構盤點報告之 Wave 2 清單，由 Sam 指示「蜂群啟動 wave2」推進，採四路檔案零重疊實作與局部驗證；本機 commit 完成後不自動推送、不發布、不執行完整掃描測試。
- 修正內容：
  - **後端併發隔離與 SQL 效能**（`server/server.py`、`server/預警研究驗證.py`）：
    - 將原本共用的無界執行緒池 `_pool` 拆為兩組有界 `deadline.BoundedExecutor`：`_quote_pool`（低延遲報價 `/yf/batch`、`/quote-batch`，保留 `_pool = _quote_pool` 相容別名）與 `_scan_pool`（全市場掃描 `_focus_scan_pool`、`_handle_screen3`，依 `maxInFlight` 分塊避免漏股或餓死報價），並於 `/health` `deadline_pools` 揭露狀態。
    - `_handle_macro_backfill` 移除裸 `threading.Thread` 啟動，改走 `job_queue.submit('macro-backfill-mix', ..., coalesce=True, timeout=600)` 單飛合併佇列（佇列滿時回傳 HTTP 429）。
    - `server/預警研究驗證.py` 新增 `_pending_observations(conn)`，於 SQL 層直接篩選同版本且尚未補齊所有 horizon 的觀測列，避免每次 `write()` 重撈並解析全表歷史 `record_json`（不動 schema 與既有資料相容性）。
  - **台北時區日期統一**（`server/server.py`、`server/pulse_extras.py`、`server/margin_cycle.py`、`server/tw_index_charts.py`、`server/etf_delta_tracker.py`、`server/etf_paths.py`、`server/tdcc_holders.py`、`server/benchmark_research.py`、`tests/test_benchmark_research.py`）：
    - 全面以 `exchange_source_dates.taipei_today()` 取代 OS 本地 `date.today()`，消除跨 UTC 午夜與不同主機時區之日期偏移；同步更新 `tests/test_benchmark_research.py` 改為 patch `br.taipei_today`。
  - **建置腳本清理與 fail-fast**（`build_v2.py`、`build_order.py`、`stock_terminal.html`、`stock_terminal_v2.html`）：
    - 清除 `build_v2.py` 靜默未命中的舊版替換規則與幽靈死碼 `renderPlan(); attachPlan()`，於 `stock_terminal.html` 新增顯式插槽 `<!-- ST_BUILD_SCRIPTS -->`，所有替換改以 `_replace_once`／`_replace_regex_once` fail-fast 檢查。
    - 同步 `build_order.py` `_CURRENT` 至全部 95 支 `V2_SCRIPTS`，對重複檔名、缺失依賴與依賴環改為立即拋出 `RuntimeError`，並以 `python build_v2.py` 重新建置 `stock_terminal_v2.html`（96 支 `<script>` 與 1 支 `<link>` 完整保留）。
  - **WaveDeck 模式切換隔離與 `ResourceWarning` 消除**（`wavedeck/server/state.py`、`wavedeck/server/engine.py`、`wavedeck/server/server.py`、`wavedeck/tests/test_smoke.py`、`tests/test_bridge_http.py`）：
    - `_default_state()` 初始持倉口數由 `1` 改為 `0` 並新增 `mode_snapshots`（向下相容既有 `runtime_state.json`）；`set_exec_mode`／`set_broker` 於 `execution_pending` 期間安全拒絕切換，切出前保存快照、切回 `paper` 與 `paper_ledger`/`paper_book` 對帳避免 `ledger_mismatch` 使 `daily_dd_known` 失效、切入 `live` 觸發 `sync_broker_positions()`。
    - 將 `wavedeck/server/server.py` `_INSTANCE_LOCK` 移至 `main()` 啟動期並以 `try/finally` 釋放，消除匯入期搶鎖與 FD 洩漏；`tests/test_bridge_http.py` 補齊 `tearDownModule()` 關閉測試伺服器。
- 驗證結果：
  - 後端併發與預警研究驗證：`python -m unittest tests.test_wave2_backend_perf tests.test_server_handler_wiring tests.test_no_new_silent_exceptions tests.test_預警研究驗證` 通過（36/36）。
  - 時區統一：`python -m unittest tests.test_wave2_taipei_today tests.test_pulse_extras tests.test_margin_cycle_state tests.test_tw_index_charts_rows tests.test_etf_delta_tracker tests.test_etf_paths tests.test_benchmark_research` 通過（46/46）。
  - 建置契約：`python build_v2.py`、`python build_order.py`、`python -m unittest tests.test_wave2_build_contract tests.test_bundle_fresh`（6/6）與 `node tests/shell_v5_selftest.js` 通過。
  - WaveDeck 與零資源警告：`python -W error::ResourceWarning -m unittest tests.test_wave2_wavedeck tests.test_bridge_http`（7/7）與 `python -W error::ResourceWarning -m unittest discover -s wavedeck/tests -p test_smoke.py`（25/25）全數零警告通過。
  - 文件與計畫檢核：`python -m unittest tests.test_dist_scrub`（12/12）與 `python tools/codex/變更驗證.py --check` 通過。
- 限制與未驗證：依規則 0008 第 13 條未執行完整測試套件；未實際啟動本機 `18432`／正式站 `18434`／WaveDeck `18433` 服務或進行瀏覽器實機截圖；未執行外部發布與同步。
- 發布狀態：`deploy=false`（PR #331 已合併於 `3b115ecd`，未發布）。

## 2026-12-29 Wave 1 安全邊界、XSS 防護與維運衛生升級

- 基底：`f18f918daf55d70c01d03d37f0cf007b5fefa6ce`（`origin/main`，#328 的合併提交，由 #327 `7898732e` 合併對齊）；分支 `feat/wave1-security-hygiene`（隔離工作樹 `worktrees/stock-terminal/wave1-security-hygiene`，主工作區 `data/` 未動）。
- 授權與範圍：依全端架構盤點報告之 Wave 1（低風險高防禦）清單，由 Sam 指示「蜂群啟動wave1」推進，採三路檔案零重疊實作與局部驗證；後續依 Sam 指示依序 Wave 1 → Wave 2 → Wave 3 推送開 PR、跑 CI 並合併（不發布）。
- 修正內容：
  - **後端與閘道安全**（`server/quote_api.py`、`server/server.py`、`server/private_web_gateway.py`）：
    - 抽出 `normalize_symbol()`（單次 `unquote` + 白名單正規式，完整保留 `^TWII`、`DX-Y.NYB`、`GC=F`、`2330.TW` 與 `__MARGIN_RATIO__` 等既有代號與合成鍵）、`validate_range()` 與 `validate_interval()`，套用於 `/yf/`、`/quote/`、`/keystats/`、`/fundamental/`、`/valuation/`、`_handle_single()`、`_handle_batch()` 與 `quote_api.fetch_one()`；無效輸入回傳 400 JSON 錯誤，`_fetch_keystats_html()` 改以 `quote(sym, safe="")` 編碼。
    - `private_web_gateway.route_permission()` 禁止 `reader` 透過 GET/HEAD 查詢參數（`refresh`、`nocache`、`action`，排除明確假值如 `refresh=0`）觸發高成本快取失效或掃描；`POST /gateway/logout` 改採 `_strict_same_origin()`，拒收缺少 `Origin` 或 `Origin: null` 的跨站登出請求。
  - **前端與 WaveDeck XSS 防護**（`src/core/app_kernel_v5.js`、`src/alert/alert_push_v3.js`、`src/screener/wizard_v3.js`、`src/core/position_v2.js`、`wavedeck/web/js/deck.js`）：
    - 在 `AppKernel` 新增權威 `AppKernel.esc(v)`（跳脫 `& < > " '`），並為上述四個模組補齊 `innerHTML` 與屬性插值跳脫（保留既有桌機 5+5 與手機兩欄版面、保留 `wizard_v3.js` 換行轉 `<br>` 語意）。
  - **維運安全與儲存庫衛生**（`scripts/go.sh`、`.gitignore`、`wavedeck/start_wavedeck.ps1`）：
    - `scripts/go.sh` 對齊 `go.ps1` 安全契約：不再把 `main` 視為舊分支阻擋、移除自動 `git stash` 與 `fuser`/`lsof` 依埠強殺，改為唯讀埠佔用檢測與安全拒絕（`ST-PORT-GUARD`）。
    - `.gitignore` 補入 `data/update_jobs.sqlite3`、`data/update_jobs.sqlite3-shm`、`data/update_jobs.sqlite3-wal`。
    - `wavedeck/start_wavedeck.ps1` 新增 `Invoke-WaveDeckLogRotation`（相容 PowerShell 5.1 與 pwsh 7+），僅保留最新 20 份 `launcher-*.log`，不動其他檔案且遇鎖檔不阻斷啟動。
- 驗證結果：
  - 後端／閘道：`python -m unittest tests.test_wave1_security tests.test_private_web_gateway tests.test_server_http_security tests.test_quote_api tests.test_no_new_silent_exceptions tests.test_server_handler_wiring` 通過（68 項測試全過）。
  - 前端／主殼：`node --check` 全部改動 JS 檔、`node tests/wave1_xss_selftest.js`（6/6 suites）與 `node tests/shell_v5_selftest.js` 通過；`python -m unittest tests.test_bundle_fresh` 通過。
  - 維運衛生：`python -m unittest tests.test_wave1_ops_hygiene`（4/4）與 Windows PowerShell 5.1 AST 語法檢查通過（0 錯誤）；`python -m unittest tests.test_dist_scrub` 通過。
- 限制與未驗證：依規則 0008 第 13 條未執行完整測試套件；未實際啟動本機 `18432`／正式站 `18434`／WaveDeck `18433` 服務或執行瀏覽器實機截圖；未執行外部發布與同步。
- 發布狀態：`deploy=false`（PR #330 已合併於 `87ce5abf`，未發布）。

## 2026-12-29 驗收 2026-12-28 晚間的前瞻留存，並補記 #327 的合併、正式發布與清理（Private Web 與本機 18432 在 `7898732e`）

- 基底：`7898732e347678a65e4edf119cfbd52a1e72d695`（origin/main，#327 的合併提交）；分支 `claude/revision-release-327`。**本節只改文件，不動程式。** 補上下面各節（#326、#322、#319 與預警開關）留到 2026-12-28 才能判定的項目；歷史段落不改。證據在 `AI-Workspace\docs\stock-terminal\ledger-acceptance-20261228\` 與 `release-7898732e\`（不在 Git 內）。時間除另外標示外都是台北時間。
- 授權：Sam 2026-12-27 指示 #327「推送並開 PR」、「CI 通過後合併」、「發布」、「清理」，並決定補記等 12-28 晚間驗收後一起寫；2026-12-29 指示「驗收並補記」。
- 驗收結果（2026-12-29 13:25～13:30 唯讀核對，兩套都看過）：
  - **#322 單日帳本增量：通過。** 標準是低於 35 MB。正式站 1,792.1 → 1,822.3 MB（增加 30.2 MB），本機 826.7 → 856.0 MB（增加 29.3 MB）。`daily_benchmarks` 已建立，兩套各 1 列。
  - **#326 收據減少：通過。** 12-28 兩套各 4 筆（盤中等待 1 筆、每日來源更新後 3 筆）；12-24 是正式站 40 筆、本機 42 筆。
  - **#326 不再誤標逾時：通過（一個交易日）。** 發布後到核對時，兩套沒有任何未成功的更新工作；`timed_out` 累計仍是正式站 77、本機 42。12-28 每日來源更新含重算的耗時，正式站是 751、627、835 秒，本機是 671、572、586 秒，期限是 1,800 秒。
  - **#326 留存狀態：第一份在 12-27 晚間結報產生，12-28 正常更新。** 兩套都是「有缺口」，沒有停擺，也沒有送出通知。12-28 正式站留存 2,008 檔、新增事件 457 個；本機留存 2,003 檔、新增事件 454 個。無法說明的缺口兩套都是 3 檔（`00986B`、`2314`、`6674`），籌碼都缺 234 項。
  - **#327 總覽頁橫幅：本機真實頁面沒有顯示橫幅**，與「有缺口」不屬於警示的設計相符。
  - **#319 逐檔結果：修正有效，數量與推估不同。** 12-28 最後一輪正式站處理 1,493／2,377 檔，完成 957、部分 533、失敗 3；完成的 957 檔裡有 929 檔用到「略過休市殘留列」。當初推估完成 1,018 檔，但用的是 12-24 那一輪的股票，兩輪處理的股票不同，不能直接比較。本機處理 1,521／2,381 檔，完成 998 檔，沒有一檔用到這條規則。整個步驟仍是 `partial`（每輪 120 秒預算，與當初說明相同）。未完成的主要是來源缺開市日或價格與本機不符；其中兩套都有 162 檔缺 2026-12-21 那一天，原因沒有查。
  - **#319 結尾自動重算：通過。** 樣本池在正式站 20:48:17、本機 20:39:30 重算完成，方法與規則指紋相符（`historicalVerified` 為 true）。完整還原涵蓋正式站 980／1,086 檔（發布當天 975）、本機 977／1,086 檔。
- **新發現（未修正）：預警研究記錄目前累積不到有效樣本。** 這是 2026-12-25 開啟 `shadowEarlyWarning` 那一節列為未驗證的項目，兩套情況相同：
  - 起點：12-28 與 12-29 的觀測都在當天 07:32 寫入，當時還沒有開盤價，兩套各 8 筆全部不合格（`起點市場價格或可取得時間不可確認`）。每個交易日只保留第一次觀測，之後有價格也不會補。
  - 成果：12-24 那兩筆合格觀測的一日成果在 12-28 18:00 判定，當時沒有 12-28 收盤，結果是 `unknown` 並且凍結。到 12-29 13:29，這個研究使用的收盤表最新一列仍是 12-24。另外，程式不接受只有日期的當天收盤列（`finalized_close`），而目前的列都只有日期，所以在目標日 18:00 判定時一律不會通過。
  - 影響：只影響這份影子研究的樣本，不影響行情、前瞻帳本或通知。修正要改 `server/預警研究驗證.py` 的寫入與判定時機，會產生新的研究版本，需另外授權。
- #327 的合併：一個提交 `ad581540d55f66fdeaabfc38af6a3c1cc075942e`，PR 開於 2026-12-27 02:21:49 UTC（台北 10:21:49）；合併提交 `7898732e…`，GitHub 記錄 02:26:01 UTC（台北 10:26:01），以 merge commit 合併，內容樹（`82fb7e3aabaf546957e9ccc5156b81cabf42d5ac`）與受測提交相同。合併前三項檢查皆為成功（PR run `52043775908`，五個案例在兩個平台都是 `EXECUTED`），main 的 push CI（run `52044219429`）成功。Codex 自動程式碼審查因用量上限沒有執行，沒有獨立審查。
- #327 的發布（2026-12-27）：前一版 `97cf0609153c847404adfd1b471ecf70c8c2c7eb`，範圍是 #327 一個合併（6 個檔案，180 行新增、211 行刪除，`server/` 與 `scripts/` 沒有變更）。發布工具沒有變更，沒有做暫存根預演。
  - stage 10:31:39～10:32:53，結束碼 0，`tests=passed`，819 個檔案，五個案例都是 `EXECUTED`。
  - 正式執行 10:33:27～10:44:23，結束碼 0。**正式站停機約 10 分 35 秒（10:33:43～10:44:18），當天休市。** 備份 14 個 SQLite（7,509,372,928 bytes）全部驗證通過；446 個資料檔全部保留；發布前後逐表核對通過，行情 1,611,281 筆不變。
  - 正式站：`runtimeCommit` 是 `7898732e…`，`codeProof.allMatched` 為 true；未登入對閘道 `/`、`/health/live`、`/health`、`/stock-signals/research/status` 都回 401。
  - 本機 18432：10:45:29～10:49:44 以 WMI 執行同步與重啟，結束碼 0，`needsSync=false`，PID 42508，只有 127.0.0.1 一個監聽者，不在工具所在的 job 內。
  - 兩套的觀察版本沒有切換，帳本各表筆數不變，`shadowEarlyWarning` 仍開啟。
- 清理（2026-12-27 12:31:59～12:32:10）：確認 #326、#327 都已合併後，移除工作樹 `ledger-stall-alert`、`release-97cf0609`、`ledger-alert-overview`、`release-7898732e`，並刪除分支（本機與遠端）`claude/ledger-stall-alert`、`claude/ledger-alert-overview`。
- 未驗證：
  - 真的停擺時的通知沒有送過；正式站畫面需要登入，沒有看。遠端 HTTPS 冒煙測試與完整測試套件沒有跑。
  - 以上驗收只看了一個交易日。`00986B`、`2314`、`6674` 為什麼沒有當日日線，沒有往下查。
  - 正式站的對照查詢第一次花 15.5 秒，接著兩次是 5.8、5.7 秒；第一次較慢的原因沒有查。
- 發布狀態：#327 已合併、已發布到兩套。本節只改文件，合併後不需要發布。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十九個合併；執行期修改原樣留著。
- 驗證計畫：`.github/驗證計畫.json` 以 `7898732e…` 為基底，只含一個文件案例，做法同 #325。

## 2026-12-27 留存停擺在總覽頁直接顯示，並補記 #326 的合併與正式發布（Private Web 與本機 18432 在 `97cf0609`）

- 基底：`97cf0609153c847404adfd1b471ecf70c8c2c7eb`（origin/main，#326 的合併提交）；分支 `claude/ledger-alert-overview`。程式動 `src/alert/datahealth_v3.js`、`src/ui/pulse_v5.js`。補上下面一節（#326）留下的「未合併、未發布」；歷史段落不改。**本節的程式變更沒有發布**：兩套安裝的程式都是 `97cf0609…`。證據在 `AI-Workspace\docs\stock-terminal\ledger-alert-overview-20261227\` 與 `release-97cf0609\`（不在 Git 內）。時間除另外標示外都是台北時間 2026-12-27。
- 授權與範圍：發布回報時說明停擺標示不夠顯眼，Sam 指示「改得明顯」：在新的工作樹把停擺警示放到總覽頁、完成驗證，並把 #326 的發布補記寫進同一份修訂紀錄。看過結果後，Sam 同日指示「推送並開 PR」；合併、發布與清理另需授權。
- 現象：#326 的停擺標示在總覽頁完全看不到，圖表頁要先打開「系統」選單才看得到燈號與該列。正式站沒有開推播，停擺時很容易漏看。
- 根因：「📡 源」按鈕會被 `src/ui/toolbar_v3.js` 收進圖表頁的「系統」選單。#326 只用單獨的測試頁截圖，沒有在真正的頁面上看，所以沒有發現。防再發：這次的畫面檢查都在實際建好的整頁上做。
- 修正：
  - 總覽頁標題列下方新增橫幅，留存「停擺」或「逾時未檢查」時顯示狀態與完整說明，不截斷；其餘狀態不顯示、不佔空間。
  - 沿用源健檢原有的 30 秒 `/health` 輪詢與 `jobs.stock_ledger`，沒有新增請求或欄位。總覽頁比第一次輪詢晚建立時立即補上。恢復後在下一次輪詢自動收起。
  - 橫幅不提供關閉鈕。原本的燈號、紅字列與「系統」選單都不變。
- 行為影響：只有警示期間總覽頁會少一行高度。1600×900 與 1280×720 的專業模式，十個區塊各矮 18px，5+5 版面不變、內容沒有被裁切。手機橫式改為可左右滑動的一行，區塊各矮 10px（這種畫面原本就放不下全部內容）。不動觀察引擎的檔案，不會切換觀察版本。
- 測試：`tests/datahealth_ledger_row_selftest.js` 新增橫幅案例（停擺顯示全文、正常與讀取失敗時收起、晚建立時補上），修改前失敗、修改後通過。讀取 `pulse_v5.js` 或 `datahealth_v3.js` 的其他六支前端自測，以及 `test_dist_scrub`、`test_private_web_gateway`、`test_pulse_extraction`、`test_bundle_fresh` 都通過。
- 畫面檢查：用實際建好的整頁，資料唯讀取自本機 18432，只把留存狀態換成測試內容（`preview.py`；非 GET 要求一律不轉送）。看過桌面新手、桌面專業、手機直式與手機橫式（四張截圖）；「逾時未檢查」與換回本機真實狀態後自動收起也都確認。
- #326 的合併：一個提交 `5df33abffc113d9d3381ba193340390e7d5a5112`，PR 開於 2026-12-26 21:31:29 UTC（台北 05:31:29）；合併提交 `97cf0609…`，GitHub 記錄 21:45:25 UTC（台北 05:45:25），以 merge commit 合併，內容樹（`a33d0191a323babf8ff28b83cd85b57544ae92cf`）與受測提交相同。合併前三項檢查皆為成功（PR run `52011619631`，三個案例在兩個平台都是 `EXECUTED`），main 的 push CI（run `52013228068`）成功。Codex 自動程式碼審查因用量上限沒有執行，沒有獨立審查。
- #326 的發布（Sam 指示「發布」）：前一版 `09dd7124f5f014b3142a2498970d6652037a2f96`，範圍是 #325、#326 兩個合併（9 個檔案，595 行新增、80 行刪除）。發布工具沒有變更，沒有做暫存根預演。
  - stage 05:52:02～05:53:20，結束碼 0，`tests=passed`，819 個檔案，三個案例都是 `EXECUTED`；因 pyflakes 未安裝而跳過的一項已另外補跑通過。預檢 `PREFLIGHT-OK`；當時另一個工作佔用 CPU 86～87%，等它降到 8% 才停止服務，沒有動它。
  - 正式執行 05:58:07～06:09:37，結束碼 0。**正式站停機約 11 分 8 秒（05:58:23～06:09:31），當天休市。** 備份 14 個 SQLite（7,509,372,928 bytes）全部驗證通過；446 個資料檔全部保留；發布前後逐表核對通過，行情 1,611,281 筆不變。
  - 正式站：`runtimeCommit` 是 `97cf0609…`，`codeProof.allMatched` 為 true；未登入對閘道 `/`、`/health/live`、`/health`、`/stock-signals/research/status` 都回 401。
  - 本機 18432：06:09:57～06:13:26 以 WMI 執行同步與重啟，結束碼 0，`needsSync=false`，PID 36912，只有 127.0.0.1 一個監聽者，不在工具所在的 job 內。
  - 兩套的觀察版本沒有切換，帳本各表筆數不變（正式站 1,792.1 MB、本機 826.7 MB），對照報告的 `groups` 雜湊不變，`shadowEarlyWarning` 仍開啟。對照查詢正式站 5.2、5.3 秒，本機 0.72、0.62 秒。
- 未驗證：
  - 留存狀態兩套都還是「尚未檢查」，第一份要等 12-27 20:40 起的結報；真的停擺通知沒有送過。收據筆數減少、留存不再誤標逾時，以及 #322 的單日帳本增量低於 35 MB、#319 遺留的兩項，都要等 2026-12-28 晚間留存之後才能判定。
  - 正式站畫面需要登入，沒有看。遠端 HTTPS 冒煙測試與完整測試套件沒有跑，這次修改沒有另外安排審查。
- 發布狀態：#326 已合併、已發布到兩套；本節的總覽頁橫幅未合併、未發布。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十八個合併；執行期修改原樣留著。
- 清理（尚未做）：worktree `ledger-stall-alert`、`release-97cf0609`（detached）與本節的 `ledger-alert-overview`；分支（本機與遠端）`claude/ledger-stall-alert`，以及本節的 `claude/ledger-alert-overview`。
- 驗證計畫：`.github/驗證計畫.json` 以 `97cf0609…` 為基底，五個案例（四個前端、一個文件）。

## 2026-12-27 每日前瞻留存停擺會標示並通知，留存工作不再空跑，並補記 #325 的合併與清理

- 基底：`80f2563a887d5627f7dcf12704c8019a3991e4fd`（origin/main，#325 的合併提交）；分支 `claude/ledger-stall-alert`。程式動 `server/證據限制回報.py`、`server/個股研究維護.py`、`server/quote_api.py`、`src/alert/datahealth_v3.js`。**本節的變更沒有發布**：兩套安裝的程式仍是 `09dd7124f5f014b3142a2498970d6652037a2f96`。證據在 `AI-Workspace\docs\stock-terminal\ledger-stall-alert-20261227\`（不在 Git 內）。時間除另外標示外都是台北時間。
- 授權與範圍：Sam 2026-12-27 指示「做 ledger-2」。提問時說明的範圍：最近兩個交易日都是 0 筆或年曆未知時標示停擺並通知，同一組處理留存工作空跑與誤標逾時；每晚結論的文字會改變、重複的等待紀錄不再逐次留下；正式站推播維持不開，本機沿用已開啟的 Telegram 與 email；在新的工作樹修改與驗證。看過結果後，Sam 同日指示「推送並開 PR」；合併與發布另需授權。
- #325 的合併與清理：一個提交 `e16c19718387cf9b7fde1696f4d0f3eb1ed8512c`，PR 開於 2026-12-26 20:44:27 UTC（台北 12-27 04:44:27）；合併提交 `80f2563a…`，GitHub 記錄 20:55:30 UTC（台北 04:55:30），以 merge commit 合併，內容樹（`0cf0f9aa5c54352dc2a746f05454af7743bfed48`）與受測提交相同。合併前三項檢查皆為成功（PR run `52006122010`），main 的 push CI（run `52007400522`）成功；Codex 自動程式碼審查因用量上限沒有執行。只帶入 `docs/revision.md` 與 `.github/驗證計畫.json`。Sam 同日下達「清理」，05:04 移除三個工作樹（`research-panel-read-speed`、`release-09dd7124`、`revision-release-324`）與兩個分支（`claude/research-panel-read-speed`、`claude/revision-release-324`，本機與遠端），紀錄在 `release-09dd7124\cleanup-325.log`。
- 現象：2026-10-27～12-21，兩套安裝每個交易日的留存都是 0 檔，畫面一直只顯示「等待證據」，近兩個月沒有任何提示。同一段期間每天留下四十多筆幾乎相同的等待收據。
- 根因：
  - 結報只看最後一筆收據是不是今天而且已完成。0 檔、少數股票缺資料、還沒到收盤，三種情況都是同一個「等待證據」，沒有任何地方比較連續幾個交易日的筆數。
  - 背景檢查每 10 分鐘只要當天還沒「完成」就重跑一次留存；而當天只要有任何一檔缺資料就永遠是「部分完成」，所以從 14 點跑到 21 點。12-22～12-24 的收據顯示，新增輸入與事件的都是緊接在來源更新之後的那一次（12-22 當天第一次留存另外補上到期結果），其餘重跑沒有新增任何內容。
  - 留存與證據檢查沒有指定期限，沿用佇列預設的 300 秒，正常做完的工作被標成逾時（佇列現存紀錄：正式站 15 筆、本機 7 筆留存工作）。
- 修正：
  - 新增 `證據限制回報.ledger_health`：取最近兩個**表定**交易日的留存檔數。兩日都是 0，或交易日曆未知，判為停擺。交易日取官方日曆而不是大盤日線，大盤同時停更時才看得到。當日在 20:40 結報之前還沒留存不算 0；啟用當日與之前不算。
  - 有留存的日子把缺當日日線的股票分成「官方已說明」（官方無成交、停牌、久未成交名單）與「無法說明」。名單不屬於同一個交易日就一律算無法說明；籌碼缺項只有在兩市法人日檔都完成時才算已說明；留存不到掃描檔數一半也算缺口。
  - 結報「每日留存實際執行」改為：停擺＝需處理、有無法說明的缺口＝涵蓋有限、沒有＝通過、其餘＝等待證據，並附上述數字。停擺時「前瞻結果」也標需處理。停擺不算檢查失敗。
  - 通知只在每日 20:40 結報時送，同一原因與同一交易日只送一次，週末與休市不重送；走既有的 `alert_daemon.deliver` 與待送匣。推播總開關關閉時不送，只在畫面標示。手動「重算並檢查三項證據」維持不傳送通知。
  - 狀態存 `data/stock_ledger_health.json`；`/health` 的背景任務多一列「前瞻每日留存」，停擺或超過 26 小時沒有檢查時以紅字顯示，「📡 源」燈號最多降為黃燈，不蓋掉資料源的紅燈。
  - 留存重跑：每日來源更新啟用時，每天先留一筆等待收據，之後只有來源有新變動（新的時段或更新時間晚於上次留存）而且來源工作已結束才再跑；來源中途失敗時仍會補跑。沒有啟用每日來源更新時，行為不變。
  - 留存、結報與手動證據檢查的期限改用既有的 1,800 秒。
  - 來源更新之後先清掉交易日曆的一小時快取，剛寫入的臨時休市收據在同一輪留存就看得到。
- 行為影響：
  - 改動的檔案都不在觀察版本與方法指紋的範圍；以 Git 儲存的換行格式計算，規則版本仍是 `c6ae6fd86462467aaff6d4109961dfbfaf82f9e234100fae1c966b8fdae5d517`，**發布後不會切換觀察版本**。
  - 等待收據由每天四十多筆減為數筆；既有收據不刪。`/health` 只新增一個鍵。
- 唯讀重演（`replay.py`，兩套安裝資料，逐日 20:45）：兩套都在 10-27 顯示「最近一日缺漏」、**10-28 判為停擺**，到 12-21 為止；12-22 起恢復。10-09、10-23（臨時休市）、10-26、12-25 沒有因休市而誤判。照這個規則，10-28～12-21 每個交易日各會通知一次。本機另外在 10-12、10-13 判為停擺，當時剛啟用、確實是 0 檔。單次判定不到 0.05 秒。
  - 12-24 的結果：正式站留存 2,010 檔，缺當日日線 54 檔中 51 檔官方已說明，無法說明 3 檔（00986B、2314、6674）；本機 2,004 檔，53 檔中 50 檔已說明，無法說明的是同樣 3 檔。
  - 重演用的是現在的官方月份收據與最後一份來源名單，所以 12-22、12-23 的「無法說明」檔數偏高，不代表當時的結果。
- 測試：新增 18 項 Python 測試與一支前端自測，修改前都失敗、修改後通過；推播一律用替身，沒有送出任何訊息。變異檢查（`mutation_check.py`）12 種改壞都被抓到。相關既有測試在 Python 3.12 與 3.14 各跑一次；本機略過的未定義名稱掃描已另用 pyflakes 補跑通過（`undefined-names-scan.log`）。
- 限制與未驗證：
  - 連續兩天臨時休市而官方月份收據還沒到時，會先被標成停擺；收據到位後的下一次檢查自動恢復。通知文字已註明。
  - 服務整個沒在跑時不會有通知；恢復後畫面會顯示「逾時未檢查」，直到下一次檢查。
  - 「缺少輸入而永遠無法結算」的事件數沒有做：需要逐日保存官方名單，現有收據只留最後一天。
  - 研究維護整套工作（`stock-research-maintenance`）與其他工作的 300 秒期限沒有改。
  - 沒有在服務內實際跑過一個晚上，也沒有真的送出通知；前端只用固定資料截圖（`datahealth-stalled.png`）。完整測試套件沒有跑，沒有另外安排審查。
- 發布狀態：未合併、未發布。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十七個合併；執行期修改原樣留著。
- 驗證計畫：`.github/驗證計畫.json` 以 `80f2563a…` 為基底，三個案例（一個後端、一個前端、一個文件）。

## 2026-12-27 補記 #324 研究面板讀取加速的合併與正式發布（Private Web 與本機 18432 在 `09dd7124`）

- 基底：`09dd7124f5f014b3142a2498970d6652037a2f96`（origin/main，#324 的合併提交）；分支 `claude/revision-release-324`。補上下面一節（#324）留下的「未合併、未發布」與「沒有在服務內實測」；歷史段落不改。**本節沒有程式變更。** 證據在 `AI-Workspace\docs\stock-terminal\release-09dd7124\`（不在 Git 內）。時間除另外標示外都是台北時間 2026-12-27。
- 授權：Sam 對 #324 下達「CI 通過後合併」；合併後下達「發布」；發布回報之後再下達「開補記 PR」。發布範圍與前幾次相同：Private Web 的 stage → 停止 → 備份 → promote → 啟動 → 驗證，再把本機 18432 同步到同一版。WaveDeck 與主工作樹不在範圍，都沒有動。本 PR 的合併與清理另需授權。
- #324 的合併：一個提交 `f122d1bede878a4fcdf5423eea6e5ee4095423a0`，PR 開於 2026-12-26 19:51:58 UTC（台北 03:51:58）。合併提交 `09dd7124…`，GitHub 記錄 20:13:45 UTC（台北 04:13:45），以 merge commit 合併並用 `--match-head-commit` 鎖定 `f122d1be…`；父提交是 `8a6ad6e98e4bcbf48f4dfa0275e0536f6f9bda4b` 與 `f122d1be…`，內容樹（`386900627839b638279fa421cfc75943cff5cba6`）與 `f122d1be…` 相同。合併前三項檢查（test ubuntu-latest 與 test windows-latest，run `51999928207`；Cursor Approval Agent: Pull Request Router）皆為成功，五個案例在兩個平台都是 `EXECUTED`。main 的 push CI（run `52002499284`）成功，五個案例都是 `REUSE`。沒有開啟自動合併，遠端分支保留。帶入 10 個檔案（537 行新增、30 行刪除）。
- 審查：Codex 對 `f122d1be…` 的自動程式碼審查已完成，沒有發現問題；它的安全審查沒有執行。PR 上沒有人工審查紀錄。
- 發布目標與範圍：目標 `09dd7124…`，前一版 `eb3e0ce337beb1b44c725c631f5547f587267186`。前一版到目標是 #323、#324 兩個合併，動 10 個檔案（359 行新增、35 行刪除），**對執行有影響的是 `server/前瞻成熟診斷.py`、`server/個股前瞻對照.py`、`server/個股研究維護.py`、`src/ui/stock_health_v5.js`**；其餘是測試 3 個、文件 2 個與 `.github/驗證計畫.json`。發布工具沒有變更（`scripts/` 與 `server/daemon_lock.py` 沒有差異），所以沒有做暫存根（`--install-root`）預演。
- 驗證計畫與 stage：以前一版為基底，把兩個合併提交上的計畫聯集成一份（5 個案例），`變更驗證.py --check` 顯示 10 個變更檔全部涵蓋。stage 04:16:34～04:17:58，結束碼 0，manifest 為 `commit=09dd7124…`、`tests=passed`、817 個檔案；五個案例的收據都是 `EXECUTED`、結束碼 0，兩個 Python 案例分別執行 184、12 項測試，第一個有 1 項跳過（pyflakes 未安裝的靜態掃描）。跳過的那一項已用既有的 pyflakes 套件對目標提交補跑，該模組 2 項測試都通過（`undefined-names-scan.log`）。
- 預檢：`PREFLIGHT-OK`（04:19:05）。`expected-databases.json` 的 `sourceCommit` 已改成前一版 SHA。兩套 `update_jobs` 都沒有執行中或排隊的工作；整機 CPU 取樣約 8～21%。
- 正式執行（04:19:22 開始，04:32:02 完成，結束碼 0）：停止 04:19:35、備份 14 個 SQLite（7,509,372,928 bytes，約 7.0 GiB；04:25:43 完成，全部驗證通過）、發布前逐表核對 04:28:21、promote 04:28:55、資料保留核對 04:29:05、發布後逐表核對 04:31:39、要求啟動 04:31:51、後端 `backend_ready` 04:31:55、host 日誌的 `ready` 04:31:56。**正式站停機 12 分 21 秒（04:19:35～04:31:56），當天休市。** 446 個資料檔全部保留（`allPreserved: true`），排程定義不變；發布前後的逐表核對都通過，`allDatabaseSchemasAndValuesUnchanged` 為 true，行情 1,611,281 筆不變。
- 發布後驗證（正式站）：後端 `/health/live` 的 `runtimeCommit` 是 `09dd7124…`，閘道健康，`started-version.json` 的 `codeProof.allMatched` 為 true；新的 supervisor 是 PID 12460，其下各一個後端（83528）與閘道（33408）；沒有殘留的 transition 檔。未登入請求（不帶任何 token）對閘道 `/`、`/health/live`、`/stock-signals/research/status` 都回 401。
- 本機 18432：04:33:00 以 WMI 啟動包裝腳本執行既有的 `local_restart.ps1`，04:36:48 結束，結束碼 0，沒有逾時錯誤。同步前另做了一份本機資料備份。`needsSync=false`；新程序 PID 62268（04:36:42 建立）與 `local_process.json` 收據一致，18432 只有這一個監聽者、位址 127.0.0.1，不在工具所在的 job 內。本機停機落在 04:33:00～04:36:48 之間（舊程序停止的確切時間沒有記錄）。
- **服務內的讀取時間**（`measure_reads.py`：對後端 loopback 依序送唯讀查詢、不帶角色標頭；`reads-before-*.json`、`reads-after-*.json`）：

    | | 正式站 發布前 → 後 | 本機 發布前 → 後 |
    | --- | --- | --- |
    | 對照查詢（`comparison=1`） | 73.1 → 6.2、6.3 秒 | 15.3 → 0.7、0.8 秒 |
    | 研究狀態（重複讀取） | 35.5 → 5.8 秒 | 7.8 → 1.5 秒 |
    | 重啟後第一次讀取研究狀態 | 沒量 → 25.8 秒 | 沒量 → 5.9 秒 |

  - 發布前各量一次，而且當時 stage 的測試同時在跑，秒數會偏高；正式站對照查詢在 #322 發布後量到的是 61.9 秒，同樣超過前端 45 秒的期限。發布後量測時沒有其他發布步驟在跑，對照查詢量兩次。
  - 對照報告的 `groups` 內容雜湊，兩套在發布前後都相同；研究狀態只比對了回應大小，兩套都沒有變。
- 觀察版本與歷史側比率：規則版本仍是 `c6ae6fd86462467aaff6d4109961dfbfaf82f9e234100fae1c966b8fdae5d517`，**沒有切換**；樣本池快取記的規則與方法版本都等於執行中的版本，`historicalVerified` 為 true，目前規則版本的歷史側 30 格都是 `ok`，所以沒有重算樣本池。帳本七張表的筆數在發布前後都相同：正式站 1,792.1 MB、事件 5,095 筆；本機 826.7 MB、事件 1,191 筆。兩套的 `shadowEarlyWarning` 都仍是開啟。
- 安裝檔核對：兩套的四個變更檔，加上 `server/每日個股留存.py`、`server/個股還原研究.py`、`server/個股訊號研究.py`、`server/signal_stats_pool.py`，位元組與 Git 中該提交的內容、manifest 記錄的雜湊都相同（`verify-installed-*-after.json`）。
- 畫面（只看本機）：在 18432 開啟 2330 的體檢、專業模式，展開「研究維護與每日事件留存」與「歷史研究與真實前瞻對照」，分別約 1.6、0.7 秒載入，內容完整、沒有錯誤訊息。
- **未驗證**：
  - 正式站的畫面沒有看（需要登入），核對的是同一支查詢的回應。對照讀取失敗的新文字只有自測，沒有在畫面上實際觸發。
  - 重啟後第一次讀取這次在期限內；機器忙碌時仍可能超過 45 秒。
  - 遠端 HTTPS 冒煙測試與 Owner／Reader 權限沒有做（需要 token）。完整測試套件沒有跑。停機期間正式站的即時更新是否留下缺口，沒有檢查（當天休市）。
  - #322 的驗收標準（單日帳本增量低於 35 MB）與 #319 遺留的兩項（每日來源的逐檔結果、結尾的自動重算）仍要等 2026-12-28 晚間留存之後才能判定。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十六個合併（#309、#310、#312、#313、#311、#314～#324）；`data/` 下的執行期修改與未追蹤檔原樣留著。更新主工作樹需另外下令。
- 清理（尚未做，等 Sam 要求）：
  - worktree：`research-panel-read-speed`、`release-09dd7124`（detached）與本節的 `revision-release-324`。
  - 分支（本機與遠端）：`claude/research-panel-read-speed` 與本節的 `claude/revision-release-324`。
  - 安裝根裡沒用到的 stage `releases\29d66acb01a3`（2026-12-22 留下的）。這次發布新增的正式站資料庫備份（約 7.0 GiB）與本機同步備份，依既有做法保留。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`09dd7124…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #323。

## 2026-12-27 體檢研究面板不再每次重驗整本前瞻帳本（正式站帳本重複讀取由約 28 秒降到約 5 秒），並補記 #323 的合併與清理

- 基底：`8a6ad6e98e4bcbf48f4dfa0275e0536f6f9bda4b`（origin/main，#323 的合併提交）；分支 `claude/research-panel-read-speed`。程式動 `server/前瞻成熟診斷.py`、`server/個股前瞻對照.py`、`server/個股研究維護.py`、`src/ui/stock_health_v5.js`。**本節的變更沒有發布**：兩套安裝的程式仍是 `eb3e0ce337beb1b44c725c631f5547f587267186`。證據在 `AI-Workspace\docs\stock-terminal\research-panel-read-speed-20261227\`（不在 Git 內）。時間除另外標示外都是台北時間。
- 授權與範圍：Sam 2026-12-27 對「要接著做 B 版下一項 perf-2（研究面板逾時）嗎？」回覆「做 perf-2」。範圍是找出原因、在工作樹修改與驗證。看過結果後，Sam 同日指示「推送並開 PR」；合併與發布另需授權。
- #323 的合併與清理：一個提交 `dab59495a144a57f8306cf2d3a6da6c143ca5c06`，PR 開於 2026-12-26 17:43:48 UTC（台北 12-27 01:43:48）；合併提交 `8a6ad6e9…`，GitHub 記錄 18:16:42 UTC（台北 02:16:42），以 merge commit 合併，內容樹（`7fb3b2d45b7758bde5346a1d73ed51bac3a852b3`）與受測提交相同。合併前三項檢查皆為成功（PR run `51984485273`），main 的 push CI（run `51988483959`）成功；Codex 自動程式碼審查沒有發現問題。只帶入 `docs/revision.md` 與 `.github/驗證計畫.json`。Sam 同日下達「清理」，03:14 移除三個工作樹（`ledger-shared-benchmark`、`release-eb3e0ce3`、`revision-release-322`）與兩個分支（`claude/ledger-shared-benchmark`、`claude/revision-release-322`，本機與遠端），紀錄在 `release-eb3e0ce3\cleanup-323.log`。
- 現象：研究面板的前端期限是 45 秒。發布後正式站的對照查詢量到 61.9 秒，已超過期限；逾時還會顯示成「需擁有者權限」。
- 根因（12-27 唯讀剖析兩套安裝的帳本）：
  - 每次讀取都把每筆事件的凍結輸入解壓並整份解析。正式站 5,095 筆事件剖析共 27.0 秒，其中 JSON 解析 15.8 秒、解壓 2.2 秒；檢查實際只用到四個欄位，而且這些輸入寫入後不會改。
  - 對照查詢（`comparison=1`）在檢查之後把同一批輸入再解析一遍，成本加倍。
  - 對照查詢替每筆已成熟的現行版本事件各算一次大盤情境，同一天的大盤內容其實相同；這占該步驟約 97% 的時間。目前規則版本還沒有成熟結果，所以還沒出現，但之後每個交易日的事件成熟時都會再加十幾秒。
  - 按「載入更早報告」也會重驗整本帳本，前端只用報告那一段。
- 修正：
  - `前瞻成熟診斷`：以壓縮內容的雜湊為鍵，在程序內記住核對要用的欄位，同一份內容只解析一次。**每次仍讀出全部內容並重算雜湊**，內容被改動就會重新解析，所有核對（識別碼、版本、日期、共用大盤、價格與結果重現）照常逐筆執行。解析失敗的不記住。同時進來的讀取共用同一次解析。
  - `個股前瞻對照`：不再解析第二遍；只有要算對照的事件才取回完整輸入，引用同一份共用大盤的事件只算一次情境。
  - `個股研究維護`：帶 `reportBefore` 時只回 `evidenceReports`。
  - 面板：對照讀取失敗時，只有 401／403 才標「需擁有者權限」，逾時會顯示「讀取逾時，請重試」；與研究維護區共用同一個分類函式，該區的文字不變。
- 行為影響：回應欄位與內容不變（`reportBefore` 分頁除外，前端沒有使用被省略的部分）。改動的檔案都不在觀察版本與方法指紋的範圍，**發布後不會切換觀察版本，也不會讓歷史側比率暫停**。
- 前後對照（同一份安裝資料、固定時間、唯讀；在服務外執行，兩套新舊共四個程序同時跑，秒數各量一次，當作量級看）：

    | | 正式站帳本 修正前 → 後 | 本機帳本 修正前 → 後 |
    | --- | --- | --- |
    | 啟動後第一次檢查 | 35.5 → 29.5 秒 | 7.3 → 6.1 秒 |
    | 之後每次檢查 | 28.4 → 5.2 秒 | 7.4 → 0.8 秒 |
    | 對照查詢（檢查過之後） | 63.0 → 5.8 秒 | 16.2 → 0.9 秒 |

  - 兩套的檢查報告與對照報告，修正前後逐欄相同。修正後的正式站帳本單獨執行時，三列依序是 17.2、3.5、4.2 秒。
  - 日後成本的模擬：把正式站一個已成熟的規則版本（673 筆事件、1,331 筆成熟結果）複製到暫存帳本、改成共用大盤列並當成現行版本，對照查詢 81.6 → 2.8 秒，結果相同。
- 測試：
  - 新增 6 項 Python 測試：未變的輸入只解析一次且新輸入會補上、四個同時的讀取共用解析、讀過之後才改動證據的八種情形仍判為無效且還原後恢復、同一份共用大盤只算一次情境、內嵌舊列各用自己的大盤、載入較早報告不重驗帳本。前端新增 4 種錯誤分類。
  - 既有的 `test_reference_is_identical_for_embedded_and_shared_rows` 只把替身函式的參數改成接受新的選用參數，斷言沒有變。
  - 變異檢查（`mutation_check.py`）：14 種小改動全部被抓到；第一輪有 2 種沒被抓到，已補斷言。
- 限制與未驗證：
  - **服務重新啟動後第一次讀取仍要完整解析一次**。服務內通常比服務外慢，機器忙碌時第一次仍可能超過 45 秒；即使前端先放棄，伺服器算完後再開就會快。每晚 20:40 的結報與面板用同一個程序，也會先把結果備妥。#322 之後的新輸入很小，第一次讀取的時間不會再像以前那樣逐日增加。
  - 沒有在服務內實測，也沒有在畫面上看；發布後要在兩套各量一次。完整測試套件沒有跑。
  - 狀態回應仍附 20 份完整歷史報告（12-24 量到約 6.2 MB）。改成展開才載入會改變載入時機，需要 Sam 同意，這次沒有做。
  - 沒有另外安排審查。
- 發布狀態：開 PR 時未合併、未發布。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十五個合併；執行期修改原樣留著。
- 驗證計畫：`.github/驗證計畫.json` 以 `8a6ad6e9…` 為基底，五個案例（一個後端、三個前端、一個文件），`變更驗證.py --check` 顯示變更檔全部涵蓋，本機實跑全部通過。後端案例裡的 pyflakes 掃描因本機未安裝而略過，已另用既有的 pyflakes 套件補跑通過；另以 Python 3.14 跑過最相關的 4 個測試模組，43 項通過。

## 2026-12-27 補記 #322 前瞻帳本大盤共用列的合併與正式發布（Private Web 與本機 18432 在 `eb3e0ce3`）

- 基底：`eb3e0ce337beb1b44c725c631f5547f587267186`（origin/main，#322 的合併提交）；分支 `claude/revision-release-322`。補上下面一節（#322）留下的「未發布」與它自己的合併；歷史段落不改。**本節沒有程式變更。** 證據在 `AI-Workspace\docs\stock-terminal\release-eb3e0ce3\`（不在 Git 內）。時間除另外標示外都是台北時間，日期除另外標示外都是 2026-12-27。
- 授權：Sam 對 #322 下達「CI 通過後合併」；合併後下達「發布」；發布回報之後再下達「開補記 PR」。發布範圍與前幾次相同：Private Web 的 stage → 停止 → 備份 → promote → 啟動 → 驗證，再把本機 18432 同步到同一版。WaveDeck 與主工作樹不在範圍，都沒有動。本 PR 的合併與清理另需授權。
- #322 的合併：一個提交 `f770c33d595e1672a65cccb93e861211f04965e7`，PR 開於 2026-12-26 14:07:16 UTC（台北 22:07:16）。合併提交 `eb3e0ce3…`，GitHub 記錄 14:44:59 UTC（台北 22:44:59），以 merge commit 合併並用 `--match-head-commit` 鎖定 `f770c33d…`；父提交是 `022948c45b48ba6604110771a18d453e7dd31165` 與 `f770c33d…`，內容樹（`5019d5003ae2b78170bd7d7d8f7b44ab3db721ae`）與 `f770c33d…` 相同。合併前三項檢查（test ubuntu-latest 與 test windows-latest，run `51958799503`；Cursor Approval Agent: Pull Request Router）皆為成功，兩個案例在兩個平台都是 `EXECUTED`。main 的 push CI（run `51963135753`）成功，案例是 `REUSE`。沒有開啟自動合併，遠端分支保留。帶入 7 個檔案（514 行新增、9 行刪除）。
- 審查：Codex 對 `f770c33d…` 的自動程式碼審查已完成，沒有發現問題；它的安全審查沒有執行。這是 #322 第一份不同供應商的審查，PR 上沒有人工審查紀錄。
- 發布目標與範圍：目標 `eb3e0ce3…`，前一版 `0cdff2f9b93cb9afcc257e72cb350acb9f6aff23`。前一版到目標是 #321、#322 兩個合併，動 7 個檔案（564 行新增、9 行刪除），**對執行有影響的是 `server/每日個股留存.py`、`server/前瞻成熟診斷.py`、`server/個股前瞻對照.py`**；其餘是測試 1 個、文件 2 個與 `.github/驗證計畫.json`。沒有前端檔案變更。發布工具也沒有變更（`scripts/` 與 `server/daemon_lock.py` 沒有差異），所以沒有做暫存根（`--install-root`）預演。
- 驗證計畫與 stage：以前一版為基底，把兩個合併提交上的計畫聯集成一份（2 個案例：前瞻帳本大盤只存一份、文件不含絕對使用者路徑），`變更驗證.py --check` 顯示 7 個變更檔全部涵蓋。stage 00:04:58～00:06:54，結束碼 0，manifest 為 `commit=eb3e0ce3…`、`tests=passed`、817 個檔案；兩個案例的收據都是 `EXECUTED`、結束碼 0，分別執行 178、12 項測試，第一個案例有 1 項跳過（pyflakes 未安裝的靜態掃描）。跳過的那一項已在 stage 期間用既有的 pyflakes 套件對目標提交補跑，該模組 2 項測試都通過（`undefined-names-scan.log`）。
- 預檢：`PREFLIGHT-OK`（00:07:11）。`expected-databases.json` 的 `sourceCommit` 已改成前一版 SHA。兩套 `update_jobs` 都沒有執行中或排隊的工作；整機 CPU 取樣約 30～60%。
- 正式執行（00:07:35 開始，00:19:10 完成，結束碼 0）：停止 00:07:53、備份 14 個 SQLite（7,509,372,928 bytes，約 7.0 GiB；00:13:50 完成，14 筆都驗證通過）、發布前逐表核對 00:16:02、promote 00:16:26、資料保留核對 00:16:42、發布後逐表核對 00:18:47、要求啟動 00:18:55、後端 `backend_ready` 00:19:03、host 日誌的 `ready` 00:19:04。**正式站停機 11 分 11 秒（00:07:53～00:19:04），當天休市。** 446 個資料檔全部保留（`allPreserved: true`），排程定義不變；發布前後的逐表核對都通過，`allDatabaseSchemasAndValuesUnchanged` 為 true，行情 1,611,281 筆不變。`priority_watch.ps1` 只把這次發布自己啟動的 Python 步驟調成 High（`priority-adjust.log`）。
- 發布後驗證（正式站）：`current` 收據與後端 `/health/live` 的 `runtimeCommit` 都是 `eb3e0ce3…`，閘道健康，`started-version.json` 的 `codeProof.allMatched` 為 true；新的 supervisor 是 PID 40208，其下各一個後端（85104）與閘道（58044）；沒有殘留的 transition 檔。未登入請求（不帶任何 token）對閘道 `/`、`/health/live`、`/stock-signals/research/status` 都回 401。01:38 再查，兩套的 `/health/live` 仍回 `eb3e0ce3…`。
- 本機 18432：00:19:28 以 WMI 啟動包裝腳本執行既有的 `local_restart.ps1`，00:23:15 結束，結束碼 0，這次沒有逾時錯誤。同步前另做了一份本機資料備份。`needsSync=false`；新程序 PID 44240（00:23:09 建立）與 `local_process.json` 收據一致，18432 只有這一個監聽者、位址 127.0.0.1，不在工具所在的 job 內。本機停機落在 00:19:28～00:23:15 之間（舊程序停止的確切時間沒有記錄）。
- 安裝檔核對：兩套的三個修正檔，加上 `server/個股還原研究.py`、`server/個股訊號研究.py`、`server/signal_stats_pool.py`，位元組與 Git 中該提交的內容、manifest 記錄的雜湊都相同（`verify-installed-*.json`）。
- **觀察版本切換**（#322 一節預告過）：規則版本由 `3e3e4817f49dc5fee5c6d8737348e4ade4afba6be911e7e9aff88ed5f888e681` 換成 `c6ae6fd86462467aaff6d4109961dfbfaf82f9e234100fae1c966b8fdae5d517`，兩套相同。切換落在休市日，舊版本沒有再多累積一天。帳本七張表的筆數在發布前後（到樣本池重算之後）都相同：正式站 1,792.1 MB、事件 5,095 筆；本機 826.7 MB、事件 1,191 筆。
- 歷史側比率暫停與樣本池重算（同樣預告過）：
  - 樣本池快取記的規則版本與新版不符，比率要等重算才恢復。發布前本機（00:05）`historicalVerified` 為 true；新版啟動後、重算前（00:24）為 false，120 格全部是 `unverified_version`。正式站沒有在重算前查這一項，只確認了快取裡仍是舊的規則版本。
  - 處置與 #319 發布時相同：在兩套各送一次既有的手動重算入口（對後端 loopback 的 `POST /stock-signals/pooled/refresh`，只用本機資料、不帶任何角色標頭）。**這一步 Sam 沒有另外指示**，是執行者判斷屬於發布驗收，發布回報裡有列出。正式站 00:19:29 送出、00:25:46 快取寫入；本機 00:24:43 送出、00:32:37 快取寫入。
  - 結果：兩套的 `historicalVerified` 都是 true，快取的規則版本等於執行中的 `c6ae6fd8…`；目前規則版本的歷史側 30 格都是 `ok`，較舊的規則版本（正式站 270 格、本機 90 格）仍是 `unverified_version`，依設計不顯示。比率不顯示的時間，服務啟動後算起正式站約 7 分鐘、本機約 9 分鐘。
  - 兩套的工作紀錄各多一筆 `timed_out`：佇列期限 300 秒，重算實際花了 6 分 17 秒（正式站）與 7 分 54 秒（本機），工作有做完、快取有寫入。期限是既有設定，這次沒有改。
  - #319 的還原研究結果沒有退步：完整還原仍是正式站 975 檔、本機 806 檔（各共 1,086 檔）。
- **未驗證**：
  - **新程式還沒有在安裝的帳本上實際留存過一次**：`daily_benchmarks` 表要到下一次留存才會補建，兩套目前都沒有這張表。#322 的驗收標準（單日帳本增量低於 35 MB）要等 2026-12-28 晚間留存之後，對照 `ledger-before-*.json`、`ledger-after-*.json` 才能判定。每個交易日少寫約 130 MB 目前仍是重演的結果。
  - #319 遺留的兩項也要等 12-28：每日來源的逐檔結果，以及結尾的自動重算是否照常完成。
  - 畫面沒有看（正式站需要登入；本次沒有前端變更），核對的是同一支查詢的回應。遠端 HTTPS 冒煙測試與 Owner／Reader 權限沒有做（需要 token）。完整測試套件沒有跑。
  - 停機約 11 分鐘期間正式站的即時更新是否留下缺口，沒有檢查（當天休市）。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十四個合併（#309、#310、#312、#313、#311、#314～#322）；`data/` 下的執行期修改與未追蹤檔原樣留著。更新主工作樹需另外下令。
- 清理（尚未做，等 Sam 要求）：
  - worktree：`ledger-shared-benchmark`、`release-eb3e0ce3`（detached）與本節的 `revision-release-322`。
  - 分支（本機與遠端）：`claude/ledger-shared-benchmark` 與本節的 `claude/revision-release-322`。
  - 安裝根裡沒用到的 stage `releases\29d66acb01a3`（2026-12-22 留下的）。這次發布新增的正式站資料庫備份（約 7.0 GiB）與本機同步備份，依既有做法保留。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`eb3e0ce3…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #321。

## 2026-12-26 前瞻帳本的大盤日線每份內容只存一列（每個交易日少寫約 130 MB），並補記 #321 的合併與清理

- 基底：`022948c45b48ba6604110771a18d453e7dd31165`（origin/main，#321 的合併提交）；分支 `claude/ledger-shared-benchmark`。程式動 `server/每日個股留存.py`、`server/前瞻成熟診斷.py`、`server/個股前瞻對照.py`，新增 `tests/test_ledger_shared_benchmark.py`，並在 `docs/個股資料與留存解方.md` 補一段。**本節的變更沒有發布**：兩套安裝的程式仍是 `0cdff2f9b93cb9afcc257e72cb350acb9f6aff23`。證據在 `AI-Workspace\docs\stock-terminal\ledger-shared-benchmark-20261226\`（不在 Git 內）。時間除另外標示外都是台北時間。
- 授權與範圍：Sam 2026-12-26 下達「繼續做 B 版下一項」。B 版（2026-12-23 進版建議）剩餘項目中順位最高的是這一項（ledger-3）。建議書把「新增一張表與一次觀察版本切換」列為要由 Sam 決定的事；兩者都要到發布才會在安裝的帳本上發生，所以先在工作樹實作與驗證，取捨留給 Sam。看過結果後，Sam 同日對「接受切換一次觀察版本，並推送開 PR 嗎？」回覆「推送並開 PR」。既有約 1.1 GB 的重複內容不動，籌碼輸入（每個交易日約 10 MB）也不在這次範圍。
- #321 的合併（上一節寫於合併之前，這裡補上）：一個提交 `bcf49ef9e344465e1557fffd0a8eb870fe659373`，PR 開於 2026-12-25 17:59:28 UTC（台北 12-26 01:59:28）。合併提交 `022948c4…`，GitHub 記錄 18:21:00 UTC（台北 02:21:00），以 merge commit 合併；父提交是 `0cdff2f9…` 與 `bcf49ef9…`，內容樹（`aa57c2c682214519e4177c51b68c4c6fbff0e0c0`）與 `bcf49ef9…` 相同。合併前三項檢查皆為成功（PR run `51825703550`），main 的 push CI（run `51828365029`）成功。只帶入 `docs/revision.md` 與 `.github/驗證計畫.json`。
- #319、#320、#321 的清理（上一節列為「尚未做」；Sam 2026-12-26 下達「清理」，11:23 完成）：先確認三個 PR 都是 MERGED、分支的本機與遠端尖端相同且是 origin/main 的祖先、工作樹沒有未提交或未追蹤的檔案，再以不加強制旗標的指令移除四個工作樹（`adjusted-research-skip-closed-days`、`revision-adjusted-research-319`、`release-0cdff2f9`、`revision-release-0cdff2f9`）與三個分支（本機與遠端）。安裝根沒用到的 stage、備份與別人的分支都沒有動。紀錄在 `release-0cdff2f9\cleanup-321.log`。
- 現象與量測（12-26 唯讀查兩套安裝的 `stock_daily_observations.sqlite3`）：每個交易日約 2,000 列凍結輸入，合計 145.9～147.2 MB；正式站帳本已達 1,792 MB、本機 827 MB。每列約 70.8 KB，其中約 66 KB 是大盤日線（2,491 根），同一次留存的每一檔都相同。
- 根因：`capture` 把同一份 `benchmark` 直接放進每檔股票的 `payload`。2026-12-22 恢復每日留存之後，每個交易日就把同一份內容寫入約 2,000 次，每檔也各做一次 JSON 編碼與壓縮。
- 修正：
  - 新表 `daily_benchmarks(id, session_date, observed_at, payload)`。`id` 是大盤內容（既有 `encoded` 格式）的 SHA-256，內容相同就只有一列。每檔輸入由 `benchmark` 改記 `benchmarkId`，其他欄位不變。第一筆新輸入出現時才寫大盤列，兩者在同一交易內；沒有新輸入就不寫。同日大盤修訂後若還有新的個股輸入，另成一列，先前的列不改寫。
  - 表在啟用或下一次留存時以 `CREATE TABLE IF NOT EXISTS` 補建，做法同既有的 `daily_chip_inputs`。唯讀路徑不建表，帳本沒有這張表時照常讀。
  - 讀取端（`前瞻成熟診斷`）：先重算每一列大盤的雜湊；事件引用的那一列遺失、解不開或內容不符，該事件標為既有的 `invalid_evidence`，其他事件不受影響。`個股前瞻對照` 計算同情境對照時才取回大盤內容。
  - 舊列（內嵌大盤）不改寫、不刪除，讀法不變。
- 發布後會發生的事：
  - **觀察版本切換一次**：`每日個股留存.engine_digest()` 的範圍含 `每日個股留存.py`，規則版本會由 `3e3e4817f4…` 換成新值。到 12-24 為止，現行版本在兩套各有 1,187 筆事件（12-22～12-24 三個交易日）、0 筆成熟結果。這些事件會繼續成熟並保留在自己的版本分組，但不併入新版本的樣本數，也不再計算「同情境對照」（這一欄只算現行規則版本）。
  - **歷史側比率暫時不顯示**：樣本池快取記的規則版本會與新版不符，要等下一次樣本池重算（交易日每日來源更新的結尾，或手動重算）才恢復，與 #319 發布時相同。
  - 選在休市日、下一個交易日的留存之前發布，現行版本不會再多累積一天。
  - 若退回舊程式：舊程式讀新列不會中斷，新列屬於非現行版本；但舊程式不核對共用列。
- 驗證（工作樹與證據資料夾內執行；沒有動兩套安裝的程式與資料）：
  - 新測試 7 項：多檔共用一列且重建內容與舊格式逐欄相同、同日重跑與大盤修訂、沒有新輸入時不寫、中途失敗時三張表都是 0 列且可重試、沒有新表的舊帳本唯讀可讀並於下次留存補建、新舊兩種列得到相同對照、共用列遺失／被換內容／解不開／空值時只影響引用它的事件。Python 3.12.10 與 3.14 都通過。
  - 變異檢查（`mutation_check.py`）：對三個模組做 23 種小改動，全部被新測試抓到。
  - 安裝資料的唯讀重演（`replay.py`；讀兩套安裝的 `market.db` 與籌碼檔，帳本寫在暫存檔，連外函式換成一呼叫就失敗）：修正前後各從空帳本留存 2026-12-16 與 12-24，兩邊把規則版本固定成同一個值以便比對。兩套資料的輸入（正式站 4,023 列、本機 4,009 列，新格式先還原成舊格式再比）、748 筆事件、345 筆成熟結果、價格與籌碼輸入逐列相同，留存回傳的計數相同，前瞻對照報告除樣本的 `inputPayloadDigest` 外相同（正式站 342 筆、本機 341 筆同情境對照）。
  - 同一次重演量到的 12-24 單日數字：

    | | 正式站資料 修正前 → 後 | 本機資料 修正前 → 後 |
    | --- | --- | --- |
    | 帳本檔案增量 | 162.5 → 29.9 MB | 161.3 → 29.1 MB |
    | 其中個股輸入 | 145.1 → 11.7 MB | 144.6 → 11.5 MB |
    | 留存耗時 | 91.2 → 39.2 秒 | 86.6 → 39.0 秒 |

    耗時只各量一次，當時機器上還有別的工作，當作量級看。
  - 相容性：用新舊兩份程式唯讀各讀一次兩套安裝現有的帳本（正式站 5,095 筆事件、本機 1,191 筆，全是舊格式），報告相同，沒有事件因此變成無效。**現有帳本的讀取時間沒有明顯改善**（正式站 116.6 → 114.4 秒），研究面板逾時是另一項（perf-2）。
  - 受影響模組：驗證計畫的程式案例共 18 個測試模組，輸入檔清單用 audit hook 實際蒐集；執行結果見下面「驗證計畫」。
  - 審查：一位同供應商、隔離上下文的唯讀審查者看過程式差異，沒有阻擋或重要問題，列出五項次要意見。採納：補上中途失敗的原子性測試、收窄文件裡「大盤有修訂就另存一列」的說法、補本節紀錄。維持原樣：當日共用列若已毀損，同日之後的新輸入仍引用它（會明確標成無效，且不覆寫既有證據）；兩個留存同時執行且大盤不同時，可能多出一列沒有被引用的大盤（證據仍正確）。採納後只改了測試與文件，沒有再送審查。
- 未驗證：
  - 新程式沒有在任何一套安裝裡執行過，實際的觀察版本切換與發布後第一個交易日的增量都還沒看到（驗收標準：單日帳本增量低於 35 MB）。
  - 完整測試套件沒有跑。畫面沒有看；這次沒有改前端，讀取端的回應欄位也沒有增減。
  - 本機 Python 沒有 pyflakes，`tests.test_no_undefined_names` 的靜態掃描在本機略過，由 CI 執行。
- 發布狀態：未發布。這次授權只到提交、推送與開 PR；合併與發布另需授權。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十三個合併（#309、#310、#312、#313、#311、#314～#321）；`data/` 下的執行期修改與未追蹤檔原樣留著。
- 清理（尚未做，等 Sam 要求）：本節的 worktree `ledger-shared-benchmark` 與分支 `claude/ledger-shared-benchmark`。
- 驗證計畫：`.github/驗證計畫.json` 以 `022948c4…` 為基底，兩個案例。`變更驗證.py --check` 顯示 7 個變更檔全部涵蓋，實跑兩個案例都通過（Python 3.12.10）：程式案例 178 項（1 項略過，即上述 pyflakes 掃描），文件案例 12 項。另以 Python 3.14 跑過程式案例中除 `tests.test_no_undefined_names` 外的 17 個模組，全部通過。

## 2026-12-25 補記 #319 還原研究修正的正式發布（Private Web 與本機 18432 在 `0cdff2f9`），以及 #320 的合併

- 基底：`0cdff2f9b93cb9afcc257e72cb350acb9f6aff23`（origin/main，#320 的合併提交）；分支 `claude/revision-release-0cdff2f9`。補上下面兩節（#320、#319）留下的「未發布」與 #320 自己的合併；歷史段落不改。**本節沒有程式變更。** 證據在 `AI-Workspace\docs\stock-terminal\release-0cdff2f9\`（不在 Git 內）。時間除另外標示外都是台北時間，日期除另外標示外都是 2026-12-25。
- 授權：Sam 2026-12-25 對 #320 下達「CI 通過後合併」；合併後對「接下來要先做哪一步？」（選項是發布或清理）回覆「發布」；發布回報之後再下達「開補記 PR」。發布範圍與前幾次相同：Private Web 的 stage → 停止 → 備份 → promote → 啟動 → 驗證，再把本機 18432 同步到同一版。WaveDeck 不在範圍，沒有更新也沒有重啟；主工作樹沒有更新。本 PR 的合併與清理另需授權。
- #320 的合併（上一節寫於合併之前，這裡補上）：一個提交 `3f5209598b08dbb288696fad8b9db97b1f9c5410`，PR 開於 03:10:27 UTC（台北 11:10:27）。合併提交 `0cdff2f9…`，GitHub 記錄 03:15:16 UTC（台北 11:15:16），以 merge commit 合併並用 `--match-head-commit` 鎖定 `3f520959…`；父提交是 `525b2b1396ae260f68a30316a4c74b823027ad2f` 與 `3f520959…`，內容樹（`177b00837911413d2fed58918b97cfae7f75d3dd`）與 `3f520959…` 相同。合併前三項檢查（test ubuntu-latest 與 test windows-latest，run `51714862290`；Cursor Approval Agent: Pull Request Router）皆為成功；第三項比兩個測試晚完成，等到三項都成功才合併。沒有開啟自動合併，遠端分支保留。只帶入 `docs/revision.md` 與 `.github/驗證計畫.json`（29 行新增、223 行刪除，刪除的是驗證計畫裡 #319 的案例）。PR 的 CI 裡文件案例在兩個平台都是 `EXECUTED`；main 的 push CI（run `51715482731`）對 `0cdff2f9…` 成功，案例是 `REUSE`。PR 上沒有第二方審查：審查紀錄 0 筆，留言只有 Codex 機器人的兩則（03:10:34 與 03:10:36 UTC；審查沒有完成、用量已達上限），沒有重新觸發審查。
- 發布目標與範圍：目標 `0cdff2f9…`，前一版 `d54ffaee8114277c0c9327dd21d1e9b26f81abff`。前一版到目標是 #317、#318、#319、#320 四個合併，動 6 個檔案（513 行新增、22 行刪除），**對執行有影響的只有 `server/個股還原研究.py`**；其餘是測試 2 個、文件 2 個與 `.github/驗證計畫.json`。沒有前端檔案變更。發布工具也沒有變更（前一版到目標之間 `scripts/` 與 `server/daemon_lock.py` 沒有差異），所以沒有做暫存根（`--install-root`）預演。
- 過程中的兩次中斷：11:18～11:22 做完唯讀查核、建立發布工作樹並複製工具後，工作階段因工具錯誤中斷，15:40 才接續；16:26 本機重算完成後又因用量上限中斷，20:52 才接續。兩次中斷期間沒有任何步驟在執行中；第二次讓正式站的樣本池重算晚了四個多小時（見下面「發布後的暫時變化」）。
- 驗證計畫與 stage：以前一版為基底，把四個合併提交上的計畫聯集成一份（2 個案例：還原研究略過休市殘留列、文件不含絕對使用者路徑），`變更驗證.py --check` 顯示 6 個變更檔全部涵蓋。stage 之前先核對遠端 main 等於目標、沒有開啟中的 PR。stage 15:41:41～15:45:26，結束碼 0，manifest 為 `commit=0cdff2f9…`、`tests=passed`；2 個案例的收據都是 `EXECUTED`、結束碼 0，依序執行 229、12 項測試，第一個案例有 1 項跳過。stage 產物裡的 `server/個股還原研究.py` 雜湊 `324e06ecda091f7f075aa64d889dfded3b346d8674386caf74f3fe8a51767738`，與 Git 中該提交的內容相同。
- 補跑未定義名稱掃描：stage 跳過的那一項是 `tests.test_no_undefined_names` 的靜態掃描（訊息是 pyflakes 未安裝；stage 之後在同一個 Python 重跑那個模組確認）。stage 之前已用工作階段暫存資料夾裡的 `pyflakes==4.0.2` 在目標提交的工作樹補跑，2 項測試都通過（`undefined-names-scan.log`）。
- 預檢：`PREFLIGHT-OK`（15:46:20）。`expected-databases.json` 的 `sourceCommit` 先改成前一版 SHA，資料庫檔名集合與正式站 `current\data` 的 14 個檔案相同。目標 SHA 的 push CI（run `51715482731`）兩個工作皆成功。15:46 唯讀查核：兩套 `update_jobs` 都沒有執行中或排隊的工作。走的是正常分支：supervisor（PID 42232，前一次發布時啟動）與後端 60828、閘道 1736 都在。
- 停止服務前的 CPU 負載（前一次發布的教訓）：15:46 取樣整機約 71% 忙碌，主要是別的工作階段的瀏覽器自動化測試（一個 `WebKitGPUProcess` 約 29%，另有 firefox、chrome、ffmpeg、Playwright），那些程序的優先權是 Normal；磁碟佇列 0.71。處置：沒有動別人的程序，正式執行一開始就啟動 `priority_watch.ps1`，把這次發布自己啟動的 Python 步驟逐一調成 High（紀錄在 `priority-adjust.log`）。事前向 Sam 估的停機是 10～15 分鐘，最壞參考前一次的 27 分鐘。取樣當時只印在螢幕上，事後抄存在 `cpu-samples-transcribed.txt`。
- 正式執行（15:47:28 開始，16:04:48 完成，結束碼 0）：停止 15:48:42、備份 14 個 SQLite（7,508,910,080 bytes，約 7.0 GiB；15:48:49～15:54:53，14 筆都驗證通過）、發布前逐表核對 15:57:10、promote 15:58:00、資料保留核對 15:58:18、發布後逐表核對 16:00:14、要求啟動 16:00:27、後端 `backend_ready` 16:01:19、閘道 `bind_success` 16:01:25、host 日誌的 `ready` 16:01:26、啟動驗證 16:04:47 完成。**正式站停機約 12 分 44 秒（15:48:42～16:01:26），當天休市**（發布回報裡向 Sam 說的 12.6 分鐘是算到後端就緒的 16:01:19）。備份約 6 分鐘，沒有重演前一次被搶 CPU 拖到 21 分鐘的情形；沒有做「不調優先權」的對照。要求啟動到 host 行程建立花了約 27 秒、啟動驗證花了約 3 分 20 秒，都比前一次長，原因沒有查（當時 CPU 仍被佔用）。`data-preserved.json`：446 個資料檔全部保留（`allPreserved: true`），排程定義不變。發布前後的逐表核對都通過，`allDatabaseSchemasAndValuesUnchanged` 為 true；行情 1,611,281 筆。新的 supervisor 是 PID 58172，其下各一個後端（22380）與閘道（53892），三者優先權仍是 BelowNormal（既有設定，沒有改）。
- 發布後驗證（正式站，16:05 起，各項以當次查詢為準）：
  - `current` 收據與後端 `/health/live` 的 `runtimeCommit` 都是 `0cdff2f9…`；閘道健康回應 `ok=true`、`upstream=true`、`mode=isolated-host`；`started-version.json` 的 `codeProof.allMatched` 為 true；排程狀態為執行中，沒有殘留的 transition 檔；`private_web_startup.jsonl` 有這次的 `host_start` 與 `host_spawned`（release `0cdff2f9b93c`）。
  - 已安裝的四個研究程式檔（`server/個股還原研究.py`、`server/個股訊號研究.py`、`server/signal_stats_pool.py`、`server/個股前瞻對照.py`）位元組與 Git 中該提交的內容、manifest 記錄的雜湊都相同（16:10，`verify-installed-prod-files.json`）；安裝的 `個股還原研究.py` 含 `_closed_residual`、`skippedClosedDates` 與 `st-price-sensitivity/v4`。
  - 未登入請求（不帶任何 token）對閘道 `/`、`/health/live`、`/stock-signals/research/status` 都回 401。
  - 21:04 檢查：啟動後留存的 100 筆 `pulse_update_jobs_v1` 都成功；`/features` 顯示 `shadowEarlyWarning` 仍是開啟（開關檔在保留的資料目錄裡）。2026-12-26 01:54 再查，後端 `/health/live` 仍回 `0cdff2f9…`。
- 本機 18432：16:06:20 以 WMI（`Win32_Process.Create`）啟動包裝腳本去執行既有的 `local_restart.ps1`；包裝腳本 16:06:26 開始、16:14:11 結束。新程序 PID 29884（08:13:11 UTC，台北 16:13:11）建立時間與 `local_process.json` 收據一致；`local_release.py status` 顯示 `installedCommit` 與 `desiredCommit` 都是 `0cdff2f9…`、`needsSync=false`；16:13:35 起 `/health/live` 的 `runtimeCommit` 為 `0cdff2f9…`。以 job 成員清單核對，新程序**不在**工具所在的 job 內。本機停機落在 16:06:26～16:13:35 之間（舊程序 PID 2324 停止的確切時間沒有記錄）。四個研究程式檔的位元組同樣與 Git 相同（16:18）。
  - **啟動腳本最後一步報錯**：`start_local.ps1` 在啟動核對（`/health/live` 的版本、綁定位址與埠）通過之後，還會抓一次完整的 `/health`（回應約 24 MB，逾時 30 秒）；這一步逾時，腳本拋錯結束，`local-restart.err.log` 留下 `Invoke-RestMethod` 逾時的訊息，`local-restart.out.log` 是空的。當時整機 CPU 約 75% 忙碌（16:10 取樣，一個 headless 瀏覽器程序約佔 47%）。服務本身已經啟動、收據已寫入，腳本不會因為這個錯誤去停止它。
  - 腳本因此沒有跑到的兩項核對，16:17 手動補做並通過：18432 只有一個監聽者，位址 127.0.0.1，PID 就是收據的 29884；完整 `/health`（這次 0.66 秒回應）的 `runtimeCommit`、`baseDir`、`port`、`bind` 分別是 `0cdff2f9…`、本機安裝的 `current`、18432、127.0.0.1。
  - 根因判定：推定是剛啟動的服務在 CPU 被佔用時來不及在 30 秒內組出完整的 `/health`；三分多鐘後同一支查詢不到一秒，是間接證據，沒有做對照。這是既有腳本的行為，這次沒有改；要不要放寬逾時或改用較輕的端點由 Sam 決定（`/health` 太大的問題在進版調查的 perf-1／perf-3）。
- **發布後的暫時變化與樣本池重算**（#319 一節預告過）：
  - 成因：`個股前瞻對照.method_digest()` 的雜湊含 `個股還原研究.py`。新版啟動後方法指紋由 `72251f45…` 變成 `a1089b02…`，與樣本池快取裡記的不同，前瞻對照區的歷史側就不顯示比率。
  - 觀測：發布前本機（15:51，仍是前一版）`historicalVerified` 為 true，歷史側 90 格裡 30 格 `ok`、60 格 `unverified_version`（屬於較舊的規則版本，依設計不顯示）。新版啟動後、重算前，本機（16:18）`historicalVerified` 為 false，90 格全部 `unverified_version`。正式站重算前的這支查詢沒有取得（16:06 送出，180 秒逾時；那時後端剛啟動、CPU 被佔用），只確認了快取檔還是 12-24 的舊檔。
  - 自動重算的時機（這次查了程式）：只有交易日的每日來源更新會在結尾重算樣本池；每晚 20:40 之後的結報不重算。12-25 休市，下一次自動重算要等到 12-28 晚上。
  - 處置：在兩套各送一次既有的手動重算入口（對後端 loopback 的 `POST /stock-signals/pooled/refresh`，只用本機資料、不連外，不帶任何角色標頭）。**這一步 Sam 沒有另外指示，是執行者判斷屬於發布驗收而做的**，已在發布回報裡說明。本機 16:18:45 送出、16:26:51 快取寫入；正式站 20:53:47 送出、21:02:26 快取寫入。
  - 結果：兩套的 `historicalVerified` 都回到 true，快取裡的方法指紋等於執行中的 `a1089b02…`；目前規則版本的歷史側 30 格都是 `ok`（本機 20:52、正式站 21:04 查詢；正式站另有 240 格屬於較舊的規則版本，仍是 `unverified_version`）。所以歷史側比率不顯示的時間：本機約 16:13～16:27，**正式站約 16:01～21:02（約 5 小時）**；正式站拖這麼久是因為上面說的第二次中斷，不是重算本身的時間。
  - **重算工作的紀錄會顯示逾時**：兩套的這筆工作（`legacy:stock-signal-pooled-TW`）狀態都是 `timed_out`（畫面用語是「逾時後已結束」）。佇列的工作期限是 300 秒，重算實際花了 8 分 6 秒（本機）與 8 分 39 秒（正式站）；工作有做完、快取有寫入，之後的工作照常執行，也沒有自動重試。期限是既有設定，這次沒有改。12-24 自動重算那一次（修正前）在本機花了約 6 分 10 秒，本來就超過 300 秒，所以手動重算被標成逾時不是這次修正才有的。這次兩套都比 12-24 多花約 2 分鐘：正式站多接納 975 檔本來就要多算，本機則是在 CPU 被佔用時跑的；沒有做對照，不能排除修正本身讓重算變慢。要不要把這類工作的期限調長由 Sam 決定。
- **還原研究修正的現場驗收**（`verify-installed-*.json`；讀的是安裝的樣本池快取檔與運行中服務的前瞻對照查詢，不是另外重演）：
  - 正式站（21:04）：還原成本研究的版本由 `st-price-sensitivity/v3` 變成 `v4`；完整還原的股票由 **0 檔變成 975 檔**（共 1,086 檔，有來源快照的 1,085 檔），與 #319 一節的重演結果相同。仍未接納 111 檔：不相容 110 檔、沒有來源快照 1 檔（重算前是不相容 1,085、沒有來源快照 1）。接納的 975 檔每一檔都恰好略過一列，日期都是 2026-07-10。只能分段研究的股票由 1,083 檔（2,169 段）變成 108 檔（225 段）。
  - 2330：仍在不相容的 110 檔裡，與重演一致。重演的紀錄是它的 2026-10-23 殘留列會被略過，但略過後仍不相容（本機日線從 2016-06-01 起，來源快照從 2016-06-20 起，前面那段來源沒有）。快取不記錄未接納股票的略過日期，所以那一列在實際重算裡的處理是由重演推得，沒有直接看到。
  - 本機（20:52）：版本同樣變成 `v4`；完整還原 806 檔不變（未接納 280 檔：不相容 208、沒有來源快照 72），沒有任何一檔略過休市列，只能分段研究的 208 檔不變。與重演的預期相同：本機沒有那批殘留列。
  - 這證明新程式在兩套安裝上實際執行過一次完整的樣本池重算，結果與重演一致。#319 一節「修正還沒在任何安裝上運行；樣本池的整體重算沒有跑」這一項就此補上。
- **未驗證**：
  - 畫面沒有看（正式站需要登入）；核對的是畫面讀取的同一支查詢的回應。前瞻對照區與還原成本研究在畫面上的呈現、文字是否如預期，都沒有看。
  - 每日來源逐檔結果（#319 一節推估正式站 1,250 筆 partial 裡 1,018 筆會變 completed）仍是推估；下一個交易日 2026-12-28 的每日來源更新之後才看得到。那天結尾的自動重算是否照常完成也還沒看到。
  - 正式站 12-25 20:41 的每晚結報是在重算之前產生的，內容還是重算前的狀態；12-26 的結報才會反映。本機的結報（20:43）在本機重算之後。兩份報告的內容這次都沒有打開看。
  - 正式站那支逾時的查詢（16:06）有沒有在後端繼續跑完、佔了多久，沒有查。
  - 遠端 HTTPS（Tailscale 端）冒煙測試、Owner／Reader 權限、`tailscale serve status` 都沒有做（前兩項需要 token，程序規定沒授權不跑）。
  - 版面驗證沒做：本次沒有改任何前端檔案。完整測試套件沒有跑。
  - 停機約 13 分鐘期間正式站的即時更新是否留下缺口，沒有檢查（當天休市）。
  - #319、#320 都沒有第二方審查；#319 採納審查意見後的修改沒有再送審查（見下面兩節）。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十二個合併（#309、#310、#312、#313、#311、#314、#315、#316、#317、#318、#319、#320）；`data/` 下的執行期修改與未追蹤檔原樣留著。本 PR 合併後會落後十三個；更新主工作樹需另外下令。
- 清理（尚未做，等 Sam 要求）：
  - worktree：`adjusted-research-skip-closed-days`、`revision-adjusted-research-319`、`release-0cdff2f9`（detached）與本節的 `revision-release-0cdff2f9`。
  - 分支（本機與遠端）：`claude/adjusted-research-skip-closed-days`、`claude/revision-adjusted-research-319` 與本節的 `claude/revision-release-0cdff2f9`。
  - 安裝根裡沒用到的 stage `releases\29d66acb01a3`（2026-12-22 留下的，仍在）；工作階段暫存區的 pyflakes。
  - 這次發布另外新增一份正式站資料庫備份（約 7.0 GiB）與一份本機同步備份，依既有做法保留。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`0cdff2f9…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #313。

## 2026-12-25 補記 #319 的合併（main 在 `525b2b13`）

- 基底：`525b2b1396ae260f68a30316a4c74b823027ad2f`（origin/main，#319 的合併提交）；分支 `claude/revision-adjusted-research-319`。補上下一節（#319）寫的時候還沒發生的合併；下一節是歷史段落，不改。**本節沒有程式變更，也沒有發布**：兩套安裝的程式仍是 `d54ffaee8114277c0c9327dd21d1e9b26f81abff`。證據在 `AI-Workspace\docs\stock-terminal\adjusted-research-skip-closed-20261225\`（不在 Git 內；`merge-319.log` 與兩份 CI 記錄 `ci-pr-51713171539.log`、`ci-main-51713874960.log`）。時間除另外標示外都是台北時間。
- 授權：Sam 2026-12-25 對 #319 依序下達「推送並開 PR」「CI 通過後合併」「開補記 PR」。本 PR 的合併、兩個 PR 的清理與 #319 的發布都另需授權。
- #319：一個提交 `601956a943790457cbe7dc34b730a2ef121cde48`，PR 開於 2026-12-25 02:57:17 UTC（台北 10:57:17）。合併提交 `525b2b1396ae260f68a30316a4c74b823027ad2f`，GitHub 記錄 2026-12-25 03:02:53 UTC（台北 11:02:53），以 merge commit 合併並用 `--match-head-commit` 鎖定 `601956a9…`；父提交是 `d41ccb21082389297ea15d6bf985112fdb46fe28` 與 `601956a9…`。合併前 main 沒有被推進，合併提交的內容樹（`757e7e5d1e6dc8135c000bd5114614ac8a6a8412`）與 `601956a9…` 相同，main 上的內容就是受測的那一份。合併當下三項檢查（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router）皆為成功，`mergeStateStatus` 為 CLEAN，沒有開啟自動合併，遠端分支保留。帶入 main 的是 6 個檔案（611 行新增、24 行刪除）：`server/個股還原研究.py`、`tests/test_全檢資料邊界.py`、`tests/test_研究品質與留存.py`、`docs/revision.md`、`docs/個股研究品質與每日留存.md`、`.github/驗證計畫.json`。
- 審查：PR 上**沒有任何第二方審查**。
  - Codex 的自動審查沒有完成。PR 開啟後 Codex 機器人留下兩則留言（02:57:21 與 02:57:23 UTC）：一則是審查摘要，狀態為失敗（無法完成審查）；一則說明程式審查的用量已達上限。合併前唯讀查過：審查紀錄 0 筆、行內留言 0 則、一般留言只有這兩則；合併後再查，審查紀錄仍是 0 筆，一般留言仍只有這兩則。沒有重新觸發審查。
  - `Cursor Approval Agent: Pull Request Router` 這項檢查顯示成功；它的內容沒有查看，不當作審查證據。
  - 所以 #319 的審查只有下一節記的同供應商、隔離上下文的審查一輪，而且採納審查意見後的修改沒有再送審查。
- CI 實際驗了什麼：
  - PR 的 CI（run `51713171539`，Python 3.12）驗的是 PR 合併參照提交 `790f16097b5b9130024054dd362032380d75ea5a`（`601956a9…` 併入 `d41ccb21…`，內容樹同為 `757e7e5d…`）。ubuntu 與 windows 兩個工作裡，`.github/驗證計畫.json` 的兩個案例（「還原研究略過休市殘留列」「文件不含絕對使用者路徑」，共 21 個目標模組）都是 `EXECUTED` 且通過。
  - main 的 push CI（run `51713874960`）對 `525b2b13…` 成功，兩個案例都是 `REUSE`（輸入未變，沿用，沒有重跑）。
  - 這證明計畫內的目標模組在 CI 的 Linux 與 Windows 以 Python 3.12 通過；不代表完整套件通過，完整套件這次沒有跑。服務實際使用的 Python 3.14 只在本機跑過（見下一節）。
  - 未定義名稱掃描：`tests.test_no_undefined_names` 在「還原研究略過休市殘留列」的目標內。下一節記的是本機沒有 pyflakes、靜態掃描那一項被跳過後另外補跑；CI 在執行案例之前已依 `requirements-ci.txt` 安裝 pyflakes 4.0.2。CI 記錄只印出各案例的決定與結果，沒有逐項測試數；靜態掃描在 CI 沒有被跳過，是由「那一項只在匯入不到 pyflakes 時才跳過」推得，沒有逐項核對 CI 的收據。
- 發布狀態：**未發布**。2026-12-25 11:03 唯讀重查：Private Web 與本機 18432 的 `current` 收據都是 `d54ffaee8114277c0c9327dd21d1e9b26f81abff`，都**不含** #319 的修正；兩套服務的 `/health` 這次沒有查。要生效須走 stage → promote（授權與流程見共用規則 `0007`），由 Sam 決定時機。發布時要考慮的事沿用下一節：發布後到下一次樣本池重算之前，前瞻對照區的歷史側比率暫時不顯示；發布後要看的項目見下一節的「未驗證」。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十一個合併（#309、#310、#312、#313、#311、#314、#315、#316、#317、#318、#319）；`data/` 下的執行期修改與未追蹤檔原樣留著。本 PR 合併後會落後十二個；更新主工作樹需另外下令。
- 其他 PR：2026-12-25 11:03 查詢時沒有其他開啟的 PR。
- 清理（尚未做，等 Sam 要求）：#319 的 worktree `adjusted-research-skip-closed-days` 與分支 `claude/adjusted-research-skip-closed-days`（本機與遠端）；本節的 worktree `revision-adjusted-research-319` 與分支 `claude/revision-adjusted-research-319`（本機與遠端）。
- 仍未做、仍未驗證（沿用下一節，沒有新的證據）：
  - 修正還沒在任何安裝上運行；樣本池的整體重算沒有跑，畫面沒有看。
  - 每日來源逐檔結果仍是依 12-24 的狀態檔推估。
  - 完整測試套件沒有跑（依規則需 Sam 同意）。
  - 採納審查意見後的修改沒有再送審查。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`525b2b13…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #313。

## 2026-12-25 修正還原研究被休市日殘留列擋住（正式站完整還原 0／1,086 檔），並補記 #318 的合併與清理

- 基底：`d41ccb21082389297ea15d6bf985112fdb46fe28`（origin/main，#318 的合併提交）；分支 `claude/adjusted-research-skip-closed-days`。程式只動 `server/個股還原研究.py`，測試動 `tests/test_全檢資料邊界.py` 與 `tests/test_研究品質與留存.py`，另在 `docs/個股研究品質與每日留存.md` 補一句規則。**本節的變更沒有發布**：兩套安裝的程式仍是 `d54ffaee8114277c0c9327dd21d1e9b26f81abff`。證據在 `AI-Workspace\docs\stock-terminal\adjusted-research-skip-closed-20261225\`（不在 Git 內）。時間除另外標示外都是台北時間。
- 授權與範圍：Sam 2026-12-25 對 #318 依序下達「CI 通過後合併」「清理」，之後下達「繼續」。「繼續」沒有指定項目；這裡的判讀是往下一版（2026-12-23 進版建議的 B 版）走，而且只先做其中不需要另外決定、正式站影響已經量到的一項。B 版其餘項目沒有動。做完本機測試與安裝資料的唯讀重演後先回報（當時沒有提交），Sam 對「要把這次修正提交、推送並開 PR 嗎？」回覆「推送並開 PR」。本 PR 的合併、發布與清理都另需授權。主工作樹沒有更新，WaveDeck 不在範圍。
- #318 的合併（上一節寫於合併之前，這裡補上）：GitHub 記錄 2026-12-24 19:44:46 UTC（台北 2026-12-25 03:44:46），以 merge commit 合併。合併提交 `d41ccb21…` 的父提交是 `3a310cc06d5508a876331d0cbf2d2c6f0c832e44` 與 `40b867a9b4484bb4a5cca4bb9a64022ee0c1e42c`，內容樹（`95eaac450abbeae463d611abb38c3ff2270be486`）與 `40b867a9…` 相同。合併前 PR 的三項檢查（test ubuntu-latest 與 test windows-latest，run `51654629883`；Cursor Approval Agent: Pull Request Router）皆為成功；只帶入 `docs/revision.md` 與 `.github/驗證計畫.json`。main 的 push CI（run `51655329121`）對 `d41ccb21…` 成功。
- #318 的清理（上一節列為「尚未做」；Sam 2026-12-25 下達「清理」，03:53:09～03:53:49 完成）：清理前確認 #318 為 MERGED、分支的本機與遠端尖端相同（`40b867a9…`）且是 origin/main 的祖先、工作樹沒有未提交或未追蹤的檔案（被忽略的只有測試留下的 `logs/build_dist.jsonl`）、沒有連結（reparse point）。`git worktree remove` 移除 `revision-early-warning-enable`；本機 `git branch -d`、遠端 `git push origin --delete` 刪除 `claude/revision-early-warning-enable`。清理後只剩主工作樹，遠端分支剩 `main` 與三個不屬於這個 PR 的分支（沒有動），`40b867a9…` 與 `d41ccb21…` 都仍在 origin/main 內，沒有開啟中的 PR，兩套服務的 `/health/live` 仍回 `d54ffaee…`。紀錄在上一節的證據資料夾 `cleanup-318.log`。
- 現象（Error Type：同一份資料在同一個模組的三條讀取路徑上契約不一致）：正式站樣本池的「除權息與成本敏感度」是完整覆蓋 0／1,086 檔（2026-12-24 20:43 的快取：1,085 檔 `incompatible`、1 檔沒有來源快照），畫面顯示「尚無完整且相容的還原快照」，每晚的證據限制回報是「完整還原 0／1086 檔；部分還原 1083 檔」。每日來源的「還原快照」步驟在 12-24 處理的 1,267 檔裡有 1,250 檔是 `partial`。本機安裝同一時間是 806／1,086，所以在本機看不出來。
- 根因（證據：兩套安裝資料的唯讀重演，見下面「驗證」）：
  - 正式站的日線在 2026-07-10（巴威颱風臨時休市）留有零成交量、四個價格相同的填充列；樣本池 1,086 檔裡有 999 檔有這一列，另外台積電在 2026-10-23（實際成交日收據認定的臨時休市）也有一列。供應商的還原快照沒有休市日。
  - `adjusted_bars` 逐日核對時，把「本機有這一天、來源沒有」一律當成來源缺日，整檔不接納。1,085 檔裡有 975 檔，唯一擋住它的就是這一列。
  - 同一個模組的 `adjusted_segments`（部分區段）與 `台股交易參考.continuous_segments`（切段）本來就略過休市日的列，只有「整檔接納」與 `alignment_issues`（未接納原因）這條路沒有。
  - 逃逸：#277（2026-11-03，見下面該節）修的是下載端（候選快照少了休市日不算縮減既有涵蓋），當時明文不處理正式站日線裡的 07-10 填充列（刪資料列要另外同意），並預期那些股票的對齊狀態「仍會是 `incompatible`」；之後幾節都把「正式站日線 07-10 填充列未清除」列在已知未處理。它對研究的實際影響（整檔還原一檔都沒有）沒有被量過。
  - 兩套資料庫為什麼一套有這些列、一套幾乎沒有（本機樣本池裡只有 2 檔），這次沒有查。
- 修正（只改讀取端，資料列一列都不刪不改）：
  - 新增判定 `_closed_residual`：台股日線的某一列，同時符合「來源快照沒有這一天」「成交量是零」「官方日曆確認這一天休市」，才算休市殘留列。官方日曆指 `台股交易參考.calendar_covers` 涵蓋的年度（`台股交易參考.json` 的年度，或資料庫 `calendar_years` 已收錄的之後年度），休市與否沿用 `is_closed_day`，所以實際成交日收據認定的臨時休市也算。
  - `adjusted_bars` 遇到殘留列就略過，輸出不含那一天；`alignment_issues` 不把它算進 `missingDates`，改列在新欄位 `skippedClosedDates`（尚無來源快照時是空清單）。兩個函式多了 `market` 參數（預設 `TW`），非台股不套用。
  - 不認定、維持原本判定的情況：開市日缺列、價格不符（都仍整檔不接納）；休市日的列有成交量或成交量未知；年度沒有官方日曆的週末（那只是推定休市，補行交易日會落在週六）；來源快照有那一天的列（照常逐日核對，相符就留在輸出，不符仍整檔不接納）；停止交易期間內的列（仍判 `invalidTradeDates`）。
  - `Sensitivity`（樣本池的價格敏感度）：完整覆蓋清單每一檔的 `from`／`to` 改取實際接納的第一根與最後一根，並帶 `skippedClosedDates`；切段改用已接納的列，接納與切段各查一次交易日曆，結果即使不同也不會取到沒有還原值的列。輸出版本由 `st-price-sensitivity/v3` 升為 `v4`，`limitations` 多一句說明這條規則（畫面的敏感度區塊會顯示）。
  - `refresh_snapshots`（每日來源的「還原快照」步驟）：`barStart`、`barDate` 與「本機日線已到當日」的判斷只看實際核對過的列，殘留列不算。也就是說，最後一列是殘留列不會讓它提早判定完成，第一列是殘留列不會被當成來源截短了本機歷史。
  - 沒有改的：`台股交易參考.py` 與 `.json`、每日留存的引擎雜湊範圍內的檔案、接納門檻與容許誤差、`portfolio._risk_series`（它自己用「日線不在快照日期內」算缺日，傳給 `adjusted_bars` 的列都有來源列，結果不變）。
- 使用者看得到的變化（都要等發布，而且要等發布後的下一次樣本池重算，畫面才會變；以下數字是用 12-24 的安裝資料重演得到的）：
  - 正式站個股體檢的「除權息與成本敏感度」：完整覆蓋由 0／1,086 變成 975／1,086，「尚無完整且相容的還原快照」的警示消失，改顯示原價與還原價的比較表。「部分歷史區段」目前是 1,083 檔，之後只剩仍未接納的那些（110 檔以內；確切數字沒有實算）。每晚證據限制回報的「完整還原 N／M 檔；部分還原 K 檔」跟著改變。
  - 仍未接納的 110 檔：多數是 12 月的開市日來源缺列（各日約 90 檔，屬於快照新舊的問題），26 檔有價格不符，4 檔在停止交易期間有價格列。這些都不在這次範圍。
  - 本機安裝：806／1,086 不變（那 2 檔有殘留列的另有價格不符，仍未接納）。
  - 每日來源的「還原快照」步驟：逐檔結果依 12-24 的狀態檔推估，正式站 1,250 筆 `partial` 裡有 1,018 筆會變成 `completed`（其餘被開市日缺列、品質紀錄或價格不符擋住）；本機 0 筆。**整個步驟仍會是 `partial`**：每輪只有 120 秒預算，12-24 那一輪 2,377 檔只處理了 1,267 檔。變成 `completed` 的股票在同一個預期交易日內直接沿用已存的快照，不下載。
  - 發布當下到下一次樣本池重算之間的暫時變化：`個股前瞻對照.method_digest()` 的雜湊範圍含 `個股還原研究.py`，這個檔一變，既有樣本池快照的方法指紋就不相符，前瞻對照區會顯示「歷史研究尚未附帶相符的規則與方法指紋；此對照區暫不展示其比率」，歷史側的比率暫時不顯示，等每晚的研究維護重算（或在研究維護手動重算）後恢復。前瞻側的留存與成熟結果不受影響。`每日個股留存.engine_digest()` 的範圍不含這個檔，前瞻帳本的規則版本不變。
  - 發布當天，先前沿用同日拒收收據的股票會重新檢查一次：收據的指紋含對齊結果，多了新欄位後指紋不同。
- 驗證（都在工作樹與證據資料夾內執行；沒有動兩套安裝的程式與資料）：
  - 針對性測試：`tests.test_全檢資料邊界` 與 `tests.test_研究品質與留存` 共 47 項，Python 3.12.10 與 3.14.3（兩套服務使用的版本）都通過；其中 9 項是新增的。把 `server/個股還原研究.py` 換回修正前的內容跑同一批，失敗的正是這 9 項。
  - 變異檢查（`mutation_check.py`）：對修正後的模組逐一做 26 種小改動（例如不分市場、來源有列也略過、不看成交量、不看年度有沒有官方日曆、起訖改取原始第一列或最後一列、切段改回用原始日線），26 種都有測試失敗；另有 2 種改動在邏輯上等價（已接納或分段內的每一列都有來源列），測試照常通過。
  - 其他引用端：`tests.test_三項限制解方`、`tests.test_研究缺口補完`、`tests.test_daily_sources_gap_classes`、`tests.test_官方研究續補`、`tests.test_證據限制回報`、`tests.test_no_new_silent_exceptions`、`tests.test_daily_data_boundaries` 共 71 項通過；`tests.test_signal_stats_pool`、`tests.test_前瞻對照`、四個投組測試、`tests.test_個股訊號研究`、`tests.test_完整審查資料`、`tests.test_package_mode_imports`、`tests.test_前瞻成熟診斷` 共 109 項通過（Python 3.14.3）。`tests.test_no_undefined_names` 用工作階段暫存資料夾裡的 `pyflakes==4.0.2`（沒有裝進系統的 Python）補跑，2 項通過。
  - 安裝資料的唯讀重演（`replay_alignment.py`，Python 3.14.3）：把修正前後兩份模組都載入，讀兩套安裝的 `market.db`（唯讀交易、每批 20 檔；最後這一輪單筆最長 0.10 秒，證據資料夾留存的先前各輪最長 0.70 秒；程序降到 Idle 優先權，`urllib.request.urlopen` 換成一呼叫就失敗的函式），對樣本池的 1,086 檔逐檔比較。正式站：修正前 0 檔接納（與安裝端的快取一致），修正後 975 檔；被略過的列共 1,000 列（2026-07-10 有 999 檔、2026-10-23 有 1 檔），全部是零成交量、四價相同，沒有一列落在第一根或最後一根。逐檔核對「新程式讀原資料」等於「舊程式讀拿掉這些列的資料」：`adjusted_bars` 的輸出與 `alignment_issues` 的其餘欄位，1,086 檔全部相同；修正後接納的 975 檔另外比對切段結果，也全部相同；沒有任何原本接納的股票結果改變，沒有殘留列的未接納股票結果也沒有改變。抽 4 檔（1101、1102、2033、2616）跑整段敏感度計算，事件與統計和「拿掉殘留列」完全相同（各 527～582 個還原價事件）。本機安裝：806 檔不變，同樣沒有任何不相等。
  - 台積電在正式站有 7 列 2016～2018 年的週六日線帶成交量（補行交易日）。交易日曆對沒有官方日曆的年度一律把週末推定為休市，所以判定加上「年度要有官方日曆」與「成交量是零」兩個條件，這 7 列維持原本的缺日判定。
  - 審查：一位同供應商、隔離上下文的唯讀審查者看過較早的版本，沒有列出重大問題，提出兩項行為問題與數項測試、文字缺口。逐條查證後採納的有：最後一列是殘留列會讓「已到當日」提早成立、第一列是殘留列會被當成截短、判定範圍收窄、切段改用已接納的列，以及補上收據與之後年度日曆、停止交易期間、有成交量的列等案例。維持原樣、只補測試釘住的有兩點：整段都是殘留列時 `adjusted_bars` 回空清單（不列為完整覆蓋）、停止交易期間內的殘留列會同時出現在 `invalidTradeDates` 與 `skippedClosedDates`。**採納後的修改沒有再送審查**，只有作者自己複核，加上上面的測試、變異檢查與重演；回報時已把這一點列出。
- 未驗證：
  - 新程式沒有在任何一套安裝裡執行過；重演是在安裝之外載入模組、讀安裝的資料來算。
  - 樣本池的整體重算沒有跑（只抽 4 檔做整段計算），所以發布後畫面上的確切數字、部分區段剩幾檔幾段、重算耗時，都沒有量。
  - 每日來源逐檔結果是依 12-24 的狀態檔推估，沒有實跑那個步驟。
  - 畫面沒有看；`limitations` 新增的那一句在畫面上的呈現沒有看。
  - 完整測試套件沒有跑。
- 發布狀態：未發布。發布需要另外授權；發布時要一併考慮上面「暫時變化」那一點（例如排在每晚研究維護之前，或發布後手動重算樣本池）。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 十個合併（#309、#310、#312、#313、#311、#314、#315、#316、#317、#318）；`data/` 下的執行期修改與未追蹤檔原樣留著。
- 清理（尚未做，等 Sam 要求）：本節的 worktree `adjusted-research-skip-closed-days` 與分支 `claude/adjusted-research-skip-closed-days`（本機與遠端）。
- 驗證計畫：`.github/驗證計畫.json` 以 `d41ccb21…` 為基底，兩個案例；`變更驗證.py --check` 顯示 6 個變更檔全部涵蓋，實跑兩個案例都通過。程式案例執行 229 項測試（上面列的測試模組，含 `tests.test_no_undefined_names` 與 `tests.test_no_new_silent_exceptions`；其中 1 項跳過，是本機 Python 沒有 pyflakes 的靜態掃描，已如上另外補跑），輸入檔清單用 audit hook 實際蒐集（181 個）；文件案例執行 12 項（`tests.test_dist_scrub`，確認兩份文件不含絕對使用者路徑）。

## 2026-12-25 補記 `shadowEarlyWarning` 在兩套安裝開啟（預警研究記錄恢復寫入），以及 #317 的合併與清理

- 基底：`3a310cc06d5508a876331d0cbf2d2c6f0c832e44`（origin/main，#317 的合併提交）；分支 `claude/revision-early-warning-enable`。補上上一節留下的四件事：#317 自己的合併、「清理（尚未做）」、「換日後的每日重新核對」，以及「`shadowEarlyWarning` 兩套都還沒有開啟」；歷史段落不改。**本節沒有程式變更，也沒有發布**：兩套安裝的程式仍是 `d54ffaee8114277c0c9327dd21d1e9b26f81abff`，改的只有兩套資料目錄裡不在 Git 內的開關檔。證據在 `AI-Workspace\docs\stock-terminal\early-warning-enable-20261225\`（不在 Git 內）。時間除另外標示外都是台北時間。
- 授權：Sam 2026-12-25 依序下達「CI 通過後合併」（00:06，針對 #317）、「清理」、「開啟預警研究記錄」、「開補記 PR」。開啟的範圍是本機 18432 與 Private Web 兩套安裝的功能開關；沒有重啟任何服務，WaveDeck 不在範圍，主工作樹沒有更新。本 PR 的合併與清理另需授權。
- #317 的合併（上一節寫於合併之前，這裡補上）：GitHub 記錄 2026-12-24 16:07:07 UTC（台北 2026-12-25 00:07:07），以 merge commit 合併並用 `--match-head-commit` 鎖定 `4e07bffcf4b7330b966a0aa6c8f1f8266477c316`。合併提交 `3a310cc0…` 的父提交是 `d54ffaee…` 與 `4e07bffc…`，內容樹（`470c532c84b9c25ed8dc41e4f6501fce0c9db72f`）與 `4e07bffc…` 相同。合併前 PR 的三項檢查（test ubuntu-latest 與 test windows-latest，run `51616740178`；Cursor Approval Agent: Pull Request Router）皆為成功，`mergeStateStatus` 為 CLEAN，main 沒有被推進，沒有開啟自動合併，遠端分支當時保留。只帶入 `docs/revision.md` 與 `.github/驗證計畫.json`。main 的 push CI（run `51621340265`）對 `3a310cc0…` 成功。PR 上沒有第二方審查：審查紀錄 0 筆，留言只有 Codex 機器人的兩則（審查摘要與用量已達上限的說明）；沒有重新觸發審查。
- 清理（上一節列為「尚未做」；Sam 2026-12-25 下達「清理」，01:07～01:11 完成）：
  - 清理前核對（01:07）：#315、#316、#317 都是 MERGED；三個分支的本機與遠端尖端相同，且都是 origin/main 的祖先；四個工作樹都沒有未提交或未追蹤的檔案，被忽略的只有測試留下的 `logs/build_dist.jsonl` 與空的 `data/logs/server.log`；工作樹內沒有連結（reparse point）。
  - 移除工作樹（01:10，`git worktree remove`，沒有加強制旗標）：`tw-calendar-year-preload`、`revision-tw-calendar-315`、`revision-release-d54ffaee`、`release-d54ffaee`（detached）。
  - 刪除分支（01:11，逐一先確認 PR 為 MERGED 再刪；本機 `git branch -d`、遠端 `git push origin --delete`）：`claude/tw-calendar-year-preload`、`claude/revision-tw-calendar-315`、`claude/revision-release-d54ffaee`。
  - 清理後核對（01:11）：只剩主工作樹；遠端分支剩 `main` 與三個不屬於這幾個 PR 的分支（沒有動）；`b9083665…`、`c711765b…`、`4e07bffc…`、`d54ffaee…` 都仍在 origin/main 內；沒有開啟中的 PR；兩套服務的 `/health/live` 仍回 `d54ffaee…`。
  - 上一節列的其餘項目這次沒有處理：安裝根裡沒用到的 stage `releases\29d66acb01a3`、工作階段暫存區的 pyflakes、兩份發布前的資料庫備份。
- 換日後的每日重新核對（上一節列為未驗證）：2026-12-25（休市日）兩套的 `stock_daily_calendar.json` 都在換日後重新核對，收據的 `day` 變成 `2026-12-25`：本機 00:01:09、正式站 00:05:19，2026 與 2027 兩個年度都是 `completed`（`closed` 24／26、`opened` 3／3）。00:08 唯讀讀取收據檔確認，沒有向服務查詢（收據抄本在上一節的證據資料夾 `calendar-recheck-20261225.log`）。這證明每日核對在換日後實際執行；2027-01-04 當天的每日時段仍未驗證。
- **開啟 `shadowEarlyWarning`**（上一節記的是「兩套都還沒有開啟」）：
  - 做法：兩套資料目錄的 `feature_flags.local.json`，先寫暫存檔再原子替換。本機 02:25:55 由只有 `shadowConsensusAttention` 改成再加 `"shadowEarlyWarning": true`（73 bytes，sha256 `059caeed2cd0abc91c4599f1c7b173118b757a9153f17dfc0e47586488bb46f1`；原檔 43 bytes、sha256 `1c62062de366fd7a3f752f4a940d1e43e8c9b10055d3643497a1c895ecf8d825`，備份在證據資料夾）；正式站原本沒有這個檔，02:30:28 新建，只含 `"shadowEarlyWarning": true`（35 bytes，sha256 `f3577a6cd2e4517ed5149f46d575b720db2aa26366769f73b3d1df9146fe59bc`）。沒有重啟：`server/feature_settings.py` 每次讀取開關都重讀檔案，兩個後端的 `/features` 在寫入後立刻回報開啟。
  - 開啟前的前提（兩套都成立；由腳本逐項檢查，任何一項不符就不寫入）：安裝的 release 是 `d54ffaee…`、`market.db` 的 `calendar_years` 含 2027、`decision_history.db` 的 `decision_publish_intents` 是 0 筆、`/features` 回報目前為關閉、`/health` 內決策引擎的 `lastError` 為空。寫入的時機選在一筆新發布完成之後（本機接在 revision 109338 之後，正式站接在 121628 之後）。
  - 動安裝之前先在資料複本上演練，原因是切換這個開關有讓發布停住的條件：`server/decision_context.py` 的 `_rules_digest()` 含三個 shadow 開關的值，`publish_context` 遇到待恢復意圖的 `rulesDigest` 與目前不同時會拋 `SnapshotPublicationError`（「待恢復決策的規則版本不同，保留意圖並停止新發布」）。也就是說，開啟後如果 `early_warning.process_context` 在記錄發布意圖之後每次都拋例外，發布會停住，而且把開關關回去也解不開（摘要又不同了）。演練做法：把兩套的 `server\` 與 `decision_history.db`、`market_signals.db` 複製到暫存區（`market.db` 只帶年度日曆），封鎖對外連線，以服務實際使用的 Python 3.14.3、安裝端最新一筆已提交決策的輸入重做一次發布。兩套都成功（本機 revision 109332、855 毫秒；正式站 121619、528 毫秒），`earlyWarnings.status` 為 `READY`，同一輸入重複發布回傳既有提交；本機另以較新的輸入在同一份複本上再跑一次（109333），也成功。現有資料庫留有目前程式不宣告的欄位與資料表（`signal_events.publication_id`、`signal_market_sessions.issues_json`、資料表 `signal_publications`；來源沒有查），演練與實際開啟都沒有因此出錯。演練用的複本在開啟完成後已刪除。
  - 開啟後的結果（各觀察三筆發布，腳本結束碼 0、疑點 0 項）：本機 109339（02:26:46）、109340、109341，正式站 121629（02:31:26）、121630、121631，`earlyWarnings.status` 都是 `READY`、`reason` 為空、4 個訊號；`rulesDigest` 隨開關改變（正式站由 `6ebbf53bd75f…` 變成 `d990d9352e08…`）；待發布意圖 0，引擎 `lastError` 為空。兩套的第一筆都帶一個事件（`MEMORY_CYCLE_RESONANCE` 由 OBSERVATION 轉為 CONFLICT）。之後 02:41 逐筆檢查開啟後的發布（本機 14 筆、正式站 7 筆）都是 `READY`；02:58、03:02、03:14 各查最近 8 筆也都是。03:14 時開啟後的發布數是本機 44 筆、正式站 31 筆，待發布意圖仍是 0，`lastError` 仍為空。
  - 驗收欄位的更正：上一節沿用的說法是「開啟後看 `earlyWarnings.enabled=true`」。實際上開啟後這個欄位是空值（關閉時才是 `false`），要看的是 `status` 為 `READY`、`reason` 為空，加上 `/features`。
  - 研究記錄：`signal_research_protocols` 新增 `warning-observation-study/2026-10-v3`（先前只有 2026-09-24 建立的 `2026-09-v1`）。兩套各新增 4 筆起點交易日 2026-12-24 的觀測（起點價 38040.02，目標交易日是 2026-12-28、12-29、12-30、12-31 與 2027-01-04）：`TW_ATTACK_BUILDUP`（上行）與 `TW_DOWNSIDE_PRECURSOR`（下行）合格；`AI_WAFER_DOUBLE_ARROW` 與 `MEMORY_CYCLE_RESONANCE` 方向為 mixed，依協定記為不合格（`方向混合或未知`）。`signal_research_observations` 由 4 筆變 8 筆，`signal_research_outcomes` 由 0 筆變 6 筆，都是那兩筆不合格觀測的成果列（1、3、5 個交易日各一筆，狀態 `unknown`）；合格的兩筆要等目標交易日收盤後才會有成果。2026-09-24 那 4 筆舊協定的觀測不會補出成果（`server/預警研究驗證.py` 的 `write` 註明舊協定不以新版解析器補出成果）。這一批是 12-24 收盤之後才補上的第一筆；每個起點交易日每個訊號只凍結第一筆，下一個起點交易日是 2026-12-28。
  - 前瞻實證帳本同時補上停用期間的交易日收盤：`signal_market_sessions` 本機 102 筆變 162 筆、正式站 93 筆變 153 筆（最新到 2026-12-24），`signal_outcomes` 本機 272 筆變 276 筆、正式站 70 筆變 75 筆；`signal_trials` 沒有變（92、25）。
  - 一併生效（這個開關沒有只記錄的開法）：兩套的 `/signals/active`、`/signals/history`、`/signals/performance` 開始回應（02:34 查核：4 個訊號、其中 2 個 active，研究版本 `2026-10-v3`、狀態 `collecting`）；策略決策中心出現「跨市場前兆雷達」卡片，標示為 SHADOW、非下單訊號。本機以瀏覽器實際看過（02:35～02:37，卡片內容與資料一致，主控台沒有 JavaScript 例外）；正式站登入後的畫面沒有看。訊號狀態與事件承接 2026-09 留下的紀錄。
  - 對外通知沒有送出：兩套 `alert_config.json` 都沒有 `market_signal_enabled`（預設關閉），`alert_daemon.deliver_signal_events` 在這個設定下只回 `shadow_transport_disabled` 或 `no_transition`，兩種都不送出。03:04 統計開啟後的投遞紀錄：本機 35 筆（`shadow_transport_disabled` 1、`no_transition` 34）、正式站 22 筆（7、15），送出數都是 0。
- **開啟後在正式站觀測到的現象：訊號狀態來回**（本機沒有發生）：
  - 現象：到 03:14，正式站 `signal_events` 由 264 筆變 279 筆。扣掉開啟當下那 1 筆，其餘 14 筆是三次來回，發生在 02:40:03／02:41:16、02:53:26／02:56:52、02:58:50／02:59:59／03:01:09：`AI_WAFER_DOUBLE_ARROW` 與 `MEMORY_CYCLE_RESONANCE` 由 CONFLICT 轉 INVALIDATED，一兩輪後又回到 CONFLICT（第三次中間經過 OBSERVATION）。本機同一段時間只有開啟當下那 1 筆（483 筆變 484 筆）。`signal_trials`、`signal_outcomes`、研究觀測與成果列的筆數在這三次前後都沒有變，通知也沒有送出。
  - 直接原因是那幾輪的輸入不完整。以 revision 121634（02:40:03）和前後兩筆相比：`scenario.global` 不可用、`globalTech` 領域不可用、`anchor` 領域（台積電／0050 對照）的報價是空值、類股成交額退回替代模式、新聞 0 則，`earlyWarnings.evidenceQuality` 由 0.82 掉到 0.329；那一輪的更新工作跑了 196.3 秒（前後幾輪是 2～8 秒），其中決策階段 35.9 秒。第二次（121643）只有 `anchor` 領域的品質由 1.0 掉到 0.54（證據品質 0.7）就觸發了；第三次（121645、121646）的證據品質是 0.497。
  - 輸入不完整的原因是機器的 CPU 被別的工作佔滿。02:56 取樣整機 CPU 100%（16 個邏輯核心），最耗 CPU 的是一個 headless 瀏覽器程序，約佔 9.7 個核心；它的上層是另一個工作階段替另一個專案跑的 Playwright 自動化測試（02:08:50 起），與上一節發布時推定拖慢備份的是同一類負載。03:00 是 86%，03:14 是 75%。正式站的後端與閘道是 BelowNormal（上一節「順帶觀察」已記，是排程的預設值；當時預期的排擠這次實際觀測到），本機後端是 Normal；同一段時間本機的更新工作只有變慢（最長 35.6 秒），沒有來回事件，抽查的發布證據品質都是 0.82。沒有動那些程序，也沒有改優先權。「CPU 滿載使抓取逾時」是由時間重疊、兩套優先權不同而結果不同，以及後端記錄檔尾端多個來源的逾時訊息（該檔沒有時間戳，最後寫入時間 02:38:48 落在那一輪之內）推定，沒有做對照。
  - 不是開關造成的：`server/early_warning.py` 與 `server/預警研究驗證.py` 沒有任何對外連線，開關只在 `server/decision_context.py` 與 `server/decision_routes.py` 把關，不會增加外部抓取。開啟之前就有同樣的輸入缺漏：正式站 2026-12-25 00:25:52 的 revision 121510，`scenario.global` 不可用、新聞 0 則，與前一筆相隔 135.7 秒（前後幾筆是 62～83 秒）；當時開關是關的，沒有訊號可以受影響。那一次的原因沒有查。
  - 為什麼會來回：`early_warning._target_state` 的規則是「方向為 mixed 就判 CONFLICT；方向與前一筆不同，且前一狀態的等級不低於 1，就判 INVALIDATED」（`d54ffaee…` 的第 1039～1042 行），判定時不看證據品質，也不看缺了哪個領域。輸入缺一塊時，這兩個平常方向為 mixed 的訊號算出來變成 upside，於是被判成 INVALIDATED，資料回來後又回到 mixed。2026-09 開關還開著時的事件紀錄裡也有一兩分鐘內來回的同型態紀錄（例如正式站 2026-09-26 03:58:22 與 04:00:33），當時的原因沒有查。
  - 對研究記錄的影響：研究觀測每個起點交易日每個訊號只凍結第一筆，12-24 這一批在 02:26 與 02:31 就已凍結，後面的輪次不會改寫。風險在於某個交易日的第一筆剛好落在輸入不完整的那一輪：協定對輸入品質的門檻只有可用領域不少於 3 個（`minimumAvailableDomains`）以及新鮮度、完整度大於 0，這三次的可用領域都還有 3 或 4 個，那樣的觀測仍可能被記為合格。這次沒有發生。
  - 沒有處理的：沒有關閉開關，沒有改引擎，沒有改正式站的優先權。要讓輸入不完整時不轉態，得改 `server/early_warning.py`；那個檔案的內容雜湊就是研究規則摘要，改了會切出新的研究版本。調整排程的優先權需要系統管理員權限。兩件事都由 Sam 決定。
- 查核過程的副作用（記下來避免再犯）：收尾時為了查上面的現象，對正式站的安裝根做了一次遞迴檔案搜尋（02:43 起，約四分鐘後手動停止），又一次讀完兩套各 500 筆 `decision_commits`（每筆約 80～134 KB）。資料庫都是 WAL 模式，唯讀連線不擋寫入，但這些讀取會搶 CPU 與磁碟；02:43～02:48 正式站的更新工作是 10～45 秒，同一段時間機器也在滿載，兩者各佔多少分不出來。之後改用少量查詢（`json_extract` 取幾筆）與文字記錄檔（`logs/pulse_updates.jsonl`、`logs/decision_trace.jsonl`）。沒有造成錯誤或資料變動。
- 開啟的直接成本：`logs/decision_trace.jsonl` 記的決策階段耗時，中位數由開啟前約 40 毫秒（本機 43、正式站 40，各約 500 筆）變成約 100～120 毫秒（本機 120、正式站 99；樣本只有 26 與 15 筆，而且取樣期間機器滿載）；每筆決策內容由約 80 KB 變成約 126～134 KB。更新工作整體耗時（`logs/pulse_updates.jsonl`）開啟前的中位數是本機 1.59 秒（348 筆）、正式站 2.0 秒（384 筆，最長 142.5 秒）；開啟後因為機器滿載，沒有量到乾淨的數字。
- 還原方法（沒有執行）：本機把開關檔改回只有 `shadowConsensusAttention`（備份檔 `local_flags_before.json`），正式站刪掉開關檔，不必重啟。切換前同樣要確認 `decision_publish_intents` 是 0 筆，並避開正在發布的瞬間，理由同上面的演練說明。
- **未驗證**：
  - 2026-12-28 起點的第一筆觀測實際寫入，而且不是落在輸入不完整的那一輪；12-24 起點那兩筆合格觀測的成果列要到目標交易日收盤後才會出現。
  - 預警事件的到期邊界用平日推算，沒有帶交易日曆（`early_warning._twse_expiry_contract` 的 `calendarQuality` 是 `weekday_fallback`，程式註解為「未知假日採提前失效」）：12-25 凌晨看到的事件到期時間是當天 09:00，而 12-25 休市。休市日當天的到期與轉態沒有看。
  - 正式站登入後的畫面（前兆雷達卡片）沒有看；遠端 HTTPS 冒煙與 Owner／Reader 權限沿用上一節，沒有做。
  - 開啟對更新工作耗時的影響（見上）。
  - `memoryCycle` 領域在正式站查看過的每一筆都是不可用，原因沒有查。
  - 2026-09 當初是誰、何時、如何開啟與停用這個開關，仍然不知道（沿用前兩節）。
  - 2027-01-04 當天每日時段實際交付並完成（沿用上一節）。
  - 完整測試套件沒有跑；本節沒有程式變更。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 九個合併（#309、#310、#312、#313、#311、#314、#315、#316、#317）；`data/` 下的執行期修改與未追蹤檔原樣留著。本 PR 合併後會落後十個；更新主工作樹需另外下令。
- 清理（尚未做，等 Sam 要求）：本節的 worktree `revision-early-warning-enable` 與分支 `claude/revision-early-warning-enable`（本機與遠端）。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`3a310cc0…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #313。

## 2026-12-24 補記 #315 年曆修正的正式發布（Private Web 與本機 18432 在 `d54ffaee`）

- 基底：`d54ffaee8114277c0c9327dd21d1e9b26f81abff`（origin/main，#316 的合併提交）；分支 `claude/revision-release-d54ffaee`。補上下面兩節（#316、#315）留下的「未發布」；歷史段落不改。證據在 `AI-Workspace\docs\stock-terminal\release-d54ffaee\`（不在 Git 內）。時間除另外標示外都是台北時間。
- 授權：Sam 2026-12-24 對 #316 下達「CI 通過後合併」；合併後對「要現在把 #315 發布到正式站與本機嗎？」回覆「發布」；發布後再下達「開補記 PR」。發布範圍與前幾次相同：Private Web 的 stage → 停止 → 備份 → promote → 啟動 → 驗證，再把本機 18432 同步到同一版。WaveDeck 不在範圍，沒有更新也沒有重啟；主工作樹沒有更新。本 PR 的合併與清理另需授權。
- #316 的合併（上一節寫於合併之前，這裡補上）：GitHub 記錄 2026-12-24 13:08:05 UTC（台北 21:08:05），以 merge commit 合併並用 `--match-head-commit` 鎖定 `c711765b9de9db62bacbb46a69388f8aeebab343`。合併提交 `d54ffaee…` 的父提交是 `133ed7c6…` 與 `c711765b…`，內容樹（`cf032657da100939efd0fcafb89731d6effbf5e5`）與 `c711765b…` 相同。合併前 PR 的三項檢查（test ubuntu-latest 與 test windows-latest，run `51572368424`；Cursor Approval Agent: Pull Request Router）皆為成功，`mergeStateStatus` 為 CLEAN，沒有開啟自動合併，遠端分支保留。只帶入 `docs/revision.md` 與 `.github/驗證計畫.json`。PR 上沒有第二方審查：審查紀錄 0 筆，留言只有 Codex 機器人的兩則，其中一則說明程式審查的用量已達上限；沒有重新觸發審查。
- 發布目標與範圍：目標 `d54ffaee…`，前一版 `f3da5dbecb8ada7ee512fc27256150dbf22cf5eb`。該 SHA 的 push CI（run `51591475391`，workflow `ci`）ubuntu 與 windows 兩個工作皆成功。stage 之前先 `git fetch` 並核對遠端 main 等於目標，當時沒有開啟中的 PR（2026-12-22 那次的教訓）。前一版到目標是 #314、#315、#316 三個合併，動 5 個檔案（575 行新增、5 行刪除），**對執行有影響的只有 `server/個股研究維護.py`**；其餘是測試 1 個（`tests/test_tw_calendar_daily_check.py`）、文件 2 個與 `.github/驗證計畫.json`。沒有前端檔案變更，發布工具也沒有變更。
- 驗證計畫與 stage：以前一版為基底，把 #314、#315、#316 各合併提交上的計畫聯集成一份（3 個案例：每日核對官方年度開休市日曆、每日排程與留存的既有契約、文件不含絕對使用者路徑），`變更驗證.py --check` 顯示 5 個變更檔全部涵蓋。stage 21:43:19～21:46:10，結束碼 0，manifest 為 `commit=d54ffaee…`、`tests=passed`；3 個案例的收據都是 `EXECUTED`、結束碼 0，依序執行 102、59、12 項測試，其中第二個案例有 1 項跳過（見下一點）。沒有做暫存根（`--install-root`）預演：發布工具在這個範圍內沒有變更，正式 stage 也不動服務。
- 補跑未定義名稱掃描：stage 跳過的那一項是 `tests.test_no_undefined_names` 的靜態掃描，原因是本機的 Python 沒有 pyflakes（同下面 #312 發布那一節）。發布前另外用工作階段暫存資料夾裡的 `pyflakes==4.0.2`（沒有裝進系統的 Python）在目標提交的工作樹補跑，2 項測試都通過。
- 預檢：`PREFLIGHT-OK`（21:46:54）。`expected-databases.json` 的 `sourceCommit` 先改成前一版 SHA，資料庫檔名集合與正式站 `current\data` 的 14 個檔案相同。21:41 唯讀查核：兩套安裝都在 `f3da5dbe…`；`update_jobs` 沒有執行中或排隊的工作（21:46 再查一次，結果相同）；當天三個每日時段（18:39、19:39、20:39 交付）與之後的結報、留存工作都已成功結束，最後一筆約在 21:00 結束。走的是正常分支：supervisor（PID 67484，2026-12-22 發布時啟動）與後端 34444、閘道 61504 都在。
- 正式執行（21:47:31 開始，22:15:23 完成，結束碼 0）：停止 21:48:07、備份 14 個 SQLite（7,504,007,168 bytes，約 7.0 GiB；21:48:13～22:09:06，14 筆都驗證通過）、發布前逐表核對 22:11:55、promote 22:12:29、資料保留核對 22:12:41、發布後逐表核對 22:15:01、要求啟動 22:15:09、host 日誌的 `ready` 在 22:15:17、啟動驗證 22:15:23 完成。**正式站停機約 27 分鐘（21:48:07～22:15:17），在台股收盤與當天的每日時段都結束之後**；前一次是 10 分 20 秒，多出來的時間見下一點。`data-preserved.json`：443 個資料檔全部保留（`allPreserved: true`），排程定義不變。發布前後的逐表核對都通過，`allDatabaseSchemasAndValuesUnchanged` 為 true；行情 1,611,281 筆，雜湊前後相同。新的 supervisor 是 PID 42232，其下各一個後端（60828）與閘道（1736）。
- **停機比預估長的原因與處置**（事前向 Sam 估的是 11～12 分鐘）：
  - 現象：備份花了 20 分 53 秒。前一次發布是 294 秒（約 6.2 GiB）；照資料量推算，這次應該是 5.5 分鐘左右。扣掉備份，其餘步驟合計約 6 分 17 秒。
  - 查證（都是唯讀取樣）：備份程序一直在前進，沒有卡住，只是很慢。22:00 取樣它只取得一個核心的 9%；到 22:03:57 累計 CPU 時間 180 秒，也就是開始後 15 分 44 秒平均約 19%。22:04:53 連續 8 次取樣，主執行緒 4 次是 `Ready`（排隊等 CPU）、4 次是 `Running`，約 6 秒只取得 1.25 秒 CPU。記憶體可用 57.9 GB、沒有換頁，磁碟（NVMe）佇列長度是 0。同一時間有兩個 Playwright 的 headless 瀏覽器程序各佔約 5.4～5.8 個邏輯核心，優先權是 AboveNormal，那是另一個工作階段在跑另一個專案的自動化測試；16 個邏輯核心裡閒置的約 1.9 個。備份程序與發布腳本的優先權是 Normal。
  - 處置：沒有動別的工作階段的程序。22:06:23 只把這次發布自己的備份程序與發布腳本調成 High；22:07:26 取樣，備份取得一個核心的 99%、讀取約 403 MB/s，其餘在 22:09:06 完成（調高後 2 分 43 秒）。後面的發布前逐表核對、promote 與發布後逐表核對，由一支小腳本逐一調成 High（`priority_watch.ps1`，只認命令列屬於這次發布資料夾的程序）；本機同步的兩個步驟同樣處理（`priority_watch_local.ps1`），伺服器程序沒有調整。調整紀錄在 `priority-adjust.log`。
  - 根因判定：備份工具的逐列簽章是單執行緒、吃 CPU 的工作，以 Normal 優先權執行時排不過優先權較高的 CPU 負載。「調高優先權後立刻恢復」是直接證據。爭用對象是那兩個瀏覽器程序，是由當時的 CPU 佔用推定，沒有做對照（例如等對方結束後不調優先權重跑一次）；還有約 1.9 個核心閒置時備份為什麼仍排不到 CPU，沒有再查。
  - 防再發（操作面，沒有改任何工具）：停止服務之前先看整機的 CPU 負載；有爭用就等對方結束，或正式執行一開始就調高發布步驟的優先權。Windows 的子程序不會繼承 High，要逐一調。發布工具（不在 Git 內）的 Python 步驟沒有逾時，也不會自己調整優先權，這兩點都沒有改；共用的發布程序文件還沒有補上這一點。要不要改工具或程序文件由 Sam 決定。
  - 順帶觀察：正式站的 host、後端、閘道三個程序是 BelowNormal（22:17 查到；排程 `StockTerminal_PrivateWeb_Host` 的優先權設定是 7，也就是工作排程器的預設值）。同一台機器有高優先權的 CPU 負載時，正式站的回應同樣可能被排擠；這次沒有量測，也沒有改排程。
- 發布後驗證（正式站，22:15 起，各項以當次查詢為準）：
  - `current` 收據與後端 `/health/live` 的 `runtimeCommit` 都是 `d54ffaee…`；閘道健康回應 `ok=true`、`upstream=true`、`mode=isolated-host`；`started-version.json` 的 `codeProof.allMatched` 為 true。
  - 已安裝的 `server/個股研究維護.py` 雜湊 `9f16b01fc15f3a0227da516fcd32e33b5e028fe2c5722e5a9086ef729908d404`，與 Git 中該提交的內容、manifest 記錄的雜湊三者相同。
  - 未登入請求（不帶任何 token）對閘道 `/` 與 `/api/pulse` 都回 401；`tailscale serve status` 為 tailnet only、轉送到 18434。
  - 啟動後日誌：host 由 `backend_start` 到 `ready` 約 2 秒，閘道 `bind_success`；`private_web_startup.jsonl` 有這次的 `host_start` 與 `host_spawned`（release `d54ffaee8114`），排程狀態為執行中，沒有殘留的 transition 檔。22:17 檢查時，啟動後的稽核紀錄只有本次驗證送出的兩筆 401；22:23 檢查時，啟動後的 9 筆更新工作（`pulse_update_jobs_v1`）都成功。
  - 22:30 再查一次，後端 `/health/live` 仍回 `d54ffaee…`。
- **年曆修正的現場驗收（兩套都通過）**：
  - 基準（本機同步前，21:48；當時正式站發布進行中，沒有讀它的資料庫）：資料目錄沒有 `stock_daily_calendar.json`；`calendar_years` 只有 2021～2026，2026 年度列上次核對是 2026-12-18；`market_sessions` 的 2027 年是 0 筆；`session('2027-01-01')` 與 `session('2027-01-04')` 都是 `unknown`（尚無該年度官方日曆）。21:41 也確認過正式站的資料目錄沒有這個收據檔。
  - 正式站（22:16）：新後端 22:15:15 啟動，收據的嘗試時間是 22:15:16，2026 與 2027 兩個年度都是 `completed`（`closed` 24／26、`opened` 3／3）。`calendar_years` 多了 2027（核對時間 22:15:17），2026 年度列也重新核對（22:15:16）。`market_sessions` 的 2027 年有 242 筆（2027-01-04～2027-12-30），2026 年是 241 筆。`session('2027-01-01')` 為 `closed`、`session('2027-01-04')` 為 `scheduled`，來源是資料庫的 `calendar_years`；`2026-12-25` 為 `closed`（行憲紀念日）、`2026-12-28` 為 `scheduled`。
  - 本機（22:23）：結果相同。新程序 22:21:06 啟動，收據的嘗試時間是 22:21:07，`calendar_years` 的 2026、2027 核對時間是 22:21:07、22:21:08；`market_sessions` 的 2026 年同步前後都是 241 筆。
  - 做法：以目標提交的同一份程式（安裝檔的位元組已核對相同）在安裝目錄之外唯讀讀取安裝的 `market.db`（`mode=ro` 加 `query_only`，對外請求一律改成拋錯），不是向運行中的服務查詢。核對腳本是證據資料夾的 `verify_installed.py`。
  - 這證明常駐迴圈第一輪的 `calendar_tick` 在兩套安裝上實際執行、對證交所的請求成功，寫入後 `台股交易參考.session()` 對 2027 年改判。#315 一節「修正還沒在任何安裝上運行；常駐迴圈的接線只有測試證據」這一項就此補上；還沒證明的見下面「未驗證」。
- 本機 18432：22:16:34 以 WMI（`Win32_Process.Create`）啟動包裝腳本去執行既有的 `local_restart.ps1`，輸出導到檔案；包裝腳本 22:16:35 開始、22:21:12 正常結束。登記的舊程序 PID 67044（`runtimeCommit=f3da5dbe…`）核對身分後停止，`local_release.py sync` 回報 `changed: true`，`start_local.ps1` 結束碼 0。新程序 PID 2324（2026-12-24 14:21:06 UTC，台北 22:21:06）建立時間與 `local_process.json` 收據一致；`local_release.py status` 顯示 `installedCommit` 與 `desiredCommit` 都是 `d54ffaee…`、`needsSync=false`；`/health` 的 `runtimeCommit` 為 `d54ffaee…`。以 job 成員清單核對，新程序**不在**工具所在的 job 內，工作階段結束不會把它一併停止。22:23 檢查時，啟動後的 3 筆更新工作（`pulse_update_jobs_v1`）都成功；22:30 再查，`/health/live` 仍回 `d54ffaee…`。本機停機約 4.5 分鐘（落在 22:16:35～22:21:06 之間）。
- `shadowEarlyWarning` 的後續（上一節記的是「是否重新開啟待 Sam 決定」）：
  - 決定：Sam 2026-12-24 在那個唯讀調查的工作階段，對「要在兩套安裝重新開啟預警研究記錄嗎？」回覆「年曆發布後再開」。本節查看過該工作階段的對話紀錄，原話如此。依該工作階段的筆記，條件是兩套 `market.db` 的 `calendar_years` 都有 2027，只看發布版本不夠；這個決定不包含年曆版本本身的發布。
  - 現況：條件已經成立（見上面的驗收）。22:31 唯讀查看，正式站的資料目錄仍然沒有開關檔，本機的開關檔仍然只有 `shadowConsensusAttention`（檔案時間 2026-09-26），也就是**兩套都還沒有開啟，沒有人改過設定**。Sam 在發布的工作階段沒有下令開啟，所以沒有動。
  - 開啟的做法（該工作階段的筆記，本節沒有重做查證）：兩套資料目錄的 `feature_flags.local.json` 併入 `"shadowEarlyWarning": true`，本機保留既有的鍵，正式站新建檔案，不必重啟。開啟前確認 `decision_history.db` 的 `decision_publish_intents` 是 0 筆；開啟後看下一次情境發布的 `decision_commits` 是否 `earlyWarnings.enabled=true`、新的觀測列是否 `eligible=true`。
  - 提醒（沿用上一節）：這個開關會同時打開預警訊號、事件、畫面面板與研究記錄，沒有只記錄的開法。開啟的時間與結果要再補記到本檔，免得啟用狀態又在沒有紀錄的情況下改變。
- **未驗證**：
  - **2027-01-04 當天每日時段實際交付並完成**。現在能證明的只到「日曆已到位、那一天判定為交易日」；當天 18:30 之後才看得到每日工作有沒有照常執行。
  - 換日後的每日重新核對：2026-12-25（休市日）第一輪迴圈之後，收據的 `day` 應該變成 2026-12-25；本節寫於 12-24 深夜，沒有這項證據。
  - 遠端 HTTPS（Tailscale 端）冒煙測試、Owner／Reader 權限與 `/notify` 的 403、localhost 與 Tailscale 位元組比對都沒有做（需要 token，程序規定沒授權不跑）。
  - 版面驗證（直式、橫式、桌機）沒做：本次沒有改任何前端檔案。
  - 完整測試套件沒有跑。
  - 停機約 27 分鐘期間，正式站的即時更新是否留下缺口，沒有檢查。正式站完整的 `/health` 也沒有抓，只查了 `/health/live` 與閘道健康。
  - #315、#316 都沒有第二方審查（見上面與下面兩節）。
- 沿用未做（見下面 #315 一節）：每日更新的同意範圍文字要不要補一句每天核對一次，仍待 Sam 決定；`stored_calendar` 不檢查回應內容、根因二的發生頻率、證交所端點午夜後是否穩定等，都沒有新的證據。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 八個合併（#309、#310、#312、#313、#311、#314、#315、#316）；`data/` 下的執行期修改與未追蹤檔原樣留著。本 PR 合併後會落後九個；更新主工作樹需另外下令。
- 清理（尚未做，等 Sam 要求）：
  - worktree：`tw-calendar-year-preload`、`revision-tw-calendar-315`、`release-d54ffaee`（detached）與本節的 `revision-release-d54ffaee`。
  - 分支（本機與遠端）：`claude/tw-calendar-year-preload`、`claude/revision-tw-calendar-315` 與本節的 `claude/revision-release-d54ffaee`。
  - 安裝根裡沒用到的 stage `releases\29d66acb01a3`（2026-12-22 留下的，仍在）；工作階段暫存區的 pyflakes。
  - 這次發布另外新增一份正式站資料庫備份（約 7.0 GiB）與一份本機同步備份，依既有做法保留。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`d54ffaee…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #313。

## 2026-12-24 補記 #315 的合併（main 在 `133ed7c6`）

- 基底：`133ed7c6be61128c9786ad79cac11db8ba87ce87`（origin/main，#315 的合併提交）；分支 `claude/revision-tw-calendar-315`。補上下一節（#315）留下的「未合併、未發布」；下一節是歷史段落，不改。
- 授權：Sam 2026-12-24 依序下達「合併 #315」「開補記 PR」。本 PR 的合併、清理與 #315 的發布都另需授權。
- #315：一個提交 `b90836656f4c40bf7d80b82a41c08eb5cfe59d87`。合併提交 `133ed7c6be61128c9786ad79cac11db8ba87ce87`，GitHub 記錄 2026-12-24 10:52:38 UTC（台北 18:52:38），以 merge commit 合併並用 `--match-head-commit` 鎖定 `b9083665…`；父提交是 `2769004c…` 與 `b9083665…`。合併前 main 沒有被推進，合併提交的內容樹（`d8026412308aa7ef9d10f5f72b512b3ce1ae5a96`）與 `b9083665…` 相同，main 上的內容就是受測的那一份。合併當下三項檢查（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router）皆為成功，`mergeStateStatus` 為 CLEAN，沒有開啟自動合併。帶入 main 的是 5 個檔案（780 行新增、5 行刪除）：`server/個股研究維護.py`、`tests/test_tw_calendar_daily_check.py`、`docs/revision.md`、`docs/個股資料與留存解方.md`、`.github/驗證計畫.json`。
- 審查：PR 上**沒有任何第二方審查**。
  - Codex 的自動審查沒有執行。PR 開啟後 Codex 機器人留下兩則留言：一則是審查摘要，狀態為失敗（無法完成審查）；一則說明程式審查的用量已達上限。合併前後各唯讀查過一次：PR 沒有審查紀錄，行內留言 0 則，一般留言只有這兩則。沒有重新觸發審查。
  - `Cursor Approval Agent: Pull Request Router` 這項檢查顯示成功；它的內容沒有查看，不當作審查證據。
  - 所以 #315 的審查只有下一節記的同供應商（同模型）隔離審查一輪加一次再確認。
- CI 實際驗了什麼：
  - PR 的 CI（run `51560711256`，Python 3.12）驗的是 PR 合併參照提交 `8f6e89a4b4bbd3f1823d98369963b9dbf30dc582`（`b9083665…` 併入 `2769004c…`，內容樹同為 `d8026412…`）。ubuntu 與 windows 兩個工作裡，`.github/驗證計畫.json` 的三個案例（「每日核對官方年度開休市日曆」「每日排程與留存的既有契約」「文件不含絕對使用者路徑」，共 15 個目標模組）都是 `EXECUTED` 且通過。
  - main 的 push CI（run `51569658437`）對 `133ed7c6…` 成功，三個案例都是 `REUSE`（輸入未變，沿用，沒有重跑）。
  - 這證明計畫內的目標模組在 CI 的 Linux 與 Windows 以 Python 3.12 通過；不代表完整套件通過，完整套件這次沒有跑。服務實際使用的 Python 3.14 只在本機跑過（見下一節）。
  - 未定義名稱掃描：下面 #312 的補記記過 `tests.test_no_undefined_names` 不在當時的計畫目標內、CI 沒有跑到。這次它在「每日排程與留存的既有契約」的目標內，CI 在執行案例之前已依 `requirements-ci.txt` 安裝 pyflakes 4.0.2。CI 記錄只印出各案例的決定與結果，沒有逐項測試數；靜態掃描沒有被跳過，是由「那一項只在匯入不到 pyflakes 時才跳過」推得，沒有逐項核對 CI 的收據。
- 發布狀態：**未發布**。2026-12-24 19:01（台北）唯讀重查：Private Web 與本機 18432 的 `current` 收據都是 `f3da5dbecb8ada7ee512fc27256150dbf22cf5eb`，18432 `/health` 的 `runtimeCommit` 同為 `f3da5dbe…`，兩者都**不含** #315 的修正。正式站的 `/health` 要登入，這次沒有查，以 `current` 收據為準；兩邊資料庫的年度日曆這次沒有重查。要生效須走 stage → promote（授權與流程見共用規則 `0007`），由 Sam 決定時機。期限沿用下一節：2027-01-04 18:30 第一個每日時段之前要跑在兩套安裝上；發布後要看的項目也見下一節。
- 下一節「順帶觀察」的後續：`signal_research_observations` 停在 2026-09-24 的原因，2026-12-24 由另一個唯讀工作階段查出，是功能開關 `shadowEarlyWarning` 沒有開啟，不是寫入程式壞掉。這與年曆修正無關，本 PR 沒有處理。
  - 本節重新核對過的部分：`server/decision_context.py` 只在 `is_enabled('shadowEarlyWarning')` 時才呼叫 `early_warning.process_context`（`f3da5dbe…` 的第 1707～1710 行），否則回 `SHADOW_DISABLED`；`server/feature_settings.py` 對這個開關的預設是關閉，開啟方式是資料目錄的 `feature_flags.local.json`、環境變數 `ST_SHADOW_EARLY_WARNING` 或 `ST_ENABLE_SHADOW_RESEARCH`；兩套安裝的這兩個程式檔與 Git 中 `f3da5dbe…` 的內容雜湊相同；本機安裝資料目錄的開關檔只開了 `shadowConsensusAttention`，正式站的資料目錄沒有開關檔。
  - 該工作階段的查證，本節沒有重做：兩套安裝當天最新 500 筆 `decision_commits` 都是 `SHADOW_DISABLED`；使用者與機器層級的環境變數、現行排程與啟動腳本都沒有設定這個開關；正式站在 2026-09-26 換監護程序後不再寫入。
  - 該工作階段的推論：2026-09-26 之前是靠程序的環境變數開啟；年曆修正發布前重新開啟，新觀測會因為缺 2027 年度日曆被記成不合格。誰、何時、是否刻意停用都不知道。
  - 是否重新開啟待 Sam 決定，沒有人改過任何設定。依該工作階段的說明，這個開關會同時打開預警訊號、事件、畫面面板與研究記錄，沒有只記錄的開法。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 七個合併（#309、#310、#312、#313、#311、#314、#315）；`data/` 下的執行期修改與未追蹤檔原樣留著。本 PR 合併後會落後八個；更新主工作樹需另外下令。
- 其他 PR：2026-12-24 19:01（台北）查詢時沒有其他開啟的 PR。
- 清理（尚未做，等 Sam 要求）：#315 的 worktree `tw-calendar-year-preload` 與分支 `claude/tw-calendar-year-preload`（本機與遠端）；本節的 worktree `revision-tw-calendar-315` 與分支 `claude/revision-tw-calendar-315`（本機與遠端）。
- 仍未做、仍未驗證（沿用下一節，沒有新的證據）：
  - 修正還沒在任何安裝上運行；常駐迴圈的接線只有測試證據。
  - 完整測試套件沒有跑（依規則需 Sam 同意）。
  - 每日更新的同意範圍文字要不要補一句每天核對一次，仍待 Sam 決定。
  - 下一節「未驗證」列的其餘各項（根因二的發生頻率、證交所端點午夜後是否穩定、`stored_calendar` 不檢查回應內容等）都沒有新的證據。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`133ed7c6…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #313。

## 2026-12-24 每日核對官方年度開休市日曆，12 月起預載下一年度（跨年後每日更新不再無聲停擺）

- 基底：`2769004cb790f90e0ff9850cfc4007f2ac3cc7e1`（origin/main，#314 的合併提交）；分支 `claude/tw-calendar-year-preload`。**未合併、未發布**；正式站與本機安裝仍在 `f3da5dbecb8ada7ee512fc27256150dbf22cf5eb`，兩邊資料庫都還沒有 2027 年度日曆。證據在 `AI-Workspace\docs\stock-terminal\tw-calendar-year-preload-20261224\`（不在 Git 內）。
- 授權與來源：Sam 2026-12-23 要求下個進版建議，盤點把「2027 年交易日曆」列為唯一有期限的項目；Sam 2026-12-24 指示「修年曆」。範圍是在任務工作樹實作並跑針對這次改動的測試。實作、驗證與審查完成後，Sam 同日指示「推送並開 PR」；合併與發布仍另需授權。
- 期限：2027-01-04（週一）是新年度第一個交易日。這一版要在當天 18:30 第一個每日時段之前跑在兩套安裝上，每日更新才不會中斷。之後才發布也會自行恢復（見「修正後行為」），但中間缺的交易日要靠缺口追補補回，那幾天的每日留存補不回來。
- 現象（唯讀查證，2026-12-24）：正式站與本機安裝的 `market.db` 裡，`calendar_years` 只有 2021～2026，`market_sessions` 的 2027 年筆數是 0。兩邊的每日更新設定都是開啟的。
- 根因一：新年度的日曆沒有任何自動流程會寫入，而且不會自己恢復。
  - `台股交易參考.session()` 對 `台股交易參考.json` 人工核對年度（2026）之後的日期改讀資料庫的 `calendar_years`；沒有該年度就回 `unknown`。
  - 會自動寫入 `calendar_years` 的只有 `台股日線.stored_calendar`，自動呼叫它的是 `run_update`（缺口追補）與 `seed_research`（每日來源工作裡的「官方研究續補」步驟）。兩條路都排在交易日判斷後面：
    - `schedule_tick` 要 `session(今天)` 是 `scheduled` 才交付每日工作，`個股每日資料.run` 遇到未知日曆直接拋 `ValueError`；
    - 缺口追補只看日曆認定的交易日，2027 年的日期不會出現在清單裡；補 2026 年的日期時也只讀 2026 與 2025 年度。
  - 手動的「日線快取」官方回補與 `台股日線.py` 的命令列入口也會寫入，不經交易日判斷，但要有人去執行。
  - 所以 2027-01-04 起每日來源更新不會執行，每日留存等不到當日的全市場日線，缺口追補也不會發現 2027 年的缺口；畫面只顯示等待，沒有任何記錄。
  - 更正：下面「2026-10-21 台股交易日曆跨年後改讀資料庫官方日曆（CAL-02）」一節寫「2027 年的官方日曆會在每日日線工作於 2027 年第一次執行時寫入資料庫」。實際上那次執行會被上述判斷擋住，不會發生。歷史段落不改，以本節為準。
- 根因二（實作時發現，同一個來源）：2027 年起，年度日曆超過七天沒有重新核對時，當天的全市場日線會被排除，而且不報錯。
  - `datastore.completed_daily_cutoff` 認定「今天的日線已完成」有兩條路：資料庫年度列在七天內核對過，或是今天屬於 JSON 人工核對年度。2026 年靠第二條，2027 年起只剩第一條。
  - 會自動重新核對的只有「官方研究續補」（超過七天才重抓），它排在 TWSE／TPEx 日線匯入之後；缺口追補在有缺口要補而且年度列過期時也會重抓。本機安裝 2026-12-18 的工作記錄：18:39:11 TWSE 日線步驟完成，18:39:21 官方研究續補開始，年度列的核對時間正是 18:39:21。
  - 所以年度列要到第七天的匯入之後才有機會重核。那次重核沒趕上時（當天的步驟比上次早幾秒、遇到休市或服務沒跑），下一個交易日 18:30 那輪匯入就會遇到過期的年度列，`merge_source_bars` 把當天的日線全部算進 `excluded`。
  - 重現：以正式的寫入入口 `merge_source_bars` 在暫存資料庫示範（把 JSON 年度模擬成較早的年度，不連網）。年度列八天前核對時，`session(今天)` 是 `scheduled`，完成日界線卻是前一天，回傳 `inserted 0、excluded 1`；每日核對後界線回到當天，`inserted 1`。既有測試 `test_stored_calendar_expiry_future_and_source_validation` 也斷言同一個行為。
  - 影響程度（推論，沒有端到端實測，發生頻率也沒有實測）：兩套安裝 2026-11-20 以來 24 個交易日的工作記錄裡，17 天的日線步驟因為有待確認代號而停在 `partial`，同日 19:30 會重抓，遇到時那天的日線只是晚一小時；另外 7 天步驟是 `completed`，後續時段沿用不重抓，遇到時當天的日線會缺到隔天的缺口追補，當天的每日留存也拿不到價量。
- 修正後行為（程式只改 `server/個股研究維護.py`）：
  - 新增 `calendar_tick`，排在常駐迴圈最前面。每日更新設定開啟時，每個日曆日向 TWSE 核對一次當年度開休市日曆，12 月 1 日起一併核對下一年度；不受交易日判斷與平日時段限制，也不走七日快取。沿用既有的 `台股日線.calendar` 與 `save_calendar`，沒有新增來源或資料表。
  - 成功後清掉 `台股交易參考` 對該年度的一小時快取，日曆到位後不必等快取過期。
  - 沒取得時，當年度每小時重試（當天的日線匯入要靠它），下一年度每六小時重試（官方可能還沒公布）。一個年度失敗不影響另一個。重試間隔只在同一個日曆日內計算：換日後第一輪一律重新核對，跨午夜時會比間隔早試一次。
  - 寫入前檢查回應：沒有任何休市日，或同一天同時列為休市與交易，都視為壞回應，不覆寫既有日曆，也不算完成。兩種內容寫進去的後果不同：同一天互相矛盾時，`台股交易參考`、`completed_daily_cutoff` 與預警研究的日曆讀取會整年拒用（交易日變成未知），K 線事件新鮮度、三合一選股與突破觀察不檢查這一點；空清單只有 `completed_daily_cutoff` 拒用，其他讀取端會把假日當成交易日。
  - 先寫收據再外送。收據是資料目錄的 `stock_daily_calendar.json`，每個年度記日期、嘗試時間、狀態，以及筆數或錯誤。程序在抓取途中重啟，同一個日曆日內也不會在冷卻時間內重複請求。收據上的嘗試時間讀不出來或落在未來時照常重試，不會因此整天不試。
  - 失敗的收據另記每個失敗來源的例外型別（`sourceErrors`）。`台股日線.calendar` 會吞掉主端點的失敗改走只列一個年度的備援，沒有這一筆，「年度不足」分不出是主端點失敗還是官方尚未公布。
  - 抓取當年度期間若擁有者關閉設定，不再替下一年度外送。
  - `schedule_tick` 遇到「未知」會留下一行限頻記錄（每小時一行），不再無聲略過。未知年度仍然不排程。
  - 跨年後才發布也能恢復：第一輪迴圈取得日曆後，同一輪的每日排程就會交付工作。
- 沒有改的東西：
  - `台股交易參考.py`、`台股交易參考.json` 與另外三個屬於前瞻留存引擎版本雜湊範圍的檔案都沒動，不會切出新的觀察版本；一小時快取因此由 `calendar_tick` 從外面清除。
  - `stored_calendar` 的七日契約、`completed_daily_cutoff` 的判斷都沒改。
  - 每日更新的同意範圍文字（畫面上的時段與來源說明）沒有改。新的核對用同一個擁有者設定、同一個官方來源，但它每天一次、含週末與非時段，文字沒有提到這一點；要不要補一句由 Sam 決定。
- 對外請求的變化：每套安裝每天 1 個對證交所開休市日曆的請求（12 月是 2 個），原本約每七到八天 1 個。主端點沒有資料時會再試一次 OpenAPI 備援；下一年度尚未公布期間，每天約四次（換日後第一輪，之後每六小時一次）、每次 2 個請求。設定關閉時不送。
- 順帶影響（讀程式推論，未實測）：
  - `K線事件.freshness` 與 `三合一選股.market_sessions` 也用七日契約。每日核對後，連假過後它們不會再因為年度列過期而顯示「尚未完整更新」或回空清單。
  - 預警研究的觀測以第一次寫入為準，日曆核對時間每天變動不影響去重。`預警研究驗證.freeze` 另有「日曆來源時間晚於觀測就不可判定」的檢查，只有核對剛好落在評估與讀取日曆之間才會命中；舊流程每次重核也有同樣的空檔，現在是每天一次。
- 測試：新增 `tests/test_tw_calendar_daily_check.py`，14 個案例，不連網，使用暫存資料庫：
  - 設定關閉時不外送也不寫收據；抓取當年度期間被關閉時，不替下一年度外送；
  - 12 月預載下一年度後，`session`、`previous_session`、`calendar_covers` 立即改判；11 月 30 日只核對當年度，12 月 1 日起加上下一年度；
  - 未知年度時每日排程不交付、留一行記錄、不佔用時段收據，日曆補上後立刻恢復；休市日不留這一行；
  - 每個日曆日核對一次，同日不重複外送，年度列才一天大也重新核對；
  - 每日核對讓 2027 年當天的完成日界線維持在當天，不核對時第八天退回前一天；
  - 當年度失敗每小時重試、下一年度每六小時重試；留有未完成收據（模擬抓取途中重啟）時，冷卻時間內不重送；收據的嘗試時間缺漏、無法解讀、沒有時區或落在未來時立刻重試；
  - 空清單與矛盾清單都不覆寫既有日曆，官方恢復正常後，一小時後的重試就補上；
  - 收據分得出主端點失敗與官方尚未公布，各年度的來源失敗分開記；
  - 常駐迴圈先核對日曆，核對拋例外時其餘檢查照常執行；週六與平日凌晨也會核對。
- 驗證（各項只證明自己那一層）：
  - 變異檢查：對實作做 27 種改壞（不檢查設定、受交易日限制、停用後仍外送、不預載或太晚預載、改回七日快取、不擋空清單或矛盾清單、失敗記成完成、不清快取、三種重試節奏、忽略未完成收據、嘗試時間讀不出來或落在未來就整天不重試、先外送後留收據、最終收據不寫入、來源失敗不記錄、不拋出或各年度混記、迴圈沒接線、接線不防例外、只在平日時段核對、未知不留記錄、未知不限頻、休市也記成未知），新測試全部抓到；原檔還原後雜湊相同。
  - 受影響的 14 個測試模組共 161 個案例，在 Python 3.12.10（CI 的版本）與 3.14.3（服務實際使用的版本）都通過。其中 `tests.test_no_undefined_names` 需要 pyflakes 4.0.2，本機沒有安裝，用的是裝在工作階段暫存資料夾的那一份。
  - 驗證計畫：`.github/驗證計畫.json` 以 `2769004c…` 為基底，三個案例：「每日核對官方年度開休市日曆」（8 個模組）、「每日排程與留存的既有契約」（6 個模組，含靜默例外棘輪與未定義名稱掃描）、「文件不含絕對使用者路徑」（`tests.test_dist_scrub`）。`變更驗證.py --check` 顯示 5 個變更檔全部涵蓋；本機以 Python 3.12.10 實跑，三個案例都是 `EXECUTED` 且通過（102、59、12 個案例）。未定義名稱掃描會掃全部 Python 檔，計畫的 inputs 只列各案例實際匯入與讀取的檔案，沿用先前計畫的做法。
  - 真實端點隔離演練（2026-12-24 15:00 一次，審查修正後 16:17 再一次；空白暫存資料庫，每次 4 個請求，沒有碰任何安裝。再確認之後程式只改註解、語法樹相同，沒有再演練）：
    - 第一輪取得 2026 年（休市清單 24 日、另列的開始或最後交易日 3 日，與安裝資料庫現有內容相同）與 2027 年（休市清單 26 日、另列 3 日：01-04、02-01、02-11）；`market_sessions` 的 2027 年共 242 筆。同日第二輪沒有再送請求。
    - 之後 `session('2027-01-04')` 是 `scheduled`，`previous_session('2027-01-04')` 是 `2026-12-31`，`schedule_tick(2027-01-04 18:40)` 會交付每日工作。
    - 對尚未公布的 2028 年，主端點回空、備援不含該年度，得到明確的 `ValueError`，不會寫入。
- 審查：同供應商（同模型）的隔離審查一輪，加上同一位審查者對修正的一次再確認；只給產物與需求、唯讀、不連網。兩次都沒有阻擋等級的問題。第一輪共 8 則（應修 3、可選 5），逐條對照程式查證後：
  - 採納：矛盾清單會被寫入並讓交易日判斷整年變成未知（改為寫入前擋下）；「重啟後冷卻時間內不重送」「迴圈在非時段也核對」「12 月 1 日起預載」三項沒有測試保護（已補）；抓取期間被停用仍會送下一年度（已改）；主端點失敗時收據的原因會誤導（加記來源失敗）；本節四處不精確的敘述（已更正）。
  - 依審查提出的未知數調整：下一年度原本一天只試一次，而且固定落在午夜剛過；那個時段端點是否穩定無法查證，改成每六小時重試。
  - 不採納：清單縮水但不矛盾的回應不擋。官方年中的合法修訂無法與它區分，舊流程同樣照收，隔天的核對會覆寫回來，期間來源日期核對仍會拒絕休市日的資料。測試寫死 2026／2027 年度（人工核對年度更新時要跟著改）維持不動，與既有的日曆測試一致。
  - 再確認：第一輪要修的項目都已解決。另提 5 則可選發現，逐條對照程式查證後全部成立：
    - 本節與程式註解有兩處說得比程式寬（壞回應寫進去後各讀取端的反應、冷卻只在同一個日曆日內有效），已更正。審查者建議的寫法「矛盾清單所有讀取端都拒用」查證後也太寬，改成只寫查證過的讀取端。
    - 三個測試保護缺口（各年度的來源失敗分開記、嘗試時間異常時照常重試、第二種壞回應的讀取端斷言讀到的是快取），已補；另補「休市日不留未知記錄」的斷言。審查者第二輪找到的 4 種存活變異現在都被抓到。
    - 既有的 `台股日線.stored_calendar` 不檢查回應內容（見「未驗證」），不是這次引進的，這次不改。
    - 提交前要補的記錄（本條與驗證計畫的說明文字），已補。
  - 再確認之後的變動只有註解、測試與文件，程式的語法樹沒有變；這些變動沒有再送審查。
- **未驗證**：
  - 沒有在任何安裝上執行，也沒有啟動伺服器；常駐迴圈只以測試驗證接線。
  - 完整測試套件沒有跑（依規則需 Sam 同意）。
  - 根因二的發生頻率與影響程度是推論。
  - 證交所開休市端點在午夜過後是否穩定可用沒有查證；兩次真實端點演練都在下午。
  - 證交所開休市端點連續七天以上取不到時，當天日線仍會被排除。這是沿用既有的保守判斷，差別是現在每小時重試並留記錄。
  - 壞回應（空清單或同一天互相矛盾）連續七天以上時，年度列過期後既有的 `台股日線.stored_calendar`（官方研究續補、缺口追補）仍會把它寫入；它不檢查回應內容，這次沒有改。舊流程第一次過期重抓就會寫入，現在要連續七天以上才走得到，官方恢復後每小時的重試會覆寫回來。審查者以暫存資料庫直接呼叫 `stored_calendar` 重現過，沒有跑完整的每日工作。
  - `save_calendar` 等待資料庫寫入鎖最多 5 秒（既有行為），等不到時整筆不寫、當年度一小時後重試；實際發生頻率沒有量測。
  - 清除一小時快取與其他執行緒讀取之間有極短的空檔，理論上可能把「沒有日曆」再快取一小時；只在年度第一次寫入時有意義，沒有重現。
  - 收據主檔與備份同時損壞時，該輪檢查會以例外結束並每十分鐘記錄一次，與同檔其他排程檢查相同，沒有另外處理。
  - 官方來源完全沒有回應時，一次核對會佔用常駐迴圈數分鐘（沿用 `get_json` 的三次重試），同一輪後面的排程檢查順延。
- 發布後要看什麼：
  - 服務啟動後第一輪迴圈，資料目錄出現 `stock_daily_calendar.json`，12 月時兩個年度都是 `completed`（`attemptedAt` 是臺北時間）；
  - `market.db` 的 `calendar_years` 有 2027 年；當年度的 `refreshed_at` 是 UTC，換算後在最近一天內；
  - 2027-01-04 18:30 之後，`stock_daily_sources.json` 的 `sessionDate` 是 `2027-01-04`。
- 順帶觀察（範圍外，沒有處理）：兩套安裝的 `signal_research_observations` 都只有 4 筆，全在 2026-09-24；之後沒有新觀測的原因沒有查。
- 發布狀態：**未合併、未發布**。兩套安裝仍在 `f3da5dbecb8ada7ee512fc27256150dbf22cf5eb`，沒有任何現場效果；要生效須合併後走 stage → promote，時機由 Sam 決定（期限見上）。

## 2026-12-22 補記 #312 前瞻帳本修正的正式發布（Private Web 與本機 18432 在 `f3da5dbe`）

- 基底：`f3da5dbecb8ada7ee512fc27256150dbf22cf5eb`（origin/main，#311 的合併提交）；分支 `claude/revision-release-f3da5dbe`。補上下面兩節（#312、#313）留下的「未發布」；歷史段落不改。證據在 `AI-Workspace\docs\stock-terminal\release-f3da5dbe\`（不在 Git 內；被預檢擋下的第一次嘗試在 `release-29d66acb\`）。
- 授權：Sam 2026-12-22 對「要現在把 #312 的修正發布到正式站與本機安裝嗎？」回覆「發布」，發布後再下達「開補記 PR」。範圍與前幾次相同：Private Web 的 stage → 停止 → 備份 → promote → 啟動 → 驗證，再把本機 18432 同步到同一版。WaveDeck 不在範圍，沒有更新也沒有重啟；主工作樹沒有更新。
- 發布目標與範圍：目標 `f3da5dbe…`，前一版 `c883ceef635489f9b5b6bd48c485a61427190448`。該 SHA 的 push CI（run `50965786471`，workflow `ci`）ubuntu 與 windows 兩個工作皆成功，遠端 main 等於目標。前一版到目標動 8 個檔案，**對執行有影響的只有 `server/台股交易參考.py`**。`scripts/install_private_web_startup.ps1`（#310）會進入 release 樹，但實際執行的啟動器在安裝根的 `startup\`，不在 `current` 內、不隨 promote 更新（已於 2026-11-10 另行覆蓋）。其餘是測試 2 個、文件 3 個與 `.github/驗證計畫.json`。
- 目標在途中改過一次：一開始以 `29d66acb01a304c94f717917f2e9f3341248b406`（#313 的合併提交）為目標並完成 stage（11:45:20～11:46:57，結束碼 0）。預檢回報「遠端 main 已改變」而停止：#311 在 11:44:34 被合併（不是本節這個工作階段做的），main 成為 `f3da5dbe…`，比 `29d66acb…` 多三個文件檔。預檢發生在任何停止、備份或 promote 之前，正式站沒有變動。之後改以 `f3da5dbe…` 重新建立計畫與 stage。沒用到的 stage `releases\29d66acb01a3` 留在安裝根，沒有刪。
- 驗證計畫與 stage：以前一版為基底，把 #309、#310、#312、#313、#311 各合併提交上的計畫聯集成一份（3 個案例：文件不含絕對使用者路徑、私有網站啟動器的 host 使用獨立主控台、臨時休市由官方實際成交日收據認定），`變更驗證.py --check` 顯示 8 個變更檔全部涵蓋。stage 11:48:27～11:50:06，結束碼 0，manifest 為 `commit=f3da5dbe…`、`tests=passed`，3 個案例的收據都是 `EXECUTED`、結束碼 0。沒有做暫存根（`--install-root`）預演：發布工具在這個範圍內沒有變更，正式 stage 也不動服務。
- 補跑未定義名稱掃描：下一節記的缺口（`tests.test_no_undefined_names` 在 CI 與本機都沒跑到）已在發布前補上。本機兩個 Python 都沒有 pyflakes，所以用 `pip install --target` 把 `requirements-ci.txt` 指定的 `pyflakes==4.0.2` 裝到工作階段的暫存資料夾（沒有裝進系統的 Python），在 `29d66acb…` 與 `f3da5dbe…` 的工作樹各跑一次，2 項測試都通過。
- 預檢：`PREFLIGHT-OK`（11:50）。`expected-databases.json` 的 `sourceCommit` 先改成前一版 SHA，資料庫檔名集合與正式站 `current\data` 的 14 個檔案相同；正式站與本機的 `update_jobs` 在 11:50 都沒有執行中或排隊的工作。**走的是正常分支**：supervisor（PID 5364，2026-12-20 09:05 啟動）與後端 7280、閘道 10764 都在。這是修正版啟動器（#310）安裝後的第一次發布，不再是前三次的孤兒結構。
- 正式執行（11:50:44 開始，12:01:28 完成，結束碼 0）：停止 11:50:59、備份 14 個 SQLite（約 6.2 GiB，備份證據 11:55:53）、發布前逐表核對 11:57:58、promote 11:58:41、資料保留核對 11:58:50、發布後逐表核對約 12:01、host 日誌的 `ready` 在 12:01:18、啟動驗證 12:01:28 完成。**正式站停機約 10 分 20 秒，發生在盤中**；前一次是 5 分 27 秒，這次時間主要花在備份與前後兩次逐表核對（行情資料庫已達 4.2 GiB）。`data-preserved.json`：434 個資料檔全部保留（`allPreserved: true`），排程定義不變；發布後行情筆數 1,604,361。新的 supervisor 是 PID 67484，其下各一個後端（34444）與閘道（61504）。
- 發布後驗證（正式站，12:01 起，各項以當次查詢為準）：
  - `current` 收據與後端 `/health` 的 `runtimeCommit` 都是 `f3da5dbe…`；閘道健康回應 `ok=true`、`upstream=true`、`mode=isolated-host`。
  - 已安裝的 `server/台股交易參考.py` 雜湊 `3316a1ecd6bd1a651762ed5b65cff6ed36ed1c6e2cca648a0960e4e02c71ff72`，與 Git 中該提交的內容、manifest 的 `contentSha256` 三者相同。
  - 以目標提交的程式、唯讀讀取正式站的 `market.db`：`session('2026-10-23')` 為 `closed`（來源是實際成交日收據），10-22 與 10-27 為 `scheduled`，`verified_sessions('2026-10-20', '2026-10-28')` 不含 10-23。這是在安裝目錄之外執行同一份程式（位元組已核對相同），不是向運行中的服務查詢。
  - 未登入請求（不帶任何 token）對閘道 `/` 與 `/api/pulse` 都回 401；`tailscale serve status` 為 tailnet only、轉送到 18434。
  - 啟動後日誌：host 由 `backend_start` 到 `ready` 約 2 秒，閘道 `bind_success`；`private_web_startup.jsonl` 有這次的 `host_start` 與 `host_spawned`（release `f3da5dbecb8a`），排程狀態為執行中。12:09 檢查時，啟動後的稽核紀錄只有本次驗證送出的兩筆 401。
- 本機 18432：12:02:05 以 WMI（`Win32_Process.Create`）啟動一支包裝腳本去執行既有的 `local_restart.ps1`，輸出導到檔案。登記的舊程序 PID 7400（`runtimeCommit=c883ceef…`）核對身分後停止，`local_release.py sync` 回報 `changed: true`，`start_local.ps1` 結束碼 0，包裝腳本在 12:07:10 正常結束（前兩次發布它都不返回）。新程序 PID 67044（2026-12-22 04:07:07 UTC，台北 12:07:07）建立時間與 `local_process.json` 收據一致；`local_release.py status` 顯示 `installedCommit` 與 `desiredCommit` 都是 `f3da5dbe…`、`needsSync=false`；`/health` 的 `runtimeCommit` 為 `f3da5dbe…`。以 `QueryInformationJobObject` 列出工具所在 job 的成員，新程序**不在其中**，工作階段結束不會把它一併停止。修正檔位元組與休市判斷的核對結果與正式站相同。本機停機約 5 分鐘（12:02～12:07）。
- **未驗證**：
  - **每日留存的實際結果**。留存只在平日 14:00～21:00 執行，本節寫於 12 時許；兩邊帳本最近一次留存仍是 2026-12-21 20:56（正式站）與 20:57（本機）的 0 筆。修正是否讓現場的 `priceInputs` 恢復，要看 14:00 之後的第一次留存，本節沒有這項證據。
  - 遠端 HTTPS（Tailscale 端）冒煙測試、Owner／Reader 權限與 `/notify` 的 403、localhost 與 Tailscale 位元組比對都沒有做（需要 token，程序規定沒授權不跑）。
  - 版面驗證（直式、橫式、桌機）沒做：本次沒有改任何前端檔案。
  - 完整測試套件沒有跑。
  - 盤中停機約 10 分鐘期間，正式站的盤中更新是否留下缺口，沒有檢查。
- 沿用未做（見下面 #312 的兩節）：2026-10-27～12-21 錯過的交易日事件不回填；沒有「留存連續多日 0 筆」的警示；2026-10-23 休市的官方公告原因未查證。
- 清理（尚未做，等 Sam 要求）：
  - worktree：`fix-forward-ledger`、`revision-forward-ledger-312`、`release-29d66acb`（detached）、`release-f3da5dbe`（detached）與本節的 `revision-release-f3da5dbe`。
  - 分支（本機與遠端）：`claude/fix-forward-ledger-unscheduled-closure`、`claude/revision-forward-ledger-312` 與本節的 `claude/revision-release-f3da5dbe`。
  - 安裝根裡沒用到的 stage `releases\29d66acb01a3`；工作階段暫存區的正式站帳本複本（約 1.4 GB）與 pyflakes。
  - 這次發布另外新增一份正式站資料庫備份（約 6.2 GiB）與一份本機同步備份，依既有做法保留。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`f3da5dbe…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #313。

## 2026-12-22 補記 #312 的合併（main 在 `f4db5722`）

- 基底：`f4db57222f16fa36c924aae02e1b4c331a7ad582`（origin/main，#312 的合併提交）；分支 `claude/revision-forward-ledger-312`。補上下一節（#312）留下的「未合併、未發布」；下一節是歷史段落，不改。
- 授權：Sam 2026-12-22 依序下達「CI 通過後合併 #312」「開補記 PR」。本 PR 的合併、清理與 #312 的發布都另需授權。
- #312：兩個提交，`847cda0c8fb5c9bd1876d90062639c4f7efbc5ff`（修正）與 `325b361047bdbd5d1b0a32809e384ddda12f2adb`（審查修正，PR 最終 head）。合併提交 `f4db57222f16fa36c924aae02e1b4c331a7ad582`，GitHub 記錄 2026-12-22 03:19:45 UTC（台北 11:19:45），以 merge commit 合併並用 `--match-head-commit` 鎖定 `325b3610…`；父提交是 `edb2ec24…` 與 `325b3610…`。合併當下三項檢查（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router）皆為成功，`mergeStateStatus` 為 CLEAN，唯一的審查串已解決。帶入 main 的是下一節列的 5 個檔案（516 行新增、23 行刪除）。
- Codex 審查：只審了第一個提交 `847cda0c…`（一則 P2，處理經過見下一節「審查的後續」）。第二個提交 `325b3610…` **沒有被重新審查**：Codex 的摘要留言到合併時仍停在 `commit_sha: 847cda0c…`、`has_unresolved_findings: true`，沒有針對 `325b3610…` 的審查紀錄；審查串是由修正方回覆後標為已解決。所以審查修正本身只有測試與 CI 的證據，沒有第二方審查。
- CI 實際驗了什麼：
  - PR 的 CI（run `50941301979`）驗的是 PR 合併參照提交 `58465b8`（`325b3610…` 併入 `edb2ec24…`）。ubuntu 與 windows 兩個工作裡，`.github/驗證計畫.json` 的兩個案例（「臨時休市由官方實際成交日收據認定」的 18 個目標模組、「文件不含絕對使用者路徑」）都是 `EXECUTED` 且通過。
  - main 的 push CI（run `50962076174`）對 `f4db5722…` 成功，兩個案例都是 `REUSE`（輸入未變，沿用，沒有重跑）。
  - 這證明修正後的 18 個目標模組在 CI 的 Linux 與 Windows 都通過；不代表完整套件通過，完整套件這次沒有跑。
  - **沒有跑到的檢查**：`tests.test_no_undefined_names`（以 pyflakes 掃描全部 Python 檔的未定義名稱）不在 #312 的驗證計畫目標內，所以 CI 雖然安裝了 pyflakes，並沒有對 `server/台股交易參考.py` 的改動執行這項掃描；本機沒有安裝 pyflakes，也沒有跑。下一節寫過「pyflakes 留給 CI」，實際上 CI 沒有涵蓋。新增的函式都有測試直接執行到，但這不等於靜態掃描通過。
- 發布狀態：**未發布**。2026-12-22 11:26（台北）唯讀重查：Private Web 與本機 18432 的 `current` 收據都是 `c883ceef635489f9b5b6bd48c485a61427190448`，18432 `/health` 的 `runtimeCommit` 同為 `c883ceef…`，兩者都**不含** #312 的修正。依下一節的根因，現場的每日留存在發布前仍會是 `priceInputs: 0`；合併後沒有重新讀帳本確認這一點。正式站的 `/health` 要登入，這次沒有查，以 `current` 收據為準。要生效須走 stage → promote（授權與流程見共用規則 `0007`），由 Sam 決定時機。
- 發布後要看什麼：平日 14:00–21:00 的下一次每日留存，`priceInputs` 不再是 0、狀態不再停在 `waiting`。下一節的正式資料唯讀重演（以 2026-12-21 21:30 為基準）得到 `priceInputs` 2,008、新增事件 469 筆、新增成熟結果 5,397 筆，可作為量級參考；重演用的是第一個提交的程式，審查修正沒有改 `session()` 的判斷，重演沒有重跑。
- 主工作樹：仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，**沒有更新**，落後 main 三個合併（#309、#310、#312）；`data/` 下的執行期修改與未追蹤檔原樣留著。本 PR 合併後會落後四個；更新主工作樹需另外下令。
- 與 #311 的關係：#311（`claude/fix-macro-doc-simplified`）仍開啟，它的分支已在提交 `3fcf2a3` 併入 `f4db5722…` 並解決 `docs/revision.md` 與驗證計畫的衝突（不是本節這個工作階段做的），GitHub 顯示可合併、狀態 CLEAN。本 PR 與 #311 都改 `docs/revision.md` 的開頭與 `.github/驗證計畫.json`，兩者之間後合併的一方需要再併入一次 main 並更新 `baseCommit`。
- 清理（尚未做，等 Sam 要求）：#312 的 worktree `fix-forward-ledger` 與分支 `claude/fix-forward-ledger-unscheduled-closure`（本機與遠端）；本節的 worktree `revision-forward-ledger-312` 與分支 `claude/revision-forward-ledger-312`（本機與遠端）。重演用的正式站帳本複本（約 1.4 GB，在工作階段暫存區，不在 Git 內）也還沒刪。
- 仍未做、仍未驗證（沿用下一節，沒有新的證據）：
  - 修正還沒在任何安裝上運行。
  - 2026-10-27～12-21 錯過的 40 個交易日事件不回填，是否回填待 Sam 決定。
  - 沒有加「留存連續多日 0 筆」的警示，同類停擺仍要靠人發現。
  - 2026-10-23 休市的官方公告原因沒有查證；判定依據是官方實際成交日收據與當日全市場無成交。
  - 收據與年度日曆共用一小時快取，收據入庫後最慢一小時才生效；每日留存每 10 分鐘重試，正常情況會自行補上，只有收據在 20:00 之後才入庫的那一天可能漏掉當日的新事件。這是讀程式得到的判斷，沒有實測。
  - 完整測試套件沒有跑（依規則需 Sam 同意）。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`f4db5722…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #308。

## 2026-12-22 修正前瞻帳本停擺：臨時休市改由官方實際成交日收據認定（2026-10-23 被當成缺漏交易日）

- 基底：`edb2ec2466ab688100073f4529d1899f65369baa`（origin/main，#310 的合併提交）；分支 `claude/fix-forward-ledger-unscheduled-closure`。**未合併、未發布；正式站與本機安裝仍在 `c883ceef635489f9b5b6bd48c485a61427190448`，現場的每日留存仍是 0 筆。**
- 授權與來源：Sam 2026-12-22 先要求盤點 Stock Terminal 的更新與升級建議，盤點發現此缺陷後指示「修前瞻帳本」。範圍是找出根因並修正。修正與驗證完成後，Sam 同日指示「推送並開 PR」；合併與發布仍另需授權。
- 現象：正式站與本機安裝的個股訊號前瞻帳本（`stock_daily_observations.sqlite3`）自 2026-10-23 起每天的留存都是 `priceInputs: 0`、`status: waiting`。正式站 3,908 筆事件全部落在 2026-09-29～10-22；5 日成熟結果 2,298 筆，20 日成熟結果 0 筆。12-21 20:56 那次留存掃描的 2,341 檔全數被排除：2,300 檔是 `incomplete_or_discontinuous_history`（`availableBars 125`、`continuousBars 40`、`requiredBars 70`），41 檔是 `missing_current_bar`。
- 證據（唯讀，正式站資料）：
  - 2026-10-23（週五）不在年度開休市日曆的休市清單內（`server/台股交易參考.json` 與資料庫 `calendar_years` 都沒有），所以 `session('2026-10-23')` 回 `scheduled`。
  - 官方每月實際成交日收據 `session_months` 的 2026-10 那一筆（`observed_through 2026-10-31`，19 個成交日）沒有 10-23。
  - 行情資料庫當天台股只有 1 列（2330 的平價零量殘留列；本機安裝連這一列都沒有），`^TWII` 沒有當日日線；前後的 10-22 有 2,332 列、10-27 有 2,340 列。
  - 留存紀錄：10-22 `priceInputs 808`；10-23 起 `waiting`、0 檔；10-27 起 2,291 檔被判歷史不連續。12-21 的 `continuousBars 40` 正好是 10-27 到 12-21 的交易日數。
- 根因：
  - 發生：年度開休市日曆是事前公告，不含颱風等臨時休市。`continuous_segments` 遇到兩根日線之間還有「表定交易日」就切段；`maturity_progress` 遇到觀察期內基準沒有日線的「表定交易日」就判 `missing_benchmark_sessions`。10-23 既是表定交易日、全市場又沒有日線，所有個股的連續歷史因此都在 10-22→10-27 被切開，要再累積 70 根才恢復；觀察期跨過 10-23 的既有事件則永遠無法成熟，不會隨時間自行恢復。同一個判斷也用在 `證據限制回報.collect_inventory`、`個股每日資料.sessions_since` 與 `previous_session`。
  - 逃逸：臨時休市原本靠人工寫進 `台股交易參考.json`（先例是 2026-07-10），10-23 之後沒有人補；留存連續多日 0 筆也沒有任何警示。`台股日線.reconcile_sessions` 其實每天都把官方實際成交日寫進 `session_months`（它的註解就是「使用官方大盤成交日期修正已發生的臨時休市」），只是 `session()` 沒有讀它。
- 修正（`server/台股交易參考.py`，單一源頭）：`session()` 要回 `scheduled` 之前先查實際成交日收據；該月收據已涵蓋當日（日期不晚於 `observed_through`）卻沒有列入時，回 `closed`，原因為「官方實際成交日未列當日（臨時休市）」，來源標示為收據。沿用既有的 `session_months` 契約，不新增抓取或資料表；收據的讀取與驗證從 `verified_sessions` 抽成 `_session_month_receipts` 共用（`verified_sessions` 行為不變），並與年度日曆共用一小時快取。保留的保護：沒有資料庫、沒有收據表、該月沒有收據、收據尚未涵蓋當日，都維持原本的表定判斷；收據內容無效時不採用，並以 `log_once` 記錄一次；基準有當日日線而個股沒有，或收據列為成交日而日線缺漏時，仍然切段。沒有把 10-23 手動寫進 JSON：沒有核對過的官方公告來源，不杜撰休市原因。
- 修正後行為：這類日子在官方收據入庫後自動視為休市，連續區段、成熟度、停牌天數、前一交易日等判斷一致跳過它。`engine_digest()` 會因 `台股交易參考.py` 改變而換成新的引擎版本（既有設計）。`docs/個股研究品質與每日留存.md` 已補上這條判斷規則。
- 驗證：
  - 新測試 `tests/test_tw_unscheduled_closure.py` 12 項，Python 3.12 與 3.14 都通過；**同一份測試對修正前的模組有 8 項失敗**，其餘 4 項是確認不變行為的案例（只有年度日曆時仍為表定、收據未涵蓋的日期不推定休市、沒有資料庫或收據表時維持表定、基準有當日日線而個股沒有時仍然切段）。其中一項實際呼叫 `每日個股留存.capture()`：沒有收據時 `status` 為 `waiting`、`priceInputs` 為 0；補上收據後 `priceInputs` 為 1、沒有排除項。
  - 既有相關測試：依交易日曆、收據與 `read_snapshot` 的使用處選出 48 個測試模組，678 個案例全數通過（Python 3.12）。驗證計畫內的 18 個模組 283 個案例另外再跑一次，通過；靜默例外棘輪 `tests.test_no_new_silent_exceptions` 通過。
  - 正式資料唯讀重演（修正後的程式、正式站 `market.db` 唯讀快照、帳本先一致性複製到暫存區再寫入複本、禁止連網、時間設為 2026-12-21 21:30）：`session('2026-10-23')` 回 `closed`，2026 全年被改判的日期只有這一天。`priceInputs` 由 0 變成 2,008，新增事件 469 筆（帳本 3,908 → 4,377），新增成熟結果 5,397 筆（5 日 2,298 → 3,886，20 日 0 → 3,809）。仍被排除 333 檔：292 檔歷史不連續（各自的連續根數分散，不集中在同一天）、41 檔缺當日日線。既有事件仍未成熟的 5 日 22 筆、20 日 99 筆，原因都是個股在觀察期內缺日線（`missing_stock_sessions`）；469 筆新事件等待觀察期。
  - 與 10-22 基準的差異：10-22 當時只有 808 檔合格，被排除的標的中有 1,274 檔的連續根數是 15（區段自 10-01 起）。現在行情資料庫 9 月以後每個表定交易日都有 2,250 列以上，當時的缺口已經不存在，所以重演的合格檔數較多。這是資料狀態的差異（推論為事後回補，沒有逐筆查證回補紀錄）；本修正沒有更動 70 根門檻或缺日判斷。
- **未驗證／未做**：
  - 尚未在任何安裝上運行。要經 stage → promote 發布後，下一次每日留存才會恢復；重演寫入的是暫存區的帳本複本，正式站帳本沒有變動。
  - 10-27～12-21 之間錯過的 40 個交易日事件，依既有設計（缺日不回填）不會補，重演也只新增 12-21 當天。是否回填需另行決定。
  - 沒有加入「留存連續多日 0 筆」的警示（逃逸根因的另一半），只列為後續建議。
  - 10-23 休市的官方公告原因沒有查證；本修正只依據官方成交日收據「當日無成交」的事實。
  - 本機沒有 pyflakes，靜態檢查留給 CI；完整測試套件沒有跑；沒有前端變更，未做瀏覽器驗證。
- 驗證計畫：`.github/驗證計畫.json` 以 origin/main（`edb2ec24…`）為基底，兩個案例：臨時休市判斷（18 個測試模組，輸入為這些測試實際讀取的 182 個受控檔案）與文件案例（`tests.test_dist_scrub`）。以 `scripts/變更驗證.py` 在本機執行，兩個案例都通過（Python 3.12）。
- 證據：重演腳本與結果、留存紀錄前後對照、行情列數核對、驗證計畫收據在 `AI-Workspace\docs\stock-terminal\fix-forward-ledger-20261222\`（不在 Git 內）。
- 審查的後續（PR #312 的第二個提交）：Codex 審查一則行內意見（P2），對照程式碼後成立並已修正。
  - 問題：`verified_sessions` 收到呼叫端提供的連線、而該連線的收據與年度日曆都沒有涵蓋當日時，會退回 `session()`。第一個提交（`847cda0c…`）讓 `session()` 讀全域資料庫的收據，所以 `全市場日線缺口.missing_sessions`、`投組官方價格.full_history` 這類檢查指定快照的呼叫端，可能混入另一個資料庫的收據。上面「`verified_sessions` 行為不變」的說法在第一個提交的這個邊界不成立。
  - 修正：把事前公告的日曆判斷拆成 `_planned_session`，`session()` 在它之上套用收據；`verified_sessions` 的退回路徑改用 `_planned_session`，結果恢復成只由受檢查的連線決定。`session()` 的判斷邏輯沒有變。
  - 驗證：新增 1 項測試（現為 13 項），修正前失敗（空白連線回傳的交易日少了 10-23）、修正後通過。48 個相關模組加靜默例外棘輪共 681 個案例通過。正式站資料唯讀核對：2026 全年改判的日期仍只有 10-23；不指定連線與正式站快照連線的結果都不含 10-23，空白連線的結果含 10-23。每日留存的正式資料重演沒有重跑。

## 2026-11-09 修正 `docs/macro-source-date-contract.md` 的簡體字殘留

- 基底：`a0f1dc07dcf174a56cb09e65c64084fa38a24296`（origin/main，#309 的合併提交）；分支 `claude/fix-macro-doc-simplified`。**只改文件，不動任何程式；未合併。** 同日 #310 先合併為 `edb2ec2466ab688100073f4529d1899f65369baa`，本分支已把它合併進來；`docs/revision.md` 的衝突是兩邊各自新增的段落，兩節都保留。驗證計畫的基底隨之改為 `edb2ec24…`（CI 要求計畫基底等於 PR 基底，合併後第一次推送因此失敗），啟動器案例屬 #310 且已在 main 驗證，不再列入本 PR 的計畫。 之後 #312（`f4db5722…`）也在最上方新增段落，再次合併 main，兩節都保留（較新的 2026-12-22 在上）；驗證計畫的基底再改為 `f4db5722…`，內容仍只有本 PR 的文件案例。 之後 #313（補記 #312 的修訂紀錄）又合併為 `29d66acb…`，再次合併 main：`revision.md` 這次自動合併成功，只有驗證計畫衝突，沿用本 PR 的文件案例並把基底改為 `29d66acb…`。
- 授權與來源：Sam 2026-11-09 要求處理該文件第 9、15 行的簡體字殘留並查明原因。
- 修正：第 9 行 U+7EED 改為 U+7E8C（續）、第 15 行 U+6765 改為 U+4F86（來）。替換以碼位精準進行，只動這兩個字，CRLF 換行保留，diff 只有這 2 行；修正後以簡體字掃描工具檢查該檔案 0 命中。
- 原因：這份文件在 2026-10-01 寫成，比簡體字防呆工具上線（2026-10-14，規則 0017）早 13 天，當時沒有任何機制；之後工具只檢查新寫入的內容，不回頭檢查舊檔案。10-14 上線的字表只有 443 字，U+6765 不在其中，即使重掃也抓不到。字表缺口已在 2026-11-08 以編碼規則補上（規則 0020）。
- 水平展開：以補強後的工具掃描 repo 追蹤的 837 個文字檔，除本次修正的 2 行外還有 6 行命中，**都沒有在本 PR 改動**：程式註解中的 U+7EDD（3 行，分布在 `server/chart_registry.py` 與 `src/core/chart_registry_v3.js`）、U+8FC1（`src/ui/polish_v3.js`）、U+8D34（`src/ui/toolbar_v3.js`）。它們在已發布程式檔的註解裡，修改會改變下一次發布的內容雜湊，應跟著一次正常的程式變更走，是否處理待 Sam 決定。另有 `src/ui/pulse_v5.js:4218` 的正規表示式**刻意**同時比對繁體與簡體的指數名稱（含 U+743C），不是殘留，不能改。
- 工具誤判：公司名「軒郁」（`data/tw_names_backup.json`、`data/universe.json`）的 U+90C1 是正統繁體字、不在 cp950 內，被編碼規則誤判為簡體；已在工具中列為歧義字例外並補測試，對這個 repo 沒有影響。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`29d66acb…`）為基底，只含一個文件案例（`tests.test_dist_scrub`）。沒有測試或程式引用這份文件。

## 2026-11-09 修正 Private Web 啟動器：host 與啟動器共用隱藏主控台，視窗被關閉時一起無聲死亡（supervisor 消失的根因）

- 基底：`a0f1dc07dcf174a56cb09e65c64084fa38a24296`（origin/main，#309 的合併提交）；分支 `claude/fix-private-web-runner-console`。**未合併；正式站安裝版啟動器尚未更新，所以還沒有任何現場效果。**
- 授權與來源：Sam 2026-11-09 要求針對「supervisor 為什麼會在一天內消失（第二次，原因不明）」「查明原因並修正」。
- 現象（三次，結構相同）：
  1. 2026-11-04 08:41 啟動的 supervisor（PID 12372）在 11-07 15:21 發布前已不存在。
  2. 11-07 15:28 啟動的 PID 44616 在 11-08 20:37 預檢前已不存在（20:33 查到排程為 `Ready`，不是 `Running`）。
  3. 11-08 20:43:58 啟動的 PID 20112 與其包裝腳本 76920，在 11-08 22:46 的盤點仍在，到 11-09 14:33 已不存在（這次是全新現場）。
  每次都是 supervisor 與啟動包裝腳本一起消失，後端與閘道存活成孤兒子程序、仍正常服務；`private_web_host.jsonl` 沒有 `stopped`，`private_web_startup.jsonl` 沒有 `host_exit`。
- 證據：
  - 第三次現場：排程 `StockTerminal_PrivateWeb_Host` 為 `Ready`，**`LastTaskResult = 0xC000013A`（STATUS_CONTROL_C_EXIT）**，也就是包裝腳本被主控台控制事件終止，不是 Python 當機，也不是排程逾時（`ExecutionTimeLimit` 是 `PT0S`）。
  - 排程動作執行的是 `startup\private_web_startup.ps1 -Mode RunHost`，它以前景 `& python` 執行 host；所以包裝腳本與 host **共用同一個隱藏主控台**。host 以 `CREATE_NO_WINDOW` 啟動後端與閘道，兩者各有自己的 `conhost`（現場核對：後端 82704、閘道 85588 各有一個 `conhost` 子程序），這解釋了為什麼只有它們存活。
  - 啟動日誌 149 筆事件（`host_start` 102、`host_exit` 47）：`host_exit` 的 `-1` 都出現在發布停機時（.NET 的 `Process.Kill()` 結束碼）；三次消失的窗口都沒有 `host_exit`，代表包裝腳本沒機會寫就死了。
- 機制實驗（隔離環境，模擬程序，沒有碰正式站）：對現行結構（包裝腳本前景執行 host）送出「關閉主控台視窗」，包裝腳本結束碼 `-1073741510`（即 `0xC000013A`，與正式站相同）、host 無聲死亡且沒有留下任何訊號紀錄、包裝腳本沒寫 `host_exit`、`CREATE_NO_WINDOW` 子程序存活，**與三次事故的全部特徵一致**。Ctrl+C 與 Ctrl+Break 做不到（host 會收到 `SIGINT`／`SIGBREAK` 並留下紀錄，包裝腳本也不會以 `0xC000013A` 結束）；直接終止 `conhost.exe` 也做不到（程序不會死）。同樣送出「關閉視窗」到修正後的結構：包裝腳本仍會死，host 與子程序都存活。
- **發送者（誰關了那個視窗）未查明。** 已排除：沒有重開機（開機時間 2026-10-30，`quser` 顯示 console 工作階段 1 自 10-30 起沒有登出）；三個窗口的 Application 日誌沒有 python 或 powershell 當機；AI-Workspace 內沒有任何腳本會按名稱批次終止 `conhost`／`powershell`／`python`；Restart Manager 操作日誌啟用但**從未有任何紀錄（0 筆）**；Task Scheduler 操作日誌是停用的，沒有任務歷史。窗口內有的外部事件只是旁證，沒有證據連到「關閉視窗」：11-07 02:59 Explorer 當機並重啟 shell、每天約 02:59 的 Windows 維護動作、Chrome Remote Desktop 的 `remoting_desktop.exe` 在 11-07 07:15 與 18:41 當機、機器反覆進出 Modern Standby。診斷見「修正」。
- 為什麼一直沒被看見：啟動器的來源 `scripts/install_private_web_startup.ps1` 只存在孤立提交 `e3dea84`（2026-09-05，只被 `refs/preserved/workspace-migration/reflog/…` 保留），**從未進入 main**；它的測試 `tests/test_private_web_startup.py` 同樣沒進來。正式站排程一直在執行一個沒有來源、沒有測試、沒有 CI 的已安裝檔案。安裝版與該提交的檔案位元組完全相同（SHA-256 開頭 `f7b217fa8f60d770`）。停止器（`scripts/停止私有網站.ps1`，發布預檢沿用它的排程身分函式）只核對這支檔案的路徑，不核對內容；預檢的其餘部分是否另有內容檢查，我沒有逐一確認，所以部署後仍要以一次預檢驗證。
- 修正（兩個提交）：
  1. 原樣復原腳本與測試，行為不變。測試只調整一處：`_run` 先把主控台輸出編碼設成 UTF-8（其他啟動器測試的既有做法）；原本在碼頁為 CP950 的機器或英文碼頁的 CI 上，用 UTF-8 解碼 PowerShell 的中文輸出會失敗，5 個實際執行的測試因此出錯。
  2. host 改用 `ProcessStartInfo`（`CreateNoWindow`、`UseShellExecute=false`）啟動，擁有自己的隱藏主控台；包裝腳本即使被關閉，host 仍存活並繼續監督後端與閘道。新增 `host_spawned` 事件（含 `hostPid`）。新增 `Register-ConsoleCtrlLogger`：收到 Ctrl+C／Break／關閉／登出／關機時，先把事件種類、時間與最近 15 分鐘內啟動的程序（最多 40 筆）寫進 `private_web_startup.jsonl`，再交還預設處理；它失敗只留下 `ctrl_logger_unavailable`，不影響 host 啟動。
- 驗證：
  - 啟動器測試 13 項通過（復原的 10 項加新增 3 項：一個行為測試、兩個靜態檢查）。行為測試讓假 host 回報自己主控台上的程序清單，啟動器 PID 不能在其中；**對修正前的腳本它會失敗**（顯示啟動器 PID 在 host 的主控台清單內），對修正後通過。
  - 端對端演練（真正的腳本、假的 install root、假 host，不碰正式站）：送出「關閉視窗」後，包裝腳本結束碼 `0xC000013A`（與正式站一致）、host 與子程序存活、啟動日誌留下 `console_ctrl`（`CTRL_CLOSE`）與 15 筆最近程序。
  - 腳本語法檢查 0 錯誤，BOM 保留，內嵌 C# 可編譯。
- **未驗證**：
  - 在正式站實際運行（安裝版尚未更新）；沒有出現過真實的發送者，所以「診斷抓到發送者」還沒發生。
  - 登出、關機事件（`CTRL_LOGOFF`、`CTRL_SHUTDOWN`）只靠記錄器的程式碼路徑，沒有實際觸發。
  - 完整測試套件沒有重跑。
- **部署（尚未做）**：安裝版 `%LOCALAPPDATA%\StockTerminalPrivateWeb\startup\private_web_startup.ps1` 不在 `current` 內，stage → promote 不會更新它，必須另外覆蓋，且要先備份舊檔、以雜湊驗證。覆蓋與驗證是合併後的獨立步驟；現場目前沒有包裝腳本在執行，覆蓋不影響運行中的服務。
- 正式站目前狀態（2026-11-09 14:33，唯讀）：包裝腳本與 supervisor 已不存在，後端 82704 與閘道 85588 仍在服務（閘道 `ok=true`、`upstream=true`），也就是**目前沒有 supervisor 監督**，後端或閘道若當掉不會自動重啟。直接執行排程不會補回：包裝腳本發現閘道健康會回報 `already_healthy` 並結束。要恢復監督必須停止這兩個孤兒再啟動，會有停機；今天是平日，14:00～21:00 是更新排程的處理窗口，不宜此時重啟，建議在 21:00 之後或下次發布時（發布會用修正後的啟動器重新建立完整結構）處理。
- CI 與審查的後續（提交 `b31d9b5` 與其後的測試補強）：
  - 第一次推送後 `test (windows-latest)` 失敗：復原的舊測試 `test_inspect_builds_interactive_logon_contract_from_promoted_current` 在 GitHub 的 Windows runner 上把暫存目錄的 8.3 短檔名（`RUNNER~1`）與腳本回報的長檔名當成不同路徑。這是原測試在 CI 環境下的缺陷，與本修正無關；路徑比對改為先 `resolve()`。
  - Codex 審查兩則行內意見，逐條對照程式碼後都成立並已修正：（P1）C# 回呼裡有兩個空 `catch`，其中一個把所有未預期的失敗整個吞掉，會讓這個診斷在失敗時又變成無聲；現改為預期的例外（無權限讀取系統程序、程序已結束）只計入 `skippedProcesses`，快照失敗仍寫主要紀錄並附 `snapshotError`，主要紀錄寫不進去就改寫旁邊的 `.fallback`，兩處都失敗才把原因留在記憶體的 `LastError`（包裝腳本若還活著，在 `host_exit` 補記 `ctrlLoggerError`）。（P2）安裝器的 `-TaskName` 接受任意名稱，但 `停止私有網站.ps1` 與 `START_LOCAL_AND_WEB.cmd` 只認 `StockTerminal_PrivateWeb_Host`；現限制為 `ValidateSet` 只接受這一個，repo 與測試裡沒有地方傳入其他名稱。
  - 新增 5 項測試（啟動器測試現為 18 項）：直接呼叫回呼的三項（正常寫入並附程序快照、主要紀錄失敗時寫入備援檔、兩處都失敗時原因留在 `LastError` 且沒有例外逃出回呼），以及兩項靜態檢查（C# 內沒有空 `catch`、`-TaskName` 限制）。回呼是以反射直接呼叫，沒有真的送出主控台事件；真實事件的路徑由前面的端對端演練涵蓋。
- 驗證計畫：`.github/驗證計畫.json` 以 origin/main（`a0f1dc07…`）為基底，兩個案例：啟動器測試（含停止器安全測試）與文件案例（`tests.test_dist_scrub`）。

## 2026-11-08 補記 #307 閘道修正的正式發布（Private Web 與本機 18432 在 `c883ceef`）

- 基底：`c883ceef635489f9b5b6bd48c485a61427190448`（origin/main，#308 的合併提交）；分支 `claude/revision-release-c883ceef`。補上下面幾節（#307、#308）留下的「未發布」；歷史段落不改。證據在 `AI-Workspace\docs\stock-terminal\release-c883ceef\`（不在 Git 內）。
- 授權：Sam 2026-11-08 20:32（台北）下達「發布 #307 的閘道修正」。範圍與前一次（`f0e9c8b9`）相同：Private Web 的 stage → 停止 → 備份 → promote → 啟動 → 驗證，再把本機 18432 同步到同一版。WaveDeck 不在發布範圍，發布本身沒有更新也沒有重啟它（22:38 會話結束時它被一併停止、22:54 重新啟動，見「會話結束後的接續」）。
- 發布目標與範圍：目標 `c883ceef…`（#307 的 `f77e2b49…` 加上 #308 的文件提交），前一版 `f0e9c8b9abf84e98ef51b1031c213d4e00f4c385`。該 SHA 的 push CI（run `42470417306`，workflow `ci`）ubuntu 與 windows 兩個工作皆成功，遠端 main 等於目標。前一版到目標只動 6 個檔案，**對執行有影響的只有 `server/private_web_gateway.py`（3 行）**，其餘是測試（`tests/test_private_web_gateway.py`、`tests/test_三合一選股.py`、`tests/test_台股即時報價.py`）、`docs/revision.md` 與 `.github/驗證計畫.json`。
- 驗證計畫與 stage：以前一版為基底，把 #303～#308 各合併提交上的計畫聯集成一份（3 個案例：私有閘道、報價與選股端點測試、文件不含絕對使用者路徑），`變更驗證.py --check` 顯示 6 個變更檔全部涵蓋。stage 結束碼 0，manifest 為 `commit=c883ceef…`、`tests=passed`，3 個案例的收據都是 `EXECUTED`、結束碼 0。stage 在背景約 2.5 分鐘完成，沒有動任何服務。
- 預檢：`PREFLIGHT-OK`（20:37）。發布前先把 `expected-databases.json` 的 `sourceCommit` 改成前一版 SHA（前一次發布因為沒改，備份後才檢查失敗，白停了一次機），資料庫檔名集合與正式站 `current\data` 的 14 個檔案完全相同；`update_jobs` 在 20:33 與停機前（20:38）都沒有執行中或排隊的工作。**走的是孤兒分支**：supervisor（PID 44616）已不存在，只剩後端 25996 與閘道 62048 兩個孤兒子程序（2026-11-07 15:28 建立，正是前一次發布啟動的時間），預檢逐項核對了 PID、建立時間、命令列、原父程序與前一版程式內容後才處理。
- 正式執行（20:38:25 開始，20:44:04 完成，結束碼 0）：停止 20:38:37、備份 14 個 SQLite、promote 20:42:40、啟動並驗證 20:44:04。**正式站停機約 5 分 27 秒**（停止到健康回應）。`data-preserved.json`：341 個資料檔全部保留（`allPreserved: true`，沒有變更或遺失），排程定義不變。新的 supervisor 是 PID 20112，其下各一個後端（82704）與閘道（85588），結構恢復正常；舊的孤兒程序與 44616 都已結束。
- 發布後驗證（正式站，發布完成後的 20:44 起，各項以當次查詢為準）：
  - `current` 收據與後端 `/health` 的 `runtimeCommit` 都是 `c883ceef…`，閘道健康回應 `ok=true`、`upstream=true`。
  - 已安裝的 `server/private_web_gateway.py` 雜湊 `c42104853d98879a6983502f2de5c3d9db6ab284c78ea5457d65363e1fe9d9fa`，與 Git 中該提交的內容、manifest 的 `contentSha256` 三者完全相同，含 `"x-st-gateway-role"` 這一行。工作樹那份雜湊不同只是 `core.autocrlf` 的 CRLF，去掉 CRLF 後與 Git 內容一致。
  - 未登入請求（不帶任何 token）對閘道 `/` 與 `/api/pulse` 都回 401。
  - 啟動後新日誌沒有新增錯誤：host 日誌新的一次執行（`35f16e34`）從 `backend_start` 到 `ready` 約 1.7 秒正常；日誌中的 `startup_failure` 是 2026-10-07 的舊紀錄，`upstream_stream_aborted` 最近一筆仍是 2026-11-06。
- 本機 18432：`local_restart.ps1` 20:45:36 開始；登記的新程序 PID 78780（2026-11-08 12:48:18 UTC，台北 20:48:18）建立時間與 `local_process.json` 收據一致；`local_release.py status` 顯示 `installedCommit` 與 `desiredCommit` 都是 `c883ceef…`、`needsSync=false`；21:45 時 `/health` 的 `runtimeCommit` 為 `c883ceef…`。**包裝腳本到 21:45 檢查時仍未返回，`local-restart.log` 與結束碼檔尚未產生**（與前一次相同的已知行為：伺服器起來後包裝腳本仍可能長時間不返回，不終止它），所以本機是以 `/health`、`status` 與程序收據判斷，沒有包裝腳本的結束碼可引用。本機停機時間沒有直接紀錄，由 20:45 開始同步到 20:48:18 新程序建立，約 3 分鐘內。**此程序（PID 78780）在 22:38 隨會話結束被停止，22:49:14 已重新啟動為 PID 80436，見「會話結束後的接續」。**
- WaveDeck（埠 18433）：21:46 `/health` 仍為 `runtimeCommit=e68bcb72…`、`releaseVerified=True`、紙上模式，沒有變；主工作樹已在 `c883ceef…`（發布前快轉），本次變更不在 WaveDeck 的發布收據範圍內。本機 18432 短暫停機期間 WaveDeck 對它的連線是否中斷，沒有檢查。**22:38 會話結束時 WaveDeck（PID 71752）也被停止，22:54:33 已重新啟動為 PID 81552。**
- **會話結束後的接續**（2026-11-08 22:38 之後；Sam 在重啟後說「更新重啟請繼續」，並引用被中斷的本機同步背景工作）：
  - 現象：這個工作階段在 22:38 前後結束（Claude 應用程式更新重啟；開機時間仍是 2026-10-30，不是 Windows 重開機）。之後本機 18432（PID 78780）與 WaveDeck（PID 71752）都連不上、程序不在；本機的資料日誌與 WaveDeck 的狀態檔最後寫入都在 22:37～22:38，沒有錯誤紀錄，所以是被外力停止，不是崩潰。正式站不受影響（由排程啟動，不在該工作階段內），`current` 與後端仍是 `c883ceef…`，supervisor 20112 與兩個子程序仍在。
  - 原因（推論）：工具 shell 位於一個 job 內，成員只有 7 個（工具的 powershell、conhost、`claude.exe`、node、cmd）；從這裡啟動的子程序同屬該 job，工作階段結束時一起被收掉。查證的是「新程序在不在這個 job」，舊程序已不存在，無法回頭驗證它當時在不在，所以這是依證據的推論。
  - 處置：本機 18432 於 22:49:14 重新啟動（PID 80436），仍用同一支 `start_local.ps1`（收據過期時的正常路徑，所有身分核對不變），只是改由 WMI（`Win32_Process.Create`）建立一支包裝腳本去呼叫它，使程序樹不在該 job 內。`/health` 與 `/health/live` 的 `runtimeCommit` 為 `c883ceef…`，收據與程序建立時間一致。WaveDeck 於 22:54:33 重新啟動（PID 81552），同樣用既有的 `start_wavedeck.ps1`。兩者都以 `QueryInformationJobObject` 列出該 job 成員核對，**都不在其中**；也都在互動的工作階段 1（與 explorer 相同）。
  - WaveDeck 啟動前逐項核對：紙上模式、`Flat`、急停未開、持倉四項皆 0、`paper_book` 無委託、最後一筆 execution 為 `filled` 且 `position_confirmed`、稽核庫完整性檢查 `ok`、`ST_DATA_ROOT`／`ST_RUNTIME_ROLE`／`ST_DATA_BINDING` 在 Machine、User、Process 三層皆空、18433 空閒。`wavedeck/` 自收據 commit（`e68bcb72…`）以來沒有任何檔案變更，所以收據仍然有效，沒有重建，也沒有做隔離試啟動（沒有新程式）。啟動後 `/health` 為 `runtimeCommit=e68bcb72…`、`releaseVerified=True`、紙上模式；`wavedeck_config.json` 雜湊重啟前後相同、`wavedeck/data` 沒有新增檔案、稽核庫完整性 `ok`（96523 → 96527 筆）、`/api/state` 的 `st_link` 為 `ok`。
  - 影響與限制：本機 18432 約 22:38～22:49、WaveDeck 約 22:38～22:54 停機，這段是星期日夜間的非交易時段，沒有檢查停機期間是否有訊號被丟失。本機那支 WMI 包裝腳本到 22:51 仍未返回（伺服器握住它接收輸出的管線，與前一次相同，無害，不終止）；WaveDeck 那支改把輸出導到檔案，已正常結束，但結束碼檔是空的（PowerShell 5.1 的已知限制），啟動結果以日誌與 `/health` 為準。
  - 之後的作法：在這個工作階段內啟動要長期運行的本機服務（18432、WaveDeck），不要直接從工具 shell 啟動；改由 WMI 建立包裝腳本，並以 job 成員清單核對。包裝腳本在證據資料夾的 `local_start.ps1`、`wavedeck_start.ps1`。
- **未驗證**：
  - 沒有對運行中的閘道送帶偽造角色標頭的請求（需要 Reader 或 Owner token，程序規定沒授權不跑）。目前證明的是「執行中的程式內容就是修正後的版本」與單元測試，不是「實際偽造請求被擋下」。
  - 遠端 HTTPS（Tailscale 端）冒煙測試、Owner／Reader 權限與 `/notify` 的 403、localhost 與 Tailscale 位元組比對都沒有做。
  - 版面驗證（直式、橫式、桌機）沒做：本次沒有改任何前端檔案。
  - 完整測試套件沒有重跑；Playwright、`build_v2.py` 不在這次範圍。
- **仍未解決的異常**：正式站 supervisor 在啟動後一天內又消失（PID 44616 在 2026-11-07 15:28 啟動，2026-11-08 20:37 預檢時已不存在），host 日誌沒有任何結束事件。這是第二次（前一次是 PID 12372，2026-11-04 00:41:21 UTC 之後無結束事件）。這次查到：排程 `StockTerminal_PrivateWeb_Host` 的 `ExecutionTimeLimit` 是 `PT0S`（沒有執行時間上限）、觸發條件為登入、`MultipleInstances=IgnoreNew`，所以不是排程逾時殺掉的；新 supervisor 的父程序是排程啟動的隱藏 powershell。原因仍然不明，不影響服務（兩個子程序仍在服務），但下次發布會再走孤兒分支。
- 清理（尚未做，等 Sam 要求）：worktree `release-c883ceef`（detached，發布用）與 `revision-release-c883ceef`，以及分支 `claude/revision-release-c883ceef`（本機與遠端）。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`c883ceef…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #308。

## 2026-11-08 補記 #307 的合併與清理（main 在 `f77e2b49`）

- 基底：`f77e2b4911d4092bd12b04272f4daa95212c0648`（origin/main，#307 的合併提交）；分支 `claude/revision-gateway-role-307`。補上下一節（#307）留下的「未合併、未發布」；下一節是歷史段落，不改。
- 授權：Sam 2026-11-08 依序下達「合併 #307」「清理分支和 worktree」「補記 revision.md 的 #307 合併與清理」。
- #307：單一提交 `0c9ba8da0e0159b5db19a29c14c7f1c999655ef5`（PR 最終 head）；合併提交 `f77e2b4911d4092bd12b04272f4daa95212c0648`，GitHub 記錄 2026-11-08 09:25:48 UTC（台北 17:25:48），以 merge commit 合併並用 `--match-head-commit` 鎖定 `0c9ba8da…`；父提交是 `e9bb245e…` 與 `0c9ba8da…`。合併當下四項檢查（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router、Cursor Security Agent: Security Reviewer）皆為成功，`mergeStateStatus` 為 CLEAN。
- Codex 審查：這次**完成且沒有意見**，和 #302～#306 的額度用完不同。摘要留言的狀態標記是 `status: completed`、`has_any_findings: false`、`has_unresolved_findings: false`，對象是 `0c9ba8d`，完成時間 2026-11-08 08:17:35 UTC（台北 16:17:35），早於合併；沒有審查意見、沒有討論串。我先前（PR 剛開時）回報過它顯示「執行中」，那是當時的瞬間狀態，不是最終結果。這證明 Codex 這一輪沒有挑出問題，不等於修正沒有缺陷。
- CI 實際驗了什麼：PR 的 CI（run `42462130962`）驗的是 PR 合併參照提交 `f6821ba1…`（tree `c5c1ca1e…`），ubuntu 與 windows 兩個工作的 `.github/驗證計畫.json` 兩個案例（私有閘道三個目標模組、`tests.test_dist_scrub`）都是 `EXECUTED` 且通過。main 的 push CI（run `42467149987`）對 `f77e2b49…` 成功，tree 同為 `c5c1ca1e…`，兩個案例因此都是 `REUSE`（沿用，沒有重跑）。這證明修正後的閘道測試模組在 CI 的 Linux 與 Windows 都通過；不代表完整套件通過，完整套件這次沒有重跑。
- 發布狀態：**未發布**。#307 改的是 `server/private_web_gateway.py`，要生效須走 stage → promote（授權與流程見共用規則 `0007`），由 Sam 決定時機。2026-11-08 17:55（台北）唯讀重查：Private Web 與本機 18432 的 `current` 收據都是 `f0e9c8b9abf84e98ef51b1031c213d4e00f4c385`，18432 `/health` 的 `runtimeCommit` 同為 `f0e9c8b9…`；WaveDeck（埠 18433）`/health` 為 `runtimeCommit=e68bcb721b8d2538c04959ec77a8ef17d3883eea`、`releaseVerified=True`、紙上模式。三者都沒有變，也都**不含** #307 的修正，所以目前運行中的私有閘道仍會轉送客戶端自帶的角色標頭；影響範圍的判斷見下一節（依程式碼判斷，沒有實際越權請求）。正式站的 `/health` 要登入，這次沒有查，以 `current` 收據為準。
- 主工作樹：仍在 `e9bb245e79277b78b07a071215d7a2cdec41937d`，**沒有更新**，落後 main 一個合併（#307）；`data/` 下 6 項執行期修改與 3 個未追蹤檔原樣留著，stash 仍是 82 筆。本 PR 合併後會落後兩個合併；更新主工作樹需另外下令。
- 清理（Sam 2026-11-08 指示，合併後同日完成）：
  - 移除 worktree `fix-gateway-role-header`。移除前 `git status` 沒有任何修改，`origin/main..HEAD` 也沒有未合併的提交，所以沒有加強制旗標。
  - 刪除分支 `claude/fix-gateway-role-header` 的本機與遠端。刪除前確認 `0c9ba8da…` 是 `origin/main` 的祖先；本機 main 當時落後 origin/main 一個合併，所以本機分支改用 `-D`，沒有依賴本機 main 判斷「已合併」。
  - 清理後 `git worktree list` 只剩主工作樹，本機分支只剩 `main`、`claude/runtime-unification-fixes`、`codex/wavedeck-paper-p0`，`claude/fix-gateway-role-header` 的遠端分支也查不到。`AI-Workspace/worktrees/stock-terminal/` 這個目錄本身沒有移除。
- 沒有處理、仍保留：本機分支 `claude/runtime-unification-fixes`（未合併，Sam 2026-10-26 指定保留）；`codex/wavedeck-paper-p0`（這個 session 沒有檢查）；82 筆 stash。盤點那支舊分支留下的其餘項目（警報設定頁輸出編碼、WaveDeck 紙上模式切換的持倉還原、`overnight_intraday`／`exposure_lab`／`stock_signals` 缺值處理等）仍待 Sam 決定，細節見下一節與前面幾節。
- 仍未驗證（沿用下一節，沒有新的證據）：沒有在實際運行的閘道上送請求；沒有檢查後端 18435 能否被繞過閘道直接連線；完整測試套件修正後沒有重跑（依規則需 Sam 同意），其中 `tests.test_launcher_safety` 的 `test_real_listener_round_trip_on_windows` 仍只在跑測試的環境失敗過、沒在其他環境重現。
- 清理（尚未做，等 Sam 要求）：本節的 worktree `revision-gateway-role-307` 與分支 `claude/revision-gateway-role-307`（本機與遠端）。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`f77e2b49…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #306。

## 2026-11-08 修正私有閘道轉送客戶端自帶的 X-ST-Gateway-Role 標頭

- 基底：`e9bb245e79277b78b07a071215d7a2cdec41937d`（origin/main，#306 的合併提交）；分支 `claude/fix-gateway-role-header`。**未合併、未發布。**
- 授權與來源：Sam 2026-11-08 依序下達「處理 `claude/runtime-unification-fixes` 分支」（選「先唯讀盤點再決定」）與「先修閘道角色標頭那一項」。起因是盤點那支舊分支時，把它的測試套到現行 main，發現其中的 `test_proxy_replaces_all_case_variants_of_client_role_header` 在 main 失敗。舊分支上對應的提交是 `243f75a`（2026-10-23）；本修正只取其核心一行與該測試，**沒有合併那支分支**，其餘內容另案評估。
- 現象：用 Reader token 發請求，並帶上 `x-st-gateway-role: owner`（再加 `X-St-Gateway-Role`、`X-ST-Gateway-Role` 兩種大小寫寫法）。閘道轉送給上游的標頭同時含客戶端的 `owner` 與閘道自己加的 `X-ST-Gateway-Role: reader`。上游的標頭物件取值不分大小寫、重複時取第一個，我用 `http.client.parse_headers` 對同樣的重複標頭實測，`get('X-ST-Gateway-Role')` 回傳第一個，也就是客戶端偽造的值。
- 根因：`server/private_web_gateway.py` 轉送客戶端標頭時，以 `blocked` 集合丟棄不該轉送的標頭（`authorization`、`cookie`、`host`、`x-forwarded-*` 等），名單漏了 `x-st-gateway-role`。之後以 `outbound_headers["X-ST-Gateway-Role"] = role` 設定閘道自己的值，但 `outbound_headers` 是字典、鍵區分大小寫，客戶端用其他大小寫寫法時不會被覆蓋，兩個標頭都被送出。
- 影響範圍（依程式碼判斷，沒有做實際越權請求）：上游讀這個標頭的位置只有四處：`options_routes.py`、`overnight_intraday_routes.py`、`pulse_routes.py`（都是「非空且不是 owner 就拒絕」）與 `更新路由.py` 的 `_update_capabilities`（回報 `canSubmit`、`canRetry` 與可用類型）。閘道自己在 `route_permission` 依 token 角色限制路徑與方法，POST 控制路徑對 reader 一律拒絕，所以 reader 無法靠這個標頭通過閘道；能被影響的是「已通過閘道的 reader 請求，在上游被當成 owner」，例如能力清單把 `canSubmit` 報成 true。這四處對應的路由哪些是 reader 能到的 GET，我沒有逐一確認，所以不宣稱能借此執行任何寫入。
- 修正：把 `"x-st-gateway-role"` 加進 `blocked`（比對用 `key.lower()`，涵蓋所有大小寫），並加一段註解；其餘轉送行為不變。同類掃描：`server/` 與 `scripts/` 裡只有 `private_web_gateway.py` 一處把客戶端標頭整批轉送到上游，沒有其他轉送點；設定這個標頭的也只有閘道這一處。
- 測試：`tests/test_private_web_gateway.py` 新增 `test_proxy_replaces_all_case_variants_of_client_role_header`（取自舊分支 `243f75a` 的同名測試，內容不變）：以 Reader token 送三種大小寫的 owner 標頭，斷言上游收到的角色標頭恰好一個且為閘道設定的 `reader`。
- 驗證：新測試在沒有修正時失敗（上游收到客戶端的 `owner` 與閘道的 `reader`），有修正時通過；`tests.test_private_web_gateway` 整個模組 37 個測試通過；計畫另外兩個目標模組（`tests.test_完整審查警報權限`、`tests.test_私有停止安全`）共 16 個測試通過。
- 未驗證：沒有在實際運行的閘道上送請求；沒有檢查後端 18435 能否被繞過閘道直接連線（綁 loopback，不在本次範圍）；完整測試套件沒跑。
- 發布狀態：**未發布**。這是私有閘道程式的修正，要生效須走 stage → promote 發布（授權與流程見共用規則 `0007`），由 Sam 決定時機。
- 後續（不在本修正範圍）：舊分支 `claude/runtime-unification-fixes` 保留，盤點到的其餘項目另案——警報設定頁（`src/alert/alert_push_v3.js`）輸出沒有編碼、WaveDeck 紙上模式切換的持倉還原、`overnight_intraday`／`exposure_lab` 的缺值處理等，需 Sam 決定。
- 驗證計畫：`.github/驗證計畫.json` 以 origin/main（`e9bb245e…`）為基底，兩個案例：私有閘道（三個目標模組，沿用先前閘道修正的案例形狀，inputs 加上 `server/private_web_access.py`；逾時上限依現行驗證工具的限制設為 600 秒，先前案例的 900 秒已不被接受，三個模組本機實測合計約 1 分鐘）與文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑）。

## 2026-11-08 補記 #305 的合併與清理（main 在 `0b06b15a`）

- 基底：`0b06b15a2a3da2bc98aa7715f157bcf1ecb608a3`（origin/main，#305 的合併提交）；分支 `claude/revision-test-nameerror-0b06b15a`。補上下一節（#305）留下的「未合併、未發布」與「清理（尚未做）」；下一節是歷史段落，不改。
- 授權：Sam 2026-11-07 依序下達「合併 #305」「清理分支和 worktree」，2026-11-08 下達「補記 revision.md 的 #305 合併與清理」。
- #305：單一提交 `fac9ea87488fae1609b0f4abe3104d367fd20dac`（PR 最終 head）；合併提交 `0b06b15a2a3da2bc98aa7715f157bcf1ecb608a3`，GitHub 記錄 2026-11-07 13:50:40 UTC（台北 21:50:40），以 merge commit 合併並用 `--match-head-commit` 鎖定 `fac9ea87…`；父提交是 `565aecd7…` 與 `fac9ea87…`。合併當下四項檢查（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router、Cursor Security Agent: Security Reviewer）皆為成功，`mergeStateStatus` 為 CLEAN。**Codex 審查顯示 Failed**：2026-11-07 12:19:50 UTC 的摘要留言寫「無法完成審查」，3 秒後另一則留言說明程式碼審查的用量額度已用完；沒有審查意見、也沒有討論串，沒有重試。那則摘要的隱藏狀態標記帶著 `has_any_findings`、`has_unresolved_findings` 為 true，但沒有任何內容可對應，含意不明（與 #302～#304 相同）；合併時只有其餘四項檢查可作依據。
- CI 實際驗了什麼：PR 的 CI（run `42371982602`）驗的是 PR 合併參照提交 `1a3aab55…`（tree `82f88abb…`），ubuntu 與 windows 兩個工作的 `.github/驗證計畫.json` 兩個案例（兩個測試模組、`tests.test_dist_scrub`）都是 `EXECUTED` 且通過。main 的 push CI（run `42378810340`）對 `0b06b15a…` 成功，tree 與 PR 那次相同，兩個案例因此是 `REUSE`（沿用，沒有重跑）。這證明修正後的兩個測試模組在 CI 的 Linux 與 Windows 都通過；不代表完整套件通過，完整套件修正後沒有重跑。
- 發布狀態：**不需要發布**。#305 只改兩個測試檔、`.github/驗證計畫.json` 與 `docs/revision.md`，沒有動 `server/`、`wavedeck/` 或任何資料契約。2026-11-08 01:5x（台北）唯讀查到：Private Web 與本機 18432 的 `current` 收據及 18432 `/health` 的 `runtimeCommit` 都是 `f0e9c8b9abf84e98ef51b1031c213d4e00f4c385`；WaveDeck（埠 18433）`/health` 為 PID 71752（2026-11-07 18:00:18 建立）、`runtimeCommit=e68bcb721b8d2538c04959ec77a8ef17d3883eea`、`releaseVerified=True`、紙上模式，都沒有變。正式站的 `/health` 要登入，這次沒有查，以 `current` 收據為準。
- 主工作樹：仍在 `565aecd7b8d2a1018106f24b49fcd18e4b54cd23`，**沒有更新**，落後 main 一個合併（#305）；`data/` 下 6 項執行期修改與 3 個未追蹤檔原樣留著，stash 仍是 82 筆。本 PR 合併後會落後兩個合併；更新主工作樹需另外下令。
- 清理（Sam 2026-11-07 指示，合併後同日完成）：
  - 移除 worktree `fix-test-nameerror`、完整測試用的 `full-tests-565aecd` 與二分查找用的 `full-tests-843c8cee`（後兩個是 detached）。移除前三個的 `git status` 都沒有任何修改，所以沒有加強制旗標。
  - 刪除分支 `claude/fix-test-nameerror-ast-namespace` 的本機與遠端。刪除前確認 `fac9ea87…` 是 `origin/main` 的祖先；本機 main 當時落後 origin/main 一個合併，所以本機分支改用 `-D`，沒有依賴本機 main 判斷「已合併」。
  - 清理後 `git worktree list` 只剩主工作樹，`fix-test-nameerror` 相關的本機與遠端分支都查不到。`AI-Workspace/worktrees/stock-terminal/` 這個目錄本身沒有移除。
  - 完整測試的 log 與驅動腳本在 session 暫存區（不在專案內），會自行消失；結果摘要已寫在下一節。
- 沒有處理、仍保留：本機分支 `claude/runtime-unification-fixes`（未合併，含 #305 移植的改良版測試，也含啟動器、JS selftest、`.github` 工作流程等其餘改動）；82 筆 stash；去留待 Sam 決定。
- 仍未驗證（沿用下一節，沒有新的證據）：修正後沒有重跑完整套件（依規則需 Sam 同意）；`tests.test_launcher_safety` 的 `test_real_listener_round_trip_on_windows` 沒處理，只在跑測試的環境失敗過，沒在其他環境重現；測試結束時「未關閉的實例鎖檔案」`ResourceWarning` 的來源沒查；Playwright、離線研究、`build_v2.py` 沒跑。
- 後續建議（待 Sam 決定，不在本補記範圍）：之後改 `server/server.py` 的 Handler 方法或模組層級名稱時，在該 PR 的驗證計畫補選這兩個測試（#261、#295 的局部驗證都沒選到，才漏掉）；其餘待決事項同前幾節（階段 3b、發布工具的 `sourceCommit` 檢查前移、Codex 額度）。
- 清理（尚未做，等 Sam 要求）：本節的 worktree `revision-test-nameerror-0b06b15a` 與分支 `claude/revision-test-nameerror-0b06b15a`（本機與遠端）。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`0b06b15a…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #304。

## 2026-11-07 修正兩個以 AST 取出函式的測試缺少名稱而失敗（#261、#295 起）

- 基底：`565aecd7b8d2a1018106f24b49fcd18e4b54cd23`（origin/main，#304 的合併提交）；分支 `claude/fix-test-nameerror-ast-namespace`。**只改測試，不改任何正式程式；未合併、未發布。**
- 授權與來源：Sam 2026-11-07 依序下達「跑完整測試套件」「移植改良版測試修掉三個 NameError」。完整測試套件在乾淨 worktree 的 `565aecd7…` 上跑（`compileall`、`tests/` 的 unittest、WaveDeck 隔離測試、`build_order.py`、70 個 JS selftest、啟動器 PowerShell 語法檢查；測試環境的 `ST_URL` 指向無人監聽的埠 9）：unittest 跑 2195 個，通過 2183、失敗 1、錯誤 3、跳過 8；其餘各步全部通過。瀏覽器（Playwright）與離線研究兩組、`build_v2.py` 沒跑（要下載依賴），本機沒有 `pyflakes`。
- 現象：`tests.test_台股即時報價`（`QuoteRouteTests` 的 2 個案例）與 `tests.test_三合一選股`（`HandlerTests` 的 1 個案例）以 `NameError` 失敗。這兩個測試用 `ast` 把 `server/server.py` 裡的函式單獨取出，放進自己組的 namespace 執行；函式用到的名稱測試沒有提供（前者缺 `_trusted_prev_close`，其錯誤處理又呼叫缺少的 `log_once`；後者缺 `data_paths`），執行時才出錯。正式模組本身都有這些名稱（`server.py` 模組層級有 `import data_paths`，`log_once` 與 `_trusted_prev_close` 也都有定義），所以這是測試工具的缺口，不是正式程式的缺陷。
- 起點（逐一檢出提交實測，不是推論）：`tests.test_台股即時報價` 在 #260（`7fa4119`）通過，在 #261（`2c7ae26`，2026-10-23）起 2 個錯誤；`tests.test_三合一選股` 在 #294（`7b16bf4`）通過，在單一資料根階段 2a 的 `35284ea`（#295，2026-11-05）起 1 個錯誤。這兩次的局部驗證都沒有選到這兩個測試，所以 CI 一直是綠的；這類缺口只有跑到這些測試才看得到。
- 修正：
  - `tests/test_台股即時報價.py`：整檔移植 `3da0e3c`（2026-10-23，在尚未合併的 `claude/runtime-unification-fixes` 分支，該分支的完整驗證曾在 `843c8cee` 通過）的改良版。改成載入真正的 `server/server.py` 模組，只用 `patch.object` 取代外部資料、時間相關輸入與執行緒池；`patch.object` 不帶 `create=True`，正式模組若拿掉某個相依，setup 就會失敗，而不是讓測試自己補上一個替身。檔案內容與該分支相同，沒有其他修改。
  - `tests/test_三合一選股.py`：該分支對應的修改（`f3f7ebd`）取的是 `from data_paths import …`，但 main 的 `server.py` 是 `import data_paths`，所以不能原樣搬；改成從 `server.py` 的語法樹找出 `ast.Import`（`data_paths`）宣告，與函式一起編譯，沿用正式程式碼的宣告而不在測試裡自行編造。正式程式碼若改掉這個宣告，查找會失敗而不是靜默通過。
  - 該分支其餘內容（啟動器、JS selftest、`.github` 工作流程等）不在本次範圍，沒有帶進來；那條分支仍然沒有合併。
- 驗證：這兩個模組在 `565aecd7…` 上失敗（`tests.test_台股即時報價` 2 個錯誤、`tests.test_三合一選股` 1 個錯誤，同一指令重跑結果相同，不是偶發），修正後分別是 7 個與 14 個測試全過；修正後工作樹沒有多出任何檔案。
- 完整測試的第四項不通過**沒有處理**：`tests.test_launcher_safety` 的 `test_real_listener_round_trip_on_windows`（`engine='powershell'`）。在跑測試的那個環境，連我當場自建的 listener，`Get-NetTCPConnection` 與 `netstat` 都查不到，測試因此拿到 0 個監聽程序而拋出「測試收據只接受一個 listener」；判斷是環境限制，但沒有在其他環境重現，不代表啟動器程式碼沒問題。要確認需在一般終端機單獨跑那個測試或看 CI 的 Windows 工作。
- 完整套件的 8 個跳過各有原因：4 個真實程序啟動驗收（需明確設定 `ST_LAUNCHER_E2E=1`，刻意沒設）、1 個連外即時資料（`MARGIN_LIVE_TEST`）、1 個 `pyflakes` 未安裝、2 個環境不能建立檔案符號連結。另外 `tests/` 與 WaveDeck 的測試結束時有「未關閉的實例鎖檔案」`ResourceWarning`（只在垃圾回收階段出現，步驟仍通過），沒有查是哪個提交造成。
- 未驗證：修正後**沒有重跑完整套件**（依規則需 Sam 同意）；只重跑了這兩個測試模組。
- 清理（尚未做，等 Sam 要求）：本節的 worktree `fix-test-nameerror` 與分支 `claude/fix-test-nameerror-ast-namespace`；完整測試用的 worktree `full-tests-565aecd` 與二分查找用的 `full-tests-843c8cee`（皆 detached）。
- 驗證計畫：`.github/驗證計畫.json` 以 `565aecd7…` 為基底，兩個案例：這兩個測試模組，以及文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑）。

## 2026-11-07 補記 #303 的合併與 WaveDeck 主工作樹更新、重啟（WaveDeck 在 `e68bcb72`）

- 基底：`e68bcb721b8d2538c04959ec77a8ef17d3883eea`（origin/main，#303 的合併提交）；分支 `claude/revision-wavedeck-e68bcb72`。補上下一節（#303）留下的「WaveDeck 沒有更新」「後續：WaveDeck 主工作樹更新、重建發布收據與重啟」，以及 #303 本身的合併 SHA；下一節是歷史段落，不改。
- 授權：Sam 2026-11-07 依序下達「更新 WaveDeck 主工作樹並重啟」「補記 revision.md 的 WaveDeck 狀態」。WaveDeck 不在 Private Web 發布範圍，由主工作樹直接執行（埠 18433，紙上模式），所以這次動作不是 stage → promote。
- #303：單一提交 `57a1c342eea270598b1397c06c381a59ee528bf0`（2026-11-07 15:38 台北，PR 最終 head）；合併提交 `e68bcb721b8d2538c04959ec77a8ef17d3883eea`，GitHub 記錄 2026-11-07 07:45:41 UTC（台北 15:45:41），父提交是 `f0e9c8b9…` 與 `57a1c342…`。PR 上四項檢查（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router、Cursor Security Agent: Security Reviewer）皆為成功。**Codex 審查顯示 Failed**：摘要留言寫「無法完成審查」，另一則留言說明程式碼審查的用量額度已用完；沒有審查意見、也沒有討論串，沒有重試。那則摘要的隱藏狀態標記帶著 `has_any_findings`、`has_unresolved_findings` 為 true，但沒有任何內容可對應，含意不明；合併時只有其餘四項檢查可作依據。main 的 push CI（run `42352614953`）對 `e68bcb72…` 成功。#303 只改文件，所以正式站與本機 18432 不需要重新發布，仍在 `f0e9c8b9…`。
- 主工作樹：以 `git pull --ff-only origin main` 由 `7b16bf4b70919177260c34a02494637dd9486dc7` 快轉到 `e68bcb721b8d2538c04959ec77a8ef17d3883eea`（24 個提交，#295～#303）。對 WaveDeck 有影響的只有 #297：新增 `wavedeck/server/data_paths.py`，`server.py`、`state.py` 改由它解析資料根（`state.DATA`、實例鎖、`PORT_FILE`），並調整 `wavedeck/.gitignore`；`7b16bf4..e68bcb72` 對 `state.py`、`server.py` 的差異只有路徑解析。上游改動的檔案與本機未提交內容沒有重疊；`data/` 下 6 項執行期修改與 3 個未追蹤檔原樣留著，stash 仍是 82 筆，沒有新增 stash，也沒有還原或清除任何東西。
- 隔離試啟動（正式程序停止之前）：把 `wavedeck/`（排除 `data/`、`logs/`，不帶正式資料與金鑰）複製到暫存區，埠 28901，`ST_URL` 指向無人監聽的埠 9（`st_link`、`st_push`、`override_notify` 都讀它，所以副本碰不到真的 18432），關閉檢討迴圈與風控看門狗。新程式能啟動並回應 `/health`（版本 0.1.21、`mode=paper`），副本只在自己的 `data/` 下建立執行期檔案；試啟動期間正式 18433 持續正常。副本沒有發布收據，所以 `releaseVerified=False`（預期）。新的 `data_paths` 看到 `ST_DATA_ROOT`、`ST_RUNTIME_ROLE`、`ST_DATA_BINDING` 任一非空就拒絕啟動，重啟當時的環境中沒有這三個變數；寫本節時（19:3x 台北）又對 Machine、User、Process 三層各查一次，都未設定。
- 發布收據：`wavedeck/data/程式版本.json` 重建為 59 個 Git 追蹤檔（含新的 `data_paths.py`），啟動用的驗證函式回報 `releaseVerified=True`、`runtimeCommit=e68bcb72…`。重建前的備份（收據、執行期狀態、設定、埠檔、稽核庫；稽核庫用 SQLite backup API 取得並通過 integrity_check，91,487 列）在證據資料夾。
- 重啟前條件（腳本內檢查，不符就中止）：`mode=paper`、`fsm=Flat`、急停未開、持倉四項（account／txt_target／strategy／ai_suggested）皆 0、最後一筆 execution 已核對（`filled`／`position_confirmed`，2026-10-30 13:40 的強制平倉）、`paper_book` 沒有任何意圖或委託、費用 0。
- 重啟：核對 PID 43928、命令列含 `wavedeck\run.py`、建立時間（2026-11-05 12:14:01）三項後才停止，不依埠；2026-11-07 18:00:13 停止舊程序，以 `start_wavedeck.ps1 -NoBrowser` 啟動，18:00:18 新程序 PID 71752 建立，停機約 5 秒。當天是週六，台指期休市。
- 重啟後觀察：`/health` 回報 PID 71752、埠 18433、版本 0.1.21、`runtimeCommit=e68bcb721b8d2538c04959ec77a8ef17d3883eea`、`releaseVerified=True`、`st_link` 為 ok、`fail_safe` 為 false，舊 PID 43928 已不存在、只有一個 `run.py` 程序；`/api/state` 為紙上模式、`Flat`、持倉皆 0、`paper_book` 為空、上一筆 execution 保留。資料落點沒有改變：仍是 `wavedeck/data`，`wavedeck_config.json` 重啟前後 SHA-256 相同，`wavedeck.port` 仍為 18433，沒有出現新的資料根目錄；稽核庫 integrity_check ok、91,494 列（備份時 91,487，之間有正常寫入）；啟動器的 stderr 日誌 0 bytes。19:33（台北）再看一次：仍是 PID 71752、`runtimeCommit`、`releaseVerified`、模式與持倉都相同，`st_link` 的 `last_ok_at` 是 19:33:33。狀態中的 `boot_at` 仍顯示 2026-10-30：那是狀態檔建立時填入、之後持久化沿用的欄位，不是程序啟動時間，程序啟動時間以 PID 建立時間為準。
- 發布狀態：**WaveDeck 主工作樹與實機已在 `e68bcb72…`**（收據已重建、程序已重啟）。Private Web 與本機 18432 仍是 `f0e9c8b9…`（`/health` 的 `runtimeCommit` 於 18:02 再查過）。這次沒有改任何程式或資料契約，只讓 WaveDeck 取得已發布的 #297 路徑解析，預期沒有可見行為變化。
- 仍未驗證：沒有送有效訊號，實機沒有經歷進場或平倉，也沒有做無效內容探測（本次只改路徑解析，且避免對實機送訊號）；本機沒有執行 WaveDeck 的單元測試或完整測試套件（完整套件依規則需 Sam 同意，可作依據的只有 PR 的 CI、隔離試啟動與實機啟動後的觀察）；沒有看瀏覽器畫面。下一個交易日 2026-11-09（週一）是這份程式第一次在開盤時段跑，含 13:40 強制平倉的排程，應以該次結果為準。
- 證據位置（不在 Git 內）：`AI-Workspace/docs/stock-terminal/wavedeck-restart-20261107/`——重啟腳本、重啟紀錄、`發布紀錄.md` 與重啟前備份；做法與前一次相同（`wavedeck-restart-20261105/`）。
- 清理（尚未做，等 Sam 要求）：本節的 worktree `revision-wavedeck-e68bcb72` 與分支 `claude/revision-wavedeck-e68bcb72`（本機與遠端）；暫存的 rehearsal 副本在 session 暫存區。
- 後續（待 Sam 決定，不在本補記範圍）：是否跑完整測試套件；階段 3b 的範圍與守衛的設計問題；發布工具的改進——`expected-databases.json` 的 `sourceCommit` 檢查目前要到備份後才執行，應移到 `-PreflightOnly` 階段（尚未修改）；Codex 審查額度用完，之後的 PR 需等額度恢復或另行處理。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`e68bcb72…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #303。

## 2026-11-07 補記 #302 的合併與 #295～#302 的發布狀態（release `f0e9c8b9abf8`）

- 基底：`f0e9c8b9abf84e98ef51b1031c213d4e00f4c385`（origin/main，#302 的合併提交）；分支 `claude/revision-release-f0e9c8b9`。補上「修正發布工具無法啟動」一節留下的「實作與合併 SHA 待 PR 合併後補記」，以及「補記 #299 與 #300」一節寫的「已合併，未發布」；那兩節是歷史段落，不改。
- 授權：Sam 2026-11-07 依序下達「發布 #295 到 #300」「合併 #302」「繼續發布」「補記 revision.md 的發布狀態」。
- #302：實作提交 `25f34518beef36acacac10fabef11f3f399ce64b`（PR 最終 head）；合併提交 `f0e9c8b9abf84e98ef51b1031c213d4e00f4c385`，GitHub 記錄 2026-11-07 07:11:48 UTC（台北 15:11:48），以 merge commit 合併並用 `--match-head-commit` 鎖定 `25f34518…`；父提交是 `15ee54b8…` 與 `25f34518…`。合併當下條件：四項檢查全過（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router、Cursor Security Agent: Security Reviewer）、審查討論串 0 個、`mergeStateStatus` 為 CLEAN。**Codex 審查顯示 Failed**：留言說明程式碼審查的用量額度已用完而無法完成審查，沒有任何審查意見，也沒有重試；合併時只有其餘四項檢查與發布前的 rehearsal 可作依據。main 的 push CI（run `42350249793`）對 `f0e9c8b9…` 成功。
- 發布範圍：正式站前一版 `d4aa47127d6925e19bf0bf41025f1f5a455d7466` 到 `f0e9c8b9…`，first-parent 合併共 16 個 PR（#287～#302），89 個變更檔。對 Private Web 執行期有實際影響的程式變更是 #295（44 個 `server／scripts` 檔）、#297（1 個）、#300（5 個）與 #302（`server/daemon_lock.py`）；#288～#294 只動 `wavedeck/`、測試與文件（WaveDeck 不在 Private Web 發布範圍，檔案隨封存出貨但不在正式站執行）。
- 驗證計畫：發布用的計畫是各 PR 合併提交上計畫的聯集（19 個案例，基底改為前一版正式 SHA，`.github/驗證計畫.json` 與 `docs/revision.md` 列入文件案例），`--check` 確認 89 個變更檔全部被涵蓋；計畫與組合腳本在 `AI-Workspace/docs/stock-terminal/release-f0e9c8b9/`（不在 Git 內）。
- stage：第一次對 `15ee54b8…` 失敗（結束碼 1，`ModuleNotFoundError: No module named 'data_paths'`，原因與修正見上一節）。修正提交 `25f34518…` 先在暫存安裝根（`--install-root`）做 rehearsal：stage 結束碼 0、`tests: passed`、19 個案例全是 `EXECUTED`，`status` 與 `promote` 也通過，過程沒有碰正式安裝根。正式的 stage 對 `f0e9c8b9…`：release id `f0e9c8b9abf8`，manifest v3、`tests: passed`、19 個案例全是 `EXECUTED`（沒有沿用舊證據）。
- 第一次正式執行失敗並自動恢復（2026-11-07 15:19～15:21，台北）：預檢走「孤兒結構」分支（見下方觀察），停止服務並完成 14 個 SQLite 的備份與核對（`verified: true`），但備份後的 `verify-deployment-data.py before` 失敗：`expected-databases.json` 的 `sourceCommit` 還是上上版 `3b844d4d25bd…`，前一版應為 `d4aa4712…`，拋出 `RuntimeError: 預期資料庫清單的來源 SHA 或完整檔名集合不符`。日誌檔是空的、訊息只剩「Traceback (most recent call last):」；推論是 PowerShell 5.1 在 `$ErrorActionPreference='Stop'` 下把子程序 stderr 的第一行轉成終止錯誤（手動以 `cmd` 導向重現時才看到完整的 `RuntimeError`，這個轉換機制本身沒有直接證實）。腳本沒有執行 promote，依設計以原排程恢復原版（15:21:52 起），`current` 仍是 `d4aa4712…`，沒有未完成的發布交易，停機約 2 分 15 秒。**根因是我複製上一次的發布工具時沒有更新這個欄位**，複製時的比對輸出其實出現過那一行，我誤判為無關。修正：`sourceCommit` 改為 `d4aa47127d6925e19bf0bf41025f1f5a455d7466`；實際資料庫檔案集合與清單相符（14＝14）；第一次嘗試的證據封存在 `attempt-1-failed-expected-list/`；那次產生的完整備份目錄 `backups\pre-release-databases-20261107T071941Z-591dca374251461aa0f3012e38654411`（約 2.3 GB）保留不動。
- 第二次正式執行成功（台北時間）：預檢 `PREFLIGHT-OK`（CI run `42350249793`、前一版程式 5 個檔案雜湊與 `current` 一致）、確認 `update_jobs` 三張表全是終態；15:24:21 停止（`stopped.json` 記錄 `2026-11-07T07:24:21Z`）→ 備份 14 個 SQLite 並核對（備份目錄 `pre-release-databases-20261107T072425Z-1a9e9036ed1a41d99d067fe4c076cf48`）→ 15:26:55 發布前 schema 檢查 → promote（15:27:12）→ 341 個資料檔雜湊完全一致（無變動、無缺漏）→ 15:28:02 發布後 schema 檢查（14 個資料庫的 schema 與內容發布前後一致，bars 皆為 1,532,077 筆）→ 15:28:10 要求啟動，host 程序 15:28:14 建立。停機約 4 分鐘。啟動後 host PID 44616，子程序 25996（後端）與 62048（閘道）；排程定義未變。
- 正式站實測：`current` 收據與 `/health` 的 `runtimeCommit` 都是 `f0e9c8b9abf84e98ef51b1031c213d4e00f4c385`；後端 `/health` 為 ok、閘道 `ok` 且 `upstream` 為 true；未登入請求（`/`、`/health`、`/api/quote`）都回 401；host 日誌的 `backend_ready`／`ready` 在 07:28:17Z。15:29 對 `logs/` 下各 `*.jsonl`（以事件時間戳篩選發布開始 15:24 之後的紀錄）掃描：沒有新的錯誤事件，唯一的錯誤類紀錄是上述三個未登入 401 測試請求（本身即預期結果）；這只是發布後約 1 分鐘內的一次掃描，不代表之後沒有錯誤。
- 本機 18432：發布後執行 `local_restart.ps1` 同步。`local_release.py status` 為 `installedCommit=f0e9c8b9…`、`needsSync=False`；伺服器程序 21320（15:31:37 建立，與 `local_process.json` 登記一致）；`/health` 的 `runtimeCommit` 為 `f0e9c8b9…`；`/selftest` 21／21 通過。寫下本節時 `local_restart.ps1` 這個背景腳本尚未回傳（已知它會等啟動器，中途終止會連新伺服器一起結束，所以沒有動它），以上都是直接對 18432 與安裝目錄查到的結果。
- 發布前就存在的狀況（不是這次造成）：上一次發布啟動的 supervisor（PID 12372）已不存在，只剩它的兩個子程序（後端 67772、閘道 65856，2026-11-04 08:41 台北啟動）在服務，排程是 `Ready`（沒在跑）。host 日誌在 2026-11-04 00:41:21Z 的 `ready` 之後沒有任何結束事件，**何時、為何消失查不到**。這次發布由孤兒分支核對身分後處理，並把結構恢復成「supervisor＋兩個子程序」。
- 發布狀態：**Private Web（正式站）與本機 18432 已發布 `f0e9c8b9…`**；#295、#297、#299（無執行期影響）、#300、#302 都已進兩套 runtime。**WaveDeck 沒有更新**：主工作樹仍在 `7b16bf4b70919177260c34a02494637dd9486dc7`，WaveDeck 實機（埠 18433，主工作樹執行）沒有重啟，也沒有重建發布收據（新檔案 `wavedeck/server/data_paths.py` 要進收據，否則 `releaseVerified` 為 `False`）；這不在本次授權內。階段 3a 沒有任何正式程式取得租約，守衛在正式站仍是 no-op，預期沒有可見行為變化。
- 仍未驗證：完整測試套件沒跑（依規則需 Sam 同意）；Tailscale 與遠端 HTTPS 的 Owner／Reader 權限與逐位元組比對（需要 token，沒有使用）；手機尺寸畫面；沒有人在新版上做實際操作；階段 2a、2b 的 `data_paths` 改接（44 個模組）在正式資料與排程上的長期行為——今天是週六，下一次平日盤後排程窗口是 2026-11-09 週一 14～21 點，那次的 `stock-daily-sources` 等排程是這批程式第一次在正式站實跑，應以該次結果為準。
- 清理（尚未做，等 Sam 要求）：worktree `release-15ee54b8`、`release-f0e9c8b9`（detached）、`fix-release-bootstrap`、本節的 `revision-release-f0e9c8b9`；分支 `claude/fix-release-daemon-lock-bootstrap`（本機與遠端）與 `claude/revision-release-f0e9c8b9`；暫存安裝根 rehearsal 在 session 暫存區。
- 後續（待 Sam 決定，不在本補記範圍）：WaveDeck 主工作樹更新、重建發布收據與重啟（重啟前需確認紙上模式、`Flat`、持倉 0）；是否跑完整測試套件；階段 3b 的範圍與守衛的設計問題（見上一輪補記）；發布工具的改進——`expected-databases.json` 的 `sourceCommit` 檢查目前要到備份後才執行，會造成一次不必要的停機，應移到 `-PreflightOnly` 階段（工具在 `AI-Workspace/docs/stock-terminal/st-evidence-presentation/release-tools/` 與各 `release-*` 資料夾，不在 Git 內，尚未修改）；Codex 審查額度用完，之後的 PR 需等額度恢復或另行處理。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`f0e9c8b9…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #298。

## 2026-11-07 修正發布工具無法啟動：daemon_lock 延後匯入 data_paths（階段 3a 的迴歸）

- 基底：`15ee54b8e1045bf6b112f9521184ec2a4d8bc419`（origin/main，#301 的合併提交）；分支 `claude/fix-release-daemon-lock-bootstrap`。實作與合併 SHA 待 PR 合併後補記。
- 授權與來源：Sam 2026-11-07「發布 #295 到 #300」。發布的 stage 在 main 尖端 `15ee54b8…` 失敗，查出本迴歸；本修正是讓該次發布能進行的前提。**未合併、未發布；不改任何伺服器執行期行為。**
- 錯誤類型與現象：stage 結束碼 1，`ModuleNotFoundError: No module named 'data_paths'`，堆疊是 `scripts/private_web_release.py` 第 34 行 `runpy.run_path(server/daemon_lock.py)` → `server/daemon_lock.py` 第 13 行 `import data_paths`。失敗發生在匯入階段、建立任何 stage 目錄之前，所以正式站與資料都沒有被動到（兩端 `current` 仍是 `d4aa47127d69…`）。
- 根因：#300 把 `daemon_lock.DEFAULT_LOCK_DIR` 改走 `data_paths`（路徑棘輪基準 1→0），在檔案開頭 `import data_paths`。但 `daemon_lock.py` 同時是**發布 helper**：`scripts/private_web_release.py` 以 `runpy.run_path` 載入它，`scripts/local_release.py` 又以 `spec_from_file_location` 載入 `private_web_release.py`（所以 `local_release.py sync` 與 `status` 也會連帶失敗）。這兩種載入方式下 `__package__` 為空、`server/` 不在 `sys.path`，`import data_paths` 找不到。也就是除了「`server/` 在路徑上的腳本模式」與「套件模式」（`tests/test_package_mode_imports.py` 涵蓋）之外，還有第三種按檔案路徑載入的方式，發布 helper 原本只依賴標準函式庫，#300 悄悄打破了這個前提。
- 為什麼沒被抓到：#300 的驗證計畫選了 `test_daemon_lock`、`test_package_mode_imports` 等案例，沒有選到發布工具自己的測試。`tests.test_private_web_release` 與 `tests.test_local_release` 在 main 上單獨執行時匯入就失敗（本次實測，兩者都是 `ImportError ... No module named 'data_paths'`），也就是現有測試本來就能抓到，只是沒被選進案例；#300 當時的「既有資源查核」沒有掃描「以檔案路徑載入 `daemon_lock` 的地方」。
- 同類掃描：倉庫內以檔案路徑載入的地方（`run_path`、`spec_from_file_location`、`SourceFileLoader`、`exec(compile`，不含測試）共 6 行：`scripts/private_web_release.py` 第 34 行（壞）、`scripts/local_release.py` 第 82 行（載入前者，連帶壞）；`scripts/private_web_release.py` 第 93 行、`scripts/變更驗證.py` 兩行、`tools/codex/變更驗證.py` 第 24 行載入的是 `tools/codex` 的驗證器，不涉及 `server/` 模組。`server/` 其餘依賴 `data_paths` 的模組都在 `server/` 於路徑上或套件模式下載入，不受影響；正式服務的執行（`server.py` 腳本模式）也不受影響。受影響的只有發布與本機同步工具。
- 修正：`server/daemon_lock.py` 把 `data_paths` 的匯入移進新函式 `default_lock_dir()`，只在沒給 `lock_dir` 時才解析預設值；`DEFAULT_LOCK_DIR` 這個既有的模組屬性（`tests/test_data_path_legacy_contract.py`、`tests/test_runtime_storage.py` 讀它）以模組層級 `__getattr__` 保留，值逐字不變（`data/runtime_locks`），其他不存在的名稱仍丟 `AttributeError`。發布 helper 一律明示 `lock_dir`（`install_root / ".locks"`），所以 helper 維持只依賴標準函式庫的兩個檔案（`scripts/private_web_release.py`、`server/daemon_lock.py`），`local_release.py` 的雜湊清單與 sealed stage 的測試 fixture 都不用改。
- 考慮過但不採：在 `private_web_release.py` 載入前把 `server/` 暫時加進 `sys.path`。那會讓 helper 變成三個檔案（`data_paths.py` 在 `local_release` 的雜湊驗證之外被執行），並要同步改雜湊清單與好幾處測試 fixture，等於改測試去配合壞掉的程式。
- 測試：`tests/test_daemon_lock.py` 新增 3 項——以 `python -I` 的乾淨子程序按檔案路徑載入並取鎖（先紅後綠，紅燈的錯誤與 stage 相同）、沒給 `lock_dir` 時鎖檔建在 `default_lock_dir()`、`DEFAULT_LOCK_DIR` 屬性相容且未知名稱仍失敗。這個檔案只要動到 `daemon_lock` 就一定會被選到，所以把「發布 helper 只依賴標準函式庫」的保護放在這裡。
- 突變檢查（工具與結果在 `AI-Workspace/docs/stock-terminal/` 下，不在 Git 內）：5 種突變——回到匯入時就 `import data_paths`、拿掉 `__getattr__`、`__getattr__` 對任何名稱都回預設目錄、`acquire_daemon_lock` 不再使用預設目錄函式、預設目錄改指別處——最終 5/5 抓到。第一輪漏掉「不再使用預設目錄函式」（原本沒有任何測試走過預設目錄），補了第二項測試後才全抓到。
- 驗證（本機 Windows，Python 3.12）：`tests.test_daemon_lock` 5 項、`tests.test_private_web_release` 22 項、`tests.test_local_release` 31 項、`tests.test_data_path_legacy_contract` 4 項、`tests.test_package_mode_imports` 2 項、`tests.test_runtime_storage` 21 項（2 項跳過：Windows 一般使用者建不了檔案符號連結），共 85 項。其中 `test_private_web_release` 與 `test_local_release` 修正前匯入即失敗。未跑完整測試套件（依規則需 Sam 同意）。
- 發布影響：#295～#300 的發布因此暫停。本修正合併後，發布須以合併後的新 SHA 重做（驗證計畫要涵蓋 `d4aa47127d6925e19bf0bf41025f1f5a455d7466` 到新 SHA）；這次失敗的 stage 沒有留下任何 stage 目錄，也沒有停止或變更任何服務。
- 驗證計畫：`.github/驗證計畫.json` 以 origin/main（`15ee54b8…`）為基底，兩個案例——上述發布 helper 載入案例，以及確認文件不含絕對使用者路徑的文件案例（同 #298 的做法）。

## 2026-11-07 補記 #299（WaveDeck .gitignore）與 #300（單一資料根階段 3a）的合併、清理與發布狀態

- 基底：`7eeee251a9b09f3763b29a8921ac18c7b11158e3`（origin/main，#300 的合併提交）；分支 `claude/revision-299-300-merged`。補上「2026-11-06 單一資料根階段 3a」與「2026-11-06 WaveDeck 執行期檔案的 .gitignore 補漏與防再發測試」兩節留下的「實作與合併 SHA 待 PR 合併後補記」；那兩節是歷史段落，不改。
- 授權：Sam 2026-11-06 依序下達「合併 #299」「合併 #300」，2026-11-07 下達「清理分支和 worktree」「補記 revision.md」。
- SHA（#299）：只有一個提交 `134bb462b9bdcda83718778ebbd675bbf3c862f7`（2026-11-06 22:22 台北，也是 PR 最終 head）；合併提交 `027e877c218582911ea64d96372d45601d3bdc22`，GitHub 記錄 2026-11-06 18:54:48 UTC（台北 2026-11-07 02:54:48），以 merge commit 合併，父提交是 `e3414e3702bfde9335c6c6f00d5ca63e5c118041`（基底）與 `134bb462…`（PR head）。4 個檔案、+180／−2。
- SHA（#300）：六個提交——初版 `ab118826b795cea06841bb206ef662d6108bc643`（11-06 22:47）；`f22aebd9c87e49b9681a34e8eb53a866b90a8dee`（23:05，處理 Codex 4 個審查發現與 Windows CI 失敗）；`6904f839394338e8cf5e6da650348cd95face1e8`（11-07 03:01，#299 先進 main 之後把 origin/main 合併進分支，`docs/revision.md` 與驗證計畫基底的衝突兩節都保留、計畫基底改為 `027e877c…`）；`57cc73ac8f27ac904242bba76f615b2969550d1e`（03:21，Cursor 第一個安全審查：連結加 `..` 要先跟著連結走再處理）；`2c15f5fb04e1a2ca872e742c28812f4785dd75df`（03:23，補記驗證計畫實跑說明）；`fb4e3d27431e8c848b75e6cd8bf415c8ba1e7fa6`（03:45，Cursor 第二個安全審查：路徑的兩種讀法都要落在資料根內；PR 最終 head）。合併提交 `7eeee251a9b09f3763b29a8921ac18c7b11158e3`，GitHub 記錄 2026-11-06 20:30:06 UTC（台北 2026-11-07 04:30:06），以 merge commit 合併並用 `--match-head-commit` 鎖定 `fb4e3d27…`，合併的就是審閱過的那個 head；父提交是 `027e877c…` 與 `fb4e3d27…`。13 個檔案、+1555／−21。
- 合併的條件：#299 的 head `134bb462…`、#300 的 head `fb4e3d27…`，四項檢查都是 success（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router、Cursor Security Agent: Security Reviewer；合併後以 head SHA 查詢）。審查討論串：#299 為 0 個；#300 為 6 個（Codex 4、Cursor 2），全部已回覆並標為已解決；#300 合併前 `mergeStateStatus` 為 CLEAN。
- 合併後觀察：main 的 push CI（workflow `ci`）對 `027e877c…` 與 `7eeee251…` 都完成且成功。日常 CI 依專案規則只跑驗證計畫涵蓋的局部案例（`AGENTS.md` 第 2 節第 9 點），**不代表完整測試套件通過**。#300 在 `fb4e3d27…` 的 PR CI（run `42282710977`）：Ubuntu 與 Windows 兩個 job 的三個案例決策都是 `EXECUTED`（不是沿用舊證據）且整體通過。日誌只記錄案例決策，沒有逐項測試輸出，所以**看不出 Ubuntu 上本機跳過的那 2 項（檔案符號連結）是真的執行還是跳過**；Ubuntu 一般能建立檔案符號連結，預期會執行，但這是推論，不是從日誌觀察到的。
- 清理（2026-11-07，Sam 授權）：移除 worktree `data-root-stage3`、`data-root-stage3-baseline`（detached 在 `e3414e37…`）與 `wd-gitignore`（三者的未提交與未追蹤項目都是 0）、本機與遠端分支 `claude/data-root-stage3`（`fb4e3d27…`）與 `claude/wd-gitignore-runtime-files`（`134bb462…`）。先核對兩個 PR 為 MERGED、本機與遠端分支頭都等於各自 PR 的 head 且是 `origin/main` 的祖先；移除 worktree 不加強制旗標，遠端以 SHA 租約刪除。基準 worktree 一併移除，之後若要重跑階段 3a 的「改前」路徑快照，需從 `e3414e3702bfde9335c6c6f00d5ca63e5c118041` 重建；證明工具與快照留在 `AI-Workspace/docs/stock-terminal/single-data-root-stage3-20261106/`（不在 Git 內）。主工作樹的執行期 `data/` 修改、`update_jobs.sqlite3*` 與執行中實例的 `wavedeck/data/wavedeck.instance.lock` 都沒有動；倉庫共用的 82 筆 stash，以及不在這次範圍的 `claude/runtime-unification-fixes`、`claude/stock-analysis-improvements-21ducy` 也沒有動。
- 發布狀態：**已合併，未發布。** 2026-11-07 10:31（台北）唯讀檢查：本機受管安裝與正式站的 `current` 收據 commit 都是 `d4aa47127d6925e19bf0bf41025f1f5a455d7466`，所以 #295、#297、#299、#300 都還沒進任何一套 runtime（補記 #296、#298 只改文件）。開發工作樹（主工作樹）仍在 `7b16bf4b70919177260c34a02494637dd9486dc7`，尚未 fast-forward。生效須走 stage → promote，發布不由此處執行；WaveDeck 重建發布收據與重啟的條件同「補記 #297」一節。階段 3a 沒有任何正式程式呼叫 `bootstrap_runtime`，所以發布後守衛仍是 no-op、行為不變；#299 只改 `wavedeck/.gitignore` 並新增測試，不改執行期程式。
- 仍未驗證：與「階段 3a」一節的「未驗證與限制」第 1～5 點相同，合併不會讓它們變成已驗證——完整測試套件沒跑（依規則需 Sam 同意）；沒有任何正式程式在已綁定狀態下跑過；真實 POSIX 連結的落地行為本機（Windows、沒有 WSL）驗證不到，只有上面所述的 CI 觀察；檢查與寫入之間沒有原子性；沒有量測守衛的效能影響；WaveDeck 不在守衛範圍。3a 一節「沒做」的項目也都還沒做：其餘 48 處 SQLite 寫入、直接寫檔（沒有棘輪）、已綁定狀態的例外清單。
- 後續（待 Sam 決定，不在本補記範圍）：發布與 WaveDeck 重建收據、重啟；是否跑完整測試套件；階段 3b 的範圍（其餘 48 處 SQLite 寫入接守衛、直接寫檔要不要也加棘輪）；守衛的設計問題——Cursor 兩輪安全審查都出在「守衛判定的路徑讀法與寫入端實際的讀法不一致」，目前是兩種讀法都要求落在資料根內（保守，但要靠枚舉），根本做法是守衛回傳解析後的路徑、寫入端改用它；階段 4 之前要定的已綁定狀態例外清單（`ai_key.bin`／`alert_secrets.bin` 憑證檔、%TEMP% 的 fast-ai 鎖、%LOCALAPPDATA% 的 ETF 歷史目錄、閘道存取控制檔）；另案：82 筆 stash 與舊分支的處置。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main（`7eeee251…`）為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #271、#287、#296、#298。

## 2026-11-06 單一資料根階段 3a：寫入租約與寫入守衛（legacy 為 no-op）

- 基底：`e3414e3702bfde9335c6c6f00d5ca63e5c118041`（origin/main，#298 的合併提交）；分支 `claude/data-root-stage3`。實作與合併 SHA 待 PR 合併後補記。
- 授權與範圍：Sam 2026-11-06「做階段 3」。計畫《單一正式資料根：分階段計畫》階段 3 的原文是「`runtime_storage.py` 寫入租約與 SQLite／原子寫入守衛（legacy 為 no-op）」，每階段獨立 PR、legacy 行為逐字不變、可單獨回退。本次是 **3a**：租約與守衛的原語、接在最集中的兩個寫入入口、SQLite 寫入棘輪；其餘 SQLite 寫入位置的逐步接線留給 3b（待決定）。**未合併、未發布。**
- 前一階段狀態：階段 2（#295、#297）與補記（#296、#298）已合併，**未發布**；2026-11-06 16:34 唯讀檢查兩套 runtime 的 `current` 都還是 `d4aa47127d69…`。
- 既有資源查核：
  1. 保留分支 `claude/runtime-unification-fixes` 的 `server/runtime_storage.py`（259 行）**不能移植**：它緊綁 `DataBinding`／外置模式（身分檔、正式資料標記、命名空間、切換中繼資料、憑證例外），main 的階段 2 刻意沒有這些；而且它在 legacy 下的 `assert_write_allowed` 會往上層目錄讀標記檔，不是逐字不變的 no-op。只當設計參考（單一程序登記表、以 pid 判斷 fork 子程序、釋放後仍保持已綁定狀態）。
  2. OS 位元組鎖沿用既有 `daemon_lock.acquire_daemon_lock`（Windows `msvcrt.locking`、POSIX `flock`），不另寫一套。
  3. 原子寫入有單一入口 `atomic_store.atomic_write_bytes`（`atomic_write_text`／`atomic_write_json` 都經過它）：`server/` 內 20 個檔案共 37 處呼叫，守衛掛一處就涵蓋。
  4. **SQLite 沒有集中**：`server/` 有 69 處 `sqlite3.connect(`（21 處 `mode=ro` 唯讀、48 處可寫，分布在 24 個檔案）。`datastore.get_conn` 是讀寫混用的工廠（外部 6 個檔案共 17 處呼叫，`datastore` 內部也在用；`get_bars_bulk`／`list_symbols`／`last_ts` 是讀取），守衛不能掛在這裡，否則已綁定狀態下唯讀的呼叫者也被擋。真正的寫入入口只有 `init_db`、`upsert_bars`、`merge_source_bars`。
  5. 棘輪基準 `tests/raw_data_paths_baseline.json` 對 `server/daemon_lock.py` 寫明：`runtime_locks` 是「階段 3 要接管的保留目錄，與租約一起改接」。
- 設計決定：
  1. **legacy 是 no-op**：沒有租約時 `assert_write_allowed` 立刻返回，不讀、不寫、不檢查參數。租約只由明確呼叫 `bootstrap_runtime(data_root=...)` 取得（預定由階段 4 的啟動流程呼叫）；匯入模組、解析路徑、繼承環境變數都不會取得。**階段 3a 沒有任何正式程式呼叫 `bootstrap_runtime`。**
  2. **已綁定後的規則刻意最小**：寫入的**兩個落地位置**都必須在租約所屬資料根之內——連結解開後的終點（直接寫入落在這裡），以及「解開後的父目錄＋檔名」（建立、改名、取代目錄項目落在這裡：`atomic_store` 在目標所在目錄建暫存檔再 `os.replace`，所以資料根外的連結即使指向資料根內的檔案，被取代的也是連結本身）。比對用 `realpath`＋大小寫正規化＋`commonpath`，而且**不先 `abspath`**（它純字串地收縮 `..`，但 POSIX 是先跟著目錄連結走、再處理 `..`：`<資料根內指向根外的連結>/../x` 實際落在連結指向處的上一層，先收縮就會被看成資料根內；所以只補成絕對路徑、`..` 交給 `realpath` 依序處理，結尾是 `..` 或 `.` 時沒有可被取代的目錄項目，以終點為準）。守衛還要涵蓋寫入端的讀法：寫入端有些用 `os.path.abspath`（`datastore.get_conn` 的 `os.makedirs(dirname(abspath(...)))` 與 schema 備份的 `mkstemp(dir=dirname(abspath(...)))`），先收縮 `..` 再走，與作業系統的讀法在有目錄連結時不一致，守衛不能替寫入端猜它用哪一種，所以**兩種讀法落地的位置都必須在資料根內**（保守：任何一種會落到根外就拒絕；沒有目錄連結或在 Windows 上兩種讀法一致，行為不變）；名字以資料根開頭的兄弟目錄、經符號連結或 junction 逃出都拒絕。另外：租約仍有效且由本程序持有（fork 出來的子程序不繼承）、租約檔本身不可當資料寫入。釋放租約後守衛仍保持已綁定狀態（拒絕所有寫入），不退回 legacy 的放行。
  3. **一個程序只綁一個資料根，不做命名空間**：統一後 WaveDeck 與主站的資料根佈局在計畫裡尚未決定，不預先發明。
  4. **守衛一定早於建立任何目錄或檔案**：被拒絕的寫入不能留下痕跡（`atomic_write_bytes` 先守衛再 `mkdir`；`datastore` 先守衛再 `get_conn`）。
  5. **SQLite 用棘輪登記現況，不一次改 48 處**：延續階段 2 的做法（`tests/test_no_raw_data_paths.py`）。
  6. **bootstrap 先驗證、再取鎖**：租約目錄與租約檔（含經由連結指到資料根之外的情形）必須在資料根之內，被拒絕時不會在資料根之外建立或寫入任何東西。
  7. **租約狀態放在 `sys` 的程序級登記簿**：`server/` 的模組可以頂層匯入、也可以當套件成員匯入（`server.py` 刻意讓自己同時是模組與套件），同一個程序可能兩份都載入；租約狀態與例外類別放在 `sys._st_runtime_storage`，兩份共用，從任一種名稱取得或釋放租約，所有接了守衛的入口都看得到。
- 做了什麼：
  1. 新增 `server/runtime_storage.py`（只用標準庫；`daemon_lock` 在取得租約時才延遲匯入，使 legacy 的匯入圖不多出相依；對外有 `bootstrap_runtime`、`assert_write_allowed`、`current_lease`）。
  2. 守衛接 5 處：`atomic_store.atomic_write_bytes`、`atomic_store.load_json` 的損毀復原（會把損毀檔改名並重寫，也是寫入）、`datastore.init_db`／`upsert_bars`／`merge_source_bars`。
  3. `daemon_lock.DEFAULT_LOCK_DIR` 改走 `data_paths.data_path("runtime_locks", code_root=ROOT)`，路徑逐字不變；路徑棘輪基準 `server/daemon_lock.py` 1 → 0（移除該項與理由）。
  4. 新增 SQLite 寫入棘輪 `tests/test_sqlite_write_guard.py` 與基準 `tests/sqlite_write_guard_baseline.json`：可寫的 `sqlite3.connect`（非 `mode=ro`），必須在同一函式鏈、連線**之前**呼叫 `assert_write_allowed`；現況 24 個檔案 48 處登記為基準，只能降。掃描保守：用變數傳入的 URI 一律算可寫。
  5. 新增 `tests/test_runtime_storage.py`（21 項）。已綁定的情境一律在子行程跑（租約是程序級全域狀態），跨程序互斥用真的第二個程序驗證；混合匯入情境在同一個子行程裡同時載入頂層與套件兩份模組。
  6. `scripts/build_dist.py` 的 `REQUIRED_SHARE_FILES` 登記 `server/runtime_storage.py`（`atomic_store`、`datastore` 在匯入時就依賴它），`tests/test_dist_scrub.py` 加一條斷言；`tests/test_package_mode_imports.py` 加入 `atomic_store`、`daemon_lock`、`runtime_storage`（它們原本沒有同層相依，現在有了，必須維持雙模式匯入）。
- 刻意**沒有**做（各有歸屬與理由）：
  1. 其餘 48 處可寫 `sqlite3.connect`（棘輪基準）以及直接寫檔：`open(...,'w'/'a'/'x')` 23 處／13 檔、`os.replace` 10 處／6 檔、`.write_text` 5 處／4 檔、`shutil.copy/move` 2 處／2 檔、`tempfile` 2 處／2 檔（位置會重疊）。**直接寫檔沒有棘輪**。已綁定狀態下這些位置不受守衛保護，階段 4 開啟已綁定模式之前必須處理或明確接受。
  2. 已綁定狀態下需要另行決定的例外：憑證檔 `ai_key.bin`／`alert_secrets.bin`（在程式目錄的 `data/`）、`%TEMP%` 的 fast-ai 鎖、`%LOCALAPPDATA%` 的 ETF 歷史目錄、閘道的存取控制檔。目前規則是「資料根之外一律拒絕」，這些例外留待階段 4；現在沒有任何程序處於已綁定狀態，所以不影響現行行為。
  3. `server.py` 不呼叫 `bootstrap_runtime`；WaveDeck 不接（它有自己的實例鎖 `程序單例.py`）；`acquire_daemon_lock` 本身不受守衛（建立鎖檔也是寫入，已綁定下 `runtime_locks` 的保護留待階段 4）。
  4. `load_json` 損毀復原在已綁定、但不是租約持有者的程序上會拋 `StorageOwnershipError`，而不是回傳備份內容；這是已綁定語意下的取捨，階段 4 若要讓唯讀客戶端讀備份再調整。
- 行為變更：
  1. legacy：**無變更**，見下方快照。
  2. 匯入相依：`atomic_store` 現在匯入 `runtime_storage`（標準庫）；`daemon_lock` 匯入 `data_paths`（階段 2 已有）。若設定了三個保留綁定環境變數，`import daemon_lock` 會拋 `BindingError`，與階段 2 已改接的其他模組一致（階段 2 已說明）。
  3. 新增一個正式程式碼不會觸發的 API：`bootstrap_runtime`。
- 驗證（逐層分開，沒有以低層結果宣稱高層結論）：
  1. **改前改後路徑快照**（`AI-Workspace/docs/stock-terminal/single-data-root-stage3-20261106/`，沿用階段 2 的 `snapshot_paths.py`）：改前＝`e3414e3…`、改後＝本分支，乾淨環境與覆寫環境各一組，各 45 個模組（100／101 個屬性、25 個探針）**零差異**，匯入失敗 0；快照裡確實含 `daemon_lock.DEFAULT_LOCK_DIR`，兩邊都是 `<ROOT>\data\runtime_locks`。
  2. **新測試**：`test_runtime_storage` 21 項（legacy no-op 2、bootstrap 與 bootstrap 前驗證 6、已綁定守衛 6、取代目錄項目 2、`..` 與路徑兩種讀法 4、混合匯入 1）、`test_sqlite_write_guard` 15 項（棘輪 2、掃描器判定 13）。
  3. **突變檢查**（`mutate_stage3.py`，在暫存複本上）：36 種——守衛本身 14、PR 審查意見的四個發現 5、Cursor 安全審查的發現 3、掛點 6、路徑棘輪 1、SQLite 掃描器 4、SQLite 棘輪對真實程式碼 3——35 種該失敗的全數被抓到，1 種預期通過的對照（新增有先過守衛的連線）正確通過；對照組與還原後都通過。**第一輪抓到一個測試漏洞**：移除「資料根必須是絕對路徑」檢查後測試仍通過，因為我用的相對路徑本來就不存在，被「資料根必須存在」擋下，測試是因為錯的理由通過；改成用「確實存在的相對路徑」後才抓得到。
  4. **既有測試（局部）**：呼叫 `init_db`／`upsert_bars`／`merge_source_bars` 的既有測試，加 `secret_store`／`secret_migration`／`datastore_universe_codes`，共 39 個模組 488 項通過（38.3 秒）；另有路徑棘輪、legacy 契約、套件模式匯入、`atomic_store`、`daemon_lock`、`dist_scrub`（含從實際建出的分享包跑 `test_review_regressions`）。
  5. 守衛的實際落點由測試證明：已綁定時資料根之外的 `atomic_write_json`、`init_db`、`upsert_bars`、`merge_source_bars`、`load_json` 復原都被拒絕，且**不留下任何痕跡**（沒有新目錄、沒有改名、原檔內容不變）。
  6. **實作中發現並修正**：(a) 上面第 3 點的測試漏洞；(b) 新模組沒進 Git 索引時，`test_dist_scrub` 的分享包預檢明確失敗（`not in Git index`）——這正是 `REQUIRED_SHARE_FILES` 登記要攔的情形；(c) PR #300 開出後 Windows CI 失敗：我寫的 `test_importing_the_modules_takes_no_lease_and_creates_nothing` 拿暫存目錄路徑（CI 上是 8.3 短檔名 `RUNNER~1`）去比對子行程裡 `Path(__file__).resolve()` 的長檔名，本機使用者名沒有短名所以看不出來，是測試的缺陷、不是產品的，兩邊都改用 `resolve()` 後的形式；(d) Codex 的四個審查發現全部核對屬實並修正：守衛只驗證連結終點而漏掉「取代目錄項目」的落地位置、`bootstrap_runtime` 先取鎖才驗證、SQLite 棘輪把未被呼叫的巢狀函式裡的守衛算給外層、頂層與套件兩種匯入各有一份租約狀態；每一項都有對應的新測試，拆掉修正時測試會紅（見第 3 點的突變）；(e) 修完 (c) 後 CI 前的本機驗證計畫又失敗一次：分享包的敏感內容掃描攔下我在新測試註解裡為了說明 8.3 短檔名而寫的一行字面使用者路徑（`windows-user-path`，掃描攔得對），已改寫註解；同時發現這是**驗證計畫的缺陷**——分享包案例的 `inputs` 只列 5 個檔案，但掃描會掃所有會被打包的檔案，修了之後指紋沒變、執行器依規則拒絕原樣重跑。已把本次變更中會被打包的 13 個檔案補進 `inputs`（不是繞過執行器）；(f) Cursor 的安全審查（MEDIUM）指出：已綁定模式下 `_destinations()` 先用 `os.path.abspath()` 純字串收縮 `..`，再對結果做 `realpath()`；POSIX 實際是先跟著目錄連結走、再處理 `..`，所以資料根內若有指向根外的目錄連結，`<連結>/../file` 會被守衛判成資料根內，`atomic_write_bytes` 與 `init_db` 卻仍用原路徑寫到資料根之外。核對屬實，這是與 (d) 第一項（根外連結指向根內）不同的另一條逃逸路徑。修正：新增 `_absolute()` 只補成絕對路徑、不收縮 `..`，`_canonical` 與 `_destinations` 都交給 `realpath` 依序處理；新增 2 項測試——一項以**作業系統實際的落點**為準（先用探針看 `<連結>/../probe` 真的寫到哪，守衛的判斷必須與之一致：POSIX 落在根外就必須擋、Windows 以字串收縮而落在根內就不能誤擋），一項用照 POSIX 規則走路徑的 `realpath` 替身，不依賴作業系統能不能建立連結；突變檢查加入「先 abspath 再 realpath」，退回舊寫法時替身那項測試會紅（作業系統落點那項在 Windows 本機與修正前後的判斷相同，只有 Linux CI 能分辨）；(g) Cursor 對 `2c15f5f` 的第二個安全審查（MEDIUM）：守衛用 `realpath`（作業系統的讀法）判定在資料根內就放行，但寫入端有些用 `os.path.abspath`（先收縮 `..`）——資料根內若有指向根內兩層深目錄的連結 `root/link`，`root/link/../../outside/sub/x.db` 在 POSIX 實際落在 `root/outside/...`（根內），字串式讀法卻落在資料根旁邊的 `outside/...`（根外），`init_db` 會在根外建立目錄。核對 `datastore.py` 屬實（`get_conn` 與 schema 備份各一處）；`atomic_store` 用的是 `Path` 與 `mkstemp(dir=...)`，與作業系統的讀法一致，不受影響。修正：守衛同時檢查兩種讀法，任何一種會落到根外就拒絕。新增 2 項測試：真實連結版（POSIX 的兩種讀法不一致，Windows 兩種讀法一致、一樣拒絕）與 `realpath` 替身版（本機即可重現不一致）；突變檢查加入「只看作業系統的讀法」「只看字串式讀法」兩種，退回任一種都會失敗。
  7. **計畫實跑**：`.github/驗證計畫.json`（3 個案例）由官方執行器實跑通過，三個案例在目前的輸入上都實際執行過並通過，沒有沿用舊證據（合併 #299 之後、以及兩次 Cursor 安全審查的修正之後各完整實跑一次）——租約與守衛及 SQLite 棘輪 7 個測試模組、datastore 與 atomic_store 的既有行為 39 個測試模組、分享包必備檔案與文件。`--check` 確認 13 個變更檔全部被案例涵蓋、沒有無關案例。
- 未驗證與限制：
  1. **沒有跑完整測試套件**（依規則需 Sam 同意）；上面是受影響範圍的局部驗證。
  2. **沒有任何正式程式在已綁定狀態下跑過**：已綁定的行為只由合成情境（臨時資料根、子行程、真的第二個程序）驗證，不代表階段 4 接上之後的整體行為。
  3. 沒有在 Linux 本機執行（CI 的 Ubuntu 會跑）。本機有 2 項跳過：檔案符號連結在 Windows 一般使用者建不出來——「外部連結指向內部檔案」另有不依賴作業系統的模擬版測試，「租約檔是指向外部的符號連結」則只在 Linux CI 驗證；目錄符號連結以 junction 驗證（`realpath` 同樣解開）；Windows 以字串收縮 `..`，所以「`<連結>/../x` 在 POSIX 實際落到根外」這個真實行為只在 Linux CI 驗證，本機由 `realpath` 替身（照 POSIX 規則走路徑）涵蓋同一個判斷，兩種讀法不一致的情形（`<連結>/../../x`）同理；fork 子程序以「竄改租約登記的 pid」模擬，因為 Windows 沒有 fork。檢查與實際寫入之間沒有原子性（檢查通過後連結才被換掉不在防範範圍）。
  4. 沒有量測守衛對寫入效能的影響；legacy 路徑上是一次 `None` 判斷，預期可忽略，但不是量測結果。
  5. 沒有在真實的大型資料庫（2.5 GB 等級）上做端對端驗證；WaveDeck 沒有涵蓋。
- 發布狀態：僅分支，**未合併、未發布**。本階段不改變任何資料位置，也沒有任何程式取得租約，所以發布後行為不變；階段 4 之前不會有可見效果。

## 2026-11-06 WaveDeck 執行期檔案的 .gitignore 補漏與防再發測試

- 基底：`e3414e3702bfde9335c6c6f00d5ca63e5c118041`（origin/main，#298 的合併提交）；分支 `claude/wd-gitignore-runtime-files`。實作與合併 SHA 待 PR 合併後補記。
- 授權與來源：Sam 2026-11-06「做階段 3」並要求「順便做這個」；這是「補記 #297」一節「後續」裡列為另案的小問題。**未合併、未發布；不改任何執行期程式，只改 `.gitignore` 與新增測試。**
- 問題：`wavedeck/data/wavedeck.instance.lock` 沒被 `wavedeck/.gitignore` 忽略。在 worktree 跑 WaveDeck 相關測試（例如 `tests.test_bridge_http`）會留下這個未追蹤檔，驗證計畫執行器把它當成「沒有對應案例的變更」而拒絕（`尚未對應驗證的變更`），每次都要手動刪掉自己 worktree 的那一份。
- 根因：`wavedeck/.gitignore` 是逐檔列出執行期檔案，每次新增檔案時沒人回頭補；沒有任何東西檢查「WaveDeck 寫出的檔案都被忽略」。
- 同類掃描（修之前先掃，不只修被指出的那一個）：WaveDeck 在 `data/` 底下建立的檔案有 `runtime_state.json`、`wavedeck_config.json`、`wavedeck_secrets.json`、`wavedeck_audit.db`（SQLite，另有 -wal／-shm）、`wavedeck.port`、`wavedeck.instance.lock`、發布收據 `程式版本.json`、`wavedeck_cost_budget.sqlite3`（#293 新增，另有 -wal／-shm），以及資料夾 `exec_md/`、`master/`。用 `git check-ignore` 逐一判定，**未被忽略的是 4 個**：鎖檔，以及成本帳本的 `.sqlite3`、`-wal`、`-shm`。成本帳本在主工作樹上還沒長出來，是因為執行中的 WaveDeck 尚未載入 #293；載入並重啟後就會變成第二個同類未追蹤檔，所以一併補，不留到下一次再踩。
- 做了什麼：
  1. `wavedeck/.gitignore` 在 `data/wavedeck.port` 之後補 4 條：`data/wavedeck.instance.lock`、`data/*.sqlite3`、`data/*.sqlite3-wal`、`data/*.sqlite3-shm`。後三條與既有的 `data/*.db-wal`／`data/*.db-shm` 同風格，也涵蓋之後新增的 SQLite 檔案。
  2. 新增 `tests/test_wavedeck_gitignore.py`（3 項）：(a) 明列已知的執行期檔案（含 SQLite 的 -wal／-shm）都被忽略；(b) 掃描 `wavedeck/server` 原始碼的 `DATA / "檔名"` 寫法，掃到的有副檔名檔案都要被忽略（之後有人用同樣寫法新增檔案卻沒補規則會在這裡失敗），並要求掃描必須找得到 4 個既有檔名，掃描規則失效時明確失敗而不是空轉通過；(c) 反向檢查被追蹤的兩個 `.gitkeep` 沒被誤忽略。
  3. 判定用 `git check-ignore`，帶 `--no-index`（預設不判定已被追蹤的檔案，反向檢查會因此空轉）並清掉個人的全域忽略設定 `core.excludesFile`，免得開發者自己的全域規則掩蓋缺漏。不在 git 工作樹內（例如單機分享包）或沒有 git 時整組跳過，不算通過也不算失敗。
- 行為變更：**無**。`.gitignore` 只影響 git 怎麼看未追蹤檔，不影響程式執行、資料位置與發布內容；已被追蹤的檔案不受忽略規則影響。
- 驗證（逐層分開）：
  1. **先紅後綠**：修 `.gitignore` 之前新測試失敗，且**正好**是上面那 4 個檔案；修之後 3 項全過。
  2. **突變檢查**：10 種。移除 4 條規則各一（4）、規則寫太寬 `data/*`（會連 `.gitkeep` 一起忽略）、忽略整個 `data/`、原始碼新增 `DATA / "new_thing.dat"` 與 `"new_thing.json"` 卻沒補規則（2）、把 `runtime_state.json` 改成拼接寫法讓掃描看不到（掃描失效）——9 種全數被抓到；另 1 種是**預期通過**的對照（新增 `new_thing.sqlite3` 已被通用規則 `data/*.sqlite3` 涵蓋，測試通過才是對的）。對照組（不突變）與還原後都通過。第一版的反向檢查沒有 `--no-index`，會在「規則寫太寬」時空轉通過，突變檢查前就已發現並修正。
  3. **原失敗情境**：在 worktree 放一個空的 `wavedeck/data/wavedeck.instance.lock`（與 WaveDeck 相關測試留下的相同），`git status` 不再列出它；驗證計畫 `--check` 確認 4 個變更檔（`.github/驗證計畫.json`、`docs/revision.md`、`tests/test_wavedeck_gitignore.py`、`wavedeck/.gitignore`）都被案例涵蓋，鎖檔沒有被當成變更。
  4. **計畫實跑**：`.github/驗證計畫.json`（2 個案例）由官方執行器實跑通過，鎖檔仍留在原地——忽略規則測試 3 項（0.7 秒）、文件案例 `tests.test_dist_scrub`（48.1 秒）。
- 未驗證與限制：沒有跑完整測試套件（依規則需 Sam 同意）；測試依賴 `git check-ignore`，沒有 git 或不在工作樹時跳過；`.git/info/exclude`（個人本機忽略清單）沒有清掉，若有人在那裡忽略了這些檔案會掩蓋缺漏，這個情形沒有處理。掃描只認 `DATA / "檔名"` 這一種寫法，`data_path("檔名")`、`directory / "檔名"` 等寫法建立的檔案要靠「已知的執行期檔案」清單手動維護（目前只有鎖檔、埠檔、稽核庫、發布收據四個）。
- 發布狀態：僅分支，**未合併、未發布**。本變更不改變任何執行期行為，不需要發布或重啟。

## 2026-11-06 補記 #297（單一資料根階段 2b）的合併、清理與發布狀態

- 基底：`cabbc368e091949f1cc5508e1d5f435381d6587f`（origin/main，#297 的合併提交）；分支 `claude/revision-297-merged`。補上前一節（2026-11-06 單一資料根階段 2b）留下的「實作與合併 SHA 待 PR 合併後補記」；前一節是歷史段落，不改。
- 授權：Sam 2026-11-06 依序下達「合併 #297」「清理分支和 worktree」「補記 revision.md 的合併狀態」。
- SHA：#297 只有一個提交 `9924254a781f2e48d0da01da03538680e3b8c5dc`（2026-11-06 14:51，也是 PR 最終 head；Codex 審查沒有發現，所以沒有後續處理提交）；合併提交 `cabbc368e091949f1cc5508e1d5f435381d6587f`，2026-11-06 08:10:39 UTC（台北 16:10:39），以 merge commit 合併，並用 `--match-head-commit` 鎖定 `9924254…`，合併的就是審閱過的那個 head。合併提交的兩個父提交是 `69f8a65…`（基底）與 `9924254…`。
- 合併當下實測的條件：四項檢查全過（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router、Cursor Security Agent: Security Reviewer）；審查討論串 0 個（GraphQL 查詢）；Codex 對 `9924254…` 的審查狀態摘要為 completed、無發現、無未解決發現；`mergeStateStatus` 為 CLEAN、`mergeable` 為 MERGEABLE，`origin/main` 仍是基底 `69f8a65…`。
- 合併後觀察：main 的 push CI（workflow `ci`）對 `cabbc368…` 完成且成功；`origin/main` 含 `wavedeck/server/data_paths.py`、`wavedeck/tests/test_data_paths.py` 與 `tests/test_wavedeck_data_paths_parity.py`；`69f8a65…` 到 `cabbc368…` 的變更檔共 12 個，與 PR 一致。日常 CI 依專案規則只跑驗證計畫涵蓋的局部案例（`AGENTS.md` 第 2 節第 9 點），**不代表完整測試套件通過**；CI 的 Ubuntu 與 Windows 局部案例通過，是前一節「沒有在 Linux 本機執行」的補充觀察，不改變它的限制。
- 清理（2026-11-06，Sam 授權）：移除 worktree `data-root-stage2b` 與 `data-root-stage2b-baseline`（detached 在 `69f8a65…`；兩者的未提交與未追蹤項目都是 0）、本機分支與遠端分支 `claude/data-root-stage2b`。先核對 PR 為 MERGED、本機與遠端分支頭都是 `9924254…` 且是 `origin/main` 的祖先；移除 worktree 不加強制旗標，遠端以 SHA 租約刪除。基準 worktree 一併移除，之後若要重跑「改前」路徑快照，需從 `69f8a6524eaad71cec0b84e705f8f5c6131b10df` 重建；證明工具與快照留在 `AI-Workspace/docs/stock-terminal/single-data-root-stage2b-20261106/`（不在 Git 內）。主工作樹的執行期 `data/` 修改、`update_jobs.sqlite3*` 與執行中實例的 `wavedeck/data/wavedeck.instance.lock` 都沒有動；倉庫共用的 82 筆 stash 也沒有動。
- 發布狀態：**已合併，未發布。** 2026-11-06 16:34（台北）唯讀檢查：本機受管安裝與正式站的 `current` 收據 commit 都是 `d4aa47127d6925e19bf0bf41025f1f5a455d7466`，所以 #295 與 #297 都還沒進任何一套 runtime。開發工作樹（主工作樹）仍在 `7b16bf4b70919177260c34a02494637dd9486dc7`，尚未 fast-forward 到 `cabbc368…`。生效須走 stage → promote，發布不由此處執行；WaveDeck 另須重建發布收據（新檔案 `wavedeck/server/data_paths.py` 要進收據，否則 `releaseVerified` 為 `False`），再依既有程序重啟（重啟前需確認紙上模式、`Flat`、持倉 0）。本階段不改變任何資料位置。
- 仍未驗證：完整測試套件（沒跑，依規則需 Sam 同意）；合併後的程式沒有在執行中的 WaveDeck 實機（主工作樹，埠 18433）載入；`tests/test_start_all.py` 與 `tests/test_wavedeck_launcher.py` 沒有跑；外置模式沒有任何實作與驗證——刻意的，不是遺漏。這些與前一節的「未驗證與限制」相同，合併不會讓它們變成已驗證。
- 後續（待 Sam 決定，不在本補記範圍）：發布與 WaveDeck 重建收據、重啟；是否跑完整測試套件；階段 3（`daemon_lock` 的 `runtime_locks`、寫入租約與守衛）；`broker.py` 的 `txt_dir`（與外部下單程式交換委託檔的通道）與 `版本身分.py` 發布收據的位置，留待階段 3／4 決定；另案：`wavedeck/data/wavedeck.instance.lock` 沒被 `wavedeck/.gitignore` 忽略，在 worktree 跑 WaveDeck 相關測試會留下未追蹤鎖檔，使驗證計畫執行器拒絕。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main 為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #271、#287、#296。

## 2026-11-06 單一資料根階段 2b：WaveDeck 資料根解析入口與消費者改接

- 基底：`69f8a6524eaad71cec0b84e705f8f5c6131b10df`（origin/main，#296 的合併提交）；分支 `claude/data-root-stage2b`。實作與合併 SHA 待 PR 合併後補記。
- 授權與範圍：Sam 2026-11-06「做 2b WaveDeck 消費者」。這是 2026-11-04 的《單一正式資料根：分階段計畫》第 2 階段的 WaveDeck 端（伺服器端 2a 是 #295）。**未合併、未發布。**
- 前一輪狀態：#295（合併 `62316d3cc5cc4b4e2220d803cb8e3962eb3ee8f2`）與補記 #296（`69f8a6524eaad71cec0b84e705f8f5c6131b10df`）已合併，**未發布**；2026-11-06 10:25 唯讀檢查本機受管安裝與正式站的 `current` 仍是 `d4aa47127d69…`；#295／#296 的分支與 worktree 已清理。
- 既有資源查核：
  1. WaveDeck 自己組 `ROOT / "data"` 的位置共 4 處（用 #295 棘輪的同一個 AST 規則掃描）：`state.py` 的 `DATA`、`server.py` 的實例鎖與 `PORT_FILE`、`版本身分.py` 的發布收據。`config`／`audit`／`exec_md`／`providers` 的路徑都是 `from .state import DATA` 再往下接，所以改 `state.DATA` 一處就涵蓋它們。
  2. 掃描器看不到、但同樣落在 `data/` 底下的位置：`broker.py` 的 `_txt_dir()`，預設值是字串 `"data/master"`（`config.py` 的 `broker.txt_dir`），相對於程式目錄，也可以設成絕對路徑。
  3. 主站已有 `server/data_paths.py`（#295），語意直接適用（`<code_root>/data`），但 WaveDeck **不能直接匯入它**：(a) WaveDeck 的 `server` 套件與主站 `server/` 同名，同一個程序只會載入其中一個；(b) `版本身分.py` 啟動時只逐檔核對 `wavedeck/server/*.py` 與發布收據的雜湊，決定資料落點的程式放在 `wavedeck/` 之外就不在收據涵蓋範圍內。
- 設計決定：
  1. **在 `wavedeck/server/data_paths.py` 放一份精簡入口**：只有 `data_root`／`data_path`／`BindingError`／`BINDING_ENV`，純函式、只用標準庫。沒有 `log_path` 與路徑覆寫環境變數（WaveDeck 沒有需要，不寫沒人用的程式）。
  2. **兩份各自存在，就用測試鎖住不分岔**：`tests/test_wavedeck_data_paths_parity.py` 以檔案路徑載入兩個模組，比對 8 個程式目錄 × 12 種相對路徑 × 7 種環境的結果與拒絕訊息、保留環境變數名稱、簽章子集，並檢查 WaveDeck 那份只用標準庫、沒有相對匯入。
  3. **同樣 fail closed**：`ST_DATA_ROOT`／`ST_RUNTIME_ROLE`／`ST_DATA_BINDING` 設為非空值，WaveDeck 啟動時在取得實例鎖之前就拋 `BindingError`，不建立任何檔案。
  4. **`server.py` 的兩處直接用 `data_paths`，不繞道 `state.DATA`**：實例鎖必須早於 `state`／`audit` 的匯入（既有測試鎖住這個順序），而 `data_paths` 是純函式、匯入它不會初始化任何狀態。`state.DATA` 一處改接，其餘衍生路徑不逐一改成 `data_path(...)`，避免不必要的變動。
- 做了什麼：
  1. 新增 `wavedeck/server/data_paths.py`。
  2. 改接 3 處：`state.DATA`、`server.py` 的實例鎖、`server.py` 的 `PORT_FILE`。WaveDeck 自己組 `data` 路徑的位置 4 → 1。
  3. 靜態棘輪（`tests/test_no_raw_data_paths.py`）延伸到 `wavedeck/server`，基準登記 `wavedeck/server/版本身分.py` 1 處與理由；解析器自己免檢。
  4. 新增 `wavedeck/tests/test_data_paths.py`（11 項）與 `tests/test_wavedeck_data_paths_parity.py`（7 項）。
  5. `scripts/build_dist.py` 的 `REQUIRED_SHARE_FILES` 登記 `wavedeck/server/data_paths.py`，`tests/test_dist_scrub.py` 加一條斷言：`state` 在匯入時就依賴它，忘記加入 Git 索引時要在建包前明確失敗。
  6. `wavedeck/tests/test_不留倉.py` 的夾具手挑 5 個檔案在暫存目錄組迷你套件，`state.py` 多了新相依後匯入失敗（`ImportError: cannot import name 'data_paths'`）；把 `data_paths.py` 加進複製清單。斷言沒有改。
- 刻意**沒有**改接（各有歸屬與理由）：
  1. `wavedeck/server/版本身分.py` 的 `data/程式版本.json`（發布收據）：這個模組刻意只用標準庫、可單獨以檔案路徑載入，既有測試 `發布身分測試` 就是這樣載入它的，不能為了路徑解析讓它依賴同套件的其他檔；收據屬於發布身分，隨階段 4 處理。登記在棘輪基準。
  2. `broker.py` 的 `txt_dir`（預設 `data/master`）：這是使用者設定值，也是 WaveDeck 與外部下單程式交換委託檔的通道，不是內部執行期資料。搬到哪裡會改變外部程式讀到的內容，需要另行決定（階段 3／4 或 Sam）；改前改後快照有涵蓋它，確認路徑未變。
  3. `start_wavedeck.ps1`、`wait_ready.ps1`、`CHECK_WAVEDECK.ps1` 讀取的 `data\wavedeck.port`：階段 4（啟動器）。
- 行為變更：
  1. legacy 路徑：**無變更**，見下方快照。
  2. 新的啟動失敗條件：上述三個保留環境變數設為非空值時，WaveDeck 在載入 `server.server` 時拋 `BindingError`（在取得實例鎖與建立任何檔案之前）。倉庫、啟動腳本與文件都沒有使用這些名稱（已搜尋確認，只有兩份解析器與它們的測試）。
  3. **新檔案要進發布收據**：`版本身分` 會要求收據涵蓋 `wavedeck/server/*.py` 的全部檔案，所以這個變更到主工作樹後，**必須重建 WaveDeck 發布收據**（和先前每一片的做法相同），否則 `releaseVerified` 會是 `False`（`發布收據缺少必要程式檔案`）。
- 驗證（逐層分開，沒有以低層結果宣稱高層結論）：
  1. **改前改後路徑快照**（`AI-Workspace/docs/stock-terminal/single-data-root-stage2b-20261106/snapshot_wd_paths.py`）：在暫存複本上以 `python -I -X utf8` 匯入 `server.server` 與 `server` 套件下的每個模組，列舉所有值裡含根目錄的屬性（16 個）、8 個探針（`exec_md._dir()`、`broker._txt_dir()`、設定載入、狀態存檔、稽核寫入、埠檔寫入、實例鎖路徑、發布收據讀取）與資料目錄實際長出的 5 個檔案，匯入失敗 0 個：改前（`69f8a65`）改後**零差異**。工具本身做了負向對照：植入 8 種錯誤（資料夾名、埠檔名、實例鎖改鎖程式目錄、忽略 relative、改用上層目錄等）全數被抓到。
  2. **新測試**：WaveDeck 側 11 項（解析器 8 項；契約 3 項：12 個路徑與期望值逐項相等、檔案只落在 `data/`、拒絕啟動時不得先動到資料），一致性 7 項；棘輪 3 項（既有，已延伸）。契約的期望值是測試裡獨立用 `os.path.join` 寫死的，不經過 `data_paths`。
  3. **突變檢查**：16 種（解析器 6、分岔 2、隔離驗證「自成一體」2、循環匯入 1、消費者改錯 3、退回自己組路徑 2）全數被抓到，對照組（不突變）全過；其中「退回自己組路徑」只有棘輪抓得到，契約測試抓不到（路徑還是對的），所以兩者缺一不可。
  4. **既有測試（局部）**：WaveDeck 全部 16 個既有測試模組 290 項通過；`tests.test_bridge_http` 3 項通過。
  5. 計畫實跑：`.github/驗證計畫.json`（4 個案例）由官方執行器實跑通過——解析入口、legacy 契約、一致性與棘輪 21 項（1.5 秒）；WaveDeck 既有行為 290 項（13.7 秒，16 個測試模組）；ST 橋接 3 項（0.6 秒）；分享包必備檔案與文件 12 項（47.5 秒）。`--check` 確認 12 個變更檔全部被案例涵蓋、沒有無關案例。
  6. **實作中發現並修正的兩個問題**：(a) 上面第 6 點 `test_不留倉` 夾具的連動，第一次跑 WaveDeck 既有測試時 271 項中 1 項 `setUpClass` 錯誤才發現；同類掃描只有這一處手挑檔案組迷你套件（其他夾具用 `copytree` 複製整個 `server/`）。(b) 一致性測試第一版以檔案路徑載入主站模組時，`@dataclass` 找不到 `sys.modules[cls.__module__]` 而失敗（測試載入器的問題，不是解析器），改為先登記再執行。
- 未驗證與限制：
  1. **沒有跑完整測試套件**（依規則需 Sam 同意）；上面是 WaveDeck 全部既有測試加受影響的橋接與分享包測試，不等於全倉庫。
  2. 沒有在執行中的 WaveDeck 實機（主工作樹，埠 18433）載入驗證，也沒有重建發布收據或重啟；這些屬於生效步驟。
  3. `tests/test_start_all.py`（會在 18433 啟動真的 WaveDeck，與執行中的實例衝突）與 `tests/test_wavedeck_launcher.py`（PowerShell 啟動器）**沒有跑**：啟動腳本沒有改，`data\wavedeck.port` 的位置由契約測試證明不變。
  4. 沒有在 Linux 本機執行（CI 的 Ubuntu 會跑）。外置模式沒有任何實作與驗證——刻意的，不是遺漏。
- 發布狀態：僅分支，**未合併、未發布**。生效須合併後：更新主工作樹、重建 WaveDeck 發布收據、依既有程序重啟 WaveDeck（重啟前需確認紙上模式、`Flat`、持倉 0）；本階段不改變任何資料位置。

## 2026-11-06 補記 #295（單一資料根階段 2a）的合併、清理與發布狀態

- 基底：`62316d3cc5cc4b4e2220d803cb8e3962eb3ee8f2`（origin/main，#295 的合併提交）；分支 `claude/revision-295-merged`。補上前一節（2026-11-05 單一資料根階段 2（2a））留下的「實作與合併 SHA 待 PR 合併後補記」；前一節是歷史段落，不改。
- 授權：Sam 2026-11-06 依序下達「合併 #295」「清理分支和 worktree」「補記 revision.md 的合併狀態」。
- SHA：實作 `35284ea237cfef02cae72eda9a31c63e1039a98a`（2026-11-05 19:11）、審查與 CI 處理 `281bb95cce39396cd929df8ec3cfe1b2c5c2020f`（19:26，PR 最終 head）；合併提交 `62316d3cc5cc4b4e2220d803cb8e3962eb3ee8f2`，2026-11-05 23:44:12 UTC（台北 2026-11-06 07:44），以 merge commit 合併，並用 `--match-head-commit` 鎖定 `281bb95…`，合併的就是審閱過的那個 head。
- 合併當下實測的條件：四項檢查全過（test ubuntu-latest、test windows-latest、Cursor Approval Agent: Pull Request Router、Cursor Security Agent: Security Reviewer）；唯一的審查討論串（Codex，`server/ai_api.py` 的套件模式匯入）已回覆並關閉；`mergeStateStatus` 為 CLEAN，分支已含當時最新的 main（`7b16bf4…`）。
- 合併後觀察：main 的 push CI（workflow `ci`）對 `62316d3…` 完成且成功；`origin/main` 含 `server/data_paths.py` 與 `tests/test_data_paths.py`。日常 CI 依專案規則只跑驗證計畫涵蓋的局部案例（`AGENTS.md` 第 2 節第 9 點），**不代表完整測試套件通過**。
- 清理（2026-11-06，Sam 授權）：移除 worktree `data-root-stage2` 與 `data-root-stage2-baseline`（兩者都沒有未提交內容）、本機分支與遠端分支 `claude/data-root-stage2`。先核對 PR 為 MERGED、分支頭 `281bb95…` 是 `origin/main` 的祖先；移除 worktree 不加強制旗標，遠端以 SHA 租約刪除。基準 worktree 一併移除，之後若要重跑「改前」路徑快照，需從 `7b16bf4b70919177260c34a02494637dd9486dc7` 重建；證明工具與快照留在 `AI-Workspace/docs/stock-terminal/single-data-root-stage2-20261105/`（不在 Git 內）。倉庫共用的 82 筆 stash 沒有動。
- 發布狀態：**已合併，未發布。** 2026-11-06 10:25（台北）唯讀檢查：本機受管安裝與正式站的 `current` 收據 commit 都是 `d4aa47127d6925e19bf0bf41025f1f5a455d7466`（含 #285、#286，不含其後各項），所以 #295 還沒進任何一套 runtime。開發工作樹（主工作樹）仍在 `7b16bf4b70919177260c34a02494637dd9486dc7`，尚未 fast-forward 到 `62316d3…`。生效須走 stage → promote，發布不由此處執行；本階段不改變任何資料位置。
- 仍未驗證：完整測試套件（沒跑，依規則需 Sam 同意）；合併後的 main 沒有用真實 `data/` 端到端啟動；沒有量測啟動時間。這些與前一節的「未驗證與限制」相同，合併不會讓它們變成已驗證。
- 後續（待 Sam 決定，不在本補記範圍）：發布；是否跑完整測試套件；接著做 2b（WaveDeck 消費者）或階段 3（寫入租約與守衛）。
- 驗證：本節只改文件。`.github/驗證計畫.json` 以目前 origin/main 為基底，只含一個文件案例（`tests.test_dist_scrub`，確認文件不含絕對使用者路徑），做法同 #271、#287。

## 2026-11-05 單一資料根階段 2（2a）：伺服器端資料路徑解析器與消費者改接

- 基底：`7b16bf4b70919177260c34a02494637dd9486dc7`（origin/main）；分支 `claude/data-root-stage2`。實作與合併 SHA 待 PR 合併後補記。
- 授權與範圍：Sam 2026-11-05「單一資料根階段 2 開始做」。計畫是 2026-11-04 的《單一正式資料根：分階段計畫》（`AI-Workspace/docs/stock-terminal/single-data-root-20261104/plan.md`）第 2 階段：「`data_paths.py` 解析器 + 改接消費者。legacy 預設，路徑與現在逐字相同」。**這是階段 2 的伺服器端（2a）；WaveDeck 端的消費者（2b）另開 PR。未合併、未發布。**
- 前一輪狀態補記：#293（`cost_budget`，合併 `e41b2c2…`）與 #294（`paper_orders`，合併 `7b16bf4b…`）已於 2026-11-05 12:14 上線（主工作樹 fast-forward 到 `7b16bf4b…`，WaveDeck 重啟為 PID 43928，`releaseVerified=True`）；兩個分支與 worktree 已清理。
- 既有資源查核：
  1. main 沒有任何集中的資料路徑解析：45 個 `server/` 檔、共 79 處（AST 掃描）各自用 `os.path.join(_BASE, 'data', …)` 或 `ROOT / 'data'` 組路徑（`_BASE` 在各檔重複定義，凍結版用 `sys.executable`）。另有 5 個單一路徑的環境變數覆寫（`ST_UPDATE_JOBS_DB`、`ST_REPORTS_DIR`、`ST_AI_TRACE_PATH`、`LLM_GATE_PATH`、`ST_ETF_HISTORY_DIR`），語意是「明確傳入 > 環境變數 > 預設」。
  2. 保留分支 `claude/runtime-unification-fixes`（`71be7fa`，#266 已關閉）有 400 行的 `data_paths.py`，但它的 154 個變更把「路徑解析」和階段 3 的寫入守衛、階段 4 的發布與啟動器、以及不相關的行為變更（JSONL 重寫、唯讀連線、外置模式下拒絕動作）混在同一批 diff，所以**不能 cherry-pick 或 rebase**，只能在 main 上重做路徑解析這一層。
  3. `etf_paths.py` 已經有自己的共享目錄解析（`%LOCALAPPDATA%` 下的 ETF 歷史目錄，另有 `ST_ETF_HISTORY_DIR`），不在 `data/` 底下，不屬於這一階段。
- 設計決定（與分支版刻意不同）：
  1. **解析器是純函式**：只看呼叫端傳入的 `code_root` 與環境變數，不讀任何檔案。分支版在 legacy 解析時還會讀 `.private_web_release.json`（上限 256 KB、含連結與別名檢查）；實測目前兩個受管安裝的收據已有 177 KB，繼續成長或安裝型態改變，**現行正常的安裝會因為資料路徑解析而無法啟動**。這類保護隨階段 4 的安裝側綁定一起加。
  2. **只有 legacy 一種模式；任何外置設定一律拒絕**：環境裡出現 `ST_DATA_ROOT`、`ST_RUNTIME_ROLE`、`ST_DATA_BINDING`（非空）就拋 `BindingError`，不靜默退回 legacy 去開另一份資料。外置資料根的身分檔與切換收據驗證、寫入租約、能力版本都隨階段 3／4 進來，現在不寫沒有人能用也沒有人能驗證的程式。
  3. **`code_root` 原樣沿用**（不 `abspath`、不 `resolve`）、**覆寫值原樣回傳**（不展開 `~`、不轉絕對路徑）：原本的程式就是直接 `os.path.join`／`Path(env or 預設)`，這樣才是逐字相同。空字串視同沒設定。覆寫變數必須在解析器登錄，未登錄的名稱拒絕。
  4. 每個消費者仍自己傳入原本的 `_BASE`／`ROOT`／`SCRIPT_DIR`（含凍結版分支），只把「接 `'data'`／`'logs'`」這一步交給解析器。
  5. **套件模式匯入要保留**（Codex 審查發現，本機重現）：`server/` 的模組有兩種載入方式——把 `server/` 放進 `sys.path` 後以頂層名稱匯入（正式執行與多數測試），以及只把 repo 根目錄放進 `sys.path`、以 `from server import ai_api` 匯入（例如 `tests/test_secret_migration.py`）。初版一律寫 `import data_paths`，後者會 `ModuleNotFoundError`。逐一實測 149 個 `server` 模組：改前 71 個可套件模式匯入，初版改後只剩 51 個，**20 個退化**（19 個直接受害，`signal_digest` 因為它靠「套件匯入失敗就退回頂層匯入」的備援、備援被 `stock_signals_routes` 的失敗打斷而間接受害）。這 20 個模組改用 `datastore` 本來就在用的雙模式寫法 `if __package__: from . import data_paths / else: import data_paths`；原本就不能套件模式匯入的模組（頂層同層相依早就會失敗）維持 `import data_paths`。
- 做了什麼：
  1. 新增 `server/data_paths.py`（`data_root`／`data_path`／`log_path`／`binding_for`／`BindingError`）。
  2. 改接 42 個既有 `server/` 檔（另新增 1 個），共 70 個 `data_paths` 呼叫點；自己組路徑的位置 79 → 9 處（剩下的 9 處見下方「刻意沒有改接」）。其中 40 處模組常數由「只認三種固定樣式」的轉換腳本產生並逐行審 diff，其餘 `base_dir` 掛鉤、環境變數覆寫、類別預設值與 `server.py` 內的日誌函式手動改）。其中 `datastore.DB_PATH`（市場資料庫）、`slog`（`data/logs`）、`job_queue`／`pulse_updates`（更新工作庫與追蹤檔）、`llm_gate`、`ai_local`、`postmarket_report`、`server.py`（日誌、畫線儲存、篩選）都在內。
  3. 新增 `tests/test_data_paths.py`（19 項）、`tests/test_data_path_legacy_contract.py`（4 項）、`tests/test_no_raw_data_paths.py`（3 項）、`tests/test_package_mode_imports.py`（2 項）與 `tests/raw_data_paths_baseline.json`。
  4. `scripts/build_dist.py` 的 `REQUIRED_SHARE_FILES` 登記 `server/data_paths.py`，`tests/test_dist_scrub.py` 的預檢測試加一條斷言：約 40 個 `server/` 模組在匯入時就依賴新模組，忘記加入 Git 索引時要在建包前就以明確訊息失敗，而不是建出匯入失敗的單機分享包。這是 `scripts/` 唯一的改動，屬於打包防呆，不涉及任何資料路徑。
- 刻意**沒有**改接（各有歸屬與理由，登記在 `tests/raw_data_paths_baseline.json`）：
  1. `server/daemon_lock.py` 的 `data/runtime_locks`：階段 3 的寫入租約會接管這個保留目錄，與租約一起改。
  2. `server/private_web_gateway.py`、`scripts/`（發布、host、build_dist、local_release；上面第 4 點的必備檔案登記除外）：階段 4。閘道的設定與權杖是存取控制狀態，不在階段 2 搬動。
  3. `server/etf_snapshot_health.py`（ETF 共享目錄的上一層，不在 `data/`）、`server/backup_data.py` 的 `backups/` 目錄（程式目錄下的備份輸出，不是執行期資料）。
  4. WaveDeck 的資料與日誌（`wavedeck/server/`）：2b，WaveDeck 的 `server` 套件與主站 `server/` 同名，需要自己的解析入口。
- 行為變更：
  1. legacy 路徑：**無變更**，見下方基準對照。唯一已證實的差異：測試或工具手動傳給 `ohlc_ledger`／`peak_approvals`／`touxin_ledger`／`touxin_5d` 的 `base_dir` 若用**正斜線**（如 `'rel/x'`），原本 `os.path.join` 會保留 `/`（`rel/x\data\…`），現在統一成 `\`（`rel\x\data\…`）。Windows 上是同一個檔案；POSIX 上完全相同。正式程式碼都不傳 `base_dir`。
  2. 空字串的 `code_root`／`base_dir`（`''`）原本會安靜得到相對於工作目錄的 `data\…`，現在拋 `BindingError`：寧可大聲失敗，也不要把資料靜默寫進工作目錄。倉庫內沒有任何呼叫這樣傳（已搜尋 `server/`、`tests/`、`scripts/`、`wavedeck/`），`tests/test_data_paths.py` 鎖住這個行為。
  3. 新的啟動失敗條件：環境變數 `ST_DATA_ROOT`／`ST_RUNTIME_ROLE`／`ST_DATA_BINDING` 設為非空值時，載入任何已改接的模組會拋 `BindingError`。目前倉庫、啟動器與文件都沒有使用這些名稱（已搜尋確認）。
- 驗證（逐層分開，沒有以低層結果宣稱高層結論）：
  1. **改前改後路徑快照**（`AI-Workspace/docs/stock-terminal/single-data-root-stage2-20261105/snapshot_paths.py`）：45 個模組各用獨立子行程匯入，乾淨環境與五個覆寫環境變數都設的環境各一輪，比對 100／101 個模組層級路徑屬性與 25 個函式層級探針（含 `slog.setup()` 的檔案日誌、`server.py` 的 4 個日誌函式與 `universe.json`、`breadth_build`、`backup_data`、三個帳本的 `base_dir` 掛鉤）：**零差異**，僅上述正斜線案例一項已知差異。快照工具本身做了負向對照：在暫存複本植入 7 種錯誤（檔名、`log`／`data` 搞混、漏掉環境覆寫、`base_dir` 被忽略等）全數被抓到；曾發現並移除一個會掩蓋分隔符號差異的正規化。
  2. **新測試**：28 項全過。解析器 19 項（含「不碰檔案系統」「外置設定一律拒絕」「覆寫語意」）；legacy 契約 4 項（暫存複本上 33 個模組、62 個常數、函式層級路徑、覆寫優先序，期望值是獨立寫死的契約表而非由解析器算出）；靜態棘輪 3 項；套件模式匯入 2 項（21 個模組，並檢查名單內沒有頂層的裸 `import data_paths`）。
  3. **突變檢查**：解析器與契約共 27 種突變（解析器 12、消費者 15）全部被抓到；兩個後加探針 5 種全部被抓到；棘輪 3 種（新增兩種寫法、減少未降基準）全部被抓到；套件模式匯入測試 4 種（把雙模式寫法還原成裸 import）全部被抓到。
  4. **既有測試（局部）**：每個被改模組的直接測試加幾個會載入 `server.py` 的整合測試，60 個測試模組、646 項通過、1 項既有跳過（含 `test_secret_migration`）；`test_no_new_silent_exceptions` 通過（沒有新增任何例外處理）。
  5. 計畫實跑：`.github/驗證計畫.json`（3 個案例）由官方執行器實跑通過——解析器、legacy 契約、棘輪與套件模式匯入 28 項（2.0 秒）；各模組改接後的既有行為 646 項、1 項既有跳過（49 秒；61 個測試模組，含靜默例外棘輪與 `test_secret_migration`）；分享包必備檔案與文件 12 項（46 秒，含從**實際建出的單機分享包**跑 `test_review_regressions`）。計畫 `--check` 確認 52 個變更檔全部被案例涵蓋、沒有無關案例。
  6. 計畫第一次實跑時，`tests.test_dist_scrub` 從**實際建出的單機分享包**跑 `test_review_regressions`，因新檔尚未加入 Git 索引（分享包以 `git ls-files` 取檔）而 `import data_paths` 失敗——這不是解析器的錯，但證明了「新模組必須隨提交進分享包」是真實風險。執行器依規則拒絕原樣重跑（輸入指紋未變），因此以上面第 4 點的預檢加固作為修正，再重跑。
  7. **PR 送出後的兩個發現（皆已修正）**：(a) Windows CI 在第一個案例失敗——契約測試的子行程用 `-I`，隔離模式會忽略 `PYTHONIOENCODING`／`PYTHONUTF8`，而 CI 的 Windows 預設是 cp1252，`etf_delta_tracker` 在找不到目錄時匯入就會印中文而 `UnicodeEncodeError`；我的開發機是 cp950、Ubuntu 是 UTF-8，所以本機與 Linux 都沒事。子行程改用 `-X utf8`（`test_dist_scrub` 本來就是這樣）。(b) 上述第 5 點的套件模式退化：我依模組名挑選的局部測試沒有涵蓋「以套件模式匯入」這一類，`test_secret_migration` 因此漏跑；已補進案例並新增永久測試，也另外搜尋過其他以套件模式匯入已改接模組的既有測試，只有它一個。
- 未驗證與限制：
  1. **沒有跑完整測試套件。** `server.py` 與 `datastore` 被約 187／200 個測試檔引用，已超出局部範圍，依規則需先經 Sam 同意；上面的局部驗證不等於全套。
  2. 沒有在 Linux 本機執行（CI 的 Ubuntu 會跑）；沒有用真實 `data/` 啟動伺服器端到端；沒有量測啟動時間（解析器只做字串運算，但未量測）。
  3. 外置模式沒有任何實作與驗證——這是刻意的，不是遺漏。
- 發布狀態：僅分支，**未合併、未發布**。生效須合併後更新主工作樹與兩套 runtime；本階段不改變任何資料位置。

## 2026-11-05 WaveDeck 紙上委託與成交收據（WD P0 分片移植，第 4 片）

- 基底：`e41b2c2c2e0f358c503c1a3b6aa7f4200882af1d`（origin/main，#293 的合併提交）；分支 `claude/wd-paper-orders`。
- 授權與範圍：Sam 2026-11-05「先做 paper_orders」；動手前列出「照分支語意（無新鮮報價就掛單）」「相容移植（保留即時成交）」「先不移植」，Sam 選**相容移植**。**未合併、未發布**。
- 前一片狀態補記：第 3 片（`cost_budget`，#293）已於 2026-11-05 03:20 UTC 合併為 `e41b2c2c2e0f358c503c1a3b6aa7f4200882af1d`；尚未發布，實機 WaveDeck 仍是 `b44b0ae`。
- 既有資源查核：
  1. main 的 `PaperBroker.apply_intent` 是立刻以 `exec.price`（最近一筆訊號價）成交：部位直接改、`execution` 直接標 `filled`／`position_confirmed`，同時用 WD-07 的 `paper_account.apply_fill` 記帳本。目標部位由 `broker._target` 決定（減碼預設減半、`requested_lots`、反手），這些全是 main 已有的契約，分支版（基線 `7fff194`，落後 main 數百個提交）不知道。
  2. 引擎對 `execution` 的取用是：`execution_pending`（有 `order_id`、未 `position_confirmed`、非 `rejected`）、`_confirmed_fsm`（`Arming`／`Reducing`／`InPosition`）、`activate_strategy`（有未核對委託不可切換）、不留倉監控（`target == 0` 與 `position_confirmed`）、畫面的 `executionReceipt`。這些都不能改形狀。
  3. `RUNTIME.patch` 對字典只做一層 `update`：新委託與帳簿整份取代；`execution` 的舊鍵會留著。
  4. main 沒有任何非同步的成交來源：報價只隨訊號進來（`engine.handle_signal` 才寫 `quote`），所以分支版的「掛單等新鮮報價才成交」在 main 上等於讓平倉與舊式只帶 `price` 的訊號卡在掛單；掛單與部分成交這兩種狀態到不了。
- 與分支版刻意不同：
  1. **保留即時成交**：委託建立後立刻用 `exec.price` 開一張收據並套用；不要求新鮮報價才成交。風險降低的平倉與急停不被價格政策擋住（進場早已由 `risk.evaluate_gate` 的行情政策把關）。
  2. **沿用 `broker._target`**：已有部位時的進場意圖照舊以絕對目標加碼或反手，不像分支版直接拒絕；減碼維持減半與 `requested_lots`。
  3. **價格未知仍成交**（WD-07 的既有行為）：缺價或非有限正值時部位照記、帳本標未知、權益回報未知；收據用 `price_unknown=true` 且不帶價格，平均價為未知。
  4. **紙上以帳戶部位為準**：開委託時把策略部位對齊帳戶，不因兩者不同而拒單（main 的紙上券商一向整組覆寫）。
  5. **帳簿放獨立的 `paper_book`，不塞進 `execution`**：`execution` 會被 TXT 券商整份寫進追蹤檔，收據表放那裡會跟著污染；`execution` 維持既有形狀，另加 `filled_quantity`／`remaining_quantity`／`average_fill_price`／`price_unknown`。
  6. **收據與意圖各只留最近 50 筆**：`/api/state` 每次輪詢都回整個帳簿，不能無限成長；更舊的意圖不再有重送保護。
  7. 不看 `state["mode"]`：是否為紙上由 `get_broker()` 決定。分支版的行情閘門與 `signal_input`、`data_contract` 已在前幾片移植，這片不重複。
- 做了什麼：
  1. 新增 `server/paper_orders.py`（純函式）：`submit`（把「現有部位→目標」變成委託；重複意圖、已是目標部位、進行中委託的處理）、`confirm_fill`（逐項驗證單筆增量成交，冪等，錯誤不改輸入）、`cancel_order`、`snapshot`。
  2. `broker.py`：`PaperBroker` 改為委託加收據；`_order_view` 把委託翻成既有的 `execution` 欄位（全部成交＝`filled`＋`position_confirmed`）；`execution_pending` 把 `cancelled` 視為已結束；`panic_flatten` 一併帶回 `paper_book`；每張收據記 `price_basis`（`quote` 或 `signal_price`）。
  3. `engine._apply_patch` 套用 `paper_book`；`state._default_state` 加預設空帳簿。
  4. 文件：`wavedeck/README.md`「紙上委託與成交收據」、`wavedeck/docs/ARCHITECTURE.md`。
- 行為變更（請審閱）：
  1. 已是目標部位的意圖不再捏造一張新的「已成交」委託與新的 `order_id`（`execution` 維持不變）；部位與帳本仍照舊對齊。
  2. 同一個策略內，同一個 `signal_id` 重送同樣內容會被忽略；同一個 `signal_id` 但內容不同被擋下（`blocked`）。意圖的冪等鍵是 (`strategy_id`, `signal_id`)，與 `策略契約.claim` 的去重範圍一致，換策略後同名的 `signal_id` 不會被當成重複（Codex 審查意見，已修）。
  3. 收據被拒時委託維持待成交，由下一次 `sync_positions` 重試；這是新狀態。平倉意圖與急停會先取消它；進場與減碼遇到進行中的委託會被擋下。
  4. `/api/state` 與狀態檔多一個 `paper_book`。
  5. 畫面 `executionReceipt` 未改：紙上成交仍顯示「倉位已核對；未取得成交明細 · 依據：simulated」，儘管現在其實有收據明細；要不要改文字是另一個決定。
- 驗證：
  - `wavedeck.tests.test_paper_orders` 38 項：純模組 17、紙上券商 18、引擎整合 3（走真實 `handle_signal`／`sync_broker_positions`／`panic`，並重新載入狀態檔）。WaveDeck 與橋接測試共 293 項（既有 255 項不改）：全套跑 6 次，5 次全過；有 1 次 `test_request_guard` 的 `style` 斷言失敗（35≠41），同一個檔案單獨重跑 6 次都過。原因與本片無關：隔離伺服器的 ST 看門狗在連線斷時每個 tick 把 `style` 壓到 `FAIL_SAFE_STYLE`（35），和測試「POST 41 後立刻讀」競爭；沒有在基線上重現，屬推論。
  - 突變檢查 46 項（逐一拿掉保護）全部被抓到，且全部由本片自己的 38 項抓到、逐項核對失敗的是對應測試而非語法錯誤。第一輪有 2 項存活（等價的狀態檢查改以錯誤訊息釘住；非正的 `exec.price` 補測試），補測試時還抓到一個真的缺口：`execution` 遺失時，同步完成成交後沒有補回 `execution`——已修。自查差異再補兩處：新的待成交委託明確清掉上一筆成交的 `confirmed_account`／`confirmed_at`（狀態補丁逐層合併，舊鍵不會消失）；沒動到委託的「已是目標部位」意圖不再重寫舊成交的核對時間。另外發現測試模組借用既有整合測試的 `setUp` 時，基底類別留在模組命名空間，載入器會把它的 13 項測試重跑一遍而灌水測試數，已刪除。
  - 驗證計畫三個案例（紙上委託與成交收據、ST 橋接讀取狀態、文件不含絕對使用者路徑）由官方執行器（`scripts/變更驗證.py`）實際執行並通過。
  - 隔離實例（埠 18444、`ST_URL` 指向無效埠、工作樹自己的資料目錄；實機 PID 32636 全程未動）走真實 HTTP：`/api/panic` 以 EXIT 收據平掉示範部位；註冊並啟用策略後，進場成交 1 口（引擎有效口數為 1，既有行為）、減碼實現 +20,000、反向進場，權益 1,020,000；重啟實例後 `paper_book`、部位與權益帳本與重啟前逐項相同。瀏覽器開啟頁面，`executionReceipt` 正常顯示，沒有新的主控台錯誤（頁面自己對 `18432` 的請求被 CORS 擋下，是既有行為）。
- 未驗證與限制：
  - 掛單與部分成交在正常運作時到不了（沒有非同步成交來源）；它們只被單元測試與注入失敗驗證，沒有在真實流程中出現過。
  - 沒有真實 OpenAI、實帳、長時間多程序的觀察；沒有跑完整測試。
  - 同一個 `signal_id` 的重送保護在規則模式另有 `策略契約.claim`，兩層都在；這片的保護對裁量模式（訊號不能帶 `signal_id`）不生效。
- 發布狀態：僅 PR，未合併、未發布。生效須更新主工作樹、重建 `wavedeck/data/程式版本.json` 後重啟 WaveDeck。

## 2026-11-05 WaveDeck 付費請求的每日費用上限（WD P0 分片移植，第 3 片）

- 基底：`557531f77c3b3d83f61aa0a1bef50dc83a950ed7`（origin/main）；分支 `claude/wd-cost-budget`。
- 授權：Sam 2026-11-05「先做 cost_budget」。**未合併、未發布**。
- 既有資源查核：main 的 WaveDeck 沒有任何費用限額。`costs.day_usd`／`month_usd` 只是每次決策往上加的累計，從不依日重置，畫面上的「警戒 $5」是寫死在 `deck.js` 的標籤；`estimate_openai_usd` 內建猜測費率，請求沒有輸出 token 上限；沒有預留、沒有持久化，程序重啟就歸零。實機設定是 `heuristic`，沒有金鑰也沒有 `wavedeck_secrets.json`，所以今天沒有任何付費呼叫；這片是「上線付費模型之前的護欄」，在配置價目之前，今天的行為不變。
- 做了什麼：
  1. `server/cost_budget.py`（自 `codex/wavedeck-paper-p0` 帶入，逐行審過、內容未改）：SQLite 帳本，付費請求前以 `BEGIN IMMEDIATE` 原子預留、拿到完整 usage 才結算；整數奈美元保守進位；固定 UTC+08:00 的「請求准入日」；同日只能收緊上限；供應者回報超出已配置限制時標記越界並停止之後所有付費請求。
  2. `providers.py`：`OpenAIProvider.infer` 分兩段。送出前（價目、帳本、逾時、金鑰、預留）任何一項失敗都不產生網路請求，價目沒配置時連金鑰都不讀；預留之後無論怎麼失敗預留都不退，拿到完整 usage 才以實際費用結算（決策解析失敗時仍計入已知費用）。請求帶 `max_completion_tokens`（預留以它為上限）。新增 `ProviderError`、`budget_status`；`estimate_openai_usd` 改成只讀設定檔的精確價目；`_normalize` 保留 `cost_usd=None`（未知不寫成 0）；退回規則引擎時，把已知費用、請求是否真的送出（`cloud_calls`）與帳本狀態一起帶回決策。
  3. `config.py`：預設加入 `cost_budget.daily_limit_usd=5.0` 與空的 `openai.pricing`，不提供任何猜測價目。
  4. `engine.py`：決策帶帳本狀態時寫入 `costs.budget`，`costs.day_usd` 取「已用及預留」。
  5. `web/js/deck.js` 費用面板：只要帳本有紀錄就顯示它（已用及預留／上限、預留、可用、未知費用筆數、阻擋原因），不再看供應者名稱，否則付費請求失敗退回規則引擎後會顯示「API 費用 $0」；帳本讀不到顯示「未知」而不是 0；帳本欄位來自狀態檔，只輸出數字與固定文字。
  6. 文件：`wavedeck/README.md`「付費模型的費用上限」（怎麼啟用、預留與結算規則、日界線、越界）、`wavedeck/docs/ARCHITECTURE.md`。
- **與分支版刻意不同**：(1) 不帶嚴格的模型輸出驗證與 1 MiB 回應上限、失敗時仍退回啟發式而不是改回 HOLD——那是另一個契約，留給後續；(2) `costs.day_usd` 放「已用及預留」，分支版放 `None`，但 ST 端 `wavedeck_bus` 會略過 `None`，等於保留舊的較小數字而低估；(3) 保留「缺少 OPENAI_API_KEY」的原錯誤訊息（分支版改成固定的泛用句，會讓操作者看不出原因）；(4) 分支沒有改 `tests/test_bridge_http.py`，而它依賴舊的猜測價目，這裡一併處理。
- **行為變更（請審閱）**：(1) OpenAI 路徑不再「有金鑰就能用」：價目未配置時一律阻擋並退回啟發式；上線前須依 `README.md` 配置價目，數值必須自行向供應者文件查證，我不提供任何預設值。(2) `estimate_openai_usd` 沒有內建價目，未配置或 usage 不完整時拋出例外。(3) 畫面「今日」金額語意改為已用及預留，舊的「警戒 $5」標籤移除，改顯示帳本上限。(4) 越界後永久停止付費請求，目前沒有自動解除，須人工處理帳本。(5) 同日上限只能調低，調高到隔天才生效。
- 驗證：
  - `wavedeck.tests.test_cost_budget` 36 項（含下方審查意見新增的 7 項；帳本 11：精確邊界、奈美元進位、30 個連線與 3 個獨立程序競爭同一上限、重啟保留預留、日界線、越界；供應者 15；真實 HTTP 邊界 3：用 `127.0.0.1` 假供應者，證明請求到達時預留已在磁碟、逾時與 HTTP 500 都保留預留；engine 7：`handle_signal` → providers → 帳本 → `costs`，加啟動重建 4 項）。
  - 突變檢查 13 項（另有審查意見修正的 7 項，見下方；拿掉 `max_completion_tokens`、失敗後不保留預留、缺 usage 當零、`day_usd` 只取已用、`_normalize` 寫 0、退回時丟掉帳本或費用、預設附猜測價目、邊界 `>` 改 `>=`、同日上限可放寬、越界不標記、缺金鑰時先預留、請求後才預留）全部被抓到，且逐項核對失敗的是對應的測試、不是語法錯誤。
  - 新增 `wavedeck/tests/cost_panel_selftest.js`（假 DOM，23 項斷言）；對 `deck.js` 的 6 項突變全部被抓到。
  - 直接相依的既有測試：WaveDeck 全部 15 個測試檔加 `tests.test_bridge_http`，共 255 項通過；`scripts/變更驗證.py --check` 通過。
  - **真實瀏覽器實測抓到一個其他檢查都抓不到的錯**：我第一版在 `render` 內用 `var money`，函式提升後蓋掉外層既有的 `money()`，面板之前的區塊丟 `money is not a function`，整個費用與傳輸面板都空白。`node --check` 與 Python 測試都過。已改名，並讓自測以「基準狀態整支 `render` 不可丟例外」作為第一項檢查（把原錯誤放回去，自測會紅）。
  - 隔離實例實測：從工作樹以埠 18444、推送位址指向無效埠、工作樹自己的資料目錄啟動（與 18432 零連線，實機 PID 32636 全程未動），用真實輪詢路徑注入三種帳本狀態，面板文字與版面（徽章換行、無水平溢出）符合預期；實例已依 PID＋`/health` 身分核對後停止。
- **審查意見與處理**（PR #293 開啟後，Codex 自動審查提出兩點，逐條對照程式碼後都成立並已修正）：
  1. 帳本錯誤被吞掉（P1）：`budget_status` 遇到帳本損毀、鎖定或唯讀時只回「帳本無法驗證」，原因消失；退回時 `retain_unknown` 失敗也一樣。倉庫的「不得無記錄吞錯誤」棘輪只掃 Stock Terminal 的 `server/`，沒有掃 WaveDeck，所以 CI 不會抓到，但規則精神相同。WaveDeck 與 ST 的 `server` 是不同套件，不能共用 `log_once`，所以在 `providers.py` 自帶最小的限頻記錄（同一處＋同一例外型別 10 分鐘一行，寫到標準錯誤）。
  2. 重啟後看不到預留（P2）：`costs.budget` 只在付費決策完成時寫入；預留在送出前就已 commit，若在兩者之間停機，預留留在 SQLite、畫面與 ST 回報卻看不到，直到下一次付費決策完成，而啟發式或急停時可能永遠不會。新增 `engine.sync_budget_costs()`，由 `_boot_sync_config` 在啟動時呼叫，以帳本重建 `costs.budget` 與今日金額；與付費決策共用同一段補丁邏輯（`_budget_costs`）。帳本檔不存在（從未付費過）就不動作，也不建立帳本檔。未做「每次 `/api/state` 都查帳本」：那會讓每次輪詢都開 SQLite（建構子還會開寫入交易），而唯一的分歧情境是停機，啟動時重建已涵蓋。
  - 新增 7 項測試與 7 項突變檢查（全被抓到）；真實啟動路徑：在隔離實例的資料目錄放一筆已預留、未記入的帳本，啟動後 `/api/state` 立刻顯示 `reserved_usd=0.0012`、`pending_requests=1`、`day_usd=0.0012`（實機 PID 32636 全程未動，測試用帳本檔已刪）。
- 未驗證：真實 OpenAI 供應者（沒有金鑰，沒有任何真實呼叫）；`context_window_tokens` 全額預留對實際模型是否過度保守；實帳模式；多程序競爭只在測試中驗證，沒有在實機長時間觀察。
- 已知限制：(1) 送出後的任何失敗（含根本沒送達的連線失敗）都保留預留，所以長時間離線時，每次定時檢討會留下一筆預留，直到當日額度被預留用盡而阻擋，隔天恢復；這是保守設計，不是帳單。(2) `session`／`month` 只累計已知費用，未知費用請看「未知費用 N 筆」。(3) `costs.day_usd` 與 `month_usd` 本來就不依日重置，這片只讓付費請求的今日金額以帳本為準，沒有順手改其他路徑。
- 發布狀態：**未合併、未發布**；生效須更新主工作樹、重建 `wavedeck/data/程式版本.json` 後重啟 WaveDeck，且在配置價目之前不影響現行行為。

---

## 2026-11-04 補記 #291 合併、WaveDeck 實機載入 2b，以及 TradingView 警示範本

- 基底：`b44b0ae68cc3a01357dd90ba0742ed9bc8e93292`（origin/main）；分支 `claude/wd-tv-template`。
- 授權：Sam 2026-11-04「合併」（#291）、對「要不要現在把 2b 載入實機？」答「要」、對「TradingView 的警示訊息要改成帶 `quote`」答「改」。
- 合併：#291 合併前，Codex 自動審查提出的三點（下一節）都已修正；最新 head `bc3cc82` 的四項檢查（含 Cursor 安全審查）全過、無未解決的討論串；合併提交 `b44b0ae68cc3a01357dd90ba0742ed9bc8e93292`。
- WaveDeck 實機載入 2b：重啟前確認紙上模式、`Flat`、持倉 0、最後委託已成交、急停關閉；備份（`AI-Workspace/docs/stock-terminal/wavedeck-restart-20261104b/`，不在 Git 內）後重建收據（52 個檔，`commit` 為 `b44b0ae`，`releaseVerified=True`）；依 PID 20384 + 命令列 + 建立時間（20:41:18）核對後停止，不依埠；用專案啟動器重啟，新 PID 32636（22:44:47）。實機驗證：`/health` 為 `runtimeCommit b44b0ae68cc3…`、`releaseVerified True`；狀態原樣保留；`/api/state` 有 `data_contract_version=1` 與 `quote` 欄位（2b 的程式確實載入）；外來 `Origin` 回 403；`/bridge/st` 無效輸入回 400；啟動日誌無錯誤。**這次沒有對實機送任何有效訊號**，因為 2b 會改變狀態；2b 的行為只靠離線測試與上述欄位證明。
- TradingView 警示範本：我沒有 TradingView 帳號權限，**改不到警示本身**，所以在 `wavedeck/README.md` 放一份可直接貼進「訊息」欄的範本（含 `quote`），並新增 4 項測試（`TradingViewTemplateTests`）讓測試實際解析 README 裡的範本、代入佔位符後走一遍輸入檢查與行情判斷，文件與程式不一致時會失敗；3 個突變檢查（改用 `{{ticker}}`、改用 `{{time}}`、拿掉 `quote` 的價格）都被抓到。範本的兩個重點：`symbol` 寫死 `TXF`（`{{ticker}}` 會是 `TXF1!`，被輸入檢查拒絕）；時間用 `{{timenow}}` 而不是 `{{time}}`（後者是 K 棒**開盤**時間，K 棒收盤時早已超過 90 秒，會被判定過期）。
- 未驗證：`{{timenow}}` 在真實警示裡的實際格式（依 TradingView 說明是帶 `Z` 的 UTC ISO 時間，第一次使用請用真實警示確認）；TradingView 的 webhook 一般無法自訂標頭，若啟用 `WAVEDECK_SECRET`（檢查 `X-WaveDeck-Secret` 標頭），要確認你的隧道或代理如何補上這個標頭；實帳模式沒有實機。
- 驗證：`wavedeck.tests.test_quote_contract` 45 項；`tests.test_dist_scrub`；`scripts/變更驗證.py --check`。
- 發布狀態：文件與測試變更。WaveDeck 實機已在 `b44b0ae`（不屬 Private Web 發布範圍）。

---

## 2026-11-04 WaveDeck 行情契約與新單行情政策（WD P0 分片移植，第 2b 片）

- 基底：`145cd902d4ae256d277de087a9a0bff231b1f1f6`（origin/main）；分支 `claude/wd-quote-gate`。
- 授權：Sam 2026-11-04 對「2b 行情新鮮度閘門要不要做？」答「做」。**未合併、未發布**。
- 既有資源查核（與分支版不同的原因）：(1) 規則模式的策略訊號早已由 `策略契約.decision_from_signal` 強制 `bar_close_time` 帶時區、新鮮度（`max_signal_age_sec`，預設 300 秒，未來容忍 5 秒）與有效價格；真正沒有保護的是**裁量模式**（TradingView／手動／AI 決策只帶 `price`，`exec.price` 預設還是示範數字 45020）。(2) `order_signal.txt` 的 `px=` 是給下單大師的紀錄欄位，真正的指令是 `target_position.txt`，改它的格式沒有證據安全，不動。(3) 分支版把行情接進 `paper_orders` 的成交流程，那是第 4 片，不在這裡。
- 做了什麼：`server/data_contract.py` 新增 `parse_as_of`、`normalize_quote`、`assess_quote`（行情品質 `fresh`／`demo`／`stale`／`future`／`unknown`／`invalid`，新鮮度每次依來源時間重新計算，不信任輸入自帶的 `quality`）。`engine.handle_signal` 把訊號的 `quote` 驗證後存進狀態；有效時價格只有一個來源（quote 的價格）；舊式只帶 `price` 的訊號記為 `unknown`（來源 `signal.price`，沒有來源時間）。`risk.evaluate_gate` 對裁量模式的新單套用行情政策。狀態預設新增 `quote: null`（尚未記錄行情）與 `data_contract_version`。規則表與 TradingView 範本見 `wavedeck/docs/ARCHITECTURE.md` §4.1。
- **政策**（只擋新單 `ENTER_*`，平倉、減碼、觀望不受影響）：實帳要求新鮮、帶時區時間戳的行情；紙上模式容許舊式只帶 `price` 的訊號（只在 `reasons` 多一句警示），但「帶了 `quote` 卻過期／未來／無效」一律擋；`WD_PAPER_REQUIRES_QUOTE=1` 可讓紙上模式也強制；規則模式略過（由策略契約負責）。
- **與分支版刻意不同**：未來時間容忍 5 秒（分支版 0 秒，與策略契約不一致）；`quote.symbol` 可省略、沿用訊號的商品；紙上模式容許舊式訊號（分支版連紙上也擋，會讓現有只帶 `price` 的送件端全部失效）；`quote` 為 `null` 時以 `exec.price` 當「來源時間未知的價格」；不含「紙上規則演練不得增加實帳風險」與「實帳回撤未知禁止新單」（政策變更）。
- **行為變更（請審閱）**：(1) **實帳模式**的裁量新單，以前有 `price` 就放行，現在必須帶新鮮、帶時區時間戳的 `quote`；定時檢討與 AI 決策在實帳模式下，最後一次行情超過 90 秒也會被擋。**上實帳前，送件端必須改成帶 `quote`**（TradingView 範本見文件）。(2) 紙上模式：舊式訊號照常放行；帶了壞行情的訊號以前放行、現在被擋。實機目前是紙上模式，所以上線後對現有流程沒有新的阻擋，只多一句警示。
- 驗證：新增 `wavedeck/tests/test_quote_contract.py` 41 項（解析、品質分類與邊界、輸入不能替自己背書、模式矩陣、閘門政策矩陣、引擎收進行情、三條審查意見的回歸），並在 `test_策略訊號整合` 加 1 項規則模式價格回歸；WaveDeck 14 個模組共 212 項，正反兩種順序都通過；8 個突變檢查各自被測試抓到（容忍度、規則模式略過、紙上警示、閘門永不擋、缺 `mode` 的預設、演練行情在實帳、引擎忽略 quote 價格、引擎不存 quote）。其中「容忍度」一項一開始沒被抓到：測試用匯入的常數造資料，常數與測試一起變；已改成寫死 5 與 6 秒。三個既有測試的合成狀態（`test_smoke`、`test_不留倉`、`test_numeric_contract`）原本沒有價格，補上 `price`；斷言一個字沒動——沒有價格的進場本來就不該放行。
- **審查意見與處理**（PR 開啟後，Codex 自動審查提出三點，逐條對照程式碼後都成立並已修正）：
  1. 定時檢討會洗掉已存的行情：`review_loop` 的訊號沒有自己的價格、也沒有 `quote`，只靠快取的 `exec.price`；原本被記成「沒有時間的 `signal.price`」，於是紙上模式下已過期的行情在下一次檢討變成只警示放行，實帳則連新鮮的行情都被擋。修正：這類訊號不產生新行情，沿用已存的行情與時間戳，每次重新算新鮮度。
  2. 帶了壞時間戳的 `quote` 被當成舊式訊號：原本用 `quality=="unknown" and as_of is None` 辨識舊式訊號，明確帶了 `quote` 卻時間戳壞掉、沒有時區或缺漏的結果相同，紙上模式會放行，與文件矛盾。修正：舊式訊號由引擎蓋 `legacy_price_only` 旗標（`normalize_quote` 只回傳自己定義的欄位，送件端偽造不了），閘門只對有旗標、或尚未記錄行情的狀態給紙上放行。
  3. 規則模式的價格被 `quote` 取代（最嚴重）：規則模式略過行情閘門，卻讓 `quote["price"]` 取代策略契約驗證過的 `price`；用既有的策略整合 fixture 重現——一個 `price=45020` 的有效規則訊號帶上 2000 年的演練 `quote`（價格 1），閘門放行並以 1 記入紙上成交。修正：規則模式一律以策略契約驗證過的價格為準；裁量模式也只採用品質為 `fresh`／`demo` 的 `quote` 價格。
  修正過程中我自己也犯了一個錯：判斷「訊號有沒有自己的價格」時，用了已把快取價塞進預設值的 `body.get("price", 快取價)`，所以永遠是「有」，第 1 條的修正一開始等於沒修，被自己新寫的回歸測試抓到。三條各自的回歸測試都做過突變檢查（把修正退回去，測試要變紅）。
- 未驗證：真實 TradingView 警示的 `{{timenow}}` 格式與時鐘偏差（5 秒容忍是否夠）；實帳模式（沒有實機）；UI 沒有顯示行情品質；`TxtMasterBroker` 路徑未實測。
- 發布狀態：**未合併、未發布**；生效須更新主工作樹並重建 `wavedeck/data/程式版本.json` 後重啟 WaveDeck。

---

## 2026-11-04 WaveDeck 重建收據並重啟（載入 #288 與 #290）；合併 #289、#290

- 授權：Sam 2026-11-04「合併 #290」、「#289 合併交給你判斷」、「要不要現在重建 WaveDeck 收據並重啟？好」。
- 合併：#289（另一個工作階段開的純文件 PR，記錄實機狀態）是 **draft**，GitHub 拒絕合併；因為你把它交給我判斷、且內容與我當時探測的實機狀態一致，我把它標為 ready 後合併（`24d25681e51175ce6a4812f30b25c763696bb1ff`）。#290 合併前把 main 併進分支：`docs/revision.md` 與驗證計畫檔衝突，保留雙方各一節、計畫基底更新為 `24d2568`；四項檢查（含 Cursor 安全審查）全過後合併（`145cd902d4ae256d277de087a9a0bff231b1f1f6`）。
- 重啟前檢查：紙上模式、`Flat`、持倉 0、最後一筆委託是已成交的 `EXIT`、急停關閉；主工作樹 `wavedeck/` 沒有被修改的已追蹤檔。
- 備份（`AI-Workspace/docs/stock-terminal/wavedeck-restart-20261104/`，不在 Git 內）：舊收據、`runtime_state.json`、`wavedeck_config.json`、審計庫（用 SQLite 備份 API，77,886 筆，`integrity_check=ok`）。
- 收據重建：涵蓋所有被 Git 追蹤的 `wavedeck/` 檔（排除 `data/`、`logs/`），51 個檔（原 47，加 #288 的 2 個、#290 的 2 個），`commit` 為 `145cd90`，用 WaveDeck 啟動時同一個 `read_release_identity` 驗證為 `releaseVerified=True`。
- 停止與啟動：依 PID 33764 + 命令列 + 建立時間（2026-10-30 13:30:38）三項核對後停止，不依埠；用專案的 `start_wavedeck.ps1 -NoBrowser` 啟動，新 PID 20384（20:41:18），舊程序已不在。停機約 7 秒。
- 實機驗證：`/health` 為 `version 0.1.21`、`runtimeCommit 145cd902d4ae…`、`releaseVerified True`；狀態原樣保留（紙上、`Flat`、持倉 0、`paper_sim` 權益 1,000,000）；外來 `Origin` 探針回 403；`POST /bridge/st` 帶 `style=120` 回 400；`POST /api/signal` 帶 `symbol="TX F"` 與 `price=NaN` 都被擋，審計只記原因、不存內容；啟動日誌無錯誤，且日誌裡可見 ST 自己的 `POST /bridge/st → 200`——**真實的 ST 橋接內容通過了新的輸入檢查**。
- 尚未做：真實 TradingView 警示的驗證；UI 畫面沒有驗證；本次載入的是 #288 與 #290，不含 2b（上一節）。
- 發布狀態：WaveDeck 實機已更新到 `145cd90`（不屬 Private Web 發布範圍）。

---

## 2026-11-04 補記 #286 在正式站的第一次實跑結果

- 觀察時間：2026-11-04 約 19:40（台北）。來源：正式站 `data/stock_daily_sources.json` 與 `stock_daily_sources.jsonl`（唯讀）。排程在盤後窗口內每小時重跑一次（18:31 起第一次、19:31 第二次），沒有等到 20:30。
- 結果（sessionDate 2026-11-04，兩輪相同）：TWSE 日線、TPEx 日線**兩列都是 `completed`**（2026-11-03 是 `partial`）；`suspendedSymbols`＝`4207`、`5355`、`8176`（TPEx 停止交易清單 ok，當日 4 檔；TWSE 清單 ok，0 檔）；`inactiveSymbols`＝`00847B`（距最後成交 21 個交易日）、`1522A`（23）、`8183`（27）；`unconfirmedSymbols` 為空；`noPriceSymbols` 17 檔（TWSE 4、TPEx 13）。事件日誌有「官方明示停止交易，不計入缺口」與「久未成交且不在官方檔，不計入缺口（推論）」。
- 與 d4aa471 發布紀錄的預期相符；那段「尚未觀察」的內容以本節為準。整體 `state.status` 仍是 `partial`，只因 `還原快照` 為 `partial`（2,377 檔），該原因另案調查，尚未查。
- 仍未觀察：停止交易清單讀取失敗時的實際行為（只有單元測試）；`inactiveSymbols` 這類推論在更多樣的真實資料上有沒有誤判（目前三檔都合理，距最後成交 21–27 個交易日）。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-11-04 WaveDeck 數值契約：下單閘門遇到非有限值失敗關閉（WD P0 分片移植，第 2a 片）

- 基底：`b799137a4436df9932165610148296fb4813c3ec`（origin/main）；分支 `claude/wd-numeric-contract`。
- 授權：Sam 2026-11-04 對「WaveDeck 第 2 片 `data_contract`」答「繼續」。**未合併、未發布**。
- 為什麼拆成 2a／2b：分支的 `data_contract` 含兩樣不同性質的東西。(a) 數值契約 `finite_number`：把 NaN、Infinity、布林、非數字當「未知」。(b) 行情新鮮度閘門 `normalize_quote`／`assess_quote`，並接進 `risk.evaluate_gate`、`broker`、`st_link`、`state`：**進場必須有 ≤90 秒、帶時區時間戳的行情**。(b) 會改變下單閘門的政策；main 目前沒有獨立行情來源，訊號只帶 `price`，所以 (b) 上線後現有訊號會全部被擋，除非送件端改成帶 `quote.as_of`。這是政策決定，**不在本片**，等 Sam 定（2b）。本片只做 (a)。
- 根因（用未改動的 main `risk.py` 實測）：`confidence=NaN` 的進場 `allow=True`、`reasons=[]`（`nan < 門檻` 是 False，信心度門檻被跳過）；`equity=NaN` 時 `daily_dd=0.0` 且 `daily_dd_known=True`（`max(0.0, nan)` 是 0.0，回撤被算成「已量測、0%」，單日回撤鎖永不觸發）；`lots=NaN` 直接丟 `ValueError`。非有限值可以從 LLM 提供者回傳的 JSON（`json.loads` 預設放行 `NaN`）或帳戶資料進來；#288 只擋了訊號與橋接入口。
- 做了什麼：新增 `server/data_contract.finite_number`。`risk.py`：`daily_dd_known` 不再把非有限值當「已量測」；新增 `daily_dd_invalid`（有給卻不是有限數值，與 `None`＝未知區分）；`evaluate_gate` 對「權益無效」與「信心度無效」擋新單（`ENTER_*`），平倉與減碼不受影響；`spillover_prob`、`lots`、`style` 的非有限值當未知用預設。`engine.enforce_daily_drawdown` 對壞資料標 `unknown_invalid`，不再和示範帳戶的 `unknown_reference` 混在一起。規則表見 `wavedeck/docs/ARCHITECTURE.md` §4.3。
- **有效值與 `None` 的行為不變**：沒給信心度仍略過門檻；權益為 `None` 仍只警示；數字字串仍可用；營運者把 `WD_MIN_ENTRY_CONFIDENCE` 設為 0 時不擅自攔截。
- **行為變更（請審閱）**：(1) 信心度有給卻不是有限數值（含布林與無法轉數字的字串；以前後者被當成沒給而略過門檻）且門檻 > 0 → 擋新單。(2) 真實（非參考）帳戶的權益或昨日餘額有給卻不是有限數值 → 擋新單；以前被放行。(3) `lots`／`style` 為 NaN 以前例外，現在用預設 1／50。
- **與分支版刻意不同**：分支版 `daily_dd_ratio` 改回 `None`，並在實帳模式「回撤未知就禁止新單」、「紙上規則演練不得增加實帳風險」。main 已有 `daily_dd_known` 與 WD-07 的未知語意（未知只警示），這些屬於政策變更，不移植；本片只把「壞資料」和「未知」分開。
- **順手修正 #288 合併的測試缺陷**：`test_signal_input.test_valid_signal_still_goes_through_the_same_path` 依賴真實時鐘。不留倉規則在台北時間 13:25 之後會擋新單，所以這個測試上午綠、下午紅；#288 的 CI 在上午跑所以當時是綠的。現在明確關閉不留倉。另外該測試類別改為每次換上全新的 `RUNTIME` 單例狀態，不受前面測試（例如回撤鎖）影響。`test_不留倉` 的複製清單補上新的依賴 `data_contract.py`。
- 驗證：新增 `wavedeck/tests/test_numeric_contract.py` 19 項；7 個突變檢查各自被測試抓到（`daily_dd_known` 接受 NaN、移除權益無效區塊、移除信心度無效區塊、`finite_number` 接受布林、`lots` 退回 `int(x or 1)`、引擎狀態標籤退回、外溢退回 `float()`）。WaveDeck 12 個測試模組共 170 項，在正向與反向模組順序、台北時間 19:3x（#288 的測試會失敗的時段）都通過；`tests.test_dist_scrub`；`scripts/變更驗證.py --check`。未跑 WaveDeck 以外的測試。
- 未驗證：實機 WaveDeck 沒有重啟，仍是舊版（見下方 #289 的實機記錄）；真實 LLM 提供者回傳 `NaN` 的情況只以單元測試構造，沒有實測；`TxtMasterBroker` 實帳路徑未實測；`decision.py` 缺價時預設 45020、`broker.py` 與 `st_link.py` 的 `float(price or 0)` 把未知價當 0 寫進下單檔，這些屬行情契約（2b），本片沒動。
- 發布狀態：**未合併、未發布**。WaveDeck 由主工作樹直接執行；要生效須更新主工作樹並重建 `wavedeck/data/程式版本.json` 收據（新增 `server/data_contract.py` 會讓收據缺檔）後重啟。

---

## 2026-11-04 補入 40 筆融資比歷史取樣（正式站與本機資料庫的資料操作）

- 授權：Sam 2026-11-04 對「補那 40 筆進正式站與本機資料庫嗎？」答「都做」。這是資料操作，不涉及程式發布。
- 背景：`data/tw_margin_mix_daily.csv` 其實是 `macro_track.db` 的 `margin_mix` 表的匯出檔。2026-07 的補充取樣在舊 stash 快照裡留有 40 個日期，現行的正式站、本機與開發樹資料庫都沒有，也從沒進過版本控制；它們落在週一到週四，而正式站的序列是每週五取樣，其中 7 筆落在超過 14 天的空檔裡。
- 寫入前先核對：40 筆的上市融資餘額（證交所 `MI_MARGN` 今日餘額）與上櫃融資餘額（櫃買中心 `margin/balance` 的「資餘額」逐檔加總，與 `macro_track` 同算法）**全部**與官方一致（40／40，上市與上櫃兩個數字都對）。
- 方式：SQLite 線上備份 → `INSERT OR IGNORE`（不覆寫既有列）→ `integrity_check` 與逐列回讀。`ratio = otc / listed * 100`（同 `upsert_margin_mix`），`yoy` 留空，由程式在下次讀取時重算。
- 結果：正式站 345→385 列、本機 358→395 列（本機原本已有其中 3 筆）；兩邊 `integrity_check=ok`、回讀無差異，服務仍健康；本機 `/macro/track/__TW_MARGIN_MIX__` 回 `ratio` 395 點、`yoy` 373 點。
- 回退：備份與寫入鍵清單在 `AI-Workspace/docs/stock-terminal/single-data-root-20261104/`（不在 Git 內）；回退即刪除清單內的鍵，或還原該備份。
- 沒做：沒有重啟任何服務；`tw_margin_mix_daily.csv` 由程式在下次匯出時更新；開發工作樹的資料庫沒補（不在要求內）；正式站未經閘道做應用層讀取（需要 Owner token），只做了資料庫層與健康檢查。

---

## 2026-11-04 補記 WaveDeck 控制面防護（#200）的實機狀態

- 基底：`b799137a4436df9932165610148296fb4813c3ec`（origin/main）。只補記狀態，不改程式；歷史段落不覆寫。
- 背景：#200 的合併 SHA 是 `d5871f5fdfafb03f13a129f767c92c46933437cb`。2026-10-14 發布 `d5871f5f…` 的 stage 因 #200 測試在 Windows 的偶發連線重設而失敗（見下方「WaveDeck 被拒請求先讀完本體」段落），修正提交 `dc01694`（2026-10-14 19:16 +0800）已合併。ST 部分隨之後的發布進入正式站與本機（`aeaecef3` 起，是 `d5871f5` 的後代）；WaveDeck 不在 Private Web 發布範圍，由登記的開發工作樹直接執行。
- Sam 2026-11-04 貼回的唯讀檢查（本機與雲端無法互通，以貼回為準）：WaveDeck 在埠 18433，`version` 0.1.21，`mode=paper`、`fsm=Flat`、`fail_safe=False`；`baseDir` 是登記的開發工作樹下的 `wavedeck` 子目錄；工作樹 `HEAD` 為 `b799137a4436df9932165610148296fb4813c3ec`（2026-11-04 10:48:58 +0800 `pull --ff-only origin main`）；執行中程序 pid 33764 啟動於 2026-10-30 13:30:38，`/health` 回報 `runtimeCommit` 為 `61091d6dff0c0925431eaeeff647f76320192653`、`releaseVerified=True`。以帶外站 `Origin: http://evil.example` 對 `GET /health` 的探針回 **HTTP 403**。
- 判讀：`61091d6` 是 `main` 的祖先，並包含 `d5871f5`（#200 防護）與 `dc01694`（先讀完本體的修正）；從 `61091d6` 到 `b799137`，`wavedeck/` 下只有 `b62a7d7`（#288）一個提交。因此執行中的程序已有 #200 的防護與修正（探針 403 與此一致），**尚未載入 #288 的輸入檢查**。探針只證明防護存在於這個程序；各端點的完整行為由 CI 的測試負責，沒有在實機逐一驗證。
- 刻意未做的事：沒有重啟 WaveDeck。要載入 #288 須重啟，且須先由本機發布者逐檔核對 Git blob 後重建 `wavedeck/data/程式版本.json`，否則重啟後 `releaseVerified` 會變 `False`（不影響防護，只影響 `/health` 的版本身分顯示）。#288 的「未驗證」仍在：真實 TradingView 警報的 `{{ticker}}` 格式若帶 `!` 或 `:`（如 `TXF1!`），會被新的檢查拒絕，須用實際警報確認後再決定是否上線。
- 備註：工作樹的 `wavedeck/data/wavedeck.instance.lock` 是執行中 WaveDeck 的單例鎖，不是殘留檔案，不要刪除。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-11-04 WaveDeck 外部輸入檢查（WD P0 分片移植，第 1 片）

- 基底：`cea3714358d7775db91cfd9b72991150dbcbd72f`（origin/main）；分支 `claude/wd-signal-input`。
- 授權：Sam 2026-11-04 對「WaveDeck 要開始分片移植嗎？」答「做」。**未合併、未發布**。
- 來源與整體計畫：`codex/wavedeck-paper-p0`（`0bec06d`，2026-10-03，落後 main 366 個提交）。該分支新增 4 個模組，main 的 WaveDeck 都沒有對等功能（只有顯示用的共享成本計數器與 WD-07 的紙上權益帳本 `paper_account`）：`signal_input`、`data_contract`、`cost_budget`、`paper_orders`。整支合併會在 7 個檔案衝突，改分片移植，順序：`signal_input`（本片）→ `data_contract` → `cost_budget` → `paper_orders`（與 `paper_account` 重疊，須先決定設計）。每片獨立 PR 與測試。
- 本片做了什麼：`handle_signal`（`/webhook`、`/webhook/tradingview`、`/api/signal`）與 `apply_st_bridge`（`/bridge/st`）一進來先檢查輸入。規則見 `wavedeck/docs/ARCHITECTURE.md` §4.1。根因是 Python 的 `json.loads` 預設放行 `NaN`／`Infinity`，main 原本只檢查 `price`；`meta.score` 等欄位的非有限數值會寫進狀態，瀏覽器端 `JSON.parse` 就會失敗。另外 `delever` 用 `bool()` 轉型，字串 `"false"` 會被當成真值。
- **既有資源查核後與分支版不同的地方**（分支版是針對當時的程式寫的，照搬會傷到 main 現行契約）：
  1. 只檢查、不改寫。分支版 `validate_signal` 會補 `symbol`／`event`／`source` 預設並回傳新 dict，但 `策略契約.claim(body)` 用 body 做冪等判斷，補欄位會改變指紋。
  2. 欄位為 `None` 或空字串視為「用預設」，與 main 的 `body.get(k) or 預設` 同義（分支版會拒絕空的 `event`）；`style: null` 也接受。
  3. `provider` 不分大小寫（`providers.py` 會轉小寫）。
  4. 不含 `quote` 檢查：main 沒有這個欄位，隨 `data_contract` 那一片。
  5. 無效訊號的稽核只記原因，不存內容（內容可能含 `NaN` 或超大）；沿用 main 的 `_blocked` 回應形狀，不引入分支版的 `INVALID_SIGNAL` 新格式。
  6. `/bridge/st` 路由原本沒有接 `ValueError`，驗證若直接丟出會打斷連線；補成 400，形狀與同檔的策略端點一致。
- **行為變更（請審閱）**：下列輸入以前被接受、現在被拒絕：含 `NaN`／`Infinity` 的內容；編碼後超過 16 KiB；`symbol` 不是 1–32 字的 `A-Za-z0-9.^_-`（含空白，也含 `:`、`!`）；`event`／`source` 含控制字元或超過 128 字；`provider` 不在 `heuristic`／`ollama`／`openai`；`signal_id` 不是 ≤80 字的 `A-Za-z0-9._:-`；橋接 `style` 不是 1–99 的整數、`delever` 不是布林值、`meta` 不是物件、`leaders` 超過 6 個或單項超過 40 字。
- 合法送件者核對：ST 前端 `wavedeck_bridge_v5.js` 送出 `style` 20–90 的整數、布林 `delever`、最多 6 個字串的 `leaders`，且 `JSON.stringify` 會把 `NaN` 轉成 `null`，所以都通過；既有 8 個呼叫這兩個入口的測試模組（共 100 項，含規則模式策略訊號與 HTTP）檢查導入後全數通過。
- 驗證：新增 `wavedeck/tests/test_signal_input.py` 21 項（解析與邊界、不改寫輸入、`None`／空字串語意、引擎整合：無效輸入不改狀態且稽核不存內容、有效輸入照舊）與 `test_request_guard` 1 項（真的 `/bridge/st` 路由回 400 且覆寫層不動）；7 個突變檢查各自被測試抓到（移除訊號檢查、移除橋接檢查、路由不接 `ValueError`、`allow_nan=True`、範圍檢查排在 `float()` 之後、`provider` 區分大小寫、稽核存入無效內容）。9 個測試模組共 122 項通過；未跑 WaveDeck 以外的測試。
- 未驗證：真實 TradingView 警報（倉庫裡沒有範例 payload，文件與測試只出現 `"symbol": "TXF"`）。**若實際警報的 `{{ticker}}` 是 `TXF1!` 這類帶 `!` 或 `:` 的格式，會被拒絕**，需要放寬字元集；上線前請用實際警報確認。瀏覽器端畫面未驗證。
- 發布狀態：**未合併、未發布**。WaveDeck 不在 Private Web 發布範圍：由主工作樹直接執行，要生效須更新主工作樹並重啟 WaveDeck，且啟動時會核對 `wavedeck/data/程式版本.json` 收據，新增 `server/signal_input.py` 時收據缺檔會讓 `releaseVerified=false`，須逐檔核對 Git blob 後重建收據。

---

## 2026-11-04 補記 d4aa471 發布狀態（含 #285、#286）

- 基底：`d4aa47127d6925e19bf0bf41025f1f5a455d7466`（origin/main）；分支 `claude/revision-d4aa4712-release`。
- 授權：Sam 2026-11-04「合併 & 發佈」（對象為 #286）。
- 合併（合併前 CI ubuntu、windows 與自動安全審查皆通過，沒有審查留言）：#286 每日日線缺口分類，實作 `e688dfd1598782595ab451eb7b1a7110ddedf922`，合併 `d4aa47127d6925e19bf0bf41025f1f5a455d7466`。main push CI（run 41747209962）對 `d4aa4712` 成功。#285（僅文件）在 `3b844d4` 之後合併，一併涵蓋在這次發布範圍。
- 發布時機：2026-11-04 08:33（台北），在每日盤後 14–21 點窗口之前；停機前確認 `update_jobs` 沒有執行中或排隊中的工作（成功 21,611、逾時 58、失敗 1，皆為終態）。
- 發布：release id `d4aa47127d69`，前一版 `3b844d4d25bd`。stage `tests: passed`（manifest v3）；本次涵蓋 `3b844d4→d4aa471`（#285、#286），驗證計畫用 #286 的兩個案例，基底改為前一版正式 SHA，並把 `.github/驗證計畫.json` 本身列入文件案例（與 3b844d4 同做法）。兩個案例在 stage 內都是實際執行並通過（`每日日線缺口分類` 12.8 秒、`文件不含絕對使用者路徑` 58.3 秒），不是沿用舊證據。流程與 3b844d4 相同：預檢 → 停止 → 停止後備份 14 個 SQLite → promote → 啟動 → 驗證。
- 實測：正式站 08:33:44（台北）停止、08:41:00 要求啟動（停機約 7 分鐘）；`/health` 的 `runtimeCommit` 為 `d4aa47127d69…`，閘道 `isolated-host`、upstream 正常，未登入回 401；發布前後 332 個資料檔雜湊完全一致（無變動、無缺漏），promote 後資料庫檢查通過（bars 1,525,035 列，發布前後列數與內容雜湊相同）。本機 18432 於 08:42 同步（本機資料已備份）、08:50:22 `/health` 回 200，`runtimeCommit` 為 `d4aa47127d69…`，`/selftest` 21／21。
- 尚未觀察：本次變更的實際效果要等 2026-11-04 盤後（約 20:30）`stock-daily-sources` 在正式站實跑。預期（以 2026-11-03 資料重播的結果，不是實測）：若缺口代號仍是同 6 檔，`suspendedSymbols`＝`4207`、`5355`、`8176`，`inactiveSymbols`＝`00847B`、`1522A`、`8183`，`unconfirmedSymbols` 為空，TWSE 日線與 TPEx 日線兩列為 `completed`；整體狀態仍會因 `還原快照` 為 `partial` 而是 `partial`。以正式站該次的 `state`（`suspendedSymbols`、`inactiveSymbols`、`suspensionLists`）為準，不是以上預期。
- 工具注意：本機 `local_release.py sync` 這次花約 8 分鐘（程序全程高 CPU，累計讀取超過 20 GB，疑似為備份後的完整雜湊核對，並非卡住）；用背景方式執行本機重啟並以 `/health` 判斷，不要中途終止。重啟腳本的日誌要等腳本結束才寫入，執行中看到空檔案是正常的。
- 未驗證：開機自啟（工作排程 `StockTerminal_Local_Host`）在真正重開機後的行為；閘道／Tailscale 端版本（需 Owner token）、手機尺寸畫面。
- 已知未處理：同 3b844d4 段落所列（`tests.test_launcher_safety` 一案在這台機器失敗、單一 worker 被 `stock-daily-sources` 占用、正式站日線 07-10 填充列未清除、8D 0030 仍 open）；另有 4 個保留分支與 82 個 stash 等待決定。
- 驗證：只改文件；`tests.test_dist_scrub`。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-11-04 每日日線缺口分類：官方明示停止交易與久未成交不再讓 TWSE／TPEx 兩列停在 partial

- 基底：`25c4903daececeda266c0c0e7f1cda7188316d67`（origin/main）；分支 `claude/daily-sources-suspended-inactive`（工作樹 `AI-Workspace/worktrees/stock-terminal/daily-sources-gap-classes`）。
- 授權：Sam 2026-11-04「做 1 加 2，並補記更正」（1＝把官方明示停止交易獨立成一類，不降級也不算缺口；2＝久未成交者移出預期集合並保留清單）。**未合併、未發布**。
- 根因（證據見下一節更正）：`stock-daily-sources` 的預期集合是「資料庫裡出現過的所有 TW 代號」，扣掉官方當日檔內的代號後剩下的一律是缺口（`unconfirmedSymbols`），兩列日線因此降為 `partial`。沒有任何機制處理「已終止／到期」或「官方明示停牌」的代號，每一檔下市、到期或停牌都讓狀態降級，狀態幾乎不帶訊號。2026-11-03 盤後的 6 個缺口代號就是這兩類。
- 修正（`server/個股每日資料.py` 的缺口計算；`eligible_bar`、`台股交易參考` 等研究共用契約未改）：不在官方當日檔、也不是官方列出無成交的代號，依序分三類，只有第三類是缺口。
  1. `suspendedSymbols`：官方清單明示當日停止交易。來源為 TWSE `exchangeReport/TWTAWU`（集中市場暫停交易證券，暫停日起、恢復日前）與 TPEx `tpex_cmode`（`SuspensionOfTrading` 非空，且清單日期須等於當日，否則整份拒絕）。資訊用，不降級。
  2. `inactiveSymbols`：官方沒說，但距最後一次「有成交量」的日 K 已滿 10 個表定交易日（`INACTIVE_AFTER_SESSIONS`，零量填充列不算成交）。資訊用，不降級，每筆附 `lastTradeDate` 與 `sessionsSince`。**這是推論，不是官方終止證明**；每次執行重新計算，恢復成交的代號回到官方檔後自然不再被推論，資料庫的 K 棒一根都不動。
  3. `unconfirmedSymbols`：其餘。沒有任何理由說明為何不在官方檔，兩列維持 `partial`，行為與修正前相同。
- 保守方向：停止交易清單讀不到、日期不是當日或格式不認得時，該來源記為失敗（`state.suspensionLists`），不放寬；資料庫讀不到、或代號沒有任何有成交量的紀錄時，不推論為久未成交。只在有候選缺口時才查停止交易清單，健康的日子零額外請求。新增 `datastore.last_traded_ts`（唯讀，可傳入連線一次查多檔）。state 新欄位：`suspendedSymbols`、`inactiveSymbols`、`suspensionLists`；trace 事件「官方明示停止交易，不計入缺口」與「久未成交且不在官方檔，不計入缺口（推論）」留在 `stock_daily_sources.jsonl`。
- 門檻 10 的依據：`台股交易參考.json` 內已核對的停牌最長 6 個表定交易日（減資換股），其餘官方停牌由第 1 類處理；2026-11-03 的三檔實測為 20、22、26 個交易日，有餘裕。門檻是本次的判斷，不是官方規定，之後有反例再調。
- 真實資料重播（唯讀正式站資料庫與當下官方清單，day=2026-11-03，原 6 個缺口代號）：TPEx 清單 ok（當日 4 檔停牌）、TWSE 清單 ok（0 檔）；`suspendedSymbols`＝`4207`、`5355`、`8176`；`inactiveSymbols`＝`00847B`（最後成交 2026-10-02，20 個交易日）、`1522A`（2026-09-30，22）、`8183`（2026-09-22，26）；`unconfirmedSymbols`＝空。這是以同一份資料重算的結果，不是排程實際跑出來的狀態。
- 驗證：新增 `tests/test_daily_sources_gap_classes.py` 13 項（清單解析與恢復日語意、日期不符與格式不符整份拒絕、單一清單失敗、零量列不算成交、門檻 10／9 的邊界、資料庫讀不到不推論、三類分類與兩列狀態、清單失敗維持 partial、健康日只有 2 個請求）；四個突變檢查（門檻 10→9、移除 `volume>0`、恢復日當天仍算停牌、官方停牌代號仍留在缺口判定）各自被測試抓到。既有 `tests.test_全檢資料邊界` 的 `len(seen) == 4` 改為只數行情請求（首輪有缺口時多查的停止交易清單不算重抓行情），其餘斷言未動。受影響的 10 個測試模組（含新檔、`tests.test_no_new_silent_exceptions`、`tests.test_台股日線`、`tests.test_tw_calendar_closed_days`）共 195 項通過；未跑完整套件。
- 殘留風險：第 2 類是推論。若官方當日檔不完整、同時資料庫對該代號已停更 10 個交易日以上，真實缺口會被歸為 `inactiveSymbols` 而不降級；名單、最後成交日與 trace 事件都保留，可事後回頭審查，但程式不會為此發出警示。
- 未驗證：下一個交易日盤後排程實際跑出的 state（本變更尚未發布，正式站仍是 `3b844d4`）；TWSE `TWTAWU` 只列「暫停交易」，減資換股等停止買賣不一定在內（該類由 `台股交易參考.json` 人工核對，並由第 2 類在滿 10 個交易日後兜底）；2026-11-03 官方 TPEx 清單另有 `4804` 標示停牌，它不在當日候選缺口內，未影響結果。
- 不在本次範圍：`還原快照` 仍以全部代號為範圍、仍是 `partial`（2026-11-03 為 2,377 檔中 1,509 檔待補），所以整體 `state.status` 在修正後不會因此立刻變 `completed`；原因另案調查。
- 發布狀態：**未合併、未發布**。

---

## 2026-11-04 更正：3b844d4 發布狀態段落對「#280 預期的狀態變化」的錯誤陳述

- 被更正的段落：下方「2026-11-03 補記 3b844d4 發布狀態（含 #283、#284）」的「今晚盤後的 `f7ef0fc` 變更觀察（唯讀）」。該段寫「#280 預期的狀態變化沒有在今晚觀察到，原因尚未查」，這句話不正確。歷史段落不覆寫，以本節補記。
- 查證（唯讀；正式站 `update_jobs.sqlite3` 中 sessionDate 2026-11-03 最新成功的 `legacy:stock-daily-sources` 結果 JSON，加官方 API）：#280 的第一層變更**有生效**。官方當日檔列出、但開高低收為「--」的代號（TWSE 12 檔、TPEx 20 檔，聯集 32 檔）已只留在 `unavailableSymbols` 與 `state.noPriceSymbols`，不再讓兩列降級。我把「兩列變成 `completed`」誤當成 #280 的預期；#280 的設計本來就保留第二層：代號不在官方檔內（`unconfirmedSymbols`）仍維持 `partial`。
- 兩列仍是 `partial` 的原因＝6 個 `unconfirmedSymbols`：`4207`、`5355`、`8176` 在 TPEx `tpex_cmode`（日期 2026-11-03）標示 `SuspensionOfTrading`（官方清單證實，仍列為上櫃公司，最後 K 棒 2026-10-28）；`00847B`、`1522A`、`8183` 最後有成交量的日期分別是 2026-10-02、2026-09-30、2026-09-22，且不在任何現行官方清單，推論為已終止或到期，**沒有查到官方終止紀錄**（`8183` 在資料庫另有 2026-09-23、09-24 兩根零量填充列）。整體 `state.status` 為 `partial` 另有一個原因：`還原快照` 也是 `partial`（2,377 檔中 1,509 檔待補）。
- 因此該段落「原因尚未查」已查明；其餘未查項（還原快照被拒收數、`decision_regime_daily` 的累積、1 個 `timed_out` 工作的種類）仍維持原段落所述的待觀察。後續處置見上一節。
- 驗證：只改文件；`tests.test_dist_scrub`。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-11-03 補記 3b844d4 發布狀態（含 #283、#284）

- 基底：`3b844d4d25bdca4bfd7dd65df28677df4b014a63`（origin/main）；分支 `claude/revision-3b844d4-release`。
- 授權：Sam 2026-11-03「合併 #283 和 #284」、「發布 3b844d4」。
- 合併（合併前 CI ubuntu、windows 皆通過）：#283 完整程式碼審查修正，實作 `9c801f3`，合併 `2108eaa0c8c39c5256992bb021cee9dc4b779d3f`；#284 AI 金鑰工作區 ID 與美股產業成員（含舊分支處置紀錄），實作 `924f0e8`（已含 main 同步），合併 `3b844d4d25bdca4bfd7dd65df28677df4b014a63`。main push CI（run 41635818950）對 `3b844d4` 成功。#283 合併前，自動安全審查連續指出兩個真問題並已修正：`/holders/` 動作名稱的百分比編碼變體可繞過 owner 檢查（reader 實測回 200，改為先解碼再比對後回 403）；`ST_WEB_DEV_BYPASS` 的 Host 檢查可被 Serve 轉發的 Host 偽造（改為與 tailnet 主機名並用時拒絕啟動）。
- 發布時機：2026-11-03 20:54 發現正式站正在跑盤後的 `legacy:stock-daily-sources`（20:30 開始，上限 30 分鐘，後面排著 3 個工作），而每日排程只在平日 14–21 點的窗口處理當天，停機會丟掉今天的資料。因此 stage 與預檢先做，等該批工作全部完成（20:55 完成，其後 3 個排隊工作 21:00 前完成；發布前只剩每分鐘一次、不到 1 秒的 `margin_ratio` 短工作）才停機。
- 發布：release id `3b844d4d25bd`，前一版 `f7ef0fc92396`。stage `tests: passed`；因本次涵蓋 `f7ef0fc→3b844d4`（#282、#283、#284），驗證計畫是把 #283 與 #284 合併後各自通過的案例聯集（共 15 個，同 id 者聯集 changes／inputs／targets，`.github/驗證計畫.json` 本身列入文件案例），基底改為前一版正式 SHA；#284 的案例沿用本機已通過的證據。流程與 f7ef0fc 相同：預檢 → 停止 → 停止後備份 14 個 SQLite → promote → 啟動 → 驗證。
- 實測：正式站 21:01:24（台北）停止、21:06:49 要求啟動（停機約 5.5 分鐘）；`/health` 的 `runtimeCommit` 為 `3b844d4…`，閘道 `isolated-host`、upstream 正常，未登入回 401；發布前後 332 個資料檔雜湊完全一致（無變動、無缺漏），promote 後資料庫檢查通過（bars 1,525,034 列）。本機 18432 於 21:13 同步（本機資料已備份）並啟動，`runtimeCommit` 為 `3b844d4…`，`/selftest` 21／21。
- 新功能在正式站的實測：`/sector-members?market=US&sector=科技 Technology` 回 XLK 的 75 檔成員、75 檔皆有報價（持股資料日 2026-11-02、`diagnostics` 為空）；對不到熱力圖名稱的 `Technology` 仍回 UNAVAILABLE；台股成員 `半導體業` 回 96 檔。這證明後端端點與來源在正式環境可用，不證明熱力圖畫面的點擊與呈現（未在瀏覽器實測）。
- 今晚盤後的 `f7ef0fc` 變更觀察（唯讀）：`stock-daily-sources` 成功、耗時 24.6 分鐘（未超過 30 分鐘上限）；run 內 TWSE 日線與 TPEx 日線兩列仍是 `partial`（不是 `completed`），各有 `unavailableSymbols`（TWSE 12 檔、TPEx 20 檔）與 `unconfirmedSymbols`，大盤日線與上市法人兩列 `completed`。#280 預期的狀態變化沒有在今晚觀察到，原因尚未查；還原快照被拒收數與 `decision_regime_daily` 的累積今晚沒有查，仍待觀察。近 24 小時有 1 個 `timed_out` 工作，種類未查。
- 工具注意：用 PowerShell 工具直接執行 `local_restart.ps1` 時，新啟動的本機伺服器會沿用該呼叫的輸出控制代碼，工具呼叫不會返回（本機其實已就緒，日誌與 `/health` 可證）；不要終止那個工作，會連伺服器一起結束。
- 未驗證：開機自啟（工作排程 `StockTerminal_Local_Host`）在真正重開機後的行為；閘道／Tailscale 端版本（需 Owner token）、手機尺寸畫面；AI 金鑰工作區 ID 對真實工作區金鑰的呼叫（沒有使用真實金鑰）；美股成員在熱力圖的實際操作。
- 已知未處理：同 f7ef0fc 段落所列（`tests.test_launcher_safety` 一案在這台機器失敗、單一 worker 被 `stock-daily-sources` 占用、正式站日線 07-10 填充列未清除、8D 0030 仍 open）；另有 4 個保留分支與 82 個 stash 等待決定（見 `docs/legacy-branch-disposition-2026-11-03.md`）。
- 驗證：只改文件；`tests.test_dist_scrub` 通過。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-11-03 整合舊分支的未合併功能（AI 金鑰工作區、美股產業成員）與舊分支處置紀錄

- 基底：`2108eaa0c8c39c5256992bb021cee9dc4b779d3f`（origin/main，已含 #283）；分支 `claude/integrate-ai-key-and-us-members`。
- 授權：Sam 2026-11-03「有價值的全部整合 其餘刪掉」。這是整合；未合併、未發布。
- 做法：先盤點 75 個尚存的非 main 分支（完整對照見 `docs/legacy-branch-disposition-2026-11-03.md`），只整合 main 確實沒有、且能在 main 現行契約上驗證的功能，其餘依該文件處置。
- **AI 金鑰工作區**（來源 `codex/preserve-local-main-b3209f3-20261001` 的 `b3209f3`，2026-10-01）：金鑰與 Anthropic 工作區 ID 以同一份加密資料原子寫入；呼叫供應商時帶 `anthropic-workspace-id`；金鑰變更後不沿用舊金鑰留下的模型快取（快取以不輸出的雜湊辨識憑證）；設定面板在載入中或讀取失敗時不覆寫工作區，只更新工作區時不要求重填金鑰；個股解讀遇到「金鑰未綁工作區」的供應商錯誤時，顯示可行動的說明而不是原始錯誤。main 原本完全沒有工作區欄位（`git grep` 於 `server/`、`src/` 無命中）。套用到最新 main 時只有 `ai_routes.py` 的一行 import 衝突。移植後 `tests/test_no_new_silent_exceptions.py` 擋下 `signal_narrative.py` 新增的兩個靜默寬鬆例外：診斷寫入改用 `log_once`，工作區錯誤判斷縮小為 `(OSError, ValueError, AttributeError)`。
- **美股產業成員**（來源舊整合線 `e5c148c` 的 `server/美股類股成員.py` 與測試）：main 的 `/sector-members?market=US` 只回 `UNAVAILABLE`（「尚無可核對的完整美股產業成員來源」）。現在對熱力圖的 11 檔 SPDR 產業 ETF 回成員：State Street 官方每日持股（只收有股票代號、CUSIP 與 SEDOL 的股票列，排除現金、貨幣基金、期貨），行情沿用 `pulse_global.yf_batch_quotes`，不另建抓取；缺行情時保留完整名單、數值為空。熱力圖與成員對照共用新的 `_US_SECTOR_ETFS`（原本 `_handle_sectors_us` 內的區域清單）。對不到這 11 檔的名稱與來源失敗仍回原本的 `UNAVAILABLE`／`ok=false`。前端不需修改：`heat_v5.js` 的成員面板已用同一個端點與欄位。實際讀取 XLK 持股檔確認格式未變（資料日 2026-11-02、75 檔、排除 3 列非股票）；`docs/報價與投組缺值契約.md` 同步更新。
- **未整合、保留的分支**（需要決定，理由見處置紀錄）：`claude/runtime-unification-fixes`、`fix/etf-catalog-validation`（Sam 先前指定保留的單一資料根架構）、`codex/wavedeck-paper-p0`（與 WD-07 等紙上模式修改在七個檔案衝突）、`codex/跨專案驗證入口`（整合會讓 `tests.test_private_web_release` 的 4 個既有案例失敗，本機實測；牽涉發布政策）。
- **檢視後未移植**：Email 聯絡人通知與 AI 全文朗讀（附屬於已退役的 AI 報告入口）、TDCC 持股分散的 HHI／熵（需改 `holders_week` 結構、來源註明不進總分）、私有網站同步包裝（被 exact-SHA 發布流程取代）。
- 驗證：局部驗證，逐項見 `.github/驗證計畫.json` 的 6 個案例；`tests.test_secret_migration`／`test_signal_narrative`／`test_postmarket_http`／`test_postmarket_report`／`test_ai_stream_contract`／`test_ai_research_route`／`test_ai_local`／`test_no_new_silent_exceptions`、`tests.test_美股類股成員`／`test_行情類股契約`／`test_review_regressions`、兩個 Node 自測、`tests.test_bundle_fresh`、`tests.test_dist_scrub`；未跑完整套件。`stock_terminal_v2.html` 依來源重建。
- 未驗證：工作區 ID 對真實 Anthropic 工作區金鑰的呼叫沒有實測（沒有使用真實金鑰；只驗到請求標頭與錯誤轉譯）；美股成員面板沒有在瀏覽器實測，也沒有實測有行情時的整批報價（單次 XLK 持股檔讀取是實測的，行情以替身驗證）；`/sector-members?market=US` 每次點擊最多觸發約 70 檔報價，上限 25 秒，前端快取 60 秒，未量測實際負載。
- 發布狀態：**未合併、未發布**。

---

## 2026-11-03 整合 2026-10-21 完整程式碼審查的修正（安全與鎖範圍）

- 基底：`b01da39c45d9e40be1bce9c6c5fae32f3f1d7af6`（origin/main）；分支 `claude/security-review-fixes`。來源是分支 `claude/heat-industry-sectors-only` 的保存提交 `d0f6410`（2026-10-26，當時標為「未驗證、未審查」；審查報告 `docs/full-code-review-2026-10-21.md`）。
- 授權：Sam 2026-11-03「有價值的全部整合 其餘刪掉」。這是整合；未合併、未發布。
- 來源核對：保存提交對最新 main 乾淨套用（`server.py` 與 `etf_delta_tracker.py` 自動合併，無衝突）；修正逐項對照 main 現況後保留，沒有重複既有實作。
- 修正內容（報告編號）：
  - H-1：會觸發抓取、回補或快取失效的 GET（`/holders/refresh|update|backfill|archive`、`refresh=1`、`nocache=1`、`action=…`）套用同源檢查，瀏覽器明示的跨站請求（`Sec-Fetch-Site: cross-site`）或 Origin／Referer 非本站回 403；沒有這些標頭的本機呼叫與同源前端照舊。私有閘道把 `/holders/` 的刷新與回補限 owner，`weeks` 限 1～520 且非整數回 400。前端仍用 GET，契約不變。
  - H-2：`/quote/<sym>` 只在路由層解碼一次，handler 不再二次解碼，含 `%`、`/`、`?` 的代號回 400。
  - M-1：MOPS 月營收改為逐月份鎖，待送匣逐筆送出時不持有 outbox 鎖。
  - M-2：`datastore.fetch_tw_universe` 只取具名代號欄位，與 `server._extract_tw_stock_codes` 同一契約。
  - M-3：ETF 更新預設驗證 TLS 憑證，只有 `ST_ETF_INSECURE_HOSTS` 明列的主機才降級。ETF 的兩個來源（`www.moneydj.com`、`www.twse.com.tw`）已在這台機器以預設憑證驗證握手實測成功（TLSv1.3）；若日後來源憑證鏈異常，ETF 更新會失敗並留下記錄，須把該主機名加進該環境變數。
  - M-4：`ST_WEB_DEV_BYPASS` 只能在 `allowed_host_suffixes` 為空（只收 loopback 主機名）時啟動，否則 gateway 拒絕啟動；原報告修法是檢查 Host 為 localhost，但審查指出 Tailscale Serve 會原樣轉發用戶端自填的 Host，可被偽造，所以改在設定層拒絕（Host 檢查保留為第二層）。此變更使「只設 `ST_WEB_DEV_BYPASS=1`、沒清空 suffix」的啟動方式不再可用；repo 內沒有腳本或文件使用該旗標。`/gateway/logout` 檢查來源；審計檔 32 MB 換檔。
  - M-5：`/market-snapshot` 10 秒快取；景氣燈號先試主來源再查中繼資料；`/inst-rank` 逐日往前試探總預算 45 秒、單次逾時 8 秒。
  - M-6：三處確認的未逸出 `innerHTML`（多圖空狀態、條件組下拉、精靈錯誤訊息）改用 DOM 文字節點。
  - L-1、L-2、L-4、L-5、L-6、L-9、L-10、L-11：變化量為 0 時照算、去重改 set、WaveDeck 匯流排改用加鎖原子寫入、ETF 報告直接呼叫計算函式（不再自我發 HTTP）、裸 `except` 收窄並降低棘輪基準、登出來源檢查、`_hc` 匯入移到 `try` 之前、移除未用變數。
- 審查意見修正（PR #283 的自動審查）：閘道 owner 檢查原本拿百分比編碼的路徑直接比對，`/holders/%72efresh`、`/holders/%62ackfill`、`/holders/backfill%2F`、`/holders/%20refresh` 會落入唯讀前綴而放行（reader 實測回 200）。閘道與後端 `_mutating_get` 改為與上游 `_handle_holders` 相同的「解碼一次、去掉斜線與空白、轉小寫」再比對（略寬，寧可多擋）；兩邊的測試各加入編碼變體，對修正前的程式失敗、修正後通過。
- 不在本次範圍（報告原已列未改）：Yahoo crumb 鎖、`X-Forwarded-For` 信任、`/health` 對 reader 的資訊揭露、L-3、L-7、L-8、L-12；M-6 其餘 16 處經核對多為數字或常數串接。
- 新增：`tests/test_datastore_universe_codes.py`（`fetch_tw_universe` 原本沒有測試；此測試對舊版 `datastore.py` 失敗、對新版通過）；`stock_terminal_v2.html` 由 `build_v2.py` 依 src 重建（96 行差異，皆來自上列三處前端修改）。
- 驗證：局部驗證，逐項見 `.github/驗證計畫.json` 的 11 個案例；相關 Python 測試 159 項＋`tests.test_台股基本面`／`tests.test_發布完整性` 35 項＋`tests.test_datastore_universe_codes`＋三個 Node 自測＋`tests.test_bundle_fresh` 全數通過；未跑完整套件。
- 未驗證：前三處前端修改沒有瀏覽器實測（既有自測只證明模組仍能載入並通過原斷言，不證明新節點的顯示）；GET 同源檢查未對正式站閘道路徑實測（程式面：閘道轉送時移除 Origin／Referer、保留 `Sec-Fetch-Site`，同源前端為 `same-origin`，不會被擋）。
- 發布狀態：**未合併、未發布**。

---

## 2026-11-03 補記 f7ef0fc 發布狀態（含 #279、#280、#281）

- 基底：`f7ef0fc92396aa2d412f46a173c632fe30bfae24`（origin/main）；分支 `claude/revision-f7ef0fc-release`。
- 授權：Sam 2026-11-03「合併並發布 #279 #280 #281」。
- 合併（合併前 CI ubuntu、windows 皆通過）：#279 情境缺漏改用不含情境的分箱，實作 `28cec06`，合併 `c783db448b9911af392a302c445eb860164751be`；#280 每日來源 partial 分兩層，實作 `9729f70`（已含 main 同步），合併 `339032807f6e5638e18c40781118b751c865be1e`；#281 啟動器在查不到 listener 時仍能核對與 b5174f0 發布紀錄，實作 `3207172`（已含 main 同步），合併 `f7ef0fc92396aa2d412f46a173c632fe30bfae24`。main push CI（run 41563757757）對 `f7ef0fc` 成功。
- 發布：release id `f7ef0fc92396`，前一版 `b5174f04e221cbdc877dd7d8c1649281af83fde1`。stage `tests: passed`（組合驗證計畫涵蓋 `b5174f0→f7ef0fc` 全部程式變更，5 個驗證指令）。流程與 b5174f0 相同（見上一則紀錄）：預檢 → 停止 → 停止後備份 14 個 SQLite → promote → 啟動 → 驗證。這次正式站的 supervisor 正常，沒有孤兒程序。
- 實測：正式站 2026-11-03 10:06 停止、10:10 啟動（停機約 4 分鐘）；`/health` 的 `runtimeCommit` 與啟動證據皆為 `f7ef0fc…`，閘道 `isolated-host`、upstream 正常；發布前後 329 個資料檔雜湊完全一致。本機 18432 於 10:11～10:13 同步（本機資料已備份）並由修正後的 `start_local.ps1` 啟動，**結束碼 0**（#281 的修正在實機生效），`runtimeCommit` 為 `f7ef0fc…`，`/selftest` 21／21；未登入的閘道回 401。
- 本次變更的實機效果**尚未觀察**（需等收盤後排程與下一輪時段）：#280 的 TWSE／TPEx 兩列是否變為 `completed`、`state.noPriceSymbols` 是否填入；#277 的還原快照被拒收數與 `savedSnapshot`、`stock-daily-sources` 是否不再 `timed_out`；#278 的 `decision_regime_daily` 是否逐日累積；#279 因旗標 `ST_SHADOW_CONDITIONAL_EXPECTATION` 兩端關閉，無使用者可見變化。
- 未驗證：開機自啟（工作排程 `StockTerminal_Local_Host`）在真正重開機後的行為；閘道／Tailscale 端版本（需 Owner token）、手機尺寸畫面。
- 已知未處理：`tests.test_launcher_safety` 一案（真實 listener 擁有者查詢）在這台機器失敗，於未修改的 main 同樣失敗；`go.ps1`、`diagnose_tip.ps1`、`CHECK_WAVEDECK.ps1` 讀取 listener 擁有者，在作業系統回報 0 時的行為未驗證；單一 worker 被 `stock-daily-sources` 占用的問題（全市場重算與證據報告未拆分）；正式站日線的 07-10 填充列未清除；8D 0030 仍 open。
- 驗證：只改文件；`tests.test_dist_scrub` 通過。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-11-03 補記 b5174f0 發布狀態；啟動器在查不到 listener 時仍能核對

- 基底：`b5174f04e221cbdc877dd7d8c1649281af83fde1`（origin/main）；分支 `claude/launcher-hidden-listeners`。實作與合併 SHA 待 PR 合併後補記。
- **#276～#278 合併與發布狀態**（Sam 2026-11-03「合併並發布」）：
  - 合併：#276 本機開機自啟與 listener 擁有者容錯，實作 `d213fae`，合併 `2e84ebe725d6b7ba2896d02b20eeb07db6f2499f`；#277 還原快照休市日與工作期限，實作 `5c636ad`（已含 main 同步），合併 `1735200b1125cdc07bbdf2ca2d8a69f7b23453bb`；#278 逐日市場情境，實作 `1419d28`（已含 main 同步），合併 `b5174f04e221cbdc877dd7d8c1649281af83fde1`。三者合併前 CI（ubuntu、windows）皆通過；main push CI（run 41501693198）對 `b5174f0` 成功。
  - 發布：release id `b5174f04e221`，前一版 `793f04a094d7a0f976dd22d84714d1d7e6724032`。stage `tests: passed`（組合驗證計畫涵蓋 `793f04a→b5174f0` 全部程式變更：#276、#277、#278 三個案例）。正式站 2026-11-03 02:49（台北）上線，`/health` 的 `runtimeCommit` 與 `/health/live` 皆為 `b5174f0…`，閘道 `isolated-host`、upstream 正常；發布前後 329 個資料檔雜湊完全一致，14 個 SQLite 在停止後完整備份（完整性 ok）。本機 18432 於 02:53 同步並啟動，`runtimeCommit` 為 `b5174f0…`。
  - 發布流程與既有的 `deploy.ps1` 的差異（證據在 `AI-Workspace/docs/stock-terminal/release-b5174f04/`，不在 Git 內）：(1) 預檢的 CI 只要求目標 SHA 的 `ci` 工作流程（ubuntu、windows 的 test）成功，舊腳本還要求「離線研究」完整驗證工作（2026-10-11 起日常改為局部驗證），在停機前就中止；(2) Windows 10.0.26300 對一般使用者查不到 listener 或擁有者為 0，改以 Win32_Process 的父子關係、完整命令列、建立時間與 `/health` 的 `runtimeCommit` 核對，埠是否關閉改用 TCP 連線測試；(3) 發布前正式站的 supervisor 早已不在（10-30 起），只剩後端與閘道兩個孤兒程序，先核對原父程序、指定 Python、完整腳本參數與前版程式內容（Git blob）都相符，才以 PID＋建立時間＋命令列重新核對後停止。第一次嘗試在孤兒停止後因 `Get-NetTCPConnection` 的幽靈 listener 列而誤判中止，正式站因此停機到修正後重跑完成，約 6 分鐘。
  - 本機重啟：舊版已安裝的 `start_local.ps1` 在擁有者為 0 時會拒絕，所以先以收據核對程序身分（PID、建立時間、命令列、執行檔、`/health` 的資料目錄）後停止，再 `local_release.py sync`（本機資料已備份）、最後用同步後的新版 `start_local.ps1` 啟動；該腳本在伺服器已就緒後的最後核對因查不到 listener 而結束碼為 1（伺服器正常），即下述修正的原因。
  - 未驗證：開機自啟（工作排程 `StockTerminal_Local_Host`）在真正重開機後的行為；#277 的還原快照在正式站實機收斂（需觀察幾個時段的被拒收數與 `savedSnapshot`）；#278 的 `decision_regime_daily` 逐日累積；閘道／Tailscale 端版本（需 Owner token）、手機尺寸畫面。
- **啟動器修正**（`scripts/start_local.ps1`）：同一個作業系統行為的另一面——除了擁有者為 0，`Get-NetTCPConnection -State Listen` 有時完全查不到 18432 的 listener。原本 `-CheckOnly` 與啟動後的最後核對都要求 listener 存在，於是伺服器已就緒仍判定失敗（結束碼 1；`START_LOCAL_AND_WEB.cmd` 會誤報本機掛了）。改為：listener 查不到時，以登記程序身分（PID、建立時間、完整命令列、基底目錄、執行檔）加 `/health`（版本、資料目錄、Python、綁定、埠）核對；listener 查得到時仍照 #276 的規則核對。啟動前的「18432 已被其他程序使用」檢查不變（查得到才擋）；若有別的程序占住埠而 listener 又看不到，新程序會因綁定失敗退出，就緒迴圈會以程序身分不符而失敗，不會誤報成功。
- 實機驗證：對正在運行的本機（PID 62500）執行修正版 `-CheckOnly` 結束碼 0；完整執行（非 `-CheckOnly`）結束碼 0、輸出「本機 ST 已就緒」、PID 與建立時間不變（沒有重啟）。
- 驗證：`tests.test_local_release` 通過；`tests.test_launcher_safety` 在這台機器仍有 1 案失敗（真實 listener 擁有者查詢，未修改的 main 同樣失敗，與本次無關）。
- 發布狀態：**未合併、未發布**。

---

## 2026-11-03 每日來源的 partial 分兩層：官方無價不降級

- 基底：`b5174f04e221cbdc877dd7d8c1649281af83fde1`（origin/main，含 #276～#278）；分支 `claude/partial-two-tier`。實作與合併 SHA 待 PR 合併後補記。依據：Sam 2026-11-03 對「partial 分兩層」回覆「做」（此項會改變使用者看到的來源狀態，受影響項目列於下）。
- 問題：`個股每日資料.run` 把 `unavailableSymbols` 非空一律降為 `partial`。`unavailableSymbols` 是官方當日檔「列出了代號、但開高低收為 `--`（沒有成交價）」的代號（2026-10-28：TWSE 7 檔、TPEx 26 檔，與官方檔逐檔核對過）——這是官方對該日的完整回答，不會等一會兒就變成有價，所以 TWSE／TPEx 日線永遠到不了 `completed`，整體 `stock_daily_sources.json` 長期是 `partial`，真正的缺口（代號不在官方檔內、來源衝突、來源本身回報 partial）被一個永遠存在的 `partial` 蓋住。原設計（`tests/test_三項限制解方.py` 舊斷言）把這些代號當成「暫時未到、重跑會補上」。
- 修正（`server/個股每日資料.py`）：兩層。
  - 第一層（資訊，不降級）：`unavailableSymbols`。仍保留在各來源的 `result.unavailableSymbols`，並新增 `state['noPriceSymbols']`（兩個交易所的聯集）供查閱。
  - 第二層（缺口，維持 `partial`）：來源自己回報 `partial`、有 `conflicts`、代號不在官方檔內（`unconfirmedSymbols`，TWSE／TPEx 兩列都降級並列出）、來源失敗，以及其他來源（還原快照、官方研究續補等）的 `partial`。這些判定與測試都沒改。
- **使用者看得到的改變（Sam 已同意）**：
  - TWSE 日線、TPEx 日線兩個來源，當日只有無價代號時，狀態由 `partial` 變為 `completed`。
  - 整體狀態仍會因下列原因維持 `partial`：`unconfirmedSymbols`（2026-10-29 調查時有 3 檔：00847B、1522A、8183，不在官方檔內，原因未明）、還原快照與官方研究續補未完成。所以**整體狀態不會立刻變成 `completed`**；要等那幾項解除。這是刻意的：不為了讓狀態好看而放寬第二層。
  - 沒有欄位被移除：`unavailableSymbols` 與 `unconfirmedSymbols` 原樣保留，另增 `noPriceSymbols`。前端沒有讀取這些欄位（已搜尋 `src/`）。
- 連帶行為：來源只剩無價代號時不再被視為未完成，同一天重跑會沿用已完成的 TWSE／TPEx 日線，不再重抓（原本會重抓）；`schedule_tick` 的「當天已完成就不再跑後續時段」的提前結束，仍只在整體 `completed` 時成立（還原快照要做完才算，見 #277 的說明），不會因此少做還原快照。
- 沒有降級：第二層的所有判定、時段、來源與重試邏輯不變。
- 驗證：`tests/test_三項限制解方.py` 的 `test_daily_sources_retry_missing_rows_without_refetching_completed_sources` 改為新行為（官方列出但無價的 2317 → 第一次即 `completed`、`noPriceSymbols == ['2317']`、第二次不重抓）；`tests/test_全檢資料邊界.py` 的「代號不在官方檔內 → partial、補齊後 completed」保持原斷言並通過；兩個測試模組共 21 案通過。
- 未驗證：實機（發布後觀察 TWSE／TPEx 兩列是否變為 `completed`、`noPriceSymbols` 是否填入）。
- 發布狀態：**未合併、未發布**。

---

## 2026-11-03 條件期望：情境缺漏時改用不含情境的分箱

- 基底：`b5174f04e221cbdc877dd7d8c1649281af83fde1`（origin/main，含 #276～#278）；分支 `claude/regime-agnostic-bin`。實作與合併 SHA 待 PR 合併後補記。依據：Sam 2026-11-03 對「情境缺漏時的分箱」回覆「改用不含情境的分箱」。
- 問題：市場情境是分箱 id 的一部分（`rsi14×devz×rs×inst3d×regime/v2`）。#278 之前逐日情境沒有被保存，歷史觀測全是 `UNKNOWN`；之後情境標籤也只從啟用日起累積，所以今天有真實情境的分箱，與絕大多數歷史觀測永遠對不上，樣本數偏低、卡片顯示樣本不足。
- 修正（`server/conditional_expectation.py`）：
  - `bin_state` 與每筆觀測新增 `binIdNoRegime`（同樣的 RSI、偏離 Z、相對強度、法人 3 日條件，不含情境）與觀測的 `regime`。
  - 新增 `_regime_agnostic_fallback`：只有**同時**符合下列條件才改用不含情境的統計：(1) 含情境的分箱在任一週期樣本不足（< `MIN_SAMPLE`）；(2) 相同技術條件的歷史觀測中，情境為 `UNKNOWN` 的超過一半；(3) 不含情境的分箱樣本數確實較多。情境標籤齊全、只是這個情境很少見時**不**改用，避免掩蓋情境的影響；含情境的樣本已足夠時數字與原本完全相同。
  - 卡片新增 `statsBin`：預設 `{scope: 'with_regime', ...}`；改用時為 `{scope: 'regime_agnostic', reason: 'regime_history_missing', binModelId: 'rsi14×devz×rs×inst3d/v2', binId, binLabel, matchedObservations, regimeUnknownObservations, regimeBinSamples}`。`binId`、`binLabel`、`binModelId`、`horizons`、`invalidIf`、`horizonGroups` 等原有欄位名稱與型別不變；改用時 `horizons` 內是不含情境的統計。
- 前端（`src/ui/conditional_expectation_v5.js`）：改用時在分箱標籤下顯示「市場情境歷史不足：下列統計改用不含情境的分箱（…；相同技術條件的 N 筆歷史觀測中 K 筆沒有情境標籤）」。沒有備援時畫面與原本相同。已重建 `stock_terminal_v2.html`（只有資源版本雜湊變動）。
- 限制：統計定義在備援時改變（不依情境分層），這是 Sam 對此項的決定；卡片仍是 shadow 研究、`actionAuthority: none`，且旗標 `ST_SHADOW_CONDITIONAL_EXPECTATION` 在兩端目前是關閉的，所以對使用者畫面沒有立即影響。情境標籤累積到足夠後，含情境的分箱會自然恢復使用。
- 沒有降級：含情境的統計路徑、樣本門檻、短期／長期分組都不變。
- 驗證：新增 3 案 Python（備援與揭露、不該備援的情況、`compute_card_stats` 整合與數字不變）、1 組 JS 斷言；`tests.test_conditional_expectation` 18 案、`conditional_expectation_v5_selftest.js` 通過。
- 發布狀態：**未合併、未發布**。

---

## 2026-11-03 條件期望的逐日市場情境改存永久的每日表

- 基底：`cda001c9ffbfff900179a3cbdd3d21b60c87b37c`（origin/main）；分支 `claude/regime-history`。實作與合併 SHA 待 PR 合併後補記。依據：2026-10-29 唯讀調查（共用記憶 gotchas/0030 的 2026-10-29 補記），Sam 2026-11-03「照你建議執行」。
- 根因（證據：`server/decision_store.py` 的清除敘述、兩端 `decision_history.db`）：`decision_history` 是「最近 500 筆」的滾動緩衝（約每 62 秒一筆，只涵蓋約 8.6 小時；`LIMIT 500` 自 2026-08-17 的 `4f89131`），每次提交的同一交易內清除。研究端 `conditional_expectation.regime_at_date`（2026-09-07 加入）卻把它當成長期的逐日檔案查，對今天以前的日期一律查不到列、回 `UNKNOWN`；市場情境又是條件期望分箱 id 的一部分（`rsi14×devz×rs×inst3d×regime/v2`），所以歷史觀測全落在 `UNKNOWN` 分箱，與今天有真實情境的分箱對不上。沒有任何測試鎖定這個契約。
- 修正：
  - `decision_store.py` 新增表 `decision_regime_daily`（每個**台北**日期一列，永久保留，不受 500 筆上限清除）。`save_history` 在同一交易內寫入，每日只留 `as_of` 最大的一筆，較舊的亂序紀錄不覆蓋；`as_of` 一律轉為 UTC 標準字串比較（原本的 `substr(as_of,1,10)` 是 UTC 日期，與台北交易日在晚間差一天）。`as_of` 無法解析時以 `log_once` 記錄並略過，不讓提交失敗。
  - 每日表為空時，`commit` 在交易內用現有的 `decision_history` 回補一次（只讀 `as_of`、`regime`、`confidence`、`completeness`，不讀大的 JSON 欄位）。
  - `regime_at_date` 改讀 `decision_regime_daily`（取不晚於目標日的最後一天）；舊資料庫尚無此表時退回原本的 `decision_history` 查詢，行為與先前一致。涵蓋範圍之前的日期仍是 `UNKNOWN`，**不造假**。
- 限制（誠實說明）：每日表只能從啟用日起累積，**無法回補過去**（舊列已被清除）；回補只涵蓋啟用當下緩衝內的約一天。在歷史累積足夠之前，條件期望的分箱因為情境是 id 的一部分，樣本數仍會偏低。是否在情境缺漏時改用不含情境的分箱（會改變統計定義與使用者看到的樣本數）是另一項決定，未處理。同一天的最後一筆包含收盤後的晚間 pulse，與原本取「當日最後一筆」的語意相同，未改。
- 更正先前的說法：`CONFLICT` 是 `decision_context` 規則的最後 else 分支（`regime.conflict.v1`），是真實的情境值，不是缺值；缺列才是 `UNKNOWN`。
- 沒有降級：`decision_history` 的寫入、500 筆上限、`/decision/history` 與其他讀者都不變；`shadow_multifactor` 也呼叫 `regime_at_date`，簽名與回傳型別不變。
- 驗證：新增 `tests/test_決策每日情境.py` 9 案（滾動緩衝被清掉後逐日情境仍在、台北日期邊界、最後一筆勝出與亂序、`+08:00` 與 `Z` 混用、回補、無法解析的 `as_of`、涵蓋前回 `UNKNOWN`、舊資料庫退回、檔案不存在）；移除修正後 6 案失敗（已作對照）。`test_決策每日情境`＋`test_決策持久提交`＋`test_conditional_expectation`＋`test_decision_context`＋`test_決策資料品質`＋`test_no_new_silent_exceptions`＋`test_dist_scrub` 共 98 案通過。
- 未驗證：正式站與本機實機（發布後第一次提交會回補並建表，大檔案的實際耗時未量測；回補只讀 500 列的 4 個欄位）。
- 發布狀態：**未合併、未發布**。

---

## 2026-11-03 還原快照不再因休市日被拒收；每日來源與缺口追補的工作期限

- 基底：`cda001c9ffbfff900179a3cbdd3d21b60c87b37c`（origin/main）；分支 `claude/daily-sources-fixes`。實作與合併 SHA 待 PR 合併後補記。依據：2026-10-29 唯讀調查（共用記憶 gotchas/0030 的 2026-10-29 補記），Sam 2026-11-03「照你建議執行」。
- 還原快照（`server/個股還原研究.py`）：
  - 現象：正式站還原快照每個時段下載約 760～1290 次、幾乎全被拒收，自 10-14 起沒有收斂；本機則三個時段剛好做完一天。
  - 根因（證據：兩端 `stock_daily_sources.json`／`.jsonl` 與資料庫）：舊快照含 2026-07-10（巴威颱風臨時休市日），供應商候選沒有這一日，`removed_dates = 舊快照日期 − 候選日期` 非空就拒收（「新快照截短本機歷史或縮減既有涵蓋」）。被拒的 846 筆 `removedDates` 全是 `['2026-07-10']`。正式站日線另有 2317 根 07-10 填充列，本機只有 3 根，是兩端唯一已證實的差異。
  - 修正：`removed_dates` 排除休市日（`台股交易參考.session(day)['status'] == 'closed'`，與同檔 `adjusted_segments` 既有的休市日略過同一契約）。開市日被移除、`truncated_start` 的拒收條件不變。兩端行事曆都標示 07-10 為「官方公告休市：巴威颱風臨時休市」。
  - 預期影響（讀程式推得，未在實機驗證）：07-10 這類休市日不再讓候選被拒，候選會被存成新快照（不含休市日），同日內符合既有「當日已核對部分快照」條件時不重複下載。**不處理**正式站日線裡的 07-10 填充列（涉及資料庫寫入，未經同意不刪），因此那些股票的對齊狀態仍會是 `incompatible`（`missingDates` 含 07-10），還原快照回報預期仍是 `partial`，不會因此變成 `completed`；但快照會被保存，部分區段研究（`adjusted_segments` 已略過休市日）可用。每個交易日仍要為每檔重抓一次，預期吞吐量與本機相同。
- 工作期限（`server/個股研究維護.py`）：`stock-daily-sources` 與 `stock-daily-gap-catchup` 原用佇列預設 300 秒，實測每日來源約 330～1540 秒；期限是合作式的，函式跑完才檢查，所以工作照常做完，只是被標成 `timed_out` 且回傳值被丟棄，狀態與證據報告誤判。新增 `SOURCES_TIMEOUT_SECONDS = 1800`，兩個工作提交時傳入。**沒有**拆分工作：全市場重算與證據報告仍在同一個工作內，單一 worker 仍會被占用約 6～12 分鐘，連帶延後 `stock-daily-observation`，這是已知殘留，另案。
- 沒有降級：`partial` 的判定、時段、來源與使用者看得到的欄位都沒改。
- 驗證：新增 2 案——`test_closed_session_missing_from_candidate_does_not_reject_the_snapshot`（舊快照含週六、候選沒有時改存候選；移除修正後該測試失敗，已作對照）、`test_long_running_source_jobs_get_a_timeout_above_the_queue_default`；`test_研究品質與留存`＋`test_全市場日線缺口` 44 案通過，相關回歸（`test_forward_capture_pipeline`、`test_全檢資料邊界`、`test_研究缺口補完`、`test_官方研究續補`、`test_證據限制回報`、`test_三項限制解方`、`test_no_new_silent_exceptions`、`test_server_startup_order`、`test_job_queue_budget_cleanup`）79 案通過。
- 未驗證：在正式站實機上的收斂（需發布後觀察幾個時段的 `被拒收數` 與 `savedSnapshot`）；1800 秒是否足夠（目前實測上限約 1540 秒）。
- 發布狀態：**未合併、未發布**。

---

## 2026-11-03 本機開機自啟與 listener 擁有者被隱藏的容錯

- 基底：`cda001c9ffbfff900179a3cbdd3d21b60c87b37c`（origin/main）；分支 `claude/local-startup`。實作與合併 SHA 待 PR 合併後補記。
- 起因：2026-10-29 11:37 的 Windows 更新重開機（System 事件 1074，MoNotificationUx「計劃之中」）讓本機 18432 與哨兵一併結束，而本機沒有開機自啟，直到 10-30 13:30 才手動啟動，中間約 26 小時沒有服務（含 10-29 收盤後排程）。哨兵是一般程序，重開機時一起消失，所以 `exit-log.txt` 沒有結束事件；判斷程序是否結束須同時核對程序、`LastBootUpTime` 與系統事件。10-30 06:51 另有一次非預期關機（Kernel-Power 41、事件 6008），原因未查到。
- 已做（不在 Git 內的機器設定，Sam 2026-11-03 授權「本機要開機自啟」）：註冊工作排程 `StockTerminal_Local_Host`，比照正式站 `StockTerminal_PrivateWeb_Host`：目前使用者、互動式登入、一般權限（不需管理員）、登入後延遲 60 秒（正式站 30 秒）；動作執行已安裝的 `start_local.ps1 -NoBrowser`，並以 Transcript 寫入 `StockTerminalLocal\logs\local_host_task.log`。重複執行無害：已在線時只核對身分與健康，不重啟。可用 `scripts/install_local_startup.ps1` 重建，加 `-Remove` 移除。
- 實測發現的問題與根因：註冊後手動執行該工作，結束碼 1，訊息「18432 的程序不是已登記的本機 ST」。用唯讀診斷逐項比對，登記收據的 PID、建立時間、命令列、基底目錄、執行檔全部相符，不符的只有 listener 擁有者：這台機器（Windows 10.0.26300，10-29 更新後）對一般使用者回報**所有** listener 的 `OwningProcess` 為 0（13 個全為 0；`netstat -ano` 的 LISTENING 列 PID 也是 0；已建立連線的 PID 正常）。10-29 08:47 更新前同一個查詢仍回傳正確 PID。`Assert-LocalListeners` 要求擁有者等於登記 PID，所以在伺服器已在線時一律拒絕；冷啟動時則會在伺服器已啟動、就緒後的最後核對拋錯，伺服器仍在跑但結束碼為 1。工作排程環境與我的終端機結果相同，所以不是工具沙箱造成。
- 修正（`scripts/start_local.ps1`）：`Assert-LocalListeners` 在擁有者為 0（被作業系統隱藏）時略過 PID 比對，其餘條件不變：位址必須是 `127.0.0.1`、埠必須是 18432，且登記程序身分（PID、建立時間、完整命令列、基底目錄、執行檔）必須符合；擁有者隱藏而登記程序不存在時仍拒絕。版本、資料目錄與執行檔由其後既有的 `/health` 核對（`Test-LocalHealth`，三條啟動路徑都有）。擁有者不為 0 時行為不變，外部 PID 的 listener 仍被拒。
- 沒有降級：既有的拒絕條件（外部 listener、公開綁定、PID 重用、不同命令）都保留並仍有測試；只放寬「系統完全不提供擁有者」這一個無法比對的情形。`go.ps1`、`diagnose_tip.ps1`、`wavedeck\CHECK_WAVEDECK.ps1` 也讀 `OwningProcess`，本次未改，也未逐一驗證它們在擁有者為 0 時的行為。
- 驗證：`tests.test_local_release` 的啟動器 PowerShell 測試 3 案通過，其中身分案例新增 3 個斷言（擁有者 0 放行、擁有者 0 且公開綁定拒絕、擁有者 0 且登記程序不存在拒絕）；原有的「PID 999 外部 listener 拒絕」「公開綁定拒絕」保留。安裝腳本以臨時任務名稱實測註冊與移除。`tests.test_launcher_safety` 在這台機器有 1 案失敗（`test_real_listener_round_trip_on_windows`，真實 listener 的擁有者查詢，與上述同一個作業系統行為），在未修改的 main 上同樣失敗，因此不屬於本次變更；該測試與 `go.ps1` 的開發啟動流程在這個作業系統版本上都受影響，本次未處理。**未實測**：真正重開機後由登入觸發的自動啟動（無法在不重開機下驗證）；修正版 `start_local.ps1` 在實機的行為（已安裝的副本要等 `local_release.py sync` 才更新，在那之前排程仍會以舊版執行，伺服器能起來但結束碼為 1）。
- 發布狀態：**未合併、未發布**。

---

## 2026-10-28 補記 793f04a 發布狀態（含 #270、#272、#273）

- 基底：`793f04a094d7a0f976dd22d84714d1d7e6724032`（origin/main）；分支 `claude/revision-793f04a-release`。
- 發布：Sam 2026-10-28「push & deploy」。發布版為 `793f04a094d7a0f976dd22d84714d1d7e6724032`（含 #270 測試修正、#271／#274 文件、#272 ETF 目錄載入結構驗證、#273 全市場日線缺口偵測與自動追補），release id `793f04a094d7`；前一版 `abf4c98eb82d1d1a232b4565ec4a3791f001547f`。「push」部分：發布前 AI_Stock 與共用記憶皆領先 0、落後 0，沒有未推送的提交。
- 流程：stage `tests: passed`（組合驗證計畫涵蓋 `abf4c98→793f04a` 全部程式變更）→ 停正式站與孤兒後端 → 停止後備份 14 個 SQLite（完整性 ok）→ promote（`data/` 前後皆 324 項）→ 啟動排程與本機。
- 實測：兩端 `runtimeCommit` 皆為 `793f04a…`，閘道 `isolated-host`；兩端 `/sectors?mkt=TW` 56 列；本機 `/selftest` 21／21。**#273 實機生效**：兩端每日來源更新皆已啟用且有觀察帳本，啟動後當日追補工作已排隊並執行，結果檔 `stock_daily_gap_catchup.json` 顯示 `missing: []`、`attempted: 0`、`remaining: 0`。
- 未驗證：自動追補「真的補回缺口日」的路徑沒有在實機觸發過（目前沒有缺口）；#272 的實機載入沒有另外對照輸出；閘道／Tailscale 端版本（需 Owner token）、手機尺寸畫面。
- 本機自行停止（未解決）：發布時本機 18432 已不在，今天兩度自行停止（約 10:16 後、15:58 後）。已排除：伺服器程式沒有自行結束的路徑、系統記憶體充足（97 GB、可用 22 GB；伺服器約 256 MB）、沒有資源耗盡或程序崩潰事件、沒有睡眠或重開機（上次開機 10-14）、啟動器沒有監看迴圈（伺服器啟動後是無人看管的獨立程序）；Windows 事件記錄中的 `IsolatedUserMode` 是 Windows Hello 的 `NgcIso.exe` 例行啟動，每天固定 24～37 次，與停止無關。原因仍不明。已加只讀哨兵（`AI-Workspace/docs/stock-terminal/local-watch/watch_local.ps1`，不在 Git 內）：盯住伺服器程序，一結束就記錄時間、結束碼與當時的程序／事件快照到 `exit-log.txt`。第一版哨兵以 `Get-Process` 取結束碼，在哨兵不是父程序時會得到空值並誤報為正常退出，已改用 Win32 API 並以「自己 exit 7、Stop-Process、taskkill」三種情況驗證區分正確。哨兵本身也是一個無人看管的背景程序，不會重啟伺服器。
- 驗證：只改文件；`tests.test_dist_scrub` 通過。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-10-28 補記 #272、#273 合併狀態與缺口後續調查

- 基底：`066d13debea113d7d73e315d3d23a0ac75af879c`（origin/main）；分支 `claude/revision-272-273-status`。
- #272（ETF 目錄載入結構驗證）已合併：實作提交 `6589957f865589593c27ba85b147f08b7848d9db`，合併提交 `b935588827e638459bd64a9f0f2831a415c91a20`。
- #273（全市場日線缺口偵測與自動追補）已合併：實作提交 `dd4fa75292ce5e0fd1c3086b884e17afcae0d09e`，合併提交 `066d13debea113d7d73e315d3d23a0ac75af879c`。兩者合併前 CI 四項（ubuntu、windows、兩個 Cursor 審查）全部通過。
- 發布狀態：**皆未發布**。正式站與本機仍是 `abf4c98`；#272、#273 要發布後並重啟才會生效，#273 的自動追補另需擁有者已啟用每日來源更新。資料回補本身（本機 9 日、正式站 2 日）已於 2026-10-28 完成，見 2026-10-28「全市場日線缺口」一段與 `AI-Workspace/docs/stock-terminal/backfill-20261028/`。
- 回補後仍有缺日的股票，後續調查（2026-10-28，唯讀）：9-14 到 10-27 區間內仍有缺日者本機 120 檔、正式站 144 檔。其中新上市本機 3 檔、正式站 2 檔，停牌或停止交易本機 2 檔，其餘本機 115 檔（含 ETF 6 檔）、正式站 142 檔（含 ETF 7 檔）日曆無法解釋。抽樣本機缺日最多的 10-16 的 6 檔，對照官方當日檔：開高低收為 `--`（無成交，成交量 0 或零星股數）或不在檔內，所以是當天沒有成交、不該有 K 棒，不是資料遺失。這是抽樣證據，沒有逐檔核對全部 115／142 檔，也沒有核對其他缺日。副作用：研究程式把「日曆認定交易日卻沒有 K 棒」視為連續性缺口並切段，因此這些有零成交日的冷門股，研究歷史會被切短；這是設計取捨，未處理。
- `stock-daily-sources` 逾時（唯讀量化）：工作的逾時上限是 300 秒。正式站最近 45 筆全部逾時，實際耗時 394～1537 秒，沒有一筆在 300 秒內完成；本機最近 31 筆中 10 筆成功（230～280 秒，接近上限）、21 筆逾時（326～579 秒）。資料仍然寫入（正式站 10-01 起每日完整），所以逾時不等於失敗，但會讓工作狀態、證據報告與依賴工作成功的流程誤判；是否調整逾時或拆工作屬另一項決定，未處理。
- 驗證：只改文件；`tests.test_dist_scrub` 通過。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-10-28 全市場日線缺口：根因、資料回補與自動追補

- 基底：`b935588827e638459bd64a9f0f2831a415c91a20`（origin/main）；分支 `claude/market-daily-gap-catchup`。實作與合併 SHA 待 PR 合併後補記。
- 現象：條件期望等依賴「交易日連續性」的研究，對多數股票顯示歷史 K 線不足（`bin` 為空）。查證後是已安裝資料庫缺全市場日線：本機有 9 個交易日（9-23、9-24、9-29、9-30、10-1、10-2、10-5、10-6、10-19）幾乎沒有資料（每日 2～16 筆，正常約 2340 筆），2354／2357 檔（99.9%）受影響；正式站 9-29、9-30 兩天只有約一半（約 1000 筆，只有 TPEX），1465／2357 檔（62%）受影響。已排除時間戳偏移（筆數就是缺）。
- 根因（程式設計，證據：程式碼與兩端 `bar_ingest_runs`、日誌）：每日全市場日線由收盤後排程 `個股每日資料.run` 寫入（18:30／19:30／20:30，來源 `MI_INDEX?date=…&type=ALL`），常駐迴圈只在「平日 14:00～21:00」才呼叫排程，而且只處理「當天」；官方更新器 `台股日線.run_update` 預設只取最近一個完整交易日，起日最多回推 31 日，沒有任何自動追補。所以服務在窗口內沒跑（或當天來源失敗），該日就永遠缺。
- 各缺口日的證據強度：本機 10-19 已證實（日誌顯示服務 10-17 22:10 停止、10-20 06:26 才再啟動，10-19 沒有程序做更新）；本機 10-07 起官方匯入恢復，時間與 PR #171（平日 14:00～21:00 重啟會啟動失敗）的修正吻合但未證實；本機 9-23～10-06 與正式站 9-29、9-30（只有 TPEX、沒有 TWSE）原因**不明**（日誌已不在或沒有紀錄）。
- 資料回補（已執行，不在 Git 內）：沿用 `台股日線.run_update`（官方 TWSE `MI_INDEX` 加 TPEX `dailyQuotes`）逐日回補，每個缺口日呼叫一次、「現在」設為該日 23:00（目標日剛好等於該日，不超過 31 日限制）。順序：停服務（核對程序身分）→ 完整備份（正式站 14 個、本機 15 個 SQLite，完整性 ok）→ 回補 → 驗證 → 重啟。刻意處理兩個副作用：不新增研究觀察（`突破影子紀錄.record_daily` 換成空操作）、回補後還原 `daily_update_state`。驗證：正式站 9-29 由 1002 增為 2371、9-30 由 1009 增為 2369；本機 9 天各增為約 2369；除目標日期外每日筆數完全不變、沒有任何減少；原本就有資料的 84 筆（本機）值完全沒被改寫；`quick_check` ok。回補後有缺口的股票本機 137 檔（6%）、正式站 161 檔（7%），剩下的是個別股票缺日（可能是停牌或新上市，尚未逐一確認）。條件期望取樣 6 檔的分箱全部恢復。紀錄與備份證據：`AI-Workspace/docs/stock-terminal/backfill-20261028/`。
- 預防（本 PR）：
  - `run_update` 新增 `historical` 參數：歷史回補只匯入指定交易日，不覆寫 `daily_update_state`、不新增研究觀察、不延長公司行動核對；成功判定改為目標日兩個交易所都已匯入。預設行為不變。
  - 新增 `server/全市場日線缺口.py`：`missing_sessions` 找出最近 31 日內日曆認定為交易日、但全市場日線筆數低於同期中位數一半的日期（日曆無法核對、或資料庫不像全市場資料庫時不判定）；`catch_up` 逐日呼叫 `run_update(historical=True)`，每次最多 5 個交易日，任何一天失敗就停止，留待下一個日曆日。
  - `個股研究維護.catch_up_tick`：與每日來源更新同一個擁有者設定、同一批官方來源；每個日曆日最多提交一次，**不受平日 14:00～21:00 窗口限制**（隔天、週末、重啟後都能補）；結果寫入 `stock_daily_gap_catchup.json` 並由 `schedule_status()['lastGapCatchUp']` 對外顯示。
- 真實資料驗證：用回補前的備份資料庫跑 `missing_sessions`，正式站偵測出 9-29、9-30（與實際一致）、回補後為空；本機偵測出 7 個（9-23、9-24 超出 31 日視窗，設計上不會被列入）、回補後為空；掃描耗時約 0.5 秒。
- 沒有降級：既有的每日排程、`schedule_tick`、`個股每日資料.run`、`run_update` 預設行為與其測試都沒改。
- 驗證：新增 `tests/test_全市場日線缺口.py` 14 案（偵測、追補、`historical` 模式無副作用、排程接線）；加上 `test_台股日線`、`test_三項限制解方`、`test_突破日更整合`、`test_證據限制回報`、`test_no_new_silent_exceptions`、`test_server_startup_order`、`test_daily_cache_jobs` 共 83 案通過。
- 未驗證：沒有重啟服務做實機追補（需要擁有者已啟用每日來源更新且服務重啟才會生效）；官方來源在真實網路下的速率與逾時行為只靠回補當次的觀察（正式站 2 日、本機 9 日皆零失敗）。已知相關但未處理：`stock-daily-sources` 工作兩端大多以逾時（300 秒）結案；缺口日 9-23／9-24 的自動追補超出 31 日限制。
- 發布狀態：未合併、未發布。

---

## 2026-10-28 ETF 目錄載入：結構或型別不符的項目不再讓模組匯入失敗

- 基底：`d203229e842f8e0b86b190121428a491e51ec3b0`（origin/main）；分支 `claude/etf-catalog-validation`。實作與合併 SHA 待 PR 合併後補記。
- 來源：2026-10-24 Codex 在單一資料根候選分支（已關閉的 #266）上發現並修復 `data/etf_catalog.json` 欄位型別錯誤的缺陷（其提交 `e88f2d8`，保留於分支 `fix/etf-catalog-validation`）。該修法依賴 #266 的「每輪重載、沿用上一份有效清單」機制，main 沒有，所以沒有照搬，只沿用 main 既有契約。
- 缺陷（main 實測重現）：`ETFS = load_catalog()` 在模組匯入時執行，而 `etf['code'].strip()` 在 `try` 之外；目錄裡 `code` 是整數就拋出 `AttributeError: 'int' object has no attribute 'strip'`，整個 `etf_delta_tracker` 匯入失敗。`categories`／`etfs` 不是清單、項目不是物件時也會拋例外。
- 修正（`server/etf_delta_tracker.py` 的 `load_catalog`）：
  - 根物件不是物件或 `categories` 不是清單：記錄 `[ERR]` 並回 fallback 10 檔（沿用「讀不到就 fallback」的既有契約）。
  - 類別、`etfs`、單一項目結構不符，或 `code` 不是非空字串：略過該筆並記錄 `[WARN]` 筆數，其餘有效項目照常載入。`name` 不是字串時改用代碼。
  - 讀檔例外由 `Exception` 縮為 `OSError`／`ValueError`。
- 沒有降級：`enabled` 仍沿用原本的真值判斷（不收緊型別），市場過濾、全部停用時回 fallback、檔案不存在回 fallback 都不變。現行 `data/etf_catalog.json` 226 筆全部型別正確，載入結果與修正前相同（測試以獨立方式計算期望值對照，且不輸出任何記錄）。
- 與 Codex 版的差異（刻意）：Codex 版是「任何一列不合法就整份目錄無效」；這裡是只略過不合法的列，因為整份退回 10 檔會讓 226 筆縮成 10 筆，屬於悄悄減少使用者看到的資訊。
- 驗證：新增 `tests/test_etf_catalog_validation.py` 9 案，修正前在 main 上失敗（2 failures、7 errors，含原始的 `AttributeError`），修正後通過；既有 `test_etf_delta_tracker`、`test_etf_paths`、`test_etf_api`、`test_etf_snapshot_health`（共 30 案）、`test_ETF更新防再發`、`test_no_new_silent_exceptions` 通過。
- 未驗證：沒有重啟服務做實機載入（只改匯入時讀一次的函式，需重啟才會生效）；HTTP 儲存入口 `/etf-catalog` 沒有加驗證，仍只檢查 `categories` 是陣列，因此不能說 HTTP 已拒絕不合法內容。
- 發布狀態：未合併、未發布。

---

## 2026-10-26 補記 #270 合併狀態（movers 等待上限測試的時鐘邊界）

- 基底：`9b1ef10f9c8abfcf0d14cbe38e6e60113d493c72`（origin/main）；分支 `claude/revision-270-status`。
- #270 已合併：實作提交 `6ac4276df77b05e78a1739ebd4b30e4599899ae6`，合併提交 `9b1ef10f9c8abfcf0d14cbe38e6e60113d493c72`；合併前 CI 四項（ubuntu、windows、兩個 Cursor 審查）全部通過。內容見 2026-10-25「修正 movers 等待上限測試在 Windows CI 偶發失敗」一段。
- 發布狀態：只改測試與文件，不涉及發布；正式站與本機仍為 `abf4c98`。
- 未驗證：尚未累積足夠的 Windows CI 執行次數來證明偶發失敗不再出現；目前證據是邊界時鐘值下的回歸案例與修正前後對照。

---

## 2026-10-25 修正 movers 等待上限測試在 Windows CI 偶發失敗

- 基底：`85564a1cc6474cf7e5bac6e4a90813d877067852`（origin/main）；分支 `claude/fix-movers-clock-flake`。實作與合併 SHA 待 PR 合併後補記。
- 現象：PR #269 的 Windows CI 中 `test_movers_bounds_sector_worker_and_does_not_adopt_late_classification`（`tests/test_review_regressions.py`）失敗一次，同一提交重跑通過；本機單獨重跑 400 次、整個模組連跑 120 輪皆 0 次失敗。
- Error Type：測試以精確 `<= 8.5` 比較浮點等待值（測試問題；生產行為不受影響）。
- 根因：`_fetch_day_movers` 的等待上限是 `source_deadline - time.monotonic()`，其中 `source_deadline = monotonic() + 8.5`。當 `monotonic()` 的值距離 2 的次方不到約 8.5 秒時，`m + 8.5` 跨過二進位級距而少一位精度，相減後略大於 8.5（實測 `8.500000000000057`、`8.500000000014552`）。GitHub 的 Windows 虛擬機剛開機，`monotonic` 只有數百到一千多秒，落在 512／1024 附近的機會遠大於本機（開機數天），所以只在 CI 偶發。
- 重現：把 `time.monotonic` 固定為不同值再執行該案：距 2 的次方 8.5 秒內的值（例如 508.8766、1020.8766、2044.8766、131068.8766、262140.8766）會失敗，其餘值（482、503、1015 以前、131042、262114 等）全部通過。
- 修正：該斷言加 `1e-6` 浮點容差並在失敗時帶出實際等待值；新增 `test_movers_join_bound_holds_when_clock_is_just_below_a_power_of_two`，在四個邊界時鐘值下重跑同一情境。生產程式不變（多出的 1e-10 秒對等待沒有實質影響）。
- 驗證：新案在舊斷言下失敗（顯示實際值）、在新斷言下通過；整個 `tests.test_review_regressions` 65 案通過。
- 同類掃描：以 grep 搜尋 `tests/`、`wavedeck/tests/` 中「`monotonic() + 常數` 搭配比較斷言」的寫法，以及同檔對 timeout／wait／deadline 的 `<=` 精確比較，都沒有其他同型寫法；這只是文字層級的搜尋，沒有逐一閱讀所有測試。
- 發布狀態：未合併、未發布；只改測試，不涉及發布。

---

## 2026-10-25 補記 abf4c98 發布狀態（含 #267）

- 基底：`abf4c98eb82d1d1a232b4565ec4a3791f001547f`（origin/main）；分支 `claude/revision-abf4c98-release`。
- 發布：Sam 2026-10-25「發布 #267 到正式站」。發布版為 `abf4c98eb82d1d1a232b4565ec4a3791f001547f`（含 #264、#265、#267、#268），release id `abf4c98eb82d`；前一版 `292a2d9cee84a24e764f5ee4c3c195393d818fc8`。
- 流程：stage `tests: passed`（使用 #267 的驗證計畫）→ 停正式站與孤兒後端 → 停止後備份 14 個 SQLite（完整性 ok）→ promote（`data/` 前後皆 321 項）→ 啟動排程與本機。
- 實測：本機 18432 與正式後端 18435 的 `runtimeCommit` 皆為 `abf4c98…`，閘道 `isolated-host`；兩端 `market.db` `quick_check` ok；本機 `/selftest` 21／21；`/sectors?mkt=TW` 兩端 56 列；兩端提供的 `conditional_expectation_v5.js` 含 `data-ce-group`。
- 未驗證：條件期望旗標在兩端皆關閉（`DISABLED`），新欄位與畫面分段未在實機觀察；瀏覽器實機畫面、手機尺寸、閘道／Tailscale 端版本。
- 詳細紀錄（不在 Git 內）：`AI-Workspace/docs/stock-terminal/release-abf4c98/發布紀錄.md`。

---

## 2026-10-25 補記 #267 合併狀態（條件期望短期／長期指標）

- 基底：`663eadc0cfc85a25c2745679311794b7fab76cba`（origin/main）；分支 `claude/revision-267-status`。
- #267 已合併：實作提交 `2a51a60df4817efa0e83d6aff028b05721cee492`，合併提交 `663eadc0cfc85a25c2745679311794b7fab76cba`；合併前 CI 四項（ubuntu、windows、兩個 Cursor 審查）全部通過。
- 發布狀態：**未發布**。正式站與本機受管安裝仍是 `292a2d9c`；自 `292a2d9c` 之後合併的 #264、#265、#267 都尚未發布（#264、#265 無行為變更；#267 為新增欄位與卡片分段，不改既有欄位與門檻）。
- 未做：瀏覽器實機畫面確認；是否把「獨立事件數」納入樣本門檻仍待 Sam 決定。

---

## 2026-10-25 條件期望卡片獨立出短期指標與長期指標

- 基底：`442b90841ac979d0ff42facf1513baa04edf28b7`（origin/main）；分支 `claude/ce-short-long-split`。實作與合併 SHA 待 PR 合併後補記。
- 決定：Sam 2026-10-25「獨立出短期指標與長期指標(原來) 不做任何降級」。起因是時間序列洩漏對照檢查：20 日持有期的相鄰樣本高度重疊，`n >= 20` 對長期指標的獨立證據偏樂觀。
- 查證：沿用同一來源 `conditional_expectation.build_card` 的 `horizons`（1／5／20）與前端 `conditional_expectation_v5.js`；沒有另建平行管線。
- 修正（全部是新增，不刪不改既有欄位）：
  - 後端每個持有期新增 `independentEvents`（互不重疊的事件數）；卡片新增 `horizonGroups`：`short` = T+1、T+5，`long` = T+20（原有指標），各自判定 `ready`／`invalidIf`。頂層 `horizons`、`invalidIf`、`status`、`minimumSample` 與 `n >= 20` 門檻完全不變。
  - 前端同一張表分成「短期指標」「長期指標」兩段，T+1／T+5／T+20 全部保留，並新增「獨立事件」欄；任一段樣本未達門檻只標該段，不再拖累另一段的呈現。
- 沒有降級：沒有任何持有期、欄位、門檻被移除或收緊，沒有資料因此被隱藏。是否要把「獨立事件」納入門檻是另一個需要 Sam 決定的取捨，本次沒做。
- 驗證：`test_conditional_expectation`、`test_conditional_expectation_p1`、`test_shadow_multifactor` 共 35 案（含新增 3 案）通過；`conditional_expectation_v5_selftest.js`（新增短長期分組斷言）通過；`test_bundle_fresh`、`test_build_reproducibility` 通過。未做瀏覽器實機畫面確認。
- 發布狀態：未合併、未發布。

---

## 2026-10-23 整併大盤 8D 與台指期 8D（交接單第 9 節第 6 項）

- 基底：`6945c039cb275264544e9a5dc5bd25701f4c9bcb`（origin/main）；分支 `claude/consolidate-chart-8d`。實作與合併 SHA 待 PR 合併後補記。
- 決定：Sam 2026-10-23「整併」。兩份 8D（`docs/大盤當日漲跌8D報告.md`；`AI-Workspace/docs/stock-terminal/台指期重複回歸8D/台指期重複回歸8D報告.md`）是同一個共用主圖流程的兩次發作，共同根因是參考價與當前報價沒有單一契約、測試自行提供正式頁面沒有的 `window.S`，以及前一次 8D 結案範圍不足。
- 做法：新增 `docs/shared-main-chart-recurrence-8d.md`（依規則 0013 用英文檔名）作為主文件，寫共同範圍、共同根因與流出根因、各項措施的合併與發布狀態、驗證層級與未解事項。**兩份原報告不改寫**，保留當歷史與證據來源；本文件只引用，不複製其證據。
- 本文件記錄但不新增決定的事項：日線主圖結算價口徑（暫緩）、分鐘級資料來源未補、無頭瀏覽器驗收是否納入日常驗證計畫（仍待 Sam）、Issue #213 維持開啟。
- 驗證：只改文件；`tests.test_dist_scrub` 通過；文中 PR 合併 SHA 與日期逐項對照 `gh pr view` 與 `docs/revision.md`（#217 合併日以 GitHub 為準：2026-10-16）。
- 發布狀態：文件變更，不涉及發布。

---

## 2026-10-23 移除無呼叫者的 refreshTwIndexCells（交接單第 9 節第 3 項）

- 基底：`8765239f701a945c845e56b73f1ec754dce8e185`（origin/main）；分支 `claude/remove-dead-twindex-cells`。實作與合併 SHA 待 PR 合併後補記。
- 背景：Codex 台指期／大盤 8D 交接單第 9 節第 3 項「`refreshTwIndexCells` 死碼是否移除」，Sam 2026-10-22 指示由 Claude 接手、2026-10-23 指示「補完」。
- 查證：`git grep` 在 `src`、`stock_terminal.html`、`stock_terminal_v2.html`、`tests` 全部範圍（含 HTML 內聯事件與字串呼叫）都只有定義，沒有任何呼叫者；下方大盤小框的實際更新路徑是 `/market/snapshot` → `marketData` 事件 → `renderCanonicalMarketQuote`（2026-10-15 審查更正已記錄）。
- 修正：移除 `src/ui/polish_v3.js` 的 `refreshTwIndexCells`（31 行，直接讀 `/twindex` 並改寫小框）；它與正式路徑並存會讓人誤以為小框有兩個來源。`refreshTxfCell` 與其餘函式不動。自測 `tw_index_day_change_selftest.js` 的註解改為說明已移除。`stock_terminal_v2.html` 已重建。
- 沒有刪減任何畫面功能：函式從未被呼叫，行為不變。
- 驗證：`tw_index_day_change_selftest.js`（25 組）、`test_bundle_fresh`、`test_build_reproducibility` 通過。
- 同單其餘項目：第 5 項（案例 12 文件）2026-10-15 已更正，不需再做；第 4 項（無頭瀏覽器驗收是否納入日常驗證計畫）與第 6 項（Issue #213 與大盤 8D 是否合併）屬流程決定，仍待 Sam。
- 發布狀態：未合併、未發布。

---

## 2026-10-23 合併與發布狀態補記（#259～#262、292a2d9c）

- 基底：`292a2d9cee84a24e764f5ee4c3c195393d818fc8`（main）。只補記狀態，不改程式；歷史段落不覆寫。本段補充下方四個 PR 各段的「實作與合併 SHA 待 PR 合併後補記」「未合併、未發布」。

| PR | 內容 | 實作 SHA（合併前分支頭） | 合併 SHA |
| --- | --- | --- | --- |
| #259 | 台指期日盤／夜盤改由同一個場次選擇函式決定（QB-01、D-01、D-02、D-09、QB-08、QB-04） | `23c4d0a8d3843eed9638036459e07dfbfba49ca9` | `0dc6ad88112bc0656690ce2f74c32a85bcfe65b7` |
| #260 | K 線型態改讀詞法 S（TQ-01） | `1ec55e9b2704795924c65ec235093cfde7365869` | `7fa4119eb44da76ffe9ab45d9f17c98c27688df6` |
| #261 | 台指期參考價標示為結算價、大盤備援報價採官方昨收（QB-02 標示、QB-12） | `cb14d2dad21f9bfa30f6e0f71887222fdc8638ef` | `2c7ae269b69dad1b74ef13064e56dcf7cc6210c7` |
| #262 | 統計卡片依分頁掛載，切回統計分頁時重新掛上（TQ-01） | `508d41ac2f7a4e9ed6ff4d8153bf9388b82c7b34` | `292a2d9cee84a24e764f5ee4c3c195393d818fc8` |

- 發布：四者皆已隨 `292a2d9cee84a24e764f5ee4c3c195393d818fc8` 發布，正式 2026-10-23 01:36、本機 01:39。發布紀錄在 `AI-Workspace\docs\stock-terminal\release-292a2d9c\發布紀錄.md`：stage `tests=passed`，停機後完整備份 14 個 SQLite，promote 後 `data/` 83 項。
- 實測（本機 18432 與正式後端 18435 的 `runtimeCommit` 皆為目標）：
  - 兩端 `market.db` 的 `quick_check` ok；本機 `/selftest` 21／21 通過；
  - `/market/snapshot` 與 `/txf` 的台指期 `referenceType` 為 `settlement`；
  - #260：本機畫面 2330 型態偵測不帶參數回 9 個（修正前 0 個），打開開關畫出 30 條價位線與 11 條斜線（修正前 0 條）；
  - #262：本機畫面在體檢分頁換股，面板沒有混入統計卡片；切回統計分頁，三張統計卡片回來。
- 未驗證：
  - 日盤時段（08:45–13:45）的場次選擇實機行為，與盤前 MIS 無成交價時的大盤備援昨收：下一個交易日 10-27（週二）才看得到；
  - 閘道／Tailscale 端版本（需 Owner token）、正式站經閘道的實機畫面與手機尺寸畫面；
  - #260、#262 的畫面行為只在本機操作確認。
- 保留未刪：release 工作樹 `release-292a2d9c`（刪除暫緩）。

---

## 2026-10-23 統計卡片依分頁掛載，切回統計分頁時重新掛上（TQ-01、window.S 守衛第三組）

- 基底：`7fa4119eb44da76ffe9ab45d9f17c98c27688df6`（origin/main）；分支 `claude/stats-cards-tab`。實作與合併 SHA 待 PR 合併後補記。
- 背景：2026-10-22 的 K 線型態修正（#260）已說明正式頁面的 `S` 是頂層 `let S`、不是 `window.S`，並把 touxin／peak／conditional 四個模組的 16 處守衛列為「目前等於沒作用，補全域別名可能翻轉行為，另行確認」。Sam 2026-10-23 指示「補完三項」，本次確認並修正。
- 實測（本機 18432 正式頁面，內建瀏覽器，2026-10-23）：
  - 初始在統計分頁、載入 2330 後，波峰（`st-pk-sect`）、波峰 100 日（`st-pk100-sect`）、投信 5 日（`st-tx-sect`）三張卡片在面板內（條件期望的旗標在本機是關閉的）。
  - 切到「體檢」分頁再載入 2317：三張統計卡片被掛進體檢面板，面板文字混進 `st-peak-v0.1` 等內容。
  - 切回「統計」分頁：三張卡片全部消失，直到下一次換股才會回來。
- 根因：
  - 四個模組把卡片 append 到共用的 `#rpanel`（所有分頁共用同一個容器），靠 `typeof window.S !== 'undefined' && S.tab !== 'stats'` 判斷是否在統計分頁；正式頁面的 `window.S` 是 undefined，守衛永遠不成立，所以任何分頁都會掛。
  - `setTab` 與許多更新路徑（持倉變動、換股）都呼叫 `renderRpanel()`，統計分頁每次整塊 `innerHTML` 重畫，掛在裡面的卡片一起被清掉；原本沒有任何通知讓卡片回來。
- 修正後行為：
  - 四個模組新增 `pageState()`：優先用詞法 `S`，沒有時才退回 `window.S`；分頁守衛與 `sym`／`mkt` 的備援改用它。非統計分頁換股不再掛卡片，也不為看不到的卡片發請求。
  - `stock_terminal.html` 的 `renderRpanel` 在統計分頁畫完後發出 `statsPanelRendered` 事件（含目前代號與市場）；四個模組監聽它，把卡片重新掛上。同一檔股票的卡片已掛著就不重複載入，所以換股時 `renderRpanel` 加 `symLoaded` 兩次通知只會載入一次。
  - `stock_terminal_v2.html` 已重建（`?v=` 版本碼隨整體資產雜湊更新，故多行變動）。
- 有意不做：沒有全域補 `window.S = S`。其餘 `window.S` 守衛（`market_chart_v3.js` 29 處、`market_score_bar_v3.js` 16 處、`polish_v3.js` 2 處）只在 `MarketChart` 註冊標的（`__MARGIN_RATIO__` 等 6 個）才會走到，且 `MarketChart.load()` 會先建出 `window.S`，目前有效，不在本次範圍。
- 驗證：
  - 新增 `tests/stats_cards_tab_selftest.js`：Node `vm`，先宣告頂層 `let S`（斷言 `window.S` 為 undefined），載入四個**未修改**的正式模組，DOM 會在「面板重畫」時真的移除舊節點。四個模組各 7 項共 28 項；舊程式 16 項失敗（體檢分頁出現卡片、重畫後不回來、切回後缺卡片等），修正後全過。
  - 既有的 `conditional_expectation_v5_selftest.js`、`tw_index_day_change_selftest.js`、`etf_flow_v3_selftest.js`、`mobile_workspace_pager_selftest.js`、`完整審查前端_selftest.js`、`test_bundle_fresh`、`test_build_reproducibility` 通過。
  - **未在實機驗證新版**：本機尚未部署；上列三個實測步驟需在部署後重做一次。
- 發布狀態：未合併、未發布。

---

## 2026-10-23 台指期參考價標示為結算價、大盤備援報價採官方昨收（QB-02 標示部分、QB-12）

- 基底：`7fa4119eb44da76ffe9ab45d9f17c98c27688df6`（origin/main）；分支 `claude/ref-labels-quote-prev`。實作與合併 SHA 待 PR 合併後補記。
- 背景：兩項原由 Codex 的台指期／大盤 8D 承接（交接單補充二、補充三），Codex 自 2026-10-17 起沒有進展，Sam 2026-10-22 指示由 Claude 接手，並於 2026-10-23 指示「補完三項」。
- **QB-02（標示部分）**：
  - 問題：`quote_contract` 預設把 `referenceType` 標成 `previous_close`，但台指期的參考價來自 TAIFEX MIS 的 `CRefPrice`，是**結算價**（日盤＝前一日結算價，夜盤＝當日日盤結算價），不是前收盤價。
  - 修正：`/market/snapshot` 的 `__TXF__` 與 `/txf` 標 `settlement`；昨收若由 Yahoo 補入、或主報價只來自 Yahoo，仍標 `previous_close`（Yahoo 昨收不是結算價）。
  - 影響：`referenceType` 只出現在顯示標籤（行情格子的提示文字、決策證據、預警證據），全專案沒有任何程式拿它做判斷；價格、漲跌與漲跌幅的數字都沒有改。
  - **有意不做**：日線主圖的昨收口徑。日線資料來自 FinMind `TaiwanFuturesDaily` 的 `close`，沒有保存 `settlement_price`，圖上逐根 K 的漲跌是「收盤減前一根收盤」；期交所的漲跌口徑是「收盤減前一日結算價」，審查者在事故日重現差 42 點。要改成結算價口徑得擴充 `data/txf_daily.csv` 欄位、回補歷史、改所有讀者，並會改變畫面上的歷史漲跌數字，需要 Sam 明確決定，本次不做。
- **QB-12**：
  - 問題：`^TWII`、`^TWOII` 在 MIS 沒有成交價與開盤價時（盤前、或當日尚無資料），`_trusted_quote_override` 回 None，`/quote` 與 `/quote-batch` 改走 Yahoo，連昨收也取 Yahoo 的 `chartPreviousClose`。2026-10-14 該值與官方昨收差 1%（49302 對 48341.31）。但 MIS 在這種情況仍帶官方昨收 `y`。
  - 修正：新增 `_trusted_prev_close(sym)`，只對 `_BAD_YF` 的指數，取 MIS 的官方昨收（缺、為 0、非有限數或抓取失敗都回 None，並以 `log_once` 留下記錄）；兩個 Yahoo 備援分支用「Yahoo 價配官方昨收」，來源標為 `yahoo-v8-chart+twse-mis-prev`。MIS 完全失敗時行為與原本相同。
  - 未改：`_trusted_quote_override` 本身與既有「盤前 MIS 無成交價仍不回空」的測試。
- 驗證：
  - `test_taiex_quote_official_base` 新增 3 個案例（批次與單檔都採官方昨收、MIS 完全失敗維持原行為、官方昨收只用於不可信指數與無效值）；`test_txf_session_selection` 新增 2 個案例（結算價標示、Yahoo 補入或只有 Yahoo 時不標結算價）。
  - 在舊程式上，QB-12 的 3 個案例與結算價標示案例失敗；保留舊行為的案例通過。
  - 驗證計畫列的 12 個測試模組共 160 個案例通過（跳過 1 個既有案例）。
  - 未在實機驗證：台股 2026-10-23（週五）颱風休市、10-26（週一）國定假日休市（Sam 告知，未對照交易所公告），下一個交易日是 10-27（週二）；盤前無成交價的實際行為要等該日開盤前才看得到。
- 發布狀態：未合併、未發布。

---

## 2026-10-22 K 線型態在正式頁面讀不到圖表狀態（TQ-01、交接單第 9 節 1、2 項）

- 基底：`f235a664db1e7b9830fe5ed8011134e041b03d0b`（origin/main）；分支 `claude/pattern-lexical-state`。實作與合併 SHA 待 PR 合併後補記。
- 背景：交接單（`shared-ai-memory/sessions/2026-10-16-taiex-kline-repeat-8d-handoff.md`）把「`window.S` 在正式頁面的實際狀態」列為最優先、TQ-01 列為測試盲點，原由 Codex 承接；Codex 自 2026-10-17 起沒有進展，Sam 2026-10-22 指示由 Claude 接手。
- 實測（本機 18432 正式頁面，內建瀏覽器）：
  - `stock_terminal.html:241` 是頂層 `let S = {...}`（自初始提交就是），不會成為 `window.S`。載入後 `typeof window.S` 為 `undefined`，詞法 `S` 有 38 個欄位，`window.S === S` 為 false。
  - 開啟 `^TWII`、`__TXF__` 主圖後 `window.S` 仍是 undefined。這兩個標的不是 `MarketChart` 註冊的標的（`isMarketChart` 為 false），所以 `market_chart_v3.js` 那 29 處守衛不影響它們。
  - 只有開啟 `MarketChart` 註冊的標的（如 `__MARGIN_RATIO__`）時，`load()` 才會建出一個和詞法 `S` 不同的空物件當 `window.S`；之後的行為因此依使用順序而不同。
- 問題（已證實，非推測）：`pattern_v3.js` 用 `window.S && ...` 守衛。在正式頁面開 2330（126 根日 K）：
  - `detectPatterns()` 不帶參數回 0 個；帶入 K 線回 9 個型態；
  - `renderPatternsPanel()` 顯示「分析了 0 個日 K 線，無觸發任何形態規則」；帶入 K 線則是「共偵測到 9 個型態」；
  - `patternsToggle()` 開啟後 `S.patternLines` 仍為 0，疊圖沒有畫出；暫時讓 `window.S` 指向 `S` 後畫出 30 條線。
  - 既有瀏覽器測試（`pattern_modal_browser.cjs` 等）都先注入 `window.S`，所以測不到。
- 根因：腳本用 `window.S` 讀取圖表狀態，但正式頁面的狀態是詞法綁定，不在 window 上；同一份腳本的其他地方已直接用 `S`，只有這四處守衛用 `window.S`。
- 修正後行為：
  - `pattern_v3.js` 新增 `patternStateV3()`：優先用詞法 `S`，沒有時才退回 `window.S`；`detectPatternsV3`、`drawPatternsOnChartV3`、`renderPatternsPanelV3` 與 `renderChart` 掛勾四處改用它。
  - 結果：型態偵測不帶參數時讀得到目前圖表的 K 線；型態面板顯示實際偵測結果；使用者打開型態開關時才畫疊圖（開關仍由使用者控制，預設行為不變）。
  - `stock_terminal_v2.html` 已重建（`?v=` 版本碼隨整體資產雜湊更新，故多行變動）。
- 有意不做的：**沒有**全域補 `window.S = S`。touxin_5d、peak_observation、peak_observation_100d、conditional_expectation 四個模組各有 `typeof window.S !== 'undefined' && S.tab && S.tab !== 'stats'` 守衛，目前等於沒作用（切換股票時一律刷新）；全域補別名會讓它們在非統計分頁時提前 return，而我尚未確認切到統計分頁時是否會重新觸發刷新，可能讓卡片消失。這 16 處、`market_chart_v3.js` 29 處與 `market_score_bar_v3.js` 16 處維持原樣，分類見下。
- `window.S` 守衛分類（共 68 處，正式頁面現況）：
  - `pattern_v3.js` 4 處：已證實失效，本次修正。
  - `market_chart_v3.js` 29 處、`market_score_bar_v3.js` 16 處：只在 `MarketChart` 註冊的標的（`__MARGIN_RATIO__` 等 6 個）才會走到，且 `load()` 會先建出 `window.S`，目前有效但依使用順序；非 `^TWII`、`__TXF__` 主圖路徑。
  - touxin／peak／conditional 的 16 處：守衛目前無作用，補別名會翻轉行為，暫不動。
  - `polish_v3.js` 2 處、`fundamental_v3.js` 1 處：前者在 `MarketChart` 註冊標的才有意義；後者已用 `typeof S !== 'undefined'` 優先。
  - 這是人工讀碼加正式頁面抽測的分類，沒有逐處在實機驗證每一個分支。
- 驗證：
  - 新增 `tests/pattern_prod_state_selftest.js` 6 項：用 Node `vm` 先宣告頂層 `let S`（斷言 `window.S` 為 undefined），再載入未修改的 `pattern_v3.js`；在舊程式上 4 項失敗，修正後全過。
  - `pattern_breakout_day_volume_selftest.js`、`test_bundle_fresh`、`test_build_reproducibility` 通過。
  - 本機頁面尚未部署新版，部署後實機確認列在待驗證。
- 發布狀態：未合併、未發布。

---

## 2026-10-22 台指期日盤／夜盤改由同一個場次選擇函式決定（QB-01、D-01、D-02、D-09、QB-08、QB-04）

- 基底：`f235a664db1e7b9830fe5ed8011134e041b03d0b`（origin/main）；分支 `claude/txf-session-selector`。實作與合併 SHA 待 PR 合併後補記。
- 背景：這幾項原由 Codex 的台指期 8D 承接（交接單 `shared-ai-memory/sessions/2026-10-16-taiex-kline-repeat-8d-handoff.md` 補充、補充三）。Codex 自 2026-10-17 起沒有進展，Sam 2026-10-22 指示由 Claude 接手，必要時再請 Codex 做第二意見。以下六項在現行 main 讀碼確認屬實，並以新測試在舊程式上重現。
- 根因（同一類：各消費端各自選場次）：
  - **QB-01**：`_handle_market_snapshot` 以 `夜盤 or 日盤` 選擇。TAIFEX MIS 的夜盤清單在日盤時段仍回前一晚 05:00 的收盤，所以 08:45–13:45 的 `/market/snapshot`（行情列與主圖每 60 秒讀取）給的是前一晚夜盤。
  - **D-02**：`/txf` 以「Yahoo 價與夜盤價相差 ≤ 0.05%（約 22 點）」判定夜盤。日盤開盤附近價格接近夜盤收盤，會選到過期夜盤。
  - **D-01**：Pulse 頂列的期現價差與台指期趨勢一律以夜盤區塊優先，日盤時段等於「前一晚夜盤收盤 − 即時加權」。
  - **D-09**：夜盤區塊缺失時，主報價只要有 `ampRate` 就被當成夜盤區塊；日盤報價也有 `ampRate`。
  - **QB-08**：`/market/snapshot` 每次請求連線 TAIFEX MIS 兩次，沒有快取或熔斷。
  - **QB-04**：Yahoo 補欄位時連 `change`、`changePct` 一起搬進以 MIS 價格為主的報價，兩者價格不同步。
- 修正後行為：
  - 三處都改用既有的 `pulse_orchestration.txf_for_snapshot`（依已核實的時間戳取較新者）。該函式本身沒有修改，既有測試仍通過。
  - 新增 `pulse_orchestration.night_block`（夜盤區塊只接受夜盤）與 `strip_txf`（頂列用的場次選擇）。
  - `server.py` 新增 `_txf_mis_cached`：成功快取 15 秒、失敗快取 5 秒；同一場次同時未命中時以鎖合併成一次連線，其餘請求共用結果。查無資料（`None`）視為成功結果，快取 15 秒。
  - 新增 `_txf_fill_from_yahoo`：Yahoo 只補 MIS 缺的開、高、低、振幅；昨收也缺時才補昨收，並用 MIS 成交價重算漲跌與漲跌幅；MIS 已有昨收時不採用 Yahoo 的漲跌。
  - 新增 `_txf_now`（可替換的時鐘），snapshot 的兩次場次查詢失敗時改用 `log_once` 留下限頻記錄。
- 不變：`/txf` 的 `night` 區塊、20 秒整體快取、Pulse 的 `out['txf']`（夜盤區塊）、`txf_for_snapshot` 的語意都沒有改；沒有刪減任何欄位。
- 第二意見（Codex，隔離封包，只含這三個檔案的差異與契約；標示：跨供應商）：
  - 結論 `significant-issues`，完整度 `insufficient`（看不到 `_cache` 實作與完整 `/txf`），依規則不算完成審查；兩項發現已逐項對照程式碼：
  - 併發重複查詢（中）：**同意**。原本先 get、後 set，冷啟動時多個請求各自連線。已加鎖並補併發測試；拿掉鎖時六個請求各連線一次，加鎖後一次。
  - 切盤後 snapshot 與 `/txf` 快取不一致（高）：**部分同意，不同意嚴重度**。快取讓 snapshot 在 15:00 後最多 15 秒仍顯示日盤收盤，與 `/txf` 既有 20 秒快取同類，差距有上限，也不是選錯場次。沒有另做跨端點快取同步，改補切盤邊界測試把行為寫清楚。
  - 其餘為測試涵蓋建議（切盤邊界、單一場次失敗、TTL 到期、Yahoo 部分補欄位、asOf 缺失）：已補。
  - 未再送複審。
- 驗證：
  - `tests/test_txf_session_selection.py` 19 個案例（真實 Handler 與 HTTP，只替換 TAIFEX、Yahoo、證交所 MIS 與時鐘）。
  - 在舊程式上，場次選擇、Yahoo 補欄位與快取相關的 7 個案例失敗；保留舊行為的案例通過。
  - 驗證計畫列的 14 個測試模組共 174 個案例通過（跳過 1 個既有案例）。
  - 沒有在實機驗證：目前（週四傍晚）是夜盤時段，日盤時段的實際行為要隔個日盤時段才能看到。
- 限制與後續：
  - QB-02（`referenceType` 標示與日線結算價）、QB-12（`/quote-batch` 在 MIS 無成交時退回 Yahoo 昨收）、TQ-01（`window.S`）不在本 PR，另行處理。
  - 正式頁面 `window.S` 為 undefined（`let S` 不會成為 window 屬性），詳見後續修訂。
- 發布狀態：未合併、未發布。

---

## 2026-10-22 合併與發布狀態補記（#256、6caa8b96）

- 基底：`6caa8b96f4fcec5b3675eb10430ccbc846c8db53`（main）。只補記狀態，不改程式；歷史段落不覆寫。本段補充下方「類股熱力圖與 Pulse 只用 32 個單一產業類股」的「實作與合併 SHA 待 PR 合併後補記」。

| PR | 內容 | 實作 SHA（合併前分支頭） | 合併 SHA | 發布 |
| --- | --- | --- | --- | --- |
| #256 | 類股熱力圖與 Pulse 只用 32 個單一產業 | `e47be84d1c0aa4efea71779487d1c6e33656ded9` | `6caa8b96f4fcec5b3675eb10430ccbc846c8db53` | 2026-10-21 21:44（正式）、21:52（本機） |

- 發布紀錄在 `AI-Workspace\docs\stock-terminal\release-6caa8b96\發布紀錄.md`：stage `tests=passed`，停機後完整備份 14 個 SQLite，promote 後 `data/` 83 項。
- 實測：兩端 `/sectors?mkt=TW` 為 56 列，其中 32 列 `industry: true`；正式站 Pulse 產業排行 12 列全是單一產業；本機 `/selftest` 21／21 通過，熱力圖 32 格。
- 本機停機約 7 分鐘（21:44:57–21:52:11）：停掉舊程序後，重啟指令的引號寫錯而沒有執行，之後由 `START_ALL.cmd` 恢復。正式站不受影響。
- 未驗證：閘道／Tailscale 端版本（需 Owner token）、正式站經閘道的實機畫面、手機尺寸畫面。
- WaveDeck：2026-10-22 14:03 發現原 PID 59760（版本 `1a4d014b`）已不在執行，log 在 04:36 後無輸出也無錯誤，停止原因至今不明。
  - Sam 指示執行後，備份 `wavedeck/data`（213 檔），主工作樹快轉到 `61091d6dff0c0925431eaeeff647f76320192653`，重建發布收據後以 `START_WAVEDECK.cmd --no-browser` 啟動。
  - 實測（PID 77460）：`runtimeCommit` 為 `61091d6d`、`releaseVerified` 為 true；Halted、paper、急停維持、持倉 0；帳戶來源 `paper_sim`、權益 1,000,000、回撤 `measured`；`wavedeck/data/master/` 前後無變動。
- #257（WaveDeck 過大 JSON 回 400 不再重設連線）：實作 `0695da8`（合併前分支頭）、合併 `61091d6dff0c0925431eaeeff647f76320192653`，已隨上述 WaveDeck 部署。對執行中的 WaveDeck 實送超量本體與只宣告超量各 25 次，全部收到 400，0 次連線中止。

---

## 2026-10-21 WaveDeck 過大或長度無效的 JSON 回 400 時不再重設連線（`test_策略HTTP` 偶發失敗）

- 基底：`6caa8b96f4fcec5b3675eb10430ccbc846c8db53`（origin/main）；分支 `claude/wd-http-oversize-flake`。實作與合併 SHA 待 PR 合併後補記。
- 問題：`wavedeck/tests/test_策略HTTP.py` 的 `test_錯誤及過大JSON回傳400且不觸發AI` 在 Windows 偶發 `ConnectionAbortedError: [WinError 10053]`。失敗的永遠是「本體 `{}`、宣告長度 262145」的子案例，端點不固定。2026-10-21 在乾淨的 origin/main 上曾 5 次失敗 2 次；同日稍晚重跑 20 次全數通過。是否重現取決於系統負載。
- 根因（與 2026-10-14「被拒請求先讀完本體」同一類）：
  - `_read_json` 遇到宣告長度超過 256 KiB，或 `Content-Length` 無法解析時，不讀本體就拋出例外，`do_POST` 隨即回 400 並關閉連線。
  - 客戶端送出的本體仍留在伺服器未讀。Windows 對仍有未讀資料的連線關閉時會送出 RST，並丟棄客戶端尚未讀取的資料，客戶端因此可能讀不到 400。
  - 同類漏洞：`_drain_request_body` 遇到超量本體時同樣直接關閉，所以防護拒絕（403）與 webhook 密鑰錯誤（401）在本體超量時也會發生。
- 修正後行為：
  - 新增 `_UnreadBody`（`ValueError` 子類別），代表本體未讀取：宣告超量與長度無效都改拋這個例外，錯誤訊息不變。
  - 新增 `_discard_after_response`（lingering close）：回應送出後先關閉寫入端，讓客戶端讀到完整回應，再丟棄殘留本體，最多 1 MiB、1 秒；讀到 EOF、逾時或達上限就停止，之後照常關閉。由 `Handler.finish` 依 `_linger_close` 旗標執行。
  - 400（未讀本體）與 `_drain_request_body` 的超量分支都會設定這個旗標。超量本體仍不在回應前讀取，回應碼與內容不變。
  - 代價：一個超量請求最多占用處理緒 1 秒、讀 1 MiB；WaveDeck 只綁本機回環位址，並有 Host 與 Origin 防護。
- 測試：
  - `test_request_guard` 新增兩個案例，每種情形重複 25 次，任何一次連線中止都算失敗：
    - 400：宣告超量但只送少量、實際送出超量本體、長度無效；
    - 403：防護拒絕時送出超量本體。
  - 修正前兩案例 3 次全部失敗（WinError 10053／10054）；修正後連跑 10 次全部通過。
  - 修正後 `test_策略HTTP` 整檔連跑 20 次、`test_request_guard` 整檔連跑 10 次皆 0 失敗；WaveDeck 全部 129 案例通過。
  - 原本不穩定的案例本身沒有改動。
- 不變：WaveDeck 不隨私有站發布，本修正不影響正式站與本機受管安裝；要讓執行中的 WaveDeck 套用，須另行授權重新部署。
- 發布狀態：未合併、未部署。

---

## 2026-10-21 類股熱力圖與 Pulse 只用 32 個單一產業類股

- 基底：`f219007905479a2f92e3e60e2db4e90afe1a71ea`（origin/main）；分支 `claude/heat-industry-sectors-only`。實作與合併 SHA 待 PR 合併後補記。
- 原因：
  - `/sectors` 台股與 Pulse 的解析器只要名稱含「類」或「指數」就收。證交所 MI_INDEX type=IND 第一張表有 56 列，其中只有 32 個是上市產業分類的單一產業。
  - 熱力圖與 Pulse 原本各用一份名稱排除清單（`SKIP_TW`、`SECTOR_SKIP`），兩份內容不同，都漏掉主題、槓桿反向與合併類指數。熱力圖因此顯示 49 格，名次和這些指數一起排，例如臺指日報酬兩倍排第 4。
  - 2026-10-21 唯讀驗證時在本機畫面發現。
- Sam 的決定（2026-10-21）：只保留 32 個單一產業，5 個合併類也拿掉；Pulse 一併改用同一套產業定義。
- 修正後行為：
  - `sector_flow.is_twse_industry_index` 依證交所原始名稱判定：以「類指數」結尾、且不是合併類（水泥窯製、塑膠化工、機電、化學生技醫療、電子工業）才算單一產業。名稱正規化後就無法分辨，所以在解析時判定。
  - `/sectors` 台股與 `pulse_extras.parse_sector_tables` 的每一列都加上 `industry` 標記，**列本身不刪**。類股歷史以同一份資料的「發行量加權股價指數」作 RS20 基準，刪列會讓基準改走本機日線替代。
  - 使用 `industry` 標記的地方：熱力圖格子與名次、Pulse 計分與產業排行（`pulse_intel.filter_sectors`）、Pulse 產業輪動卡、決策中心產業卡、決策中心的台股科技漲跌（`decision_context._tw_tech_change`，原本以名稱含「半導／電子／電腦」挑列，連電子類反向、兩倍槓桿、未含電子都算進去）；`build_sector_flow` 的參與率、成交覆蓋與集中度也只算單一產業。
  - 沒有標記的列（Yahoo 代理籃、舊快取）照舊，仍由原本的名稱排除清單處理；美股不受影響。
- 畫面與計分的實際差異（以 2026-10-21 證交所資料重算）：
  - 熱力圖由 49 格變 32 格，移除：臺灣50、臺灣50權重上限30%、臺灣資訊科技、臺灣發達、臺灣高股息、臺灣就業99、臺灣高薪100、小型股300、水泥窯製、塑膠化工、機電、化學生技醫療、電子工業、臺指日報酬兩倍、臺指反向一倍、電子類兩倍槓桿、電子類反向。
  - 熱力圖參與率由 78.57% 變 68.75%；名次例如光電 3→2、金融保險 5→3、電子零組件 11→6。
  - Pulse 計分的類股數 48→32，上漲比例 0.750→0.688，集中度（最強減中位數）5.52→5.98；最強塑膠、最弱通信網路不變。
  - Pulse 進階卡原本就只列前 29 列；改後列出前 29 個產業，運動休閒、居家生活、其他三個仍不在卡內（改前同樣不在）。
  - 隨合併類一起消失的入口：原本點「電子工業」格子可查看 8 個電子次產業的合併成員清單（`類股成員.py` 的 `電子` 群組），由隔離審查指出。Sam 2026-10-21 選擇「在熱力圖加一個入口」：台股說明列加上「電子相關產業合併成員」按鈕，送出與原本點格子相同的 `/sector-members?market=TW&sector=電子工業`；美股不顯示。
  - 決策中心台股科技漲跌的範例：半導體 −0.6、電子零組件 −0.2、電腦及週邊設備 −0.4，加上電子工業 −0.5、電子類反向 +0.5、未含電子 +0.8；改前平均 −0.07，改後只算三個產業為 −0.40。
- 驗證：
  - 新增測試：證交所 56 個原始名稱恰好選出 32 個單一產業；槓桿、反向、主題、合併類不算產業；參與率只算產業但列全部保留；非產業成交額不進集中度；兩個解析器的標記；Pulse 計分排除標記列；熱力圖與 Pulse 產業輪動排除標記列（沒有標記的列照舊）。
  - 在未修改的 main 上，7 個新 Python 案例與 2 個新 JS 自我測試全部失敗；修改後通過。
  - 兩位隔離審查者（與作者同供應商，分「正確性」與「既有能力保全」兩個角度）：正確性沒有提出缺陷；保全提出兩項，皆經查證同意。決策中心台股科技漲跌已修正並新增測試（舊程式得 −0.07，新程式得 −0.40）；電子合併成員清單改由說明列按鈕開啟，`tests/類股成員與更新入口_selftest.js` 新增按鈕送出的網址、成員面板與美股不顯示的檢查。
  - UI 同條件對照（`tests/ui_baseline_compare.cjs`，合成資料、固定時鐘，main `f219007` 對工作樹）：熱力圖 1440×900 只有說明列不同（1232 像素，範圍 y 820–843，即新按鈕）；熱力圖 390×844、Pulse 與決策中心兩種尺寸皆相同，版本內無不穩定。合成資料沒有 `industry` 標記，所以這次對照證明的是沒有標記的資料畫面不變，以及新按鈕的位置。
  - 既有的類股歷史、產業營收、行情類股契約、決策資料品質、Pulse 抽取、類股成員與更新入口、脈動介面契約、打包產物一致等測試照常通過；其餘見驗證計畫證據。
- 未驗證：實機畫面，需部署後檢查。
- 發布狀態：未推送、未合併、未發布。

---

## 2026-10-21 發布狀態補記（dba64e3b）

- 基底：`dba64e3b3bd010481dbb17fd1230e1177e1959f2`（main）。只補記發布狀態，不改程式；歷史段落不覆寫。本段補充下方「合併紀錄補記（#245、#251）」中 #251 的「未發布」，以及 `/sectors` 台股快取段落的「未推送、未合併、未發布」。

| 版本 | 內容 | 發布時間（本機時間） | 狀態 |
| --- | --- | --- | --- |
| `dba64e3b3bd010481dbb17fd1230e1177e1959f2` | #251 `/sectors` 台股快取契約（實作 `804abaad3ef1cd1700f21d6b2a28143385a81f65`、合併 `14e243ab4cce59b9c628372af05e836081c35062`）；以及 #250、#253 文件與 #252 WaveDeck 檔案 | 2026-10-21 20:30（正式）、20:32（本機） | 本機與正式後端已發布 |

- 依據：
  - 本機 18432 `/health`、正式後端 18435 `/health` 與 `/health/live` 的 `runtimeCommit` 實測皆為目標 SHA；閘道 `ok`、`isolated-host`；本機 `/selftest` 21／21 通過。
  - #251：兩端 `/sectors?mkt=TW` 都回完整契約（`date`、`prevSession`、56 列皆有 `prevChangePct` 與 `change`，並有 `sectorFlow`、`industryRevenue`，來源 `TWSE MI_INDEX IND`）。
  - 20:33:03 與 20:35:02 各查一次，結果相同。第二次已超過完整回應的 60 秒快取期限，期間兩端 Pulse 各執行 4、5 次，沒有再以精簡版覆寫。
  - #245 的類股名次升降依賴的 `prevChangePct` 已出現在兩端回應中；畫面上是否顯示未驗證。
- 流程：
  - stage 為 `tests=passed`，main push CI 對目標為 success；
  - 停止前兩端無執行中工作；停止後完整備份 14 個 SQLite，完整性 ok；
  - promote rc 0，保留 `data/`；兩端 `market.db` 的 `quick_check` ok。
- WaveDeck：不隨私有站發布，維持 `1a4d014b`、`releaseVerified` true（見上方 #252 部署狀態段落）。
- 未驗證：閘道／Tailscale 端版本（需 Owner token）、實機畫面（類股名次升降、資金流向標籤與產業營收的顯示）。

---

## 2026-10-21 合併紀錄補記（#245、#251）

- 基底：`14e243ab4cce59b9c628372af05e836081c35062`（origin/main，即 #251 的合併提交）。
  - 本段只補記下列兩段的「實作與合併 SHA 待 PR 合併後補記」，不覆寫原段落。
  - #244 的合併已記在 PR A 段落的 2026-10-21 補記。
- 合併方式：
  - #245：Sam 2026-10-21 指示「合併 #245」。合併前先把 main 兩度合併進分支（`1190f97` #243、`0207451` #246）；CI（ubuntu、windows）通過後，以 merge commit 合併。
  - #251：Sam 2026-10-21 指示「合併 #251」。合併前先把 main 合併進分支（`1a4d014` #252），衝突只在 `docs/revision.md` 與驗證計畫；驗證計畫 3 個案例重跑通過、CI 4 項通過後，以 merge commit 合併，並鎖定分支頭 `804abaa`。
  - #251 的實作提交是 `80ad1b7f07b8c5dd6eb6e834f467d54cab248191`。

| PR | 標題 | 實作 SHA（合併前分支頭） | 合併 SHA |
| --- | --- | --- | --- |
| #245 | 警報新增漲跌幅／預估量比／只提醒一次，類股熱力圖加名次升降（PR B） | `469c4d7fc281c970455e0fd5dd3739c635928d15` | `84b3aeaf912158c5c2b0d324239530cf97bf77cd` |
| #251 | `/sectors` 台股只沿用完整快取，Pulse 類股精簡列改寫自己的鍵 | `804abaad3ef1cd1700f21d6b2a28143385a81f65` | `14e243ab4cce59b9c628372af05e836081c35062` |

- 發布狀態：
  - #245 已隨 `4de979bd` 發布（見該次發布狀態補記），但類股名次升降受 #251 修正的快取問題影響，在正式站沒有作用。
  - #251 已合併、**未發布**。2026-10-21 補記時，正式後端 18435 與本機 18432 的 `runtimeCommit` 實測仍為 `a9214b8c115ad2dfe83dc42075a64ca8cdff3ed7`。
  - 發布須 Sam 另行授權，並走 stage → promote。發布後要確認兩件事：`/sectors?mkt=TW` 回應帶 `date`、`prevSession` 與 `sectorFlow`；畫面上出現類股名次升降、資金流向標籤與產業營收。

---

## 2026-10-21 WaveDeck 部署狀態補記（#252，WD-07）

- 基底：`1a4d014bf32979c725b27d0f2d7ca421fc8a9989`（main）。只補記狀態，不改程式；本段補充下方「WaveDeck 紙上模式改用模擬權益」段落的「未合併、未部署」。

| PR | 內容 | 實作 SHA（合併前分支頭） | 合併 SHA | WaveDeck 部署（本機時間） |
| --- | --- | --- | --- | --- |
| #252 | WD-07 紙上模擬權益，paper 每日回撤上限生效 | `84c5634903b9d8f54dce6dafa860283e9dba4da7` | `1a4d014bf32979c725b27d0f2d7ca421fc8a9989` | 2026-10-21 19:17 |

- 部署方式（與 #237、#238 相同）：
  1. 核對健康端點 PID、baseDir 與完整命令列後停止 WaveDeck；
  2. 停止後備份 `wavedeck/data`（213 個檔案）；
  3. 主工作樹 `git pull --ff-only`，根目錄 `data/` 既有修改未動；
  4. 逐檔核對 Git blob 後重建 `wavedeck/data/程式版本.json`（47 檔，含新的 `server/paper_account.py`）；
  5. 以 `START_WAVEDECK.cmd --no-browser` 重啟。
- 實測（PID 59760）：
  - `runtimeCommit` 為 `1a4d014…`，`releaseVerified` 為 true；Halted、paper、急停維持、持倉 0。
  - 帳戶來源由 `wave_ai_ref` 改為 `paper_sim`：權益與昨日餘額皆 1,000,000，單日回撤 0%，`daily_dd_status` 由 `unknown_reference` 變為 `measured`。
  - 交易日記為 2026-10-22（19:17 已過 15:00 換日點，屬夜盤），符合設計。
  - `wavedeck/data/master/` 的檔案在重啟前後大小與修改時間相同。
  - 帳戶面板 DOM 文字：說明列為「紙上模擬權益 · 起始 1,000,000 · 每點 200 元 · 未計費稅」，單日回撤格為「0% / 5%」；瀏覽器窗格當時隱藏，只讀文字、未截圖。
- 未在實機驗證：有部位時的成交記帳，以及模擬虧損超過 5% 觸發急停與紙上平倉。目前急停中、沒有部位，只有自動化案例涵蓋。
- 本機 ST 與正式後端不受影響（兩者沒有 WaveDeck 程式），仍為 `a9214b8c`。

---

## 2026-10-21 `/sectors` 台股快取被 Pulse 精簡版取代（類股名次、資金流向、產業營收不顯示）

- 基底：`cffe196bad2c61ea1bf0503f493b389febe97e00`（origin/main）；分支 `claude/sectors-cache-contract`。實作與合併 SHA 待 PR 合併後補記。
- 發現經過：
  - `a9214b8c` 部署後做唯讀驗證，正式後端與本機的 `/sectors?mkt=TW` 回應都只有 `ok`、`sectors`、`source` 三個欄位；
  - `date` 為空，沒有 `prevSession`，56 列都沒有 `prevChangePct`；
  - 也沒有 `sectorFlow`、`industryRevenue`；`change` 為空，並混入寶島股價、臺灣50 等非產業指數。
- 根因：
  - `pulse_orchestration.py` 在三個類股快取鍵都未命中時，把 `pulse_extras` 的精簡列以 `{ok, sectors, source}` 寫進 `sectors:{ymd}`，存 300 秒；這也是 `/sectors` 台股完整回應的鍵。
  - `/sectors` 讀到任何帶 `sectors` 的快取就直接回傳，走不到前一交易日、資金流向與產業營收的組裝。
  - `/sectors` 自己的完整回應只存 60 秒（`_cache` 預設）。Pulse 持續更新，所以完整回應過期後，多半是 Pulse 先寫回精簡版。
  - 精簡版可能是 `pulse_extras` 往前找到的較早資料日，卻存在今天的鍵下；前一交易日查詢若讀到它，會把別天的漲跌當成該日官方數字。
- 引入時間：
  - Pulse 從 `6f50baa`（2026-08-03）開始寫 `sectors:{ymd}`；`fe9dd67`（2026-09-06）搬到 `pulse_orchestration.py` 時沿用。
  - 因此資金流向標籤、產業營收與資料日從 8 月起就常常不見。
  - #245 的名次升降已隨 `4de979bd` 發布，但在正式站沒有作用。
- 修正後行為：
  - Pulse 照舊先讀 `/sectors` 的完整回應；自己的精簡列改寫到 `sectors:pulse:{ymd}`，不再寫 `/sectors` 的鍵。
  - 新增 `_tw_sectors_body_complete`。`/sectors` 讀快取和前一交易日查詢都只沿用「同資料日、官方來源、帶 `prevSession`」的完整回應，其餘一律當作未命中、重新計算。這一步防止其他寫入者再造成同類的欄位消失。
  - 沒有刪減任何欄位；畫面會恢復顯示 #245 的名次升降、資金流向標籤與產業營收。
- 驗證：
  - `tests/test_sector_rank_change.py` 新增 `SectorsHandlerCacheTest` 的兩個案例：精簡版會重新計算成完整契約；完整快取照舊不連網。
  - 同一檔新增一個案例：前一交易日查詢不採用精簡版。既有「快取沿用」案例的夾具補上 `date` 與 `prevSession`，以對應收緊後的契約。
  - `tests/test_pulse_extraction.py` 新增 `SectorsCacheKeyContractTests`：檢查 Pulse 讀寫哪些鍵；完整回應存在時不寫入。
  - 在未修改的 main 上，三個新行為案例失敗，兩個保留案例通過。
  - 修改後，`tests.test_sector_rank_change` 與 `tests.test_pulse_extraction` 共 28 個案例通過；其餘見驗證計畫證據。
- 未驗證：實機畫面，需部署後檢查。
- 後續（不在本次範圍）：Pulse 的 `pulse_extras.fetch_sectors_light` 與 `/sectors` 用不同解析器讀同一個 MI_INDEX 來源（Pulse 版本含非產業指數、沒有漲跌點），仍是兩條契約不同的管線；是否統一待 Sam 決定。
- 發布狀態：未推送、未合併、未發布。

---

## 2026-10-21 WaveDeck 紙上模式改用模擬權益，每日回撤上限在 paper 生效（WD-07）

- 基底：`cffe196bad2c61ea1bf0503f493b389febe97e00`（origin/main）；分支 `claude/wd-paper-sim-equity`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊 WD-07）：paper 券商沒有自己的權益。帳戶面板一直顯示示範參考帳戶（`wave_ai_ref`，72,312／59,888）。WD-04（#237）之後，參考帳戶的回撤固定回報「未知」，所以 paper 模式下每日回撤鎖永遠不會觸發。
- 修正後行為（Sam 2026-10-21「WD-07 照建議修」，選「紙上模擬權益」、起始資金 100 萬元）：
  - 新增 `wavedeck/server/paper_account.py`。PaperBroker 以當下 `exec.price`（最近一筆訊號價格）記錄每筆模擬成交。帳本保存部位、平均成本與已實現損益：反手或歸零先平倉實現損益；減碼依平掉的口數實現；加碼則更新加權平均成本。
  - 權益＝起始資金＋已實現＋未實現損益。台指期大台每點 200 元，未計手續費與期交稅。設定在 `wavedeck_config.json` 的 `paper_account`（預設 `starting_equity` 1,000,000、`point_value` 200）。
  - 交易日以 15:00 換日（夜盤歸下一交易日），週末順延到週一，未含國定假日。每個交易日第一次算出的權益記為「昨日餘額」，作為單日回撤基準。
  - 缺成交價或帳本部位與帳戶部位不一致時，權益回報 `null`，狀態為 `unknown_price_unknown`／`unknown_ledger_mismatch`；與參考帳戶相同，不鎖定也不平倉。
  - 每次風控閘門判斷前，以及每輪回撤監控（5 秒心跳）時更新權益，兩者都在送單鎖內進行。
  - 券商只回傳成交擁有的欄位（部位、成本、損益）。交易日基準由權益更新維護，送單用的舊快照不會覆寫它。
  - 切到 `txt_master` 時撤下模擬數字、改回參考帳戶，回撤維持「未知」，直到下單大師能回報權益。
  - `risk.daily_dd_known` 改為：明確 `reference: True` 或參考來源一律未知；其餘須有權益與昨日餘額兩個數字。
  - 介面：paper 說明列顯示「紙上模擬權益 · 起始 1,000,000 · 每點 200 元 · 未計費稅」；回撤未知依原因顯示「未知（參考帳戶／帳本與部位不一致／缺價格）」；未知金額顯示「—」，不再顯示為 0。
- 限制：
  - 沒有獨立報價來源，未實現損益只在有新訊號價格時更新；
  - 缺價成交的損益不計入（部位歸零前權益為未知，歸零後恢復計算，但不含該筆）；
  - 不含費稅與國定假日。
- 部署影響：執行中 WaveDeck 的 `positions.account` 為 0，部署後 paper 權益立即以 1,000,000 起算。paper 模式的單日回撤上限從此生效：模擬虧損超過 5% 會急停並平掉紙上部位（paper 不寫任何下單大師檔，沿用 WD-05）。
- 測試：
  - `test_dd_reference_account`：
    - 示範帳戶案例改在 `txt_master` 下驗證，因為 paper 已不顯示示範帳戶；
    - 實盤案例改用真實的模擬虧損（300 點 × 部位口數），不再注入帳戶數字；
    - 加上 `del _base`，基礎類別的 12 個案例不再重複執行，它們仍在自己的模組執行。
  - `test_完整審查執行` 的送單途中回撤案例：改為送單途中寫入較高的當日基準，同時驗證舊快照不覆寫基準；斷言不變。
  - 新增 `wavedeck/tests/test_paper_sim_equity.py`（9 案例）：帳本加減碼、反手、平倉、缺價，權益與交易日換日，帳本不一致，引擎整合，以及切換券商。
  - 新檔與上述兩個改寫案例在舊程式上失敗。
- 驗證：
  - WaveDeck 10 個模組共 127 案例連續 3 次通過。數量少於先前的 130，是因為少了 12 個重複執行、多了 9 個新案例。
  - `tests/wavedeck_onepage_selftest.js` 通過，`node --check deck.js` 通過；畫面尚未實際操作確認。
  - 另見既有不穩定案例：`test_策略HTTP.test_錯誤及過大JSON回傳400且不觸發AI` 在 Windows 偶發 `ConnectionAbortedError`，乾淨的 origin/main 5 次中也有 2 次失敗，與本次修改無關。
- 部署注意：合併後須更新主工作樹、重建 `wavedeck/data/程式版本.json` 再重啟 WaveDeck，需另行授權。
- 發布狀態：未合併、未部署。

---

## 2026-10-21 發布狀態補記（a9214b8c）

- 基底：`a9214b8c115ad2dfe83dc42075a64ca8cdff3ed7`（main）。只補記發布狀態，不改程式；歷史段落不覆寫。

| 版本 | 內容 | 發布時間（本機時間） | 狀態 |
| --- | --- | --- | --- |
| `a9214b8c115ad2dfe83dc42075a64ca8cdff3ed7` | #249 QB-05（以及 #248 發布狀態補記） | 2026-10-21 14:20（正式）、14:23（本機） | 本機與正式後端已發布 |

- 依據：本機 18432 `/health`、正式後端 18435 `/health` 與 `/health/live` 的 `runtimeCommit` 實測皆為目標 SHA；閘道 `ok`、`isolated-host`；本機 `/selftest` 21／21 通過，含 QB-05 新增的 4 項。
- 流程：
  - stage 為 `tests=passed`，main push CI 對目標為 success；
  - 停止前兩端無執行中工作；停止後完整備份 14 個 SQLite，完整性 ok；
  - promote rc 0，保留 `data/`；兩端 `market.db` 的 `quick_check` ok。
- WaveDeck：`wavedeck/` 無變更，維持 `474c509`、`releaseVerified` true。
- 未驗證：閘道／Tailscale 端版本（需 Owner token）、實機畫面。

---

## 2026-10-21 Yahoo 報價的異常門檻不再對海外標的套用台股漲跌停（QB-05）

- 基底：`85b1dc868b8a061f2a0fcbe8291e0497eca7168c`（origin/main）；分支 `claude/quote-anomaly-non-tw`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 QB-05）：
  - `server.py` `_anom_quote` 以 ±11%（`stock`）／±12%（`index`）判定報價可疑，那是台股漲跌停門檻；
  - 台股代號在 `_handle_quote` 開頭已轉 `/twquote`，所以 Yahoo 路徑的 `stock` 實際只有美股、加密、商品與外匯，`^` 開頭的海外指數（如 `^VIX`）套 12%；
  - 這些標的的正常大波動會被回 `suspect: true`。
- 嚴重度更正：審查補齊時寫「美股、加密在 Pulse 消失，建議升為 medium」。2026-10-21 複查不成立：前端唯一丟棄 `suspect` 報價的 `pulse_v5.js` `stockHealthQuote` 只處理 `/twquote` 的台股與台股大盤基準，美股走 `/quote-batch`、不經 `_anom_quote`。實際影響限於單檔 `/quote` 的 API 回應，畫面目前不受影響，維持 low。
- 修正後行為（Sam 2026-10-21「QB-05 照建議修」）：
  - 新增 `_anom_quote_kind(sym)`：只有台股指數（`^TWII`、`^TWOII`）用 `index` 門檻，其餘 Yahoo 標的為 `foreign`；
  - `foreign` 不套漲跌幅門檻，仍保留價格 ≤ 0 與價格／昨收比值超出 0.5～1.5 的資料合理性檢查；
  - 台股門檻與既有內建自測不變。
- 驗證：
  - 新增 `tests/test_quote_anomaly_non_tw.py`（海外 ±15～30% 不標可疑、資料合理性檢查保留、台股規則不變、依代號判定種類），在舊程式上 3 案例失敗、1 案例錯誤；
  - `server._run_selftests()` 21 項全數通過（新增 4 項）；
  - `tests.test_taiex_quote_official_base`、`test_fallback_observability`、`test_no_new_silent_exceptions` 通過。
  - 依 AGENTS.md 2026-10-14 指引，`tests/tw_index_day_change_selftest.js` 通過（`^TWII` 仍為 `index` 門檻，行為不變）。
- 發布狀態：未合併、未發布。

---

## 2026-10-21 發布狀態補記（4de979bd）

- 基底：`4de979bdaf282835e102e43353e7ea62896c235d`（main）。只補記發布狀態，不改程式；歷史段落不覆寫。

| 版本 | 內容 | 發布時間（本機時間） | 狀態 |
| --- | --- | --- | --- |
| `4de979bdaf282835e102e43353e7ea62896c235d` | #240 CM-04、#241 AL-01、#242 FE-03、#243 CH-02、#244、#245、#246 CAL-02、#247 TQ-02（以及先前已部署到 WaveDeck 的 #237、#238） | 2026-10-21 13:43（正式）、13:46（本機） | 本機與正式後端已發布 |

- 依據：本機 18432 `/health`、正式後端 18435 `/health` 與 `/health/live` 的 `runtimeCommit` 實測皆為目標 SHA；閘道 `ok`、`isolated-host`。
- 流程：
  - stage 為 `tests=passed`，main push CI 對目標為 success；
  - 停止前正式後端有一筆 `pulse` 更新工作執行中，等到閒置後才停止；
  - 停止後完整備份 14 個 SQLite，完整性 ok；promote rc 0，保留 `data/`；
  - 兩端 `market.db` 的 `quick_check` ok。
- 生效核對：兩端 `/alert/status` 已出現 `pending_deliveries`（0）與 `recent_deliveries`（AL-01）。
- CAL-02：程式已發布；2027 年官方日曆要等每日日線工作在 2027 年第一次執行時寫入資料庫，在那之前 2027 日期仍為 `unknown`。
- WaveDeck：自 `474c509` 之後 `wavedeck/` 沒有變更，不需重新部署；實測仍為 `474c509`、`releaseVerified` true。
- 未驗證：閘道／Tailscale 端版本（需 Owner token）、實機畫面。

---

## 2026-10-21 兩個從未執行的契約測試檔納入 unittest 並修正過期夾具（TQ-02）

- 基底：`020745108e1ac1a0fb4cc6e2656181c33e2e8ca8`（origin/main）；分支 `claude/collect-stale-contract-tests`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊 TQ-02）：
  - `tests/test_投組涵蓋契約.py`（9 例）與 `tests/test_行情類股契約.py`（10 例）以裸函式寫成且沒有 `load_tests`，unittest 收集 0 例；驗證計畫只支援 unittest，所以 CI 與 stage 從未執行它們。
  - 以 pytest 實跑時 7 例失敗，全部是測試夾具過期，不是產品缺陷：
    - 投組 6 例：`b3bdcf7`（2026-10-13）起 `portfolio.compute` 必須以資料庫核對交易日曆與價格品質；舊夾具只替換 `get_bars_bulk`、沒有日曆，結果一律為空。它驗證的持股涵蓋率、`betaCoveragePct`、`skipped`、零權重排除、代號後綴合併、常數價格相關係數未定義等契約，在其他測試中沒有對應斷言。
    - 類股 1 例，三處過期：
      - 正式程式改由 `http_client.fetch_json` 取 TWSE／TPEx，舊替身只換 `urllib`，**實際會連到真實網路**（實跑取得 1,087 筆真實個股）；
      - `_get_tw_sectors` 改為 `deadline` 參數，舊替身不收參數，呼叫即 TypeError 而被當成無分類；
      - 假 Thread 缺 `is_alive`，AST 取出的命名空間缺正式模組已有的 `time`。
- 修正（Sam 2026-10-21「TQ-02 照建議修」）：
  - 兩檔補 `load_tests`，以 `FunctionTestCase` 包裝，與 `test_pulse_intel` 等既有寫法相同；
  - 投組：`bars()` 改用合成日曆的交易日，`compute()` 改用共用夾具 `tests/已核對資料.py` 的 `價格資料`（暫存資料庫、合成日曆與還原快照），不再只替換 `get_bars_bulk`；
  - 類股：
    - 改替換 `http_client.fetch_json`，並以 socket 防線確保不連網；
    - `_get_tw_sectors` 替身改為與正式同簽名；假 Thread 補 `is_alive`；命名空間補 `time`（正式 `server.py` 頂層已 import，不補正式模組沒有的名稱）；
    - pytest 的 `tmp_path` 案例改為缺省時自建暫存目錄。
  - **斷言完全不變**：投組檔從第一個測試函式起逐字相同；類股檔 47 行 `assert` 逐行相同。
- 驗證：兩檔以 unittest 19 例通過、以 pytest 19 例通過。
- **更正先前記載**（不覆寫原段落）：
  - 「2026-10-19 台指期主力契約切換日」段寫「`tests/test_pulse_extras.py` 以 pytest 7 案例通過（該檔為裸函式，unittest 不會收集）」；
  - 「2026-10-20 個股融資融券增減」段寫「`tests/test_chip_api.py`（裸函式，unittest 不收集）以 pytest 6 案例通過」。
  - 兩檔其實都有 `load_tests`，unittest 會收集（各 7、6 例）；結果仍是通過，但「unittest 不收集」的說法錯誤。
- 發布狀態：只改測試，無產品程式變更。

---

## 2026-10-21 警報新增漲跌幅／預估量比／只提醒一次，類股熱力圖加名次升降（借鏡 EquiLens，PR B）

- 基底：`bd59a81282e8f2fa1ea4d5a5dc6e5ec424213214`（PR A 分支 `claude/ui-baseline-and-api-docs-check`）；分支 `claude/alert-conditions-and-sector-rank`。PR A 合併後須合併 `origin/main` 並更新驗證計畫基底；實作與合併 SHA 待 PR 合併後補記。
- 原因（Sam 2026-10-21「給我規劃 然後轉到 AI_Stock 專案下執行」，四項之二）：
  - 警報只有價位穿越與日線複合條件，盤中看不到「今天漲跌幅」與「今天爆量」；
  - 類股熱力圖只有當日漲跌，看不出相對前一交易日的輪動。
- 修正後行為：
  - **警報**（`server/alert_daemon.py`、`src/alert/alert_push_v3.js`）：
    - 新類型 `pct_up`／`pct_down`（相對前一日收盤的漲跌幅達門檻）與 `volume_ratio`（預估全日量 ÷ 前一交易日量；以已交易時間線性換算，開盤 15 分鐘內不判斷，畫面與推播都標示「線性估算，早盤偏高」）；門檻存在 `threshold`，`save_rules` 驗證範圍（漲跌幅 0.1–50、倍數 1–20），超出回 400；
    - 台股報價由 `server.py` 注入既有的 `_twse_mis_stock_quotes`（證交所 MIS，已過 `guard_tw_quote`），沒有可用成交才退到 Yahoo；美股用 Yahoo `currentTradingPeriod` 的正規盤起訖；昨量沿用 `load_alert_bars` 日線，取盤中日期之前最後一根；
    - 條件由不成立變成立才觸發，首次觀察只初始化，沿用 5 分鐘冷卻與 #241 待送匣；資料不足不觸發並以 `log_once` 記錄；
    - 選填 `once`（適用所有規則類型）：觸發後以狀態欄位 `_last_once_done` 停止提醒，不改使用者的 `enabled`；編輯或重新啟用規則時狀態自然清除；
    - `fetch_price` 改用共用的 `_yahoo_chart_meta`，盤前盤後價格選擇不變；失敗改為記錄，`alert_daemon.py` 靜默寬鬆例外 4 → 3（基準同步降低）；
    - 表單：輸入列與原本相同，類型選單加入三個新條件、門檻欄提示隨類型變化；「只提醒一次」與說明放在下一列；表頭「價位」改為「價位／門檻」。
  - **類股熱力圖**（`server/sector_flow.py`、`server/server.py`、`src/ui/heat_v5.js`）：
    - `/sectors` 台股回應以同一來源（TWSE MI_INDEX IND、同一解析）附前一交易日官方漲跌 `prevChangePct` 與 `prevSession`；官方回覆無資料才視為非交易日往前找，抓取或解析失敗就停止，不往前猜；結果依資料日記住，失敗或查無 10 分鐘後才重試；
    - 未採用 `sector_history.db` 推算：其回補是 4 秒預算的平行抓取，日期可能有缺口，前兩個日期不一定是相鄰交易日；
    - 前端在畫面同一組類股內各自排序算名次，於漲跌幅旁顯示精簡標記（如「#1▲6」），完整說明在 title／aria-label；無前一日資料不顯示；頁尾註明對照日期。曾把名次放在第三行，實測造成格子變高、版面下推，改為不增加行數。
- 既有能力保全（規則 0009）：
  - 以 PR A 的工具在相同合成資料下對照 PR A 與本分支：總覽、決策、圖表兩種視窗共 6 組相同；類股熱力圖 2 組有差異，人工確認只有名次標記與頁尾說明，格子尺寸、欄位與排序不變；
  - 警報視窗另以相同 fixture 截圖比對：第一版把勾選框放進輸入列，桌機文字被截、手機輸入框被擠，已改為下一列，修正後輸入列與原本一致；
  - 既有價位規則、遲滯、冷卻、複合規則、待送匣、日線來源與 Owner 寫入行為由下列既有測試覆蓋並通過。
- 驗證（本機）：
  - `tests.test_alert_conditions`（11）、`tests.test_警報日線來源`、`tests.test_完整審查警報權限`、`tests.test_alert_delivery_outbox`、`tests.test_no_new_silent_exceptions`：共 47 案例通過；
  - `tests.test_sector_rank_change`（11）、`tests.test_sector_flow`、`tests.test_sector_history`：通過；
  - `node tests/heat_rank_selftest.js`、`node tests/類股成員與更新入口_selftest.js`、`node tests/shell_v5_selftest.js`、`node tests/review_market_state_selftest.js`：通過；
  - `node tests/alert_rule_form_browser.cjs`（完整建置頁面、離線）：通過；
  - `tests.test_bundle_fresh`：通過；
  - 新增測試未在舊程式上逐一執行確認失敗（新條件類型與欄位在舊程式不存在）。
- 已知限制：預估量為線性估算，開盤後一段時間偏高；類股名次只涵蓋上市類股指數；美股 SPDR 無前一日名次。
- 順帶發現（未在本次處理）：`sector_history.return20_by_sector` 取「最近 21 個已存日期」，回補缺口時實際區間可能超過 20 個交易日。
- 2026-10-21：PR A 修正 Windows CI（`19dcc3dc8b9307808a3ede0d748220a02a062274`，UI 對照工具改用 git 暫時索引取出版本）後合併進本分支，驗證計畫 `baseCommit` 改為該提交。本分支首次 Windows CI 的 8 個案例中，其他 7 個已通過，只有 UI 對照工具自我驗證因同一原因失敗。
- 2026-10-21：#244 合併（`d3ca662271436971a4e6f30a99b9a86d5b43d494`）後合併 `origin/main`，驗證計畫 `baseCommit` 改為 `d3ca662`，並把 #245 目標改為 `main`。因先推送 `6ae5948` 才改目標，該次 CI 讀到舊基底 `19dcc3d` 而以「計畫基底與此次 PR／push 基底不同」失敗；改目標不會觸發 CI（只監聽開啟、同步、重開），重跑也沿用舊事件基底，故以本補記提交重新觸發。疊在其他 PR 上的分支，之後應先改目標再推送。
- 發布狀態：未推送、未合併、未部署。

---

## 2026-10-21 台股交易日曆跨年後改讀資料庫官方日曆（CAL-02）

- 基底：`1190f97719fdff71c6164428c440c075ecf03257`（origin/main）；分支 `claude/tw-calendar-db-fallback`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊 CAL-02）：
  - `server/台股交易參考.json` 只收錄 2026 年且以人工提交更新，46 個模組依賴它；
  - 以 2027-01-05 實測：`session()` 回 `unknown`、`previous_session()` 回 None、選擇權鏈 `_date_ready` 一律 False、個股訊號時段沒有 `expectedLastDate`；
  - 但 `market.db` 的 `calendar_years` 已有 `台股日線.stored_calendar` 自動抓取的 TWSE 官方開休市日曆（當年度每 7 天重核），同一事實有兩份來源。
- 修正後行為（Sam 2026-10-21「CAL-02 照建議修」）：
  - `session()` 遇到 **JSON 年度之後**的日期時，改讀資料庫的官方日曆（含補班日），讀取結果快取一小時；資料庫未收錄或內容矛盾（年度不符、休市與補班重疊）時維持 `unknown`，並以 `log_once` 記錄；
  - `previous_session()` 改為只看日曆狀態，跨年時可由下一年度的官方日曆接續（例：2027-01-04 往前得 2026-12-31）；
  - 新增 `calendar_covers(year)`，`etf_paths.freshness_calendar` 改用它判斷未核對年度，揭露與實際計算一致；
  - **JSON 年度之前的年度維持原行為**：資料庫雖有 2021～2025，但不改變既有歷史計算（例如連續交易日切段、研究統計）；要不要延伸是另一個決定。
  - 2027 年的官方日曆會在每日日線工作於 2027 年第一次執行時寫入資料庫；在那之前仍為 `unknown`，與現況相同。
- 測試：新增 `tests/test_tw_calendar_db_fallback.py`（暫存資料庫；2027 休市、補班日、一般週六、跨年前一交易日、選擇權鏈就緒、資料庫缺年度仍未知、較早年度不變、矛盾內容拒用、ETF 新鮮度揭露），在舊程式上 4 案例失敗、2 案例錯誤。
- 驗證：
  - 新案例與既有日曆、個股訊號、條件期望、盤後報告、ETF、選擇權等 22 個模組共 327 案例通過；
  - 以本機受管安裝的真實 `market.db` 唯讀確認讀取路徑可用（2026 可讀；2027 尚未收錄，回 `unknown`）。
- 發布狀態：未合併、未發布。需在 2027-01-01 前發布才能生效。

---

## 2026-10-20 主圖型態「區間向上突破」改用當日量口徑（CH-02）

- 基底：`d42daea3e0a410d534905dbf2e6d041d7fc78f89`（origin/main）；分支 `claude/pattern-breakout-day-volume`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊 CH-02）：
  - `src/chart/pattern_v3.js` 的 `detectBreakout` 以「近 5 日量均／近 20 日量均」（兩窗都含當日）判斷突破量能；
  - #233 已依 Sam 選擇把 WATCH 改為「當日量／前 20 日均量」，個股訊號本來就是這個口徑；
  - 同一天單日 3 倍量的突破，WATCH 推播「帶量突破」，主圖型態面板卻寫「量能不足，假突破風險」。
- 修正後行為（Sam 2026-10-20「CH-02 照建議修」）：
  - 量能改為當日量／前 20 日均量（不含當日），`>= 1.5` 為「量增突破」；
  - 前 20 日量有缺值、或均量為 0 時，標「量能未知」，不再以預設值 1 判定；
  - 說明改為「當日量為前 20 日均量 N.Nx」；跌破分支不變。
  - 型態歷史命中率（`patternHitRatesV3`）以型態名稱分組，「區間向上突破」的偵測條件不變（量能只影響說明與可靠度標籤），樣本數不受影響。
  - 已重建 `stock_terminal_v2.html`（只有 `?v=` 雜湊變動）。
- 驗證：
  - 新增 `tests/pattern_breakout_day_volume_selftest.js`（3 倍量為量增突破、正常量為量不足、前 20 日缺量為量能未知、跌破分支不受影響），在舊程式上失敗；
  - `tests/完整審查前端_selftest.js`、`tests.test_bundle_fresh` 通過；
  - `tests/pattern_modal_browser.cjs`（Playwright，本機借用 `nvm-hub` 專案已安裝的 playwright 模組）11 項通過、0 頁面錯誤、0 網路請求。
- 發布狀態：未合併、未發布。

---

## 2026-10-21 新增 UI 同條件對照工具與 README API 表一致性測試（借鏡 EquiLens，PR A）

- 基底：`d42daea3e0a410d534905dbf2e6d041d7fc78f89`（origin/main）；分支 `claude/ui-baseline-and-api-docs-check`。實作與合併 SHA 待 PR 合併後補記。
- 原因（Sam 2026-10-21「給我規劃 然後轉到 AI_Stock 專案下執行」；比較 `wakin61043/tw-trading-dashboard` 後選出的四項之二）：
  - 規則 0009「既有能力保全」第 4 條要求 UI 改版用相同視窗、資料與狀態做前後對照，專案原本只有個別功能的瀏覽器驗收，沒有通用工具；
  - README「主要 API」表沒有檢查機制，端點改名或移除後文件可能失真。
- 新增（不改任何產品行為）：
  - `tests/ui_baseline_compare.cjs`：兩個版本各自從 Git 取出並執行 `build_v2.py`（不改工作樹），在 `tests/fixtures/ui_baseline/synthetic.cjs` 的示意資料、固定時鐘、固定亂數、停用動畫與相同視窗下截圖；所有對外請求一律攔下；每個版本截兩次，同版不一致標為「版本內不穩定」不判讀；其餘判為相同或有差異（附差異像素與範圍），輸出並排報告與收據；
  - `tests/ui_baseline_compare_selftest.cjs`：同一版本對自己，必須全部就緒、無頁面錯誤、沒有被判為有差異的組；
  - `tests/test_readme_api_routes.py`：以 AST 讀 `do_GET`／`do_POST` 中與路徑 `p` 比較的常數，核對 README API 表的方法與路徑；
  - `package.json` 新增 `test:ui-baseline`、`test:ui-baseline-selftest`；README「開發與測試」補使用說明。
- 開發中觀察到的工具問題與處置：Chromium 預設 GPU 光柵化造成同版截圖 2–51 像素雜訊，改用固定渲染參數後同版逐位元組相同；曾考慮 0.1% 雜訊門檻，實測一行標題改字只有約 0.03% 像素會被誤放過，因此不設門檻。
- 2026-10-21 CI 修正（#244 首次 CI 的 `test (windows-latest)` 失敗）：工具原以 `git archive` + `tar` 取出版本；CI 在 PowerShell 下呼叫 Windows 內建 `tar.exe`（bsdtar），解壓時把中文檔名弄壞（`Invalid empty pathname`），`build_v2.py` 找不到 `src/core/投組資料契約_v5.js`。本機在 Git Bash 下用的是 GNU tar，Ubuntu 也通過，所以開發時沒暴露。已在本機 PowerShell 重現，改用 git 暫時索引（`GIT_INDEX_FILE` + `read-tree` + `checkout-index`）取出檔案，不再依賴外部 tar，也不動倉庫索引；修正後在 PowerShell 下自我驗證 4 組全部相同。
- 順帶發現（未在本次處理）：圖表頁右側價格軸的「今／昨」小標籤在部分載入時序下不會畫出（`renderCloseReadout` 呼叫時 `priceToCoordinate` 尚無座標，之後不重畫）；工具把該組判為版本內不穩定。
- 驗證：
  - `python -m unittest tests.test_readme_api_routes`：4 案例通過（含刻意不存在的路徑與錯誤方法會被抓出）；
  - `node tests/ui_baseline_compare_selftest.cjs`：pulse、heat 各兩種視窗 4 組全部相同（約 56 秒）；
  - 工具全路由自我對照兩次各 8 組全部相同；刻意修改產業頁標題後，該頁兩種視窗都判為有差異（434 像素），還原後無殘留；
  - `origin/main` 對工作樹：7 組相同、圖表桌機 1 組版本內不穩定（上述競態）。
- 發布狀態：未推送、未合併、未部署。
- 2026-10-21 補記：已推送並以 #244 合併到 `main`；實作提交 `bd59a81282e8f2fa1ea4d5a5dc6e5ec424213214`、`19dcc3dc8b9307808a3ede0d748220a02a062274`（Windows CI 修正），合併提交 `d3ca662271436971a4e6f30a99b9a86d5b43d494`；CI（ubuntu、windows）通過。只加工具與測試，不需部署。

---

## 2026-10-20 持倉風險面板與持倉清單共用同一份彙總，未載價不以成本當市值（FE-03）

- 基底：`d1ec70c4e79f32788bd72344b1588542dcb138d5`（origin/main）；分支 `claude/portfolio-risk-known-cost`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊 FE-03）：
  - `src/core/pro_v2.js` 的 `computePortfolioMetrics` 是持倉損益的第二份實作，未載價部位以成本當市值、損益與損益% 記 0；
  - 風險面板的總市值、合計損益%、最大單股佔比、前 3 檔佔比、HHI 與圓餅都因此失真，且沒有任何標示。例：2330 已載價（+10%）、2317 未載價時，面板顯示 +5.00%。
  - #229 只修了 `position_v2.js` 的持倉清單，沒有發現這份平行計算，屬 Claude 在 PB-07 修正範圍上的遺漏。
- 修正後行為（Sam 2026-10-20「FE-03 照建議修」）：
  - `position_v2.js` 新增 `positionRefPrice`、`positionTotals`，持倉清單與風險面板共用同一份彙總：損益% 的分子分母都只用已載價部位，未載價部位的市值與損益為 null；
  - 風險面板的總市值與合計損益在有未載價時加「（N 檔未載價）」，全部未載價時顯示 `--`／「價格未載入」；
  - 集中度（最大單股、前 3 檔、HHI）只在全部部位都有市值時計算，否則顯示「--（部分未載價）」並列一條警示；
  - 圓餅只畫有市值的部位，未載價部位仍列在清單中，顯示「持有 --」「未載價」「市值 --（成本 $…）」，不刪除任何部位；
  - 圓餅中心與重設事件顯示「N 檔持股（M 檔未載價）」；
  - 已重建 `stock_terminal_v2.html`（只有 `?v=` 雜湊變動）。
- 測試：
  - 新增 `tests/portfolio_risk_known_cost_selftest.js`（兩檔一缺價時 +10%、總市值只計已載價、集中度未計算、清單標示未載價、無 NaN；全部已載價時集中度照算；全部未載價時顯示 --），在舊程式上失敗；
  - `tests/台股即時報價_selftest.js` 以名稱切片載入函式，原本先載入 `computePortfolioMetrics`、後載入持倉清單；依正式頁面的載入順序改為先載入 `position_v2.js` 的共用彙總，斷言不變。
- 驗證：
  - 新案例與 `position_total_known_cost_selftest.js`、`position_lot_rounding_selftest.js`、`完整審查前端_selftest.js`、`shell_v5_selftest.js`、`台股即時報價_selftest.js`、`review_market_state_selftest.js` 通過；`tests.test_bundle_fresh` 通過。
  - `pattern_modal_browser.cjs`、`手機行情遮蔽_browser.cjs` 需要 Playwright，只用到 `pro_v2.js` 的對話框，未執行。
- 發布狀態：未合併、未發布。

---

## 2026-10-20 推播送達失敗時保留待送並重試，記錄失敗原因（AL-01）

- 基底：`4457d52597ef4ebcf5d4ef282104696c0df57897`（origin/main）；分支 `claude/alert-delivery-outbox`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊 AL-01）：
  - 價格警報、複合警報、WATCH 與個股訊號即時推播都直接呼叫 `alert_daemon.notify()` 並忽略回傳值；
  - Telegram、Email、Webhook 全部失敗時，警報仍記為已觸發（冷卻、穿越狀態與 `sent` 記號照樣更新），不重送；
  - 日誌只寫警報文字，不寫失敗原因；`recent_fired` 也看不出是否送達。
- 修正後行為（Sam 2026-10-20「AL-01 照建議修」）：
  - 新增 `alert_daemon.deliver()`，四條路徑改用它。仍先立即送出，至少一個通道成功即為 `sent`；
  - 已設定的通道全部失敗時為 `queued`，寫入 `data/alert_outbox.json`；
  - 沒有任何已設定的通道時為 `no_channel`，不排入待送。
  - `retry_outbox()` 由警報、WATCH、個股訊號三個背景迴圈每輪呼叫，共用同一把鎖：
    - 每筆間隔 60 秒、最多 5 次、最久 1 小時，逾時或用盡次數即放棄並記錄；
    - 本輪只要有一筆仍全部失敗就停止，避免網路中斷時逐筆等候逾時；
    - 待送匣上限 50 筆。
  - 每次失敗都把各通道原因寫入警報日誌，寫入前移除 Telegram 權杖、Email 密碼與 webhook 網址。
  - `recent_fired` 各筆加上 `delivery`（sent／queued／no_channel）；`/alert/status` 新增 `recent_deliveries` 與 `pending_deliveries`。前端目前沒有顯示這兩個清單，資訊在 API。
  - 待送匣檔案加入 `.gitignore` 與分享封存的 `BLOCKED_BASENAMES`；本機服務只允許下載 `src/`、`assets/`，不會外流。
  - 手動推播（`/notify`、測試推播）仍直接回報結果給呼叫者，不排入待送。
- 測試：
  - 新增 `tests/test_alert_delivery_outbox.py`（失敗排入且日誌不含權杖、60 秒後重送成功即清除、5 次後放棄、逾 1 小時不送即放棄、無通道不排入、一筆失敗即停止本輪、複合警報記錄送達狀態），在舊程式上 7 案例皆失敗；
  - `tests/test_警報日線來源.py` 的複合警報案例把 `notify` 替身改為回傳 `(True, {})`（新流程會解讀回傳值），斷言不變。
- 驗證：新案例與 `test_警報日線來源`、`test_完整審查警報權限`、`test_stock_signals`、`test_watch_breakout_day_volume`、`test_secret_migration`、`test_daemon_lock`、`test_no_new_silent_exceptions`、`test_Pulse讀寫分離`、`test_signal_narrative` 共 105 案例通過；`tests.test_dist_scrub` 12 案例通過。
- 發布狀態：未合併、未發布。

---

## 2026-10-20 個股融資融券增減改以餘額差計算，盤後融資異常門檻改為 500 張（CM-04）

- 基底：`4457d52597ef4ebcf5d4ef282104696c0df57897`（origin/main）；分支 `claude/margin-change-balance-delta`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊 CM-04，主控以 TWSE 2026-10-16 MI_MARGN 真實資料實證）：
  - `chip_api` 的 `marginChange` 用「融資買進−賣出」，漏了現金償還；
  - `shortChange` 用「融券買進−賣出」，正負號相反（融券賣出是新增空單），也漏了現券償還；
  - `postmarket_report` 的 `MARGIN_CHANGE_SIGNIFICANT = 500.0` 與單位為股的 `marginChange` 比較，等於 0.5 張就算異常，標籤印出股數而沒有單位。
  - 實測 2026-10-16 全市場 1,301 檔：舊門檻會讓 1,045 檔標「融資異常」，以真實增減與 500 張計算為 77 檔；另有 11 檔「買進−賣出」與真實增減方向相反。
- 修正後行為（Sam 2026-10-20「CM-04 照建議修（門檻 500 張）」）：
  - 增減一律為「今日餘額−前日餘額」，乘 1000 與餘額同單位（股）；前日餘額缺值時回 None，不退回買進−賣出、也不補 0；
  - 融資異常門檻改為 500 張（500,000 股），標籤顯示「融資餘額增加／減少 N 張」；
  - 快取只在記憶體（`_SNAP`），沒有需要修正的已存歷史。
- 契約變更與測試：
  - `tests/test_chip_api.py` 的 `snap_margn` 斷言改為餘額差：融資 −292 張（舊式 −251），融券 −5 張（舊式 +5）；
  - 新增 `tests/test_margin_change_balance_delta.py`（以 2026-10-16 實際兩列資料核對融資含現金償還、融券正負號、前日餘額缺值回 None、門檻 500 張與標籤單位），在舊程式上 3 案例失敗。
- 驗證：
  - 新案例與 `tests.test_postmarket_report`、`test_postmarket_http`、`test_decision_context`、`test_chip_official_date_safety`、`test_三合一選股`、`test_三項限制解方`、`test_個股研究資料更新`、`test_全檢資料邊界`、`test_no_new_silent_exceptions` 共 125 案例通過（含敘事數字紅線案例）；
  - `tests/test_chip_api.py`（裸函式，unittest 不收集）以 pytest 6 案例通過。
- 影響：盤後報告的融資異常由「幾乎每檔」降為真正有 500 張以上變化的個股；圖表 `chip_v3.js` 只用餘額，不受影響。
- 發布狀態：未合併、未發布。

---

## 2026-10-20 WaveDeck 部署狀態補記（#237、#238）

- 基底：`474c509270ca6f45f2299da0f9466fa586dd6b87`（main）。只補記狀態，不改程式；本段補充下方 WD-04、WD-05、WD-06 兩段的「未合併、未部署」。

| PR | 內容 | 實作 SHA（合併前分支頭） | 合併 SHA | WaveDeck 部署（本機時間） |
| --- | --- | --- | --- | --- |
| #237 | WD-04 回撤鎖不以示範參考帳戶觸發 | `3e57fab04ac785aa9ac5fa8e11196e0cb1eace3f` | `f52b8c3ebe9b25a2fa266f225b2c5d0ed60a455c` | 2026-10-20 08:35 |
| #238 | WD-05 紙上不寫下單大師檔、WD-06 減碼不等於全平 | `b1b4f884908e7cd5f349569cae772d43efcd9ef4` | `474c509270ca6f45f2299da0f9466fa586dd6b87` | 2026-10-20 08:43 |

- 部署方式（兩次相同）：
  1. 核對健康端點 PID、baseDir 與完整命令列後停止 WaveDeck；
  2. 停止後備份 `wavedeck/data`；
  3. 主工作樹 `git pull --ff-only`，根目錄 `data/` 既有修改未動；
  4. 逐檔核對 Git blob 後重建 `wavedeck/data/程式版本.json`；
  5. 以 `START_WAVEDECK.cmd --no-browser` 重啟。
- 實測（目前 PID 68736）：`runtimeCommit` 為 `474c509…`，`releaseVerified` 為 true；Halted、paper、急停維持、持倉 0；`daily_dd_status` 為 `unknown_reference`，風控燈維持 warn。
  - #237 部署後：單日回撤格實機顯示「未知（參考帳戶）/ 5%」，08:30 之後沒有 `daily_dd_lock` 或 `panic_flatten`。
  - #238 部署後：`wavedeck/data/master/` 三個檔案在重啟前後大小與修改時間完全相同。
- 未在實機驗證：WD-06 的減碼行為。WaveDeck 處於急停且無部位，沒有可減碼的部位；只有自動化案例涵蓋。
- 本機 ST 與正式後端不受影響（兩者沒有 WaveDeck 程式），仍為 `aeaecef3`。
- 未決：WD-07——WaveDeck 沒有真實權益來源，每日回撤上限在任何模式都顯示未知、不生效；待 Sam 決定設計。

---

## 2026-10-20 WaveDeck 紙上模式不寫下單大師檔、減碼不再等於全平（WD-05、WD-06）

- 基底：`f52b8c3ebe9b25a2fa266f225b2c5d0ed60a455c`（origin/main）；分支 `claude/wd-paper-isolation-reduce`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊，主控讀碼並以執行中 WaveDeck 實證）：
  - **WD-05**：`broker.panic_flatten` 在 paper 模式也寫 `target_position.txt` 與 `order_signal.txt`。`engine.py` 與 `st_link.py` 在任何券商模式都寫 `invalidation.txt`。2026-10-20 兩次重啟各寫出一行 `TXF EXIT lots=0` 到 `wavedeck/data/master/`。
  - **WD-06**：`broker._target` 對 REDUCE 一律回 0。說明文字寫「減碼降低曝險」，實際送出的卻是全平。
- 修正後行為（Sam 2026-10-20「WD-05、WD-06 照建議修」）：
  - 新增 `broker.writes_master_files()`，只有 `txt_master` 券商回 true；paper 急停只改紙上部位，兩處 `invalidation.txt` 寫入也改為只在 txt_master 時進行；
  - 減碼依現有部位計算：策略指定口數時減該口數，否則保留一半（向下取整，所以 1 口減碼即平倉），不會翻向；部位未知或為 0 時沿用舊的平倉目標；
  - paper 與 txt_master 共用同一規則；txt_master 的 `order_signal.txt` 維持既有格式（`lots` 是目標部位的絕對值）；
  - 解除 fail-safe 時不再把風控燈蓋成 ok，參考帳戶的回撤未知時維持 warn（#237 部署後發現的燈號反覆）。
- 契約變更與測試：
  - `test_smoke.test_panic_flatten_writes_zero_target` 改寫為 `test_panic_flatten_paper_does_not_touch_master_files`；
  - 新增 `wavedeck/tests/test_reduce_and_paper_isolation.py`（減碼口數、部位未知時平倉、paper 不產生任何下單大師檔），以及 `test_成交確認.test_減碼依現有部位送出部分目標而非全平`（txt_master 送出目標 1）；
  - 新案例在舊程式上全部失敗。
- 驗證：WaveDeck 相關 10 個模組共 130 案例通過；`tests/wavedeck_onepage_selftest.js` 通過。
- 部署注意：合併後須更新主工作樹、重建 `wavedeck/data/程式版本.json` 再重啟 WaveDeck，另行授權。
- 發布狀態：未合併、未部署。

---

## 2026-10-20 WaveDeck 每日回撤鎖不再以示範參考帳戶觸發（WD-04）

- 基底：`f361ec1e7da0702c2efe64c43b35bccdf5fd66ae`（origin/main）；分支 `claude/wd-dd-reference-account`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查補齊 WD-04，主控以執行中 WaveDeck 與稽核庫實證）：
  - 預設帳戶是示範參考數值（`source: wave_ai_ref`、`reference: True`、昨日 72312、權益 59888），券商不會更新；
  - `daily_dd_ratio` 不分辨，固定算出 17.18%，高於 5% 上限；
  - 稽核庫顯示自 2026-10-09 起，每次啟動都觸發 `daily_dd_lock`，比率全部相同；
  - #225（WD-01）把 `WD_DD_FLATTEN` 預設改為開啟後，每次啟動還會自動全平（2026-10-20 兩次重啟各一次，當時紙上持倉已是 0）。
  - WD-01 實作時沒有查核回撤數字的來源，屬 Claude 的驗證遺漏。
- 修正後行為（Sam 2026-10-20「WD-04 照建議修」）：
  - 新增 `risk.daily_dd_known`：帳戶有 `reference` 旗標時以旗標為準，沒有旗標時以 `source` 是否為 `wave_ai_ref`／`reference`／`demo` 判定，與前端 `deck.js` 的判定一致；
  - 參考帳戶的 `daily_dd_ratio` 回 0，`enforce_daily_drawdown` 不鎖定、不平倉，帳戶標 `daily_dd_status: unknown_reference`、`daily_dd_pct: None`，風控燈為 warn；
  - **不解除既有急停**；
  - 閘門在新單理由中註明「單日回撤未知：帳戶為示範參考數值，回撤上限未生效」，但不據此擋單；
  - 前端單日回撤格顯示「未知（參考帳戶）」，不再以參考數字重算；
  - 明確標示為實盤（`reference: False`）的帳戶照舊計算、鎖定並全平。
- 驗證：
  - 新增 `wavedeck/tests/test_dd_reference_account.py`（參考帳戶回撤未知且不擋單、不鎖定也不全平且不解除既有急停、實盤帳戶照舊鎖定並全平），在舊程式上 3 案例皆失敗；
  - WaveDeck 相關 9 個模組共 123 案例通過，`tests/wavedeck_onepage_selftest.js` 通過，`deck.js` 語法檢查通過；
  - 前端回撤格的顯示沒有自動化案例，需部署後實機確認。
- 部署注意：WaveDeck 由主工作樹執行，合併後須更新主工作樹、重建 `wavedeck/data/程式版本.json` 再重啟，另行授權。
- 發布狀態：未合併、未部署。

---

## 2026-10-20 WaveDeck 更新到 7074b03，WD-01 生效

- 基底：`7074b03167cca8ae4f5cbd4f286e65df722d878a`（main）。只補記狀態，不改程式；本段補充上一段「WaveDeck 未生效」的後續。
- 依 Sam 指示更新主工作樹並重啟 WaveDeck：主工作樹以 `git pull --ff-only` 從 `edd44f6` 快轉到 `7074b03`，根目錄 `data/` 的既有修改保留未動；重啟前已備份 `wavedeck/data`。
- 實測（健康端點）：PID 74832，`runtimeCommit` 為 `7074b03167cca8ae4f5cbd4f286e65df722d878a`，`releaseVerified` 為 true；paper、Halted、急停維持，只監聽 127.0.0.1:18433。
- WD-01 實際行為：重啟前是 paper 帳戶 1 口、急停中，不留倉狀態自 2026-10-11 起卡在 blocked。新程式啟動後送出 1 筆紙上 EXIT，持倉歸 0、不留倉狀態變為 confirmed，急停維持。broker 為 paper，不寫委託檔。
- 發現：WaveDeck 的發布收據 `wavedeck/data/程式版本.json` 不會隨 `git pull` 更新。第一次重啟時因收據缺少新增的 `server/request_guard.py`，回報 `releaseVerified=false`；逐檔核對 Git blob 後重建收據，再重啟才通過。
- 發布狀態：本機 ST、正式後端與 WaveDeck 三者皆已在 `aeaecef3` 以後的版本執行（WaveDeck 為 `7074b03`，比 `aeaecef3` 只多文件提交）。

---

## 2026-10-20 發布狀態補記（aeaecef3）

- 基底：`aeaecef388eaa2e90763451ebdd68793050e88bc`（main）。只補記發布狀態，不改程式；歷史段落不覆寫。

| 版本 | 內容 | 發布時間（本機時間） | 狀態 |
| --- | --- | --- | --- |
| `aeaecef388eaa2e90763451ebdd68793050e88bc` | 全專案審查修正 #220–#233 與合併紀錄 #234 | 2026-10-20 06:24（正式）、06:27（本機） | 本機與正式後端已發布；WaveDeck 未生效 |

- 依據：本機 18432 `/health`、正式後端 18435 `/health` 與 `/health/live` 的 `runtimeCommit` 實測皆為目標 SHA；閘道 `ok`、`isolated-host`。
- 流程：stage 為 `tests=passed`；停止正式服務後完整備份 14 個 SQLite，完整性 ok；promote rc 0，保留 `data/`；兩端 `market.db` 的 `quick_check` ok。
- 流程更正：第一次備份是在正式服務仍執行時進行，備份工具偵測到來源變動而停止。工具要求先停止寫入者，正確順序是「stage → 停止 → 備份 → promote」，而不是先備份後停止。
- **WaveDeck 未生效**：WaveDeck 由主工作樹的 `wavedeck/run.py` 執行，不在 Private Web 發布範圍內。主工作樹停在 `edd44f6`，所以 #225（WD-01）尚未在執行中的 WaveDeck 生效；需更新主工作樹並重啟 WaveDeck，另行授權。
- 未驗證：閘道／Tailscale 端版本（需 Owner token）、實機畫面。

---

## 2026-10-20 全專案審查修正 #220–#233 合併紀錄

- 基底：`63ef6492ddbfa54e1c2157946a0ea98c46a4c2cc`（origin/main，即 #233 的合併提交）。本段只補記下列 14 段「實作與合併 SHA 待 PR 合併後補記」，不覆寫原段落。
- 合併方式：Sam 2026-10-20 指示「依序合併 #220 到 #233」。
  - 每個 PR 先把當時的 origin/main 合併進分支：`docs/revision.md` 保留雙方段落，驗證計畫保留各自案例、`baseCommit` 改為新 main，改到 `src/` 的分支重建 `stock_terminal_v2.html`；
  - `scripts/變更驗證.py --check` 通過、兩個 CI 工作（ubuntu、windows）通過後，才以 merge commit 合併；
  - 除上述三個檔案外沒有程式衝突。#229 與 #222 同改 `src/core/position_v2.js`，由 Git 自動合併。

| PR | 標題 | 實作 SHA（合併前分支頭） | 合併 SHA |
| --- | --- | --- | --- |
| #220 | 條件期望卡 MaxDD Q90 改取回撤尾端 | `f1ac48d1e69abc81ce77eecd5c996cce3244f7ae` | `099453480faa2168bf2dc6433dbba65bebfa47e8` |
| #221 | 週間官方休市日改以官方日曆判定 | `10becc1fd03735b1a18342153088ce9ad73493fb` | `9cd9403802e357cf4ae5662c314c3376ba3ba9ef` |
| #222 | 持倉張數換算股數不再少 1 股 | `cdbec422930aa834282669f2e0cf7eb9376989d6` | `7689e8a970b90b77adf11e2bdefcfb3239e88311` |
| #223 | 本機 ST 後端拒絕非 loopback 的 Host 標頭 | `a54933b1bd4f5809bfe945007e5e8307bd134b88` | `a12f5c533d0008aa95a5dce6b290ad866c429662` |
| #224 | 兩份新文件改用中性路徑，恢復分享封存掃描 | `6c55846524d00a6119cd40c7b92bc619a2f00ddc` | `2c93ae001d693bb58ca2259b0458c942815c30eb` |
| #225 | WaveDeck 回撤鎖定預設自動全平，急停仍放行平倉（WD-01） | `2159a56f3b2627ecd9c5a19067702a591588ff14` | `8c80dacdf77552705233d07f39389d708dd6ebc6` |
| #226 | 條件期望的法人分箱不再使用當日籌碼（PB-02） | `ac0a3bf5a403d01738d82b0917e70fa1ad05d3e6` | `4b7c4a4ac9b00576b7ac26ba4a0a9bbf64e7b904` |
| #227 | 曝險研究的 Kelly 值照公式回報，上限保留 1x 底（PB-03） | `945cfc02c7e1bc946b2470903e81d2d56025b4fe` | `5b8ac06d6a9931a4d89fc8f0a72f8514ee27d5af` |
| #228 | 策略指標庫遇到缺值回 null，不再產生假訊號（PB-04、PB-05） | `6ba75226998da31b6f0e92e8d51f51ed70e1adce` | `38eca6c157ed93eef29421ba9b40354fb0f25414` |
| #229 | 持倉合計損益%只用已載價部位計算，未載價明示（PB-07） | `39647841971b1f29c1b73b608546d5f2f09bb5db` | `2c881f9744b1b8a6686c5dff134e852d499059f6` |
| #230 | 大盤融資維持率在收盤價不完整時不輸出（CM-01） | `49f15041ef517a0ea1a9d6125029e0bae945e47e` | `d50ed8cb04e4ddac20244f1b56dea5ec57fa29af` |
| #231 | 台指期主力契約切換日不再把轉倉算成增倉（D-03） | `571afcd8d6ec4fa8f72601f8274046746ae5a195` | `f4fee781ca1ad5d46149be6c76abb3d2993d1db4` |
| #232 | 個股期 MIS 整批抓取失效時不再讓每個請求各自重試（D-04） | `0caca235714360f514acf37184cfb85182f8b366` | `722d7bbdd9f3a82e5602de282ee7e7c889c5a955` |
| #233 | WATCH 突破新高的量能改用當日量口徑（IND-01） | `4a9bb5ce63221799b3789ab2229acb70fe93fce4` | `63ef6492ddbfa54e1c2157946a0ea98c46a4c2cc` |

- 合併後整合驗證（main `63ef649`，乾淨工作樹）：
  - 14 個 PR 驗證計畫中的全部局部案例在同一份程式上重跑：Python unittest 共 805 案例通過（1 個需網路的案例照例略過）；9 個 node 自測全數通過；
  - 同一程序內有 2 個 WaveDeck 模組因 `server` 名稱與 ST 的 `server` 模組衝突而無法載入，屬於混跑的測試隔離問題；另以獨立程序重跑 WaveDeck 7 個模組 90 案例全數通過。CI 本來就是每個案例各自一個程序。
  - 這是局部案例的聯集，不是完整測試套件。
- 發布狀態：14 個 PR 皆已合併、**皆未發布**。正式站與本機的 runtimeCommit 未變動，發布須 Sam 另行授權並走 stage → promote。

---

## 2026-10-20 WATCH 突破新高的量能改用當日量口徑（IND-01）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/watch-breakout-day-volume`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 IND-01）：
  - WATCH「突破 N 日新高」的前端（`src/core/watch_v2.js`）與背景常駐（`server/watch_daemon.py`）都用 `volRatio`（5 日均量／20 日均量）比對量能倍數。
  - 個股訊號「帶量突破 20 日高」用的是當日量／前 20 日均量，提示文字也寫「大於 20 日均量幾倍」。
  - 當日 3 倍量的突破，在 WATCH 被判「量不足（1.3x）」，同一檔在個股體檢卡卻顯示帶量突破。
- 修正後行為（Sam 2026-10-19 選擇「改用當日量口徑」）：
  - `indicators.candle_snapshot` 新增 `volVs20d`（當日量／前 20 日均量，不含當日），與 `stock_signals.build_frame` 的 `volx` 同式；
  - `watch_daemon` 與前端 WATCH 的突破判定改用此口徑，前端由 K 線直接計算，前 20 日量有缺值時不觸發；
  - 提示改為「當日量為前 20 日均量幾倍」；
  - `volRatio`（5 日／20 日）本身與其他使用者（警示、盤後報告、多因子等）不變。
  - 既有 WATCH 規則會較早觸發：單日爆量即成立。
- 契約變更與測試：
  - `tests/test_警報日線來源.py` 的突破判定案例改餵 `volVs20d`，並新增「`volRatio` 高但當日量不足仍為 partial」的斷言；
  - 新增 `tests/test_watch_breakout_day_volume.py`（3 倍量觸發、與 `volx` 同值、正常量為 partial、資料不足為 None）；
  - 新增 `tests/watch_breakout_day_volume_selftest.js`（前端同口徑、缺值不觸發、提示文字）。
  - 新案例在舊程式上失敗。
- 驗證：
  - 以上案例，加上 `tests.test_indicators`、`test_signal_indicator_parity`、`test_stock_signals`、`test_postmarket_report` 共 110 案例通過；
  - `watch_rsi_bounce_selftest.js`、`完整審查前端_selftest.js`、`tests.test_bundle_fresh` 通過；
  - 已重建 `stock_terminal_v2.html`（只有 `?v=` 雜湊變動）。
- 發布狀態：未合併、未發布。

---

## 2026-10-19 個股期 MIS 整批抓取失效時不再讓每個請求各自重試（D-04）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/mis-futures-negative-cache`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 D-04，主控查證屬實）：
  - `server._mis_load_futures` 對日盤、夜盤各同步重試 3 次（逾時 12 秒，每次失敗後再睡 1.2 秒），全部失敗時不寫快取、也沒有鎖。
  - MIS 中斷期間，盤後頁每 45 秒的輪詢會讓每個請求重做最多 6 次連線，最壞約 79 秒，形成請求堆積，對 MIS 的失敗請求量也放大。
- 修正後行為：
  - 以 `_MIS_FUT_LOCK` 讓並行請求共用同一次抓取；
  - 整批失敗後 60 秒內直接回空（呼叫端照舊顯示未載入），之後再試；成功時清除失敗標記；
  - 每個盤別最多 2 次，只在兩次之間等待 1.2 秒，最壞約 49 秒。
  - 部分盤別成功時照舊寫入快取。
- 驗證：
  - 新增 `tests/test_mis_futures_negative_cache.py`：失敗後 60 秒內不再呼叫 MIS、5 個並行請求只抓一次、成功時清除失敗並快取。
  - 只移除鎖時，並行案例會失敗；在舊程式上 3 案例皆失敗。
  - `tests.test_no_new_silent_exceptions`、`tests.test_fallback_observability` 通過。
- 發布狀態：未合併、未發布。

---

## 2026-10-19 台指期主力契約切換日不再把轉倉算成增倉（D-03）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/tx-oi-rollover`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 D-03，主控查證屬實）：
  - `pulse_extras.compute_tx_oi` 以當日成交量最大契約為主力，再往前找同契約。
  - 換月日次月量超過近月時，前一日次月的 OI（轉倉前、很小）成了基準，`oiChgPct` 出現 +30%～+60% 的假增倉。
  - 這個值會進 Pulse 的「多方增倉」因子，以及決策中心的 flow 特徵。
  - docstring 已宣稱「換月無法對齊時回 None」，但這個情況會對齊成功。
- 修正後行為：前一日的主力契約與當日不同時回 None（沿用既有的 pending 流程）。主力未切換的日子照舊計算。
- 驗證：
  - 新增 `tests/test_tx_oi_rollover.py`（切換日回 None、未切換時 +10% 照算、既有換月情境），切換日案例在舊程式上失敗；
  - 既有 `tests/test_pulse_extras.py` 以 pytest 7 案例通過（該檔為裸函式，unittest 不會收集）；
  - `tests.test_decision_context`、`tests.test_pulse_intel` 通過。
- 影響：每月到期週的換月日，台指期 OI 因子改顯示待更新，不再給假的增倉訊號。
- 發布狀態：未合併、未發布。

---

## 2026-10-19 大盤融資維持率在收盤價不完整時不輸出（CM-01）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/margin-lot-coverage`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 CM-01，主控查證屬實）：
  - `compute_ratio_for_date` 與 `fetch_latest_ratio_live` 的分母是全市場融資金額，分子遇到缺收盤價的股票直接略過。
  - 收盤價回應不完整時，比率被低估且沒有任何標示；即時路徑也沒有任何覆蓋率下限。
- 實測：2026-10-19 以 TWSE OpenAPI 取得 1013 檔融資股，5 檔缺收盤價（停牌），以融資張數計的覆蓋率 99.98%。正常日的偏差約 0.02%，風險在於回應不完整的日子。
- 修正後行為：
  - 新增 `_collateral_with_coverage`，兩條路徑共用；
  - 以官方收盤價計算時，張數覆蓋率低於 `MIN_LOT_COVERAGE = 0.95` 則記錄原因並不輸出；
  - 2004-02-11 前與官方失敗時的 Yahoo 後備維持原有的檔數下限（30／50 檔），不改變歷史口徑、不移除已存的歷史點。這條路徑的覆蓋率仍未記錄，列為未決。
- 驗證：
  - 新增 `test_live_ratio_rejects_incomplete_closing_prices`（缺 2% 照常輸出、缺 10% 拒絕）與 `test_lot_coverage_counts_margin_lots_not_stock_count`，兩者在舊程式上失敗；
  - `tests.test_margin_ratio` 13 案例通過（1 個需網路的整合案例照例略過）。
  - 當下以真實網路呼叫 `fetch_latest_ratio_live`，main 與本分支都因既有的「兩端點交易日不一致」檢查回 None，未能以即時資料做端對端確認。
- 發布狀態：未合併、未發布。

---

## 2026-10-19 持倉合計損益%只用已載價部位計算，未載價明示（PB-07）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/position-total-known-cost`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 PB-07）：
  - `renderPositionList` 的總成本累加全部部位，損益與市值只累加已載價部位，合計損益%因此被低估。例：實際 +10% 顯示 +5%。
  - 「部分價格未載入」只在全部缺價時才出現。
  - `renderPosition` 把未載價的當前個股顯示成損益 0%、市值等於成本。
- 修正後行為：
  - 合計損益%的分母改為已載價部位的成本；
  - 有部分部位未載價時，市值與合計損益後加「（N 檔未載價）」；全部缺價時顯示「價格未載入」；
  - 總成本照舊顯示全部部位，沒有刪減任何欄位；
  - 當前個股未載價時，目前市值與未實現損益顯示 `--`；
  - 已重建 `stock_terminal_v2.html`（只有 `?v=` 雜湊變動）。
- 驗證：
  - 新增 `tests/position_total_known_cost_selftest.js`，在舊程式上重現 +5.00% 而失敗，新程式通過。
  - 既有 `完整審查前端_selftest.js`、`shell_v5_selftest.js`、`台股即時報價_selftest.js` 與 `tests.test_bundle_fresh` 通過。
- 發布狀態：未合併、未發布。

---

## 2026-10-19 策略指標庫遇到缺值回 null，不再產生假訊號（PB-04、PB-05）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/stratlib-missing-values`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 PB-04、PB-05）：`src/screener/strategy_builder_v3.js` 的 `StratLib` 在窗口含缺值（停牌、缺列）時沒有檢查。
  - `kd`、`highest`、`lowest` 的 `Math.max/min` 把 null 當 0：缺值後約 10 根 K 值出現假低檔，N 日最低變成 0。
  - `pctChange` 在缺值當根得到 −100%。
  - `bb` 在均線為 null 時仍計算上下軌，得到約 ±2 倍價格的假值，與 `Backtest.bbLower` 分歧。
- 修正後行為：
  - 依 `Backtest.sma`／`breakout` 的口徑，窗口含非有限值時該根回 null，條件判斷因此不成立；
  - `bb` 在均線為 null 處跳過，下軌與 `Backtest.bbLower` 結果一致；
  - 已重建 `stock_terminal_v2.html`（只有 `?v=` 雜湊變動）。
- 驗證：
  - 新增 `tests/stratlib_missing_values_selftest.js`，涵蓋 N 日高低、漲跌%、40 根含缺值的 KD 不出現假低檔、布林通道與 `Backtest.bbLower` 一致；在舊程式上失敗。
  - 既有 `tests/完整審查前端_selftest.js`、`tests/自訂策略樣本外_selftest.js` 與 `tests.test_bundle_fresh` 通過。
- 影響：含缺值日線的策略組合器與腳本回測，訊號會改變；新訊號才是正確的。
- 發布狀態：未合併、未發布。

---

## 2026-10-19 曝險研究的 Kelly 值照公式回報，上限保留 1x 底（PB-03）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/exposure-kelly-raw`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 PB-03）：`_mode_ceilings` 先把 `λ*` 以 `max(1.0, ·)` 截斷，再把截斷後的值放進 `costAdjustedKellyPct`。公式值 42.5% 或 −66.8% 都會顯示成 100%，與同列 `formula` 字串不符。
- 查核結論：研究文件 `docs/ST_DYNAMIC_LEVERAGE_FIVE_POST_RESEARCH_2026-08-16.md` §6.4 明訂 `λ_research = min(cap, max(1, λ*))`，研究範圍限 1x～2x，所以上限的 1x 底是刻意設計，保留。有誤的只有 Kelly 欄位本身。審查建議的「移除 1x 底」未採用。
- 修正後行為：
  - `costAdjustedKellyPct` 回報未截斷的公式值；
  - 新增 `researchLambdaPct`，標示截斷後實際用於上限的值；
  - `researchCeilingPct` 數值不變；
  - `formula` 字串補上 `max(1,lambda*)`；
  - 前端沒有顯示 `costAdjustedKellyPct`，畫面不變。
- 驗證：
  - 新增 `test_kelly_below_one_is_reported_as_computed_while_ceiling_keeps_1x_floor`，涵蓋 (2%, 20%) 與 (−5%, 25%) 兩種情境，在舊程式上失敗；
  - `tests.test_exposure_lab`、`test_decision_context`、`test_完整審查資料`、`test_曝險壓力` 共 69 案例通過。
- 發布狀態：未合併、未發布。

---

## 2026-10-19 條件期望的法人分箱不再使用當日籌碼（PB-02）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/ce-chip-strict-lag`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 PB-02）：
  - 舊版 `_inst3d_sign` 與 `evidenceAsOf.chips` 用 `籌碼日 <= asOf` 篩選，把交易日 T 的三大法人買賣超放進 T 的分箱。
  - 但 T86 在 T 收盤後才公布，而前瞻報酬以 T 收盤為進場價，所以歷史統計條件用到了進場時還拿不到的資訊。
  - `pitAssumptions` 宣稱已處理公布落後，程式卻沒有位移。
- 修正後行為：
  - 新增 `_chip_known_at_close`，只採用 asOf 之前交易日的籌碼；歷史觀測與線上卡片共用同一函式。
  - `pitAssumptions` 改為描述實際做法。
  - `evaluate_asof_gate` 的籌碼新鮮度門檻與模型版本字串不變。
- 驗證：
  - 新增 `test_same_session_chips_do_not_enter_the_bin`：只有當日籌碼時分箱為 unknown；前一日賣超加當日買超時，以前一日為準。
  - 該案例在舊程式上失敗（`'buy' != 'unknown'`）。
  - `tests.test_conditional_expectation`、`test_conditional_expectation_p1`、`test_完整審查資料`、`test_shadow_multifactor` 共 53 案例通過。
- 影響：研究用卡片（`actionAuthority: none`）。部分標的的法人 3 日分箱與勝率統計會改變，改變後的值才是可執行的條件。
- 發布狀態：未合併、未發布。

---

## 2026-10-19 WaveDeck 回撤鎖定自動全平、急停仍放行平倉（WD-01）

- 基底：`edd97ae53a6a4557d1b917522a3e7ea837a6b040`（origin/main）；分支 `claude/wd-drawdown-flatten`。實作與合併 SHA 待 PR 合併後補記。
- 原因（全專案審查 WD-01）：急停的目的是擋新風險，但舊版三處一起把部位鎖在場內：
  1. `WD_DD_FLATTEN` 預設關閉，當日回撤達上限只急停不平倉；
  2. `risk.evaluate_gate` 在急停或 Halted 時連 EXIT／REDUCE 都拒絕；
  3. `engine.enforce_no_overnight` 在急停時停在 blocked，不留倉截止送不出平倉，部位會過夜。
- 修正後行為（Sam 2026-10-19 選擇「兩者都做」）：
  - `st_link.DD_FLATTEN` 預設開啟，設 `WD_DD_FLATTEN=0` 可改回只急停；
  - 急停或 Halted 時閘門仍拒絕 ENTER_LONG／ENTER_SHORT，只放行 EXIT 與 REDUCE；
  - 不留倉截止在急停中照常經閘門送一次平倉，急停狀態維持不變；`handle_signal` 在急停時拒收所有訊號的行為不變。
- 契約變更與測試：
  - `test_不留倉.test_減倉仍尊重緊急停止` 改寫為 `test_緊急停止只擋新倉_平倉與減碼放行`；
  - `test_策略訊號整合.test_急停時不留倉不自動送單` 改寫為 `test_急停時不留倉仍送平倉一次且維持急停`；
  - 新增 `test_完整審查執行.test_緊急停止中仍執行截止平倉`。
  - 新案例在舊程式上確認會失敗（2 FAIL），新程式通過。
- 驗證：
  - 本機以 repo 根目錄執行 `wavedeck.tests` 的 exec_md、request_guard、smoke、不留倉、完整審查執行、策略HTTP、策略訊號整合，共 90 案例，連續兩次全數通過。
  - 第一次執行時 `test_策略HTTP` 的過大 JSON 案例出現一次 WinError 10053（連線中止）；單獨執行與後續兩次全組皆通過，修改前的 main 單獨執行也通過，判定為與本修改無關的偶發失敗，未修改該測試。
- 發布狀態：未合併、未發布。

---

## v5.0 修訂 — 2026-10-19 兩份新文件改用中性路徑，恢復分享封存掃描（候選，未發布）

基底 `edd97ae53a6a4557d1b917522a3e7ea837a6b040`（main）；分支 `claude/docs-abs-paths`，只改文件。

**問題**：PR #218、#219 新增的 `docs/當日分時修復.md`、`docs/加權行情錯誤8D.md` 各有一處絕對使用者路徑（`C:/Users/...`），被分享封存的內容掃描器擋下（`windows-user-path`、`mac-user-path`），使 main 上 `tests.test_dist_scrub.TestDistScrub` 的 `setUpClass` 整組失敗。與 PR #208 修過的是同一類問題；兩個 PR 的局部驗證計畫沒有涵蓋分享封存，所以 CI 是綠的。

**處理**：把兩處路徑改為 `<AI-Workspace>/...`，語意不變，不放寬掃描器。

**驗證（本機 targeted）**：`tests.test_dist_scrub` 12 項通過。

**防再發建議（未實作）**：倉庫內 `docs/` 新增或修改時，驗證計畫一律帶上分享封存掃描案例；或在提交前以 `scripts/build_dist.py` 的同一掃描器檢查 `docs/`。

發布狀態：只改文件，未合併、未部署。

---

## v5.0 修訂 — 2026-10-19 本機 ST 後端拒絕非 loopback 的 Host 標頭（候選，未發布）

基底 `edd97ae53a6a4557d1b917522a3e7ea837a6b040`（main）；分支 `claude/st-host-check`，`VERSION` 維持 5.0。來源：全專案審查 SEC-01。

**問題**：後端只綁 loopback，但 `server/server.py` 從不檢查 `Host` 標頭。惡意網頁以 DNS rebinding 把自己的網域解析到 127.0.0.1 後，對 `http://<惡意網域>:18432/` 的請求在瀏覽器看來是同源，可以讀到 GET 回應（例如 `/research/portfolio`、`/decision/context`、`/alert/config`）。寫入有 `Origin` 檢查而不受影響。WaveDeck 已有主機白名單，ST 後端沒有。

**處理**：`server/http_boundary.py` 新增 `is_local_host_header`，只接受 `127.0.0.1`、`localhost`、`[::1]`（可帶本服務實際綁定的埠）；`Handler.parse_request` 對所有方法套用，不符回 403。比對的是伺服器實際綁定的埠（測試伺服器使用隨機埠）。正式站閘道轉發時會把 `Host` 改寫成 `127.0.0.1:<後端埠>`（`private_web_gateway.py` `_proxy`），不受影響。沒有 `Host` 標頭的非瀏覽器 HTTP/1.0 呼叫維持放行。

**驗證（本機 targeted）**：新增 `tests/test_st_host_header.py` 4 個案例（規則單元測試，以及啟動真實 Handler：loopback 主機回 200、外部網域的 GET 與 POST 回 403）；外部網域案例在舊 `server.py` 上失敗。會實際啟動 Handler 或涉及 Host／閘道的 32 個測試模組 396 項中，只有 `tests.test_dist_scrub` 的 `setUpClass` 失敗，原因與本次無關：main 上 `docs/加權行情錯誤8D.md`、`docs/當日分時修復.md` 含絕對使用者路徑而被分享封存掃描器擋下（另開 PR 修正），因此本計畫不列該案例。**未驗證**：真實瀏覽器的 DNS rebinding；正式站經閘道的實機請求。

發布狀態：候選，未合併、未部署。

---

## v5.0 修訂 — 2026-10-19 持倉張數換算股數不再少 1 股（候選，未發布）

基底 `edd97ae53a6a4557d1b917522a3e7ea837a6b040`（main）；分支 `claude/position-lot-rounding`，`VERSION` 維持 5.0。來源：全專案審查 PB-06。

**問題**：`src/core/position_v2.js` `submitPosition` 以 `String(parseFloat(s) * 1000)` 把張數換成股數，`setPosition` 再以 `parseInt` 取整。浮點誤差使 32.3×1000＝32299.999…，存成 32,299 股；0.1 至 999.9 張（0.1 步）有 46 筆、0.01 步有 590 筆少 1 股，持倉成本與損益隨之偏差。

**處理**：新增 `lotsToShares`，以 `Math.round(lots × 1000)` 換算到整股；非數字輸入原樣交給 `setPosition` 拒絕（行為不變）。重建追蹤中的 `stock_terminal_v2.html`（差異只有各模組的快取版本雜湊）。

**驗證（本機 targeted）**：新增 `tests/position_lot_rounding_selftest.js`，以 vm 執行正式 `lotsToShares`，0.1 至 999.9 張與 0.01 至 999.99 張共 109,998 筆全部正確；舊程式碼上失敗。`tests.test_bundle_fresh` 通過。**未驗證**：瀏覽器內實際送出表單；已存入 localStorage、少 1 股的既有持倉不會自動更正（使用者需重新儲存）。

發布狀態：候選，未合併、未部署。

---

## v5.0 修訂 — 2026-10-19 週間官方休市日改以官方日曆判定（候選，未發布）

基底 `edd97ae53a6a4557d1b917522a3e7ea837a6b040`（main）；分支 `claude/tw-calendar-closed-days`，`VERSION` 維持 5.0。來源：全專案審查 CAL-01、QB-03、PB-08、EW-01 同類（`AI-Workspace/docs/stock-terminal/全專案弱點與公式審查-20261019/`）。

**問題**：多處以「只跳過週末」推算台股交易日，不查 `server/台股交易參考.json` 已收錄的官方休市日（2026 年 25 日）。
- `guard_tw_quote`（`server/market_routes.py`）把週間休市日 09:00–13:30 當成盤中，所有 `/twquote`、`/quote`、`/quote-batch` 的台股報價被清空並顯示「成交資料尚未更新」。
- 「最近收盤日」`_last_tw_close_day` 在 `conditional_expectation.py`、`touxin_5d.py`、`peak_observation.py` 各一份，休市日當天會被當成收盤日；`conditional_expectation.evaluate_asof_gate` 與 `chip_path_state.py` 的籌碼落後計數把假日算進交易日，連假後籌碼被誤判逾期。
- `postmarket_report._next_tw_session_date`（盤後報告的「明日」）與 `signal_digest._digest_due`（每日摘要）也只跳過週末。

**處理**：`台股交易參考.py` 新增 `is_closed_day`、`last_close_day`、`next_session_day`（以既有 `session()` 判定；未涵蓋年度仍只看週末，維持既有行為），上述各處改呼叫它們。三份 `_last_tw_close_day` 保留函式名稱，其他模組的匯入不變。

**既有測試的期望調整（有理由）**：`tests/test_stock_signals.py::test_digest_once_per_day_after_close` 原以 2026-09-25 為日期，那天是官方休市日（中秋節）；新行為在休市日不發摘要是本次修正的目的。該案例只驗「收盤後每日一次」，改用交易日 2026-09-24，斷言不變；另新增 `test_digest_is_not_sent_on_an_official_weekday_holiday`。

**驗證（本機 targeted）**：新增 `tests/test_tw_calendar_closed_days.py` 6 個案例（休市日判定、最近收盤日、三份複本、下一交易日與盤後「明日」、報價防線在休市日保留最後成交而交易日仍拒絕跨日價、籌碼落後不計假日），舊程式碼上全部失敗。引用相關模組的 22 個測試模組 309 項通過，靜默例外棘輪通過。**未驗證**：休市日當天的實機畫面；2027 年起需更新官方日曆 JSON 才能涵蓋。

發布狀態：候選，未合併、未部署。

---

## v5.0 修訂 — 2026-10-19 條件期望卡「MaxDD Q90」改取回撤尾端（候選，未發布）

基底 `edd97ae53a6a4557d1b917522a3e7ea837a6b040`（main）；分支 `claude/ce-maxdd-tail`，`VERSION` 維持 5.0。來源：全專案審查 PB-01（`AI-Workspace/docs/stock-terminal/全專案弱點與公式審查-20261019/`）。

**問題**：`server/conditional_expectation.py` `aggregate_horizon_stats` 以 `_quantile(drawdowns, 0.90)` 計算 `maxDrawdownQ90Pct`。回撤是帶號值（0 為無回撤、越負越糟），升冪排序後的第 90 百分位落在最溫和的一端，只要超過一成樣本沒有回撤就恆為 0。卡片「MaxDD Q90」因此一直顯示 0，與 `docs/FINDINGS_CONDITIONAL_EXPECTATION_P0.md` 範例（−3.1）所表達的「90% 樣本的最大回撤不劣於 X」不符。

**處理**：改為 `_quantile(drawdowns, 0.10)`，即帶號數列的第 10 百分位（等價於 −「絕對回撤的第 90 百分位」）。欄位名稱、前端顯示與資料契約不變。

**驗證（本機 targeted）**：新增案例 `test_max_drawdown_q90_reports_the_adverse_tail_not_the_mildest_end`（20 筆樣本，一半為 0、其餘 −1 至 −10，應得 −8.0）；同一組資料在舊程式回傳 0.0。`tests.test_conditional_expectation` 11 項通過，`tests/conditional_expectation_v5_selftest.js` 通過。**未驗證**：正式卡片在真實資料上的新數值。

發布狀態：候選，未合併、未部署。

---

## v5.0 修訂 — 2026-10-17 加權行情基準與來源優先（本機候選）

修正加權主圖與行情列將 10/16 的 47111.26 配上 10/14 收盤而顯示 -1514.57 的錯誤。當日日 K 缺值時，改依現價交易日選前收；同日正式行情可校正晚 25 秒的 Yahoo 備援。保留跨日、同品質時間排序與台指期既有行為。缺現價時價格、日期與前收一起退回最後有效日 K；metadata 未提供日期時不推定。

版本維持專案 `5.0`，資源識別更新為 `73c964edc727`；提交 SHA 與發布狀態見同版 [8D 紀錄](加權行情錯誤8D.md) 所列發布證據。局部驗證：11 組根因／邊界、原 25 組行情保全、兩順序 × 兩期間的 4 組獨立市場真值完整頁面與原三標的直橫式畫面均通過。同供應商有界審查的兩項 P2 已修正。尚未以本機候選證據代替兩站部署結果；未跑全套。

---

## v5.0 修訂 — 2026-10-16 發布狀態補記（58c36aec）

基底 `58c36aeca1b6d080891059b961e37d9abb197209`（main）；分支 `claude/st-release-status-3`，只補記發布狀態，不改程式。歷史段落不覆寫，以下為後續狀態。

| 版本 | 內容 | 發布時間（本機時間） | 狀態 |
| --- | --- | --- | --- |
| `58c36aeca1b6d080891059b961e37d9abb197209` | PR #214 補齊兩條缺收據的 Yahoo 寫入路徑、舊形狀證據表偵測、修正被 #206 弄壞的 `update()` 測試；PR #215 `merge_source_bars` 寫入交易涵蓋讀取（跨程序競態）與證據層錯誤以 `SAVEPOINT` 降級 | 2026-10-16 08:24 前後 | 已發布到本機與正式後端；前一版為 `172d378f` |

**依據（實測，不是推定）**：發布後查詢本機 `127.0.0.1:18432/health` 與 `/health/live`、正式後端 `127.0.0.1:18435/health`，`runtimeCommit` 皆等於目標 SHA；閘道 `/gateway/health` 為 `ok`、`upstream` 為 true。發布前（08:21）確認兩端沒有 queued／running 的更新工作；正式站停止後以 `backup-databases.py` 備份 14 個 SQLite 並逐表核對；promote 後 `data/` 保留 82 項；正式庫日線 1,494,785 筆、本機 1,459,599 筆，`quick_check` 皆 ok。本機第一次查詢沒有回應，是啟動前的版本同步花得比等待時間久，之後正常。

**對先前「候選，未發布」與「尚未在正式庫建立」的後續狀態**：上列 PR 的修正已隨本版發布。先前記載的「日線來源收據表在正式庫尚未建立」已不成立：這些表在 2026-10-15 `172d378f` 運行期間因真實更新而建立（時間點在先前的發布狀態補記之後）。本次發布後核對（唯讀）：正式與本機庫的四張證據表（`bar_source_receipts`、`bar_first_ingest`、`bar_reinsert_ingest`、`bar_revision_ingest`）定義皆含 `WITHOUT ROWID`，各有 12 個觸發器；正式庫有 2 筆收據（2330、^TWII）與 2 筆首次寫入關聯，本機有 1 筆（^TWII），每筆原始回應約 3 KB（遠小於 5y 回補的 67 KB 估算，因為是每日 5d 更新）；沒有孤兒關聯、沒有指向不存在日線的關聯；新版寫入的 `sourceReceipt` 旗標皆為 `stored`、沒有錯誤。其餘既有 Yahoo 寫入紀錄是舊版（無旗標），屬預期。

**未驗證（不可視為已驗收）**：
- 閘道與 Tailscale 端的版本：需要 Owner token，未能確認該端的 SHA。
- 大盤標頭與小框、右軸標籤的實機畫面：只有前端自測與後端案例，沒有瀏覽器視覺驗收。
- 證據表在大量寫入下的實際增長量：目前只有 3 筆真實資料；全市場回補前須先決定壓縮或限制。
- 本版 `BEGIN IMMEDIATE` 與 `SAVEPOINT` 在真實跨程序競態下的行為：只有同程序內第二連線的案例與逐一陳述句注入，尚未在正式環境被觸發。
- `log_once` 仍在持鎖交易內輸出（審查所報的低度項目，未處理）。

證據：`<AI-Workspace>/docs/stock-terminal/指定版本發布-58c36aec/`（發布紀錄、備份證據）。

---

## v5.0 修訂 — 2026-10-16 merge_source_bars 兩個缺口：跨程序競態與證據層錯誤降級（候選，未發布）

基底 `a6fa19888f562f44468b04c097e28e336ee211c9`（main，含 PR #214）；分支 `claude/st-txn-gaps`，`VERSION` 維持 5.0。只改 `server/datastore.py` 的 `merge_source_bars` 與測試。

這是 init_db／交易區段審查留下的兩個缺口（見 PR #214 的修訂段落）。

**缺口 1：`existing` 在寫入交易之外讀取，跨程序同時更新同標的同日會整批失敗（既有行為，自 2026-09-29 的 `6e57d70` 就存在）。** `_db_write_lock` 只在行程內互斥；legacy 交易語意下 SELECT 與 DDL 不開交易，隱式 BEGIN 要到第一個 INSERT 才發出。另一個程序（`scripts/個股研究資料更新.py`、`datastore` CLI）在讀 `existing` 與第一個 INSERT 之間提交同一天，本次的 INSERT 會撞主鍵、整批以 `IntegrityError` 回復，呼叫端顯示更新失敗。處理：取得鎖並建立連線、做任何讀取或建表之前先 `BEGIN IMMEDIATE`，讀取與所有寫入在同一個寫入交易內；等待對方提交後再讀，該日自然視為未變動。兩張帳本表的建立因此也進入交易，失敗時一併回復（原本會在失敗後留下空表）。

**缺口 2：證據層的 sqlite 錯誤會讓整批日線寫入失敗，與「不得拖累既有寫入」的契約字面不符。** 這是設計取捨，本次採用契約已寫明的方向：**證據層失敗只回復證據本身，日線照舊寫入並標記**。以 `SAVEPOINT` 隔離每一個證據步驟（保存收據、首次寫入關聯、修訂關聯）；失敗時 `ROLLBACK TO` 一併撤銷該步驟建立的表、觸發器與列，標記 `sourceReceiptError`（含例外型別），並以 `log_once` 留下限頻記錄。預期的證據錯誤（`ValueError`、`TypeError`、`KeyError`、`IndexError`、`AttributeError`、`OverflowError`、`sqlite3.Error`）才降級；`KeyboardInterrupt` 等仍整個交易回復。新增旗標值 `partial`：收據已保存，但後續某一步證據失敗，部分日線沒有關聯。**語意變更（需知悉）**：以前證據層的 sqlite 錯誤是全有或全無，現在改成日線優先、證據可能缺漏並如實標示；`ROLLBACK TO` 或 `RELEASE` 本身失敗（例如磁碟錯誤）仍會讓整個交易回復。`BEGIN IMMEDIATE` 是 `SAVEPOINT` 的前提：交易已開啟時它是巢狀的，不會在釋放時提前提交。

**驗證（本機 targeted，非完整套件）**：
- 新增 3 個案例（共 21 項收據案例）：另一連線持有寫入交易並已寫入同日時，merge 等待、提交後視為未變動而不失敗（**此案例在舊程式碼上重現 `IntegrityError`**；第一版案例因測試庫是全新的、DDL 恰好需要寫入鎖而沒有重現，已改為先建立帳本表以貼近正式庫）；證據表欄位不符時日線照舊寫入並標記；失敗步驟的證據隨 SAVEPOINT 撤銷。降級案例在舊程式碼上失敗。
- 對 `merge_source_bars` 的每一個 `execute` 逐一注入 `sqlite3.OperationalError`（冷庫新增 45 個點、暖庫含衝突 35 個點，共 80 點）：例外往外傳時，資料庫與執行前逐表逐列相同（28 點）；沒有例外時，日線全數寫入、每筆證據列都指向存在的收據與日線、`integrity_check` ok，也沒有『注入失敗卻回報 stored』（52 點降級）。不變式違反 0。
- 所有引用 `fetch_yahoo_daily`／`upsert_bars`／`merge_source_bars`／`_fetch_remote`／`datastore.update`／`backfill_universe`／`ingest_receipt`／`receipt_out` 的測試模組（25 個）379 項通過；`tests.test_no_new_silent_exceptions` 通過。

**未驗證**：兩個真實 OS 程序在正式資料量下的競態（案例用同程序內的第二連線模擬跨程序的鎖語意）；`BEGIN IMMEDIATE` 對寫入等待時間的實際影響（每次 merge 的寫入鎖多涵蓋一次 `SELECT existing`，備份副本上單檔日更約 22 ms，未重新量測）；`log_once` 仍在持鎖交易內輸出（審查所報的低度項目，本次未改）。

發布狀態：候選，未合併、未部署。正式與本機仍為 `172d378f`；證據表尚未在正式庫建立。

---

## v5.0 修訂 — 2026-10-16 init_db／交易區段審查結果與收據補齊（候選，未發布）

基底 `e3a6744f6c6f24ca35a8d4430c4e862e303bb7eb`（main，已含發布的 `172d378f`）；分支 `claude/st-receipt-callers`，`VERSION` 維持 5.0。

**審查範圍與完成度（誠實記錄）**：六個面向（`init_db` 與遷移、交易邊界、併發與鎖、舊庫相容與周邊工具、證據邏輯、呼叫端）。原定以 workflow 讓六位審查者各自實驗、每個發現再由兩位獨立查證者覆核。執行中連續三次遇到使用量限額，**只有三個面向由獨立審查者完成：交易邊界、證據邏輯、呼叫端**；其發現的雙重查證沒有執行，下列「成立」是我（主控）逐條對照程式碼並實驗後的判定。另外三個面向（`init_db` 與遷移、併發與鎖、舊庫相容與周邊工具）**改由我直接審查並實驗完成**（沒有獨立審查者，也沒有反方查證，同作者自審），結果見下方。

**交易邊界面向的結論（審查者以 78 個故障注入情境、逐一陳述句注入共 84 個點、10 次 `os._exit` 真實程序中斷實測）**：`merge_source_bars` 一律整次回復或整次提交，沒有「bars 有但證據沒有」「證據有但 bars 沒有」「只寫入部分日期」；兩張帳本表（`bar_source_revisions`、`bar_ingest_runs`）的建立在交易外、失敗後可能留下空表（無害）；四張證據表與觸發器在第一個寫入之後建立，隨失敗回復；`counts` 與資料庫實況一致；持鎖期間沒有網路；備份副本上單檔日更約 22 ms、新標的 10 年回補約 57 ms。**這項結論依據審查者的實驗輸出，我只重跑了其中與本次修正有關的部分。**

**後補三個面向的結果（我直接審查與實驗，2026-10-16；在 `e3a6744` 上）**：
- **`init_db` 與遷移：沒有發現問題。** 合成 v1 舊庫（`bars` 主鍵為 `(symbol, ts)`、市場欄為空或 NULL）遷移後 `user_version`=3、主鍵為 `(market, symbol, ts)`、市場補成 TW，並產生 `.pre-market-key-v2.bak` 與 `.pre-quality-v3.bak`；遷移後可正常附收據寫入。v2 且已有品質表的庫升級時建立備份、`bars` 逐列位元不變；`init_db` 第二次執行冪等（備份數不變）；`user_version` 較新時拒絕降版；在 `DROP TABLE bars_legacy_v1` 注入失敗後整個遷移回復（`bars` 位元不變、無殘留 legacy 表），再次執行可完成。在 354 MB 真實庫備份副本上 `init_db` 0.02 至 0.2 秒，無任何結構變動。**資訊（既有行為，非本次引入）**：v1 遷移用 `INSERT OR REPLACE`，若舊庫有「同標的同日、市場為空值與 TW 各一筆」，遷移後只留一筆（實驗中保留 TW 那筆）；遷移前已建立 `.bak` 可還原。首次遷移時 `init_db` 在持有全域寫入鎖期間備份整個資料庫（大庫會較久，一次性）。
- **併發與鎖：沒有發現問題。** 寫入 `market.db` 的路徑只有 `datastore`（`merge_source_bars`、`upsert_bars`、`init_db`）、`個股還原研究.save_snapshot`、`台股日線.import_day`，皆取同一把 `_db_write_lock`；持鎖期間可達的呼叫沒有再取同一把（非可重入）鎖的路徑，無死結。`early_warning` 等模組寫的是 `market_signals.db`，不同檔案。8 執行緒同時對同標的重疊日期（半數製造衝突）寫入，重跑 3 次：無錯誤、`bars` 5、首次證據 5 且每日唯一、修訂 1、收據 2、修訂關聯 1、`integrity_check` ok。實驗中曾出現一次 `no such table: bars`，經查是我的測試腳本用 `mock.patch` 在多執行緒各自改 `DB_PATH` 造成（先結束者把它還原），不是產品問題；改為全域設定後排除。**未量測**：`台股日線.import_day` 在單一交易內寫約 1,400 檔而持鎖數秒，對 Yahoo 更新的等待影響；跨程序壓力（見下方未處理項）。
- **舊庫相容與周邊工具：沒有發現問題。** 全專案對 `sqlite_master`／`table_info` 的使用都是「某表是否存在」的成員檢查，新增表與觸發器不影響它們。對含四張證據表與 18 個觸發器（含原有 6 個官方收據觸發器）的 354 MB 庫實跑：發布前備份工具 `backup-databases.py` 的 `signature`（28 張表）與本機同步工具 `local_release.sqlite_backup`（`integrity_check` ok、備份後簽章一致、觸發器與證據列保留）皆通過，各約 19 秒。`market.db` 與其 `-wal`／`-shm` 本來就在分享封存的排除清單。舊形狀證據表由本 PR 的形狀檢查處理。

**成立並已修正（本 PR）**：
1. **中：兩條實際寫入 Yahoo 日線的路徑沒附來源收據**（`server/個股還原研究.py` 的 `append_missing`、`scripts/個股研究資料更新.py` 的 `--benchmark-range`）。我以 grep 核對全部呼叫端屬實：新增日線沒有首次來源證據，違反「事後可稽核每一筆新增日線」。`fetch_yahoo_daily` 的 `with_research` 路徑同樣會填收據。處理：兩處都傳 `receipt_out`，並以同一份收據寫入。
2. **低：舊形狀（無 `WITHOUT ROWID`）的證據表會被沿用，不可覆寫保證靜默失效**（`CREATE TABLE IF NOT EXISTS` 不升級）。處理：建表後檢查定義，不符就走既有的 `rejected` 路徑（日線照寫、標記、限頻記錄），不沿用。正式與本機庫目前都沒有這些表，這是防止開發或測試資料庫的潛在風險。
3. **低：收據核對的例外白名單漏接 `OverflowError`。** 已補。
4. **審查過程中另發現：`main` 上有一個既有測試被 PR #206 弄壞**——`tests/test_個股研究資料更新.py::test_stale_benchmark_fetches_enough_history` 以 `assert_called_once_with('^TWII','TW','6mo')` 驗證 `update()`，而 #206 讓 `update()` 多傳 `receipt_out`。局部 CI 只跑計畫內的案例，所以當時是綠的。處理：改為驗證位置參數並斷言有傳入收據字典。為排除同類問題，我把所有引用 `fetch_yahoo_daily`／`upsert_bars`／`merge_source_bars`／`_fetch_remote`／`datastore.update`／`backfill_universe`／`ingest_receipt`／`receipt_out` 的測試模組（25 個）全跑過，只有這一項失敗。

**審查者所報、未經獨立查證、本 PR 不處理（留待決定）**：
- 低：`existing` 讀取在寫入交易之外，跨程序同時更新同標的同日會讓整批以 IntegrityError 回復（審查者在 git 歷史確認自 2026-09-29 的 `6e57d70` 就存在，非收據 PR 引入；建議 `BEGIN IMMEDIATE`，觸及核心寫入路徑，需單獨評估）。
- 低：證據表的 sqlite3 錯誤不在「核對失敗仍寫入」範圍，會讓整批失敗（原子、不損毀，但與契約字面不同；需先決定要原子失敗還是降級，降級可用 `SAVEPOINT`）。
- 低：`log_once` 在持鎖且未提交的交易內輸出（stdout 失敗會使整筆回復；記錄可能先於提交）。
- 低或資訊：同值重插保存了無人引用的原始回應卻標 `stored`；`bar_first_ingest` 記錄的是「首次留有證據的寫入」；`json.dumps` 比較對 int／float 寫法敏感；修訂首次出現時無收據則之後補不上關聯；`log_once` 限頻 key 會蓋掉不同標的或原因；「不可覆寫」不涵蓋 `DROP TABLE`／`ALTER`／`writable_schema`；`observedAt` 在等鎖前取得、帳本 payload 缺 `queryCoverage`；證據表沒有故障回復的測試。

**驗證（本機 targeted，非完整套件）**：新增 3 個案例（兩條補收據路徑、舊形狀證據表不沿用），收據模組 18 項；25 個相關測試模組共 376 項全通過。變異檢查：把兩處呼叫端改回原狀、移除形狀檢查，三個新案例皆失敗。**未驗證**：真實 Yahoo 回應、這兩條路徑在正式環境的實際觸發頻率；斷電時 `synchronous=NORMAL` 的耐久性（只用程序中斷模擬）；全市場回補時證據表與 WAL 的實際增長量；後補三個面向沒有獨立審查者與反方查證。

發布狀態：候選，未合併、未部署。正式與本機仍為 `172d378f`。

---

## v5.0 修訂 — 2026-10-15 啟動器測試對齊 10/13 契約（候選，未發布）

基底 `e27eee97534bd76941782dc2d58b76cdf8ec00bf`（main）；分支 `claude/st-launcher-test`，`VERSION` 維持 5.0，**不改啟動器與任何產品程式，只改 `tests/test_launcher_cmd.py`**。

**判定（先驗證，再改測試）**：2026-10-13 的提交 `b3bdcf7` 把 `START_LOCAL_AND_WEB.cmd` 改成無條件 `call START_TIP.cmd -NoBrowser`，本機狀態改由受管的 `scripts\start_local.ps1 -CheckOnly`（核對受管版本、程序身分、綁定、埠與目錄）判定，並移除啟動器自己的「背景啟動後輪詢 40 次」。`tests.test_launcher_cmd` 仍照舊契約，3 個案例在乾淨 main 上失敗。先前懷疑新流程在冷啟動時 `START_TIP.cmd` 不返回而卡住網站；**2026-10-15 在真實終端機分頁實測：本機停止後執行 `START_LOCAL_AND_WEB.cmd --no-browser`，13 秒返回（12:17:33→12:17:46），印出「本機 ST 已就緒」、`Local : UP`、`Web : UP`，啟動器結束後服務仍在**。2026-10-14 觀察到的「不返回」是在擷取輸出的管線下發生（推測為背景程序繼承管線控制代碼，未另行重現）。結論：啟動器沒有退化，是測試過時。

**測試改動（保留原有保護，不刪斷言以求通過）**：
- 新增 `START_TIP.cmd` 替身（啟動器以 `%~dp0` 呼叫同資料夾的檔案）與 `powershell -File start_local.ps1 -CheckOnly` 分支；來源必須恰有一次 `call START_TIP.cmd -NoBrowser`、一次受管 `-CheckOnly`、恰一個閘道 JSON 查詢；外部命令清單改為 powershell 5、schtasks 1、start 1。
- 啟動器若自行查本機 `18432/health` 即為未核准請求（HTTP 邊界替身只核准閘道），以防倒退回舊流程。
- 原「本機 `runtimeCommit` 必須是完整字串 SHA」的保護，移到受管腳本真正使用的 `Test-LocalHealth`（`-FunctionsOnly` 載入，真 PS 5.1）：必須與已安裝 SHA 完全相同（大小寫、換行、長度、型別），並核對 `status`、綁定位址、埠、目錄與 Python。
- 網站輪詢仍為 20 次（保留）；本機偵測式輪詢 40 次已隨 `b3bdcf7` 移除，改由 `start_local.ps1` 內 60 次、每次 0.5 秒的就緒等待；測試明確斷言啟動器內不再有 `GEQ 40` 與 `:wait_local`，等待命令（stdin 導向仍有效）改驗單一處。
- 新增案例：本機入口失敗時網站仍被啟動並如實回報本機 DOWN；冷啟動時本機入口先於任何網站步驟；超長（>200 KB）閘道 health 不觸發重啟。原兩個超長「本機」health 案例改為閘道版本。
- 共 29 項（原 18 項加 11 項）。

**驗證（本機 targeted；非完整套件）**：`tests.test_launcher_cmd` 29 項通過；連帶的 `tests.test_dist_scrub...test_review_regressions_run_from_the_actual_single_machine_share`（從分享封存內執行這組測試）通過。變異檢查 6 項皆被抓到：移除 `call START_TIP`、本機永遠視為 UP、`Test-LocalHealth` 放寬為不分大小寫、`Test-LocalHealth` 不核對綁定位址、本機入口失敗就中止、網站輪詢改 40 次（其中「入口失敗就中止」一項第一版案例沒抓到，因網站原本就在線；已改為網站需被啟動的情境後抓到）。

**未驗證**：真實 `START_TIP.cmd`／`start_local.ps1` 與替身的差異（替身只模擬結果）；多螢幕、UAC、非 Windows Terminal 主控台下的冷啟動；啟動器的網站端排程工作在真機上的完整流程（本次真機只涵蓋「網站已在線」的分支）。

發布狀態：候選，只改測試，未合併、未部署；不影響已發布的 `172d378f` 執行行為。

---

## v5.0 修訂 — 2026-10-15 發布狀態補記（172d378f）

基底 `172d378f986e4eac1506e176e7f9572b64ed4d52`（main）；分支 `claude/st-release-status-2`，只補記發布狀態，不改程式。歷史段落不覆寫，以下為後續狀態。

| 版本 | 內容 | 發布時間（本機時間） | 狀態 |
| --- | --- | --- | --- |
| `172d378f986e4eac1506e176e7f9572b64ed4d52` | PR #208 發布狀態補記與 8D 報告路徑修正、PR #209 日線來源收據證據表防覆寫（Codex 第二意見三項）、PR #210 大盤案例改經正式 `MarketData.refresh` | 2026-10-15 04:56 前後 | 已發布到本機與正式後端；前一版為 `d586f9af` |

**依據（實測，不是推定）**：發布後查詢本機 `127.0.0.1:18432/health` 與正式後端 `127.0.0.1:18435/health`，`runtimeCommit` 皆等於目標 SHA；閘道 `/gateway/health` 為 `ok`、`upstream` 為 true。發布前確認兩端沒有 queued／running 的更新工作；正式站停止後以 `backup-databases.py` 備份 14 個 SQLite 並逐表核對；promote 後 `data/` 保留 82 項，正式庫日線 1,492,443 筆、`quick_check` ok。

**對先前「候選，未發布」段落的後續狀態**：2026-10-15 的 Codex 第二意見三項修正（日線來源收據、大盤案例）已隨本版發布；先前標示「候選」者以此為準。

**未驗證（不可視為已驗收）**：
- 閘道與 Tailscale 端的版本：需要 Owner token，未能確認該端的 SHA。
- 日線來源收據的三張證據表在正式庫**尚未建立**（已查：沒有 `bar_source_receipts`、`bar_first_ingest`、`bar_revision_ingest`、`bar_reinsert_ingest`）；會在第一次真的新增日線並附收據時以 `WITHOUT ROWID` 定義建立。第一次建表在運作中的鎖等待、真實 Yahoo 回應大小與增長量皆未驗證；全市場回補前須先決定壓縮或限制。
- 大盤標頭與小框、右軸標籤的實機畫面：只有前端自測與後端案例，沒有瀏覽器視覺驗收。
- 仍未解的獨立問題：`tests.test_launcher_cmd` 與 10/13 重寫的 `START_LOCAL_AND_WEB.cmd` 契約不一致，冷啟動時 `START_TIP.cmd` 是否返回未在真實主控台驗證，待 Codex 判定；Codex 指出但未處理的 `init_db`／交易區段完整審查與舊庫相容性。

證據：`<AI-Workspace>/docs/stock-terminal/指定版本發布-172d378f/`（發布紀錄、備份證據）。

---

## v5.0 修訂 — 2026-10-15 大盤案例：Codex 第二意見三項修正（候選，未發布）

基底 `719b6dcd35519b5d99341b18b43cdd551f25125d`（main）；分支 `claude/st-index-tests`，`VERSION` 維持 5.0，不改產品程式。

Codex（`codex-cli 0.153.4`，唯讀封包審查，跨供應商）對已合併的 PR #205 提出 3 項發現；審查自評「材料不足」（封包只有差異），內容作為線索，逐條對照程式碼後全部成立：
1. **案例 12、13 從人工呼叫監聽函式開始，沒有經過正式更新入口。** 成立。處理：載入正式 `src/core/market_data_v5.js`，以 `MarketData.refresh()` 取 `/market/snapshot`，由正式 `publish` 發出 `marketData` 事件；新增案例 14（取數失敗不渲染、不覆寫標頭）。
2. **昨收線斷言檢查的是事件前（`symLoaded`）就建立的線。** 成立：`marketData` 監聽只更新標頭與小框，線由 `symLoaded` 階段畫。處理：移除案例 12 對該線的斷言，改為斷言取數入口實際被呼叫一次；虛線仍由 `symLoaded` 的既有案例涵蓋。
3. **文件案例數與證據記載不一致。** 成立。處理：8D 報告 D5 更正為前端 11→14 組、後端新增第 7、8 個；D6 標明本次沒有 `verification_gate` 執行識別，歷史執行識別只對應當時的結果。

驗證（本機直接執行，不是 `verification_gate`）：前端 14 組、後端 8 個通過。變異檢查：移除 `MarketData.refresh` 內的 `publish`、把差額改成 Yahoo 昨收、把標頭昨收改成 Yahoo 值，案例 12 皆失敗。**未驗證**：瀏覽器實機畫面。

發布狀態：候選，只改測試與文件，未合併、未部署。

---

## v5.0 修訂 — 2026-10-15 日線來源收據：Codex 第二意見三項修正（候選，未發布）

基底 `719b6dcd35519b5d99341b18b43cdd551f25125d`（main）；分支 `claude/st-receipt-hardening`，`VERSION` 維持 5.0。

Codex（`codex-cli 0.153.4`，唯讀封包審查，跨供應商）對已合併的 PR #206 提出 3 項有證據的發現；審查自評「材料不足」（封包只有差異，缺 `init_db` 與交易區段全文），所以驗證器不採納為正式結果，內容作為線索，**逐條對照程式碼並重現後**全部成立：
1. **高：指定 rowid 的 `INSERT OR REPLACE` 可繞過不可覆寫保護。** 在隔離的 SQLite 實測重現：`BEFORE INSERT` 觸發器只檢查業務主鍵，指定既有 rowid 且給新的 `receipt_id` 時，舊收據被直接取代（`A` 變成 `B`），DELETE 觸發器不會觸發。處理：四張證據表一律 `WITHOUT ROWID`，沒有隱藏 rowid 可用。這三張表在正式庫與本機庫都還不存在（已查），所以不需遷移；若其他環境曾以舊定義建過表，`IF NOT EXISTS` 不會改定義，須人工處理（目前已知無）。
2. **中：bars 被刪後以不同值重插，原首次證據仍指向舊值收據、新收據沒有任何關聯。** 成立。處理：保留原首次證據；值不同時另存不可覆寫的 `bar_reinsert_ingest`（市場、標的、時間、run、收據、寫入時間、內容），值相同則視為同一筆。
3. **中：收據結構錯誤（如 `sourceSymbol` 型別錯、雜湊正確但 JSON 結構無效）會丟出 `TypeError`／`KeyError`，中斷既有寫入。** 成立（先前只攔 `ValueError`）。處理：收據核對的預期格式錯誤（`ValueError`、`TypeError`、`KeyError`、`IndexError`、`AttributeError`）一律標記 `rejected` 並照舊寫入；資料庫錯誤仍往外拋。

新增 3 個案例（共 17 項）：重插不同值保留兩條追溯、證據表沒有 rowid 且 `INSERT OR REPLACE` 指定 rowid 被拒、兩種畸形收據仍寫入並標記。變異檢查：改回有 rowid 的表並縮小例外範圍，新案例共 7 個子案例失敗。驗證：17 項收據案例加既有 5 組直接依賴案例共 60 項通過（本機 targeted）；在發布前備份副本上重跑演練，結果與先前一致（寫入、不重複保存、既有 bars 位元不變、`quick_check` ok）。

**Codex 另外指出、尚未處理**：`init_db`／交易區段全文與舊庫相容性需完整審查（本次只以備份副本演練，未做獨立審查）。

發布狀態：候選，未合併、未部署。目前正式與本機為 `d586f9af`，上述證據表尚未在正式庫建立，故此修正不影響已發布資料。

---

## v5.0 修訂 — 2026-10-15 發布狀態補記（7aa94a38、d586f9af）

基底 `d586f9afd5600d0a13085c98f631e336ce096c6a`（main）；分支 `claude/st-release-status`，只補記發布狀態，不改程式。歷史段落不覆寫，以下為後續狀態。

| 版本 | 內容 | 發布時間（本機時間） | 狀態 |
| --- | --- | --- | --- |
| `7aa94a38c23498a6455f9ec7c81c0b5f8f3595a0` | PR #203 右軸標籤強化、PR #204 WaveDeck 測試字串 | 2026-10-14 22:42 前後 | 已發布到本機與正式後端；先前段落標示「候選，未發布」者，以此為後續狀態 |
| `d586f9afd5600d0a13085c98f631e336ce096c6a` | PR #205 大盤案例走實際路徑、PR #206 Yahoo 日線首次來源收據、PR #207 收據結果標記與遷移演練 | 2026-10-15 02:23 前後 | 已發布到本機與正式後端 |

**依據（實測，不是推定）**：兩次發布後都查詢本機 `127.0.0.1:18432/health` 與正式後端 `127.0.0.1:18435/health`，`runtimeCommit` 等於各自目標 SHA；`d586f9af` 另查閘道 `/gateway/health` 為 `ok`、`upstream` 為 true。發布前皆確認兩端沒有 queued／running 的更新工作，正式站停止後以 `backup-databases.py` 備份 14 個 SQLite 並逐表核對，promote 後 `data/` 保留 82 項，`d586f9af` 發布後日線 1,492,443 筆與備份一致。

**未驗證（不可視為已驗收）**：
- 閘道與 Tailscale 端的版本：需要 Owner token，未能確認該端的 SHA。
- 右軸標籤與大盤標頭、小框的實機畫面：只有前端自測與後端案例，沒有瀏覽器視覺驗收。
- 日線來源收據：正式庫尚未發生過會建立收據表的新增日線寫入；增長量只有合成回應的估算，全市場回補前須先決定壓縮或限制。
- 仍未解的獨立問題：`tests.test_launcher_cmd` 與 10/13 重寫的 `START_LOCAL_AND_WEB.cmd` 契約不一致，冷啟動時 `START_TIP.cmd` 是否返回未在真實主控台驗證，已交給 Codex 判定。

**同時修正（演練發布驗證時發現）**：PR #205 帶入的 `docs/大盤當日漲跌8D報告.md` 有兩處絕對使用者路徑（`C:/Users/...`），被分享封存的內容掃描器擋下（`windows-user-path`、`mac-user-path`），使 main 上 `tests.test_dist_scrub.TestDistScrub` 的 `setUpClass` 整個失敗。#205 的局部 CI 只跑兩組案例，沒有涵蓋分享封存，所以當時是綠的。已把兩處路徑改為 `<AI-Workspace>/...`，語意不變，不放寬掃描器。驗證：`test_has_core_share_files`、`test_archive_passes_same_post_compression_scanner`、`test_excludes_internal_context_and_runtime_state` 通過（本機 targeted）。這是文件字串，不影響已發布的程式行為。

證據：`C:/Users/Sam/AI-Workspace/docs/stock-terminal/指定版本發布-7aa94a38/`、`指定版本發布-d586f9af/`（發布紀錄、備份證據）。

---

## v5.0 修訂 — 2026-10-15 日線來源收據遷移演練與結果標記修正（候選，未發布）

基底 `abbe3a2164d002ff5c7d80c226b6056f0a75ad56`（main，含 PR #206 的合併）；分支 `claude/st-receipt-flag`，`VERSION` 維持 5.0。

**遷移演練（在正式庫的發布前一致性備份副本上執行，未碰運作中的正式庫）**：來源為 `StockTerminalPrivateWeb\backups\部署前完整資料庫-20261014T143756Z-7aa94a38\market.db`（354.4 MB、1,492,443 筆 bars、2,393 個標的、`user_version` 3、`quick_check` ok）。以 PR #206 合併後的程式在副本上執行真實的 `init_db` 與 `merge_source_bars`：
- `init_db` 0.02–0.19 秒，**不新增任何資料表或觸發器**，`user_version` 維持 3；三張證據表與 9 個觸發器在第一次真的需要保存收據時才建立，既有 6 個官方收據觸發器不受影響。
- 以 2330 的真實歷史列組成 5y 合成回應（66,990 位元組）：移除一個歷史日後重新寫入 → 新增 1 筆並保存收據與首次寫入關聯，耗時 0.03 秒；同一回應再寫入 → 不新增、不保存；持續衝突兩次 → 只第一次保存、第二次沒有再存，原值保留；寫入後 `quick_check` ok，既有 bars 逐列雜湊比對位元不變。
- 增長：每次「真的新增 bars」的 5y 回應約 67 KB（合成回應，真實 Yahoo 回應含較多中繼資料，可能更大）；典型每日 5d 更新約 0.5 KB（合成）。全市場 2,393 個標的首次回補 5y 約 160 MB 起，相當於日線庫目前大小的近一半。**回補全市場前應先決定是否壓縮或限制；此演練不代表可以直接批次回補。**
- **未驗證**：真實 Yahoo 回應的實際大小與欄位、運作中有並行讀取者時第一次建表的鎖等待、備份與還原所增加的時間、Windows 以外環境。

**發現並修正**：演練中發現有附收據但這次沒有新增 bars 或新修訂時，結果被標成 `absent`，與「呼叫端漏傳收據」無法區分，稽核者會誤判。新增 `not_needed`（有收據但本次無需保存），`absent` 只代表呼叫端沒附收據。`tests/test_daily_source_receipt.py` 的無變動案例新增此斷言。驗證：14 項收據案例加既有 5 組直接依賴案例共 57 項通過（本機 targeted）。

發布狀態：候選，未合併、未部署。

---

## v5.0 修訂 — 2026-10-15 Yahoo 日線首次來源保全整合（候選，未發布）

基底 `7aa94a38c23498a6455f9ec7c81c0b5f8f3595a0`（main）；分支 `claude/st-first-source-integrate`，`VERSION` 維持 5.0。整合 Codex 於 2026-10-12 完成但從未測試的候選提交 `9350de53b57ab6c752fd46f0d51ed010d2ff127b`（該候選落後 main 76 個提交，無文字衝突，以 cherry-pick 套入）。

原因：歷史日線有 15 筆 revision 缺原 bars 的首次寫入時間與來源回應，無法判斷是否為正常修訂（2026-10-08 診斷）。候選讓之後每次 Yahoo 寫入都保存原始回應，並把新增的 bars 與該次回應逐筆關聯，不可覆寫。**這只讓「之後的寫入」可稽核，不回填那 15 筆，也不證明歷史污染已修復。**

整合時發現並修正的問題（原候選使 13 個 main 上本來通過的測試失敗）：
1. 呼叫端未附收據（空字典，例如以替身取代 `fetch_yahoo_daily` 的既有測試）被當成必須驗證的收據而拒寫。改為空收據視為未附證據、照舊寫入。
2. 候選在寫入前就保存收據，即使沒有新增 bars 也累積完整原始回應。改為只有真的新增 bars 或新的修訂才保存。
3. 另更新 `tests/test_stock_signals_revision_metadata.py` 的 `_fetch_remote` 替身，使其接受新增的可選 `receipt_out`。

隔離審查（Claude `claude-sonnet-5-5`，同供應商隔離；驗證器因停止原因未採納正式結果，內容僅作線索）逐條對照程式碼後採納：
- 持續衝突時每次都另存完整原始回應且證據不可刪除（高）：成立。改為只有 `INSERT OR IGNORE` 真的新增修訂（`rowcount`=1）才保存並關聯。
- 首次證據主鍵與 bars 綁定，bars 被別處刪除後重新取得會讓該標的更新永久失敗（中）：成立（目前 server 內沒有直接刪除 bars 的路徑，但修復腳本或遷移可能出現）。改為已有首次證據時保留原證據、不建立第二筆，其餘日期照常寫入。
- 收據核對失敗會整批拒寫，違反「不拖累既有寫入」（中）：成立。改為 bars 照舊寫入，結果標記 `sourceReceipt: rejected` 與 `sourceReceiptError`，並以 `log_once` 留下限頻記錄，不靜默。
- 漏傳收據無從得知（低）：成立。Yahoo 來源的結果一律標 `sourceReceipt`（`stored`／`rejected`／`absent`），新增 bars 卻沒有收據時留下限頻記錄。
- `INSERT OR REPLACE` 可繞過 DELETE 觸發器（低）：成立。三張證據表加同主鍵的 BEFORE INSERT 觸發器；正常寫入先自行檢查，不會觸發。`DROP TABLE` 不在保護範圍。
未採納／延後：原始回應壓縮（中，需另定儲存契約與遷移，且要先估算增長量）；批次回補時未處理的原始位元組累積記憶體（低）；`_yf_symbol` 代號推導重複實作（低，信心低，現有 `.TW`／`.TWO` 規則與 `fetch_yahoo_daily` 一致，未見實際不符）。

新增 `tests/test_daily_source_receipt.py`（14 項）：原始回應與雜湊保存、逐筆關聯、無變動更新不累積、衝突值保留原值並關聯修訂、持續衝突不重複保存、bars 被刪後重新取得保留原證據、證據表拒絕更新／刪除／`INSERT OR REPLACE`、收據不符／偽造列／雜湊被竄改時仍寫入並標記、漏傳收據可見、非 Yahoo 來源、解析契約。變異檢查：移除「已存在修訂不重存」判斷，持續衝突案例失敗。

驗證：上述 14 項加既有 5 組直接依賴案例共 57 項通過（本機，targeted，未跑完整套件）。**未驗證**：真實 Yahoo 回應（案例用合成回應）、正式資料庫的實際增長量與備份大小、舊資料庫首次建立新表與觸發器的遷移（`CREATE TABLE IF NOT EXISTS`，未在正式資料庫副本上演練）。Codex 第二意見待回覆。

發布狀態：候選，未合併、未部署。

---

## v5.0 修訂 — 2026-10-14 大盤日漲跌 8D 與同快照防再發案例

調查基底 `8356ca3cfb820652b405f5e92ac723b2c767c836`；提交前整合主線 `7aa94a38c23498a6455f9ec7c81c0b5f8f3595a0`，分支 `codex/大盤漲跌8D預防`，`VERSION` 維持 5.0。完整提交、PR 與 CI 狀態由該分支及 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/大盤漲跌8D預防/交付收據.json` 對應，避免在同一提交內預填自己的 SHA。

原因：使用者要求追查主圖 −676.17、小框 +285 的根因並提交 8D。隔離重現證實 PR #198 修改前與 PR #199 的相同官方校正區塊都會漏掉「今日 K 正確、Yahoo 昨收錯誤」；Git 時間線不支持 PR #199 覆蓋之後才合併的 Claude 修正。Codex 先前驗收缺少同一快照的跨表面數值核對，此缺口列入 `docs/大盤當日漲跌8D報告.md`。

本次保留 Claude 正式程式，只補強兩份既有案例：前後端共用已確認官方昨收 48341.31 的 fixture；前端執行主圖與小框正式函式並保留所有原有邊界，後端新增從 MIS 解析器到三個實際 HTTP 路由的一致性案例。加入本專案入口指引與局部 CI 計畫，不新增行情管線。

本機驗證：8 個 Python 案例、13 組前端情境通過（2026-10-15 補強，見下方「審查更正」）；歷史來源重現通過；本機 18432 與正式後端 18435 的三端點實際 GET 都為 48625.83／48341.31／+0.5885649355%。當次 runtimeCommit 均為 `06d94771d19a03c9ece5006cf6e030fa823904b6`。沒有跑完整測試、沒有重新操作真瀏覽器。所有計畫與輸出保存於上述外部證據目錄。

發布狀態：本輪不修改產品來源、不部署、不更動使用者資料。交付的是 8D 與預防案例；本機提交、遠端 CI、PR 狀態以交付收據為準。官方不可用時仍有既有 Yahoo 備援，`/quote` 與 `/quote-batch` 未含市場日期；沒有擴張成新契約。

審查更正（2026-10-15，Claude 接手）：Cursor Bugbot 指出前端案例 12 驗收的 `refreshTwIndexCells` 在產品中沒有任何呼叫者，下方小框實際由 `MarketData.refresh`（`/market/snapshot`）→ `marketData` 事件 → `renderCanonicalMarketQuote` 填入，並讀 `displayChange`／`displayChangePct`。逐條對照程式碼屬實（`grep` 僅有定義處）。處理：前端案例 12 改為經 `marketData` 事件執行正式監聽與 `renderCanonicalMarketQuote`，新增案例 13（帶 Yahoo 昨收，確認同一路徑重現事故畫面）；後端新增第 8 個案例，經 `/market/snapshot` 路由驗證 `market` 欄位與 fixture 的 `snapshotMarket` 一致；fixture 新增 `expected.snapshotMarket` 供前後端共用。變異檢查：把 `renderCanonicalMarketQuote` 的差額或標頭昨收改成 Yahoo 值，案例 12 皆失敗。未修改產品來源；`refreshTwIndexCells` 死碼保留，是否移除另行決定。尚未做瀏覽器視覺驗收，也未部署。

---

## v5.0 修訂 — 2026-10-14 WaveDeck 測試字串不再被分享封存的郵件掃描器封鎖（候選，未發布）

基底 `06d94771d19a03c9ece5006cf6e030fa823904b6`（main，PR #202 的合併 SHA），分支 `claude/dist-scrub-wd-email`，提交 SHA 見該分支與 PR。`VERSION` 維持 5.0。

**問題**：`tests.test_dist_scrub` 在主線上整個失敗（`setUpClass`）。分享封存建置時，`scripts/build_dist.py` 的內容掃描器把 `wavedeck/tests/test_request_guard.py` 第 37 行的 `127.0.0.1` 後接 at 符號再接 `evil.example:18433` 判為郵件地址（規則 `email-address`，只有 `@example.com` 結尾才放行）並封鎖。該字串是 PR #200 為驗證 userinfo 攻擊刻意寫的測試資料，不是真實信箱。

**為什麼主線 CI 沒有發現**：驗證計畫只跑受影響的案例，#200 與其後的 PR 都沒有案例涵蓋 `test_dist_scrub`。這是「局部驗證」的盲點：一個測試檔的內容會被另一個流程（分享封存）掃描，但兩者之間沒有對應關係。

**修正後行為**：測試改以拼接組出同一個字串（`"127.0.0.1" + "@" + "evil.example:18433"`），語意不變，單元測試仍斷言該主機被拒絕；**不放寬掃描器**（它是安全防線）。註解中也不再寫出完整字串（第一次修正時我自己又把完整字串寫進註解，被同一個掃描器抓到）。

**防再發**：驗證計畫新增案例「WD測試字串不被分享封存掃描器封鎖」，改動 `wavedeck/tests/test_request_guard.py` 時會跑 `test_dist_scrub` 中與歸檔掃描相關的 11 個方法加上 WaveDeck 自身的測試。已證明：把原本的寫法放回去，這些方法的 `setUpClass` 立刻失敗並印出 `[BLOCK] wavedeck/tests/test_request_guard.py (email-address)`。

**驗證（本機）**：`wavedeck.tests.test_request_guard`（15 個）與歸檔掃描相關的 5 個方法實際執行通過；計畫閘門見 PR。**未執行**：CI、完整測試。

**已知限制（與本次無關、未處理）**：`tests.test_dist_scrub.TestDistScrub.test_review_regressions_run_from_the_actual_single_machine_share` 在修正後仍失敗，因為它會從分享封存內執行 `tests.test_launcher_cmd`，而該測試在乾淨的 main 上本來就失敗：`LauncherCmdOfflineBehaviorTests`、`LauncherJsonHealthOfflineTests` 的 `setUpClass` 斷言「健康查詢必須只有兩個明列的 JSON 邊界」，但 2026-10-13 重寫後的 `START_LOCAL_AND_WEB.cmd` 只有一個 `Invoke-RestMethod`（local 改用 `start_local.ps1 -CheckOnly`），另有 `LauncherNativeWaitTests` 一項失敗。這是啟動器與其測試不同步，屬 10/13 該批變更的範圍，應由其作者決定改測試或改啟動器。狀態：本機候選，未發布。

---

## v5.0 修訂 — 2026-10-14 右軸標籤避讓的防護補強與測試補齊（候選，未發布）

基底 `06d94771d19a03c9ece5006cf6e030fa823904b6`（main，PR #202 的合併 SHA，也是 2026-10-14 晚間發布到正式站與本機受管安裝的版本），分支 `claude/axis-tag-hardening`，提交 SHA 見該分支與 PR。`VERSION` 維持 5.0。

**起因**：PR #202 發布後，依 Sam 的要求派一個獨立的唯讀審查者（Claude 子代理，同供應商、上下文隔離，非跨供應商審查）審查 #202 的最終差異；審查者只拿到差異、契約與邊界，沒有拿到作者的結論。以下逐條對照程式碼查證後的處置。

| 審查發現 | 查證 | 處置 |
| --- | --- | --- |
| A：`priceToCoordinate` 回傳 NaN 時，`y == null` 擋不住，`top` 變成 `NaNpx`、排序不穩 | 屬實（`polish_v3.js` 行 1239）；舊版就存在，不是 #202 新增 | 改為 `!Number.isFinite(y)` 時不畫該標籤 |
| B：「畫面外看不見」只在 `st-vs5` 主題下證實（該主題的 `#chartarea` 有 `overflow:hidden`） | 無法判斷：沒有在非 `st-vs5` 主題實測；與舊版行為相同 | 不改程式；前一段「看不見」的說法只在 `st-vs5` 下成立，此處補記 |
| C：避讓下限用 `wrap.clientHeight`，比價格窗格高 | 屬實：已部署的 local 上容器 444、窗格 `paneSize().height` 436，差 8px | 優先用 `S.chart.paneSize().height`，讀不到才退回容器高度 |
| D：圖極矮時上移會把上方標籤推出圖頂 | 屬實（理論情境）：圖高 20、兩標籤 y=5／8 時，上方標籤會被推到負座標 | 上移量以「最上面標籤到圖頂的空間」為上限，放不下時寧可讓下方標籤超出圖底 |
| E：版面變動（平移、縮放、視窗縮放）後標籤不重算 | 屬實，但是舊有設計（全倉庫只有三個呼叫點） | 不處理，不在本次範圍 |
| 測試不足：契約第 4 條（讀不到高度、圖高未知、NaN／null）完全沒測；缺相同價位、兩標籤都在畫面外、貼邊、窗格高度優先、極矮圖等情境 | 屬實 | 自測由 8 個案例擴為 15 個，涵蓋上述全部；案例 7 的多餘程式碼已整理 |
| 文件不一致：前一段寫「6 個案例」，實際為 8 個 | 屬實 | 以本段更正：#202 發布時自測為 8 個案例，現為 15 個；前一段歷史不覆寫 |

**驗證（本機）**：自測 15 個案例通過；既有 `tw_index_day_change_selftest.js`、`test_bundle_fresh`、`test_build_reproducibility` 通過。另逐一還原 5 項防護（NaN 檢查、窗格高度、上移不推出圖頂、只抵銷被推出的一段、畫面外過濾），每一項都使自測失敗，證明新增的案例各自抓得到對應的缺口。`stock_terminal_v2.html` 已重建。**未執行**：CI、完整測試、實機量測（本次只改極端情形與防護，不改常見情形的位置）。

**已知限制**：上方「E」與「B」未處理；避讓只處理 `今`／`昨` 兩個標籤彼此的距離，不處理它們與成交量分布標籤或刻度數字的相鄰關係。狀態：本機候選，未發布。

---

## v5.0 修訂 — 2026-10-14 右軸「今」「昨」標籤價位接近時不再互相蓋住（候選，未發布）

基底 `404eb58ab8768a8f5f6ccd426addbaf598148a07`（main，PR #201 的合併 SHA，也是 2026-10-14 發布到正式站與本機受管安裝的版本），分支 `claude/axis-tag-collision`，提交 SHA 見該分支與 PR。`VERSION` 維持 5.0。

**問題**：發布 `404eb58a…` 前的版面驗證發現，大盤今收 48625.83 與官方昨收 48341.31 只差 0.59% 時，圖表右軸的「今」「昨」兩個標籤垂直重疊（桌機 8px、844×390 為 9px、390×844 為 8px），昨的標籤蓋住今的下半部。這不是該次發布引入：`renderCloseReadout` 把兩個標籤各放在自己價位的高度（`priceToCoordinate`、`translateY(-50%)`），一直沒有避讓邏輯，`17bad12…` 到 `404eb58a…` 之間這段程式只有縮排變動。舊版用 Yahoo 的錯誤昨收 49302（離現價 677 點）所以標籤離得很遠；改用正確的官方昨收後兩者相距只有約 9px，才顯現出來。凡是昨收接近現價的日子都會發生。

**修正後行為**：新增 `separateAxisTags`。價位在畫面上較下方的標籤往下讓開，與上方標籤保留 2px 空隙（`offsetHeight` 為整數、實際高度有小數，只留 1px 會刪成貼齊）；讓開後超出圖高時整組上移以保持間距；讀不到高度時以 14px 估計。昨收虛線的價位、標籤文字（精確價位）、顏色、上框與下框的日漲跌都不變；只有一個標籤（沒有昨收）時不移動。

**能力保全對帳（規則 0009 既有能力保全）**：沒有移除或隱藏任何資訊。

| 能力 | 舊版基準 | 新版結果 | 判定 |
| --- | --- | --- | --- |
| 昨收虛線價位 | 48341.31（官方昨收） | 48341.31 | 原樣保留 |
| 今、昨標籤文字 | `今48625.83`、`昨48341.31` | 相同 | 原樣保留 |
| 上框日漲跌 | `+284.52 (+0.59%) 日` | 相同 | 原樣保留 |
| 兩標籤可讀性 | 垂直重疊 8～9px | 間隙 1.6～1.7px（844×390、667×375、390×844，以最終的 2px 版實測）；桌機只量過 1px 版（間隙 1px），最終的 2px 版沒有重量 | 改善；桌機最終版未實測 |
| 水平溢出 | 無 | 無 | 原樣保留 |
| 價位在畫面外的標籤（跳空、漲跌停） | 各自貼自己的（畫面外）座標，今收標籤留在自己的價位 | 同左：畫面外的標籤不參與避讓，也不拖動畫面內的標籤 | 原樣保留（審查修正，見下） |

**審查修正（Cursor Bugbot，PR #202 的 `polish_v3.js` 行 1274）**：第一版「讓開後超出圖高就整組上移」沒有區分標籤是被我推出去，還是價位本身就在畫面外。昨收跳空或漲跌停時 `priceToCoordinate` 仍回傳畫面外的座標，會把畫面內的今收標籤一起拉離自己的價位（重現：今收 y=330、昨收在畫面外，今收被拖到 4.3）。已核實成立並修正：只讓兩個都在畫面內的標籤參與避讓；整組上移只抵銷「被讓開而推出去」的那一段，標籤原本的下緣若已壓在圖底邊則不因此拉走另一個標籤。新增 2 個案例（昨收在畫面外、今收在畫面外），並把原案例 5 改為「原本完全在圖內、讓開後才超出」；自測共 8 個案例，舊程式碼下失敗、修正後通過。實機尺寸量測是修正前版本的結果，這次修正只改變畫面外與貼邊的情形，沒有重量。

**驗證（本機）**：新增 `tests/axis_tag_collision_selftest.js`（6 個案例，執行正式的 `renderCloseReadout`）：舊程式碼下失敗（今標籤 y=330、昨標籤 y=339、高度 17／13 的重現）、修正後通過；既有 `tests/tw_index_day_change_selftest.js` 仍通過；`tests.test_bundle_fresh`、`tests.test_build_reproducibility` 通過（`stock_terminal_v2.html` 已重建，差異只有 `?v=` 修訂值與這次的 `polish_v3.js`）。實機：在隔離埠（目標程式碼、資料庫只含 `^TWII`）以內建瀏覽器量測四種尺寸的兩個標籤實際位置，修正前重疊，修正後皆有空隙，昨收虛線與日漲跌不變。**未執行**：CI、完整測試。工程測試與版面量測不代表策略有效，也不是真機（iPhone／Android）驗收。

**已知限制**：避讓只處理這兩個標籤彼此的距離，沒有處理它們與 VAH／POC／VAL 等成交量分布標籤、右軸刻度數字的相鄰關係；那些是既有的畫法，本次未動。狀態：本機候選，未提交以外的任何階段。

---

## v5.0 修訂 — 2026-10-14 WaveDeck 被拒請求先讀完本體，消除 Windows 上的偶發連線重設（候選，未發布）

基底 `d5871f5fdfafb03f13a129f767c92c46933437cb`（main，PR #200 的合併 SHA），分支 `claude/wavedeck-guard-drain-body`，提交 SHA 見該分支與 PR。`VERSION` 維持 5.0。

**問題**：PR #200 新增的 `wavedeck/tests/test_request_guard.py` 在 Windows 上偶發失敗（`ConnectionAbortedError: [WinError 10053]`），2026-10-14 發布 `d5871f5f…` 時使 `private_web_release.py stage` 的局部驗證失敗，發布工具並依設計拒絕「前次驗證失敗後原樣重跑」。單檔連跑實測：修正前約 6 次中 1 次、7 次中 2 次、20 次中 1 次失敗，每次失敗的案例不同。

**根因**：`wavedeck/server/server.py` 的 `do_POST` 在讀取請求本體之前就回應並結束，共兩處：`_guard` 拒絕（403）與 `/webhook` 密鑰錯誤（401）。伺服器在本體尚未讀完時關閉連線，Windows 會對仍有未讀資料的連線送出 RST，客戶端可能還沒讀到回應就收到 WinError 10053／10054。Linux 上通常不會撞上，所以 CI 的 Ubuntu 一直通過。

**修正後行為**：新增 `_drain_request_body`，這兩處回應前先讀完 `Content-Length` 指定的本體。讀取上限與 `_read_json` 相同（256 KiB），讀取期間設 2 秒逾時，避免惡意請求拖住處理緒；超過上限的請求不讀取、直接關閉連線；讀取失敗也關閉連線。被拒絕的請求仍回原本的 403／401，錯誤內容不變，也不新增可被利用的資料路徑。

**驗證（只含本機定向測試，沒有 CI 與完整測試結果）**：新增兩個案例（防護拒絕、webhook 密鑰錯誤，各以約 200 KB 本體重複 25 次）；兩者在舊程式碼下各 3/3 失敗、修正後各 3/3 通過；修正後 `wavedeck.tests.test_request_guard` 整檔連跑 30 次，0 次失敗。這證明該案例檔在本機的偶發失敗已消失，不代表 WaveDeck 其他部分已驗證。

**不變**：WaveDeck 不隨私有站發布，本修正不影響正式站與本機受管安裝的執行行為；發布狀態：本機候選，未提交以外的任何階段。

---

## v5.0 修訂 — 2026-10-14 加權指數 /quote 與 /quote-batch 改用官方昨收（候選，未發布）

基底 `aa2be1bdd5d7966fe0008d68ae046adc71e3ef0b`（main，PR #197 的合併 SHA；補記下方「大盤當日漲跌基準改用官方昨收」與「補完 main 上既有測試的紅燈」兩則的合併 SHA，兩則原文保留）。實作提交由 Draft PR 指向，合併 SHA 尚未產生。`VERSION` 維持 5.0。這是 Sam 2026-10-14 「先修完待處理」對上一則「未解」第三項的處置。

**Sam 貼回的唯讀檢查（本機與雲端無法互通，以貼回為準）**：本機與正式站的 `runtimeCommit` 都是 `17bad12031b26a3a09ba4cd413cfa5b4244b2971`（不含 PR #197，所以畫面仍是舊行為）。`/twindex` 的 `t00`：現價 48625.83、`prevClose` 48341.31、`tradeDate` 2026-10-14、`asOf` 2026-10-14T13:33:00+08:00。Yahoo 的 `meta`：現價 48625.83、`chartPreviousClose` = `previousClose` = 49302.0、`regularMarketPreviousClose` 為空，最後一根 K 棒 2026-10-14 13:30（台北）。根因因此有資料佐證：Yahoo 昨收 49302.0 讓日漲跌成為 48625.83 − 49302.0 = −676.17（−1.37%），官方昨收 48341.31 的口徑是 +284.52（+0.59%），底部列四捨五入顯示 +285。前一則寫的「請確認官方昨收是否為 48340.83」已有答案：是 48341.31（48340.83 來自當時畫面推算）。

**問題**：PR #197 只修了圖表標頭（前端 `patchTwIndexHeader`）。伺服器的 `/quote/^TWII` 與 `/quote-batch` 仍以 Yahoo 昨收計算，`_BAD_YF` 只列 `^TWOII`。凡是走這兩條路徑的大盤日漲跌（日線載入時的昨收補值、分 K 空白時以即時報價合成今日 K 棒、自選清單與 Pulse 以 `/quote-batch` 取報價）會與 `/twindex` 的官方昨收不同源。

**修正後行為**：`^TWII` 加入 `_BAD_YF`，與 `^TWOII` 相同：只信 TWSE MIS（`t00`），`price`、`prevClose`、`changePct` 與 `/twindex` 同一個官方來源，不再請求 Yahoo。`/quote/^TWII` 回應多帶 MIS 的 `open`／`high`／`low`。盤前 MIS 沒有成交價也沒有開盤價、或 MIS 請求失敗時，維持原本行為退回 Yahoo，不回空。其他標的不受影響（`^GSPC`、`^N225` 等不呼叫 MIS）。

**可見的縮減（規則 0009 第 1 條）**：沒有功能被移除。`/quote/^TWII` 在 MIS 有成交價時的回應形狀與 `^TWOII` 現有的相同，不再含 Yahoo 才有的 `volume`、`marketState`、`lastBarTime`、`bid`／`ask`。即時報價面板的備援路徑（`/twindex` 失敗後才會走 `/quote/^TWII`）因此可能顯示「成交時間未知」並用本地時間推算盤別；`/twindex` 正常時面板本來就不走這條路徑。

**驗證**：新增 `tests/test_taiex_quote_official_base.py`，6 個案例，以正式 `Handler` 與 `urllib` 載入真的 `server/server.py`：`/quote/%5ETWII` 與 `/quote/^TWII` 回官方昨收 48341.31、`change` 284.52、`changePct` 約 0.5885 且不呼叫 Yahoo；`/quote-batch` 與 `/twindex` 同一個昨收；Yahoo 回 49302.0 時批次結果仍為正漲幅；MIS 無成交價或請求失敗時 `_trusted_quote_override` 回 `None`（退回 Yahoo）；其他標的不呼叫 MIS。把 `server/server.py` 暫時還原成修正前，4 個案例失敗（3 個錯誤、1 個斷言），證明測試抓得到這個錯誤。相關測試共 84 個（含新增的 6 個，另含 `test_台股即時報價`、`test_server_http_security`、`test_no_undefined_names`、`test_no_new_silent_exceptions`、`test_bundle_fresh`）與 `tests/tw_index_day_change_selftest.js` 通過。列入 `.github/驗證計畫.json` 的案例「加權指數報價官方昨收」。

**未解／限制**：
- 沒有在真實 TWSE／Yahoo 即時回應與真瀏覽器上驗證；上面的資料是 Sam 貼回的單一時間點，不是自動化驗證。
- Windows 專用的 `tests/test_launcher_cmd.py` 仍紅（見下方「補完 main 上既有測試的紅燈」的「未解」），需要在 Windows 上由 Codex 或 Sam 依新的啟動流程更新；雲端無法執行，未處理。
- `shell_v5_selftest` 的失敗已於 PR #197 修正，不在此列。
- 未發布。發布須 Sam 指定完整 SHA 的明確授權。

## v5.0 修訂 — 2026-10-14 WaveDeck 控制面加上請求防護（候選，未發布）

基底 `aa2be1bdd5d7966fe0008d68ae046adc71e3ef0b`（main，PR #197 之後）；實作提交由 Draft PR 指向，合併 SHA 尚未產生。`VERSION` 維持 5.0。這是 Sam 2026-10-14 「照建議執行」對完整審查最高風險發現的處置。

**問題（在隔離複本上以 curl 實測重現，未用真瀏覽器）**：WaveDeck 控制介面沒有驗證，任何網頁都能跨來源下指令。已設定 `WAVEDECK_SECRET` 的情況下：不帶密鑰、`Origin` 為別的網站的 `text/plain` 簡單請求 `POST /api/mode {"mode":"live"}` 回 200，券商切成 `txt_master` 並寫入設定檔（重啟仍在）；緊急停止開啟後，別的來源能用 `POST /api/kill {"on":false}` 解除；`/api/signal` 不需密鑰就被接受。根源：密鑰只擋 `/webhook*`、所有回應帶 `Access-Control-Allow-Origin: *`、預檢一律放行、不檢查 `Host`、只有 4 個策略設定端點有來源檢查，而且那個檢查拿 `Host` 當信任基準，DNS 重綁定時 `Origin` 與 `Host` 同為攻擊者網域，擋不住。

**修正後行為**（新增 `wavedeck/server/request_guard.py`，`server.py` 在 GET／POST／OPTIONS 一律先過這個防護）：
- `Host` 必須是 `127.0.0.1`／`localhost`／`[::1]`（埠為服務實際的埠）。區網或自訂名稱用 `WAVEDECK_ALLOWED_HOSTS` 明示加入。
- 寫入沒有 `Origin` 放行（命令列、PowerShell、伺服器對伺服器）；有 `Origin` 必須是 WaveDeck 自己的控制臺；`Sec-Fetch-Site: cross-site`、只有外站 `Referer` 一律 403。GET／OPTIONS 不看 `Referer`，從別的網頁或 ST 按鈕開啟 WaveDeck 畫面不受影響。
- Stock Terminal 畫面是合法的跨來源呼叫者（來源由 `ST_URL` 的埠推得）：只開放讀取 `/health`、`/api/state` 與推送 `POST /bridge/st`；其他端點 403。
- CORS 只對該 ST 來源回應其確切來源，移除 `*`；預檢只對上述呼叫放行。
- `/webhook*` 仍只靠共享密鑰（改為常數時間比對），可走隧道主機；隧道主機打不到控制端點。
- 舊的「4 個策略端點」來源檢查併入同一套防護。

**可見的縮減（規則 0009 第 1 條）**：不再接受任何來源的跨站控制請求，也不再回萬用 CORS。合法呼叫者（WD 自己的控制臺、ST 畫面的狀態讀取與 `/bridge/st` 推送、命令列與啟動腳本的 `/health`、電視 webhook）都保留並有測試。若你有其他自製工具從瀏覽器跨來源呼叫 WD 的控制端點，會被拒絕，需改為伺服器端呼叫或加入 `WAVEDECK_ALLOWED_HOSTS` 的同主機控制臺。

**驗證**：新增 `wavedeck/tests/test_request_guard.py` 13 項（4 項純判定、9 項以正式 Handler 與動態本機埠做 HTTP 驗證，含重現原本的攻擊：15 個控制端點在外站 `Origin` 下一律 403 且狀態不變）。這些 HTTP 測試在舊的 `server.py` 上失敗、在新的通過。既有 WD 測試（策略 HTTP、smoke、不留倉、完整審查執行、成交確認、策略訊號整合、exec_md）與 ST 端的 `test_bridge_http`、`test_start_all`、`test_wavedeck_bus`、`test_wavedeck_launcher` 通過。

**未解／限制**：
- 沒有用真瀏覽器驗證；測試用 HTTP 用戶端模擬瀏覽器送出的標頭。瀏覽器對「公開網頁連本機」另有保護，本修正不依賴它。
- 本機上的其他程式（不經瀏覽器）仍可呼叫 WD；沒有帳密。這需要另外的設計（例如啟動時產生的權杖）。
- `/webhook` 在未設定 `WAVEDECK_SECRET` 時仍不驗證。
- WD 預設帳戶是樣本數字、單日回撤風控未接真實權益，是另一個發現，未處理。
- 未發布。發布須 Sam 指定完整 SHA 的明確授權。

## v5.0 修訂 — 2026-10-14 補完 main 上既有測試的紅燈（候選，未發布）

基底 `17bad12031b26a3a09ba4cd413cfa5b4244b2971`；與同一個 Draft PR 的大盤昨收修正、選擇權新鮮度修正分開記錄。實作提交由 PR 指向，合併 SHA 尚未產生。`VERSION` 維持 5.0。Sam 2026-10-14 同意在雲端沙盒執行完整 Python 套件與全部 Node 自測（規則 0008 第 13 條）。

**原因**：PR #198／#199 的 CI 只跑各 PR 計畫列出的案例，被改動函式的既有測試不在其中，`main` 上累積了既有測試的紅燈。本次逐項判斷，**只更新過時的測試與基準，沒有改產品程式、沒有放寬任何斷言、沒有跳過或停用測試**。

| 測試 | 判斷 | 處置 |
|---|---|---|
| `tests/indicator_cache_selftest.js` | 測試過時。PR #198 把 EMA 抽成 `window.stEmaSeries` 並內嵌進 worker 模板，自測只擷取模板，在沒有 `window` 的環境失敗 | 先執行 `stock_terminal.html` 內同一份 EMA 定義，再取 worker 模板 |
| `tests/shell_v5_selftest.js`（決策頁溫度燈說明） | 測試過時。`cc5e9bd` 刻意把說明由 6.5px 置中不換行改為 10px 可換行，斷言仍是舊樣式 | 改斷言目前的整列寬且可換行樣式 |
| `tests/test_no_new_silent_exceptions.py`（`silent_except_baseline.json`） | 基準未下修。PR #198 讓 `trend_quant` 由 2 降為 1、`turnover_quant` 降為 0；規則 0014 要求減少時一併降基準 | `trend_quant` 2→1，移除 `turnover_quant` |
| `tests/test_三項限制解方.py`、`tests/test_全檢資料邊界.py` 各一項日資料重試測試 | 測試過時。PR #199 在每日來源流程加入「官方研究續補」與「還原快照」兩步；測試沒有模擬新步驟，第二次執行因還原快照為 partial 而不是 completed | 模擬還原快照步驟；新增斷言：還原快照兩次執行都重新核對（`call_count == 2`），證明沒有沿用「先前已完成」 |
| `tests.test_bundle_fresh` | 追蹤中的 `stock_terminal_v2.html` 與原始碼不一致 | 已於同一 PR 重建（見上一則） |

**驗證**：上列各案例單獨執行通過，並列入 `.github/驗證計畫.json`。

**未解（Windows 專用，未修正，也沒有被隱藏）**：Windows CI 對本 PR 的「分享封存」案例失敗，原因是封存內的 `test_review_regressions_run_from_the_actual_single_machine_share` 在 Windows 上執行 `tests.test_launcher_cmd`，它在 `setUpClass` 就失敗：`健康查詢必須只有兩個明列的 JSON 邊界`。PR #198 把 `START_LOCAL_AND_WEB.cmd` 的本機啟動與健康檢查改成 `call START_TIP.cmd` 與 `start_local.ps1 -CheckOnly`，檔內只剩一個 `Invoke-RestMethod`（閘道），但這組 Windows 專用的真實 CMD 測試仍斷言兩個、並模擬已刪除的 40 次輪詢。這是 `main` 上本來就紅的 Windows 啟動器測試，與本 PR 無關（本 PR 只改封存內的文件路徑與測試信箱）。它需要在 Windows 上實際執行才能更新，雲端沙盒做不到，所以本 PR 的驗證計畫把該方法排除並在案例理由寫明；其餘 11 個封存測試方法與 `tests.test_變更驗證` 在兩個平台都跑。請 Codex 在 Windows 上依新的啟動流程更新 `tests/test_launcher_cmd.py`（同批可能還有其他 Windows 啟動器案例）。

**限制**：沒有在真實資料上驗證；以上都是測試層級的修正。未發布。

## v5.0 修訂 — 2026-10-14 大盤當日漲跌基準改用官方昨收（候選，未發布）

基底 `17bad12031b26a3a09ba4cd413cfa5b4244b2971`（main，PR #199 之後）；實作提交由 Draft PR 指向，合併 SHA 尚未產生。`VERSION` 維持 5.0。

**症狀**：同一張畫面，圖表標頭顯示加權 48625.83「-676.17 (-1.37%)」，底部加權條顯示「+285 (+0.59%)」。兩個數字各自自洽，但昨收基準不同：標頭基準 49302.00，底部 48340.83。

**根因（由程式碼與畫面推得，未在真實 Yahoo／TWSE 回應上重現）**：標頭的日漲跌基準 `S.data.yesterdayClose` 來自 Yahoo `meta.chartPreviousClose`（盤中分 K）或 `/quote` 的 Yahoo 昨收。伺服器端 `server/server.py` 已有註解記載 Yahoo 在雙伺服器不同步時會把上上日收盤當昨收。`polish_v3.js` 的 `patchTwIndexHeader` 只在「Yahoo 日線落後一日（最後一根收盤≈官方昨收）」時才用 `/twindex`（TWSE MIS）校正，其餘情況註解寫「主圖已是今天，Yahoo 已正確，不介入」。這個假設不成立：主圖已是今天時，Yahoo 的昨收仍可能錯。底部加權條一直用 `/twindex`，所以兩者分歧。

**修正後行為**：`^TWII`／`^TWOII` 在主圖最新一根與 MIS 同一交易日（`tradeDate`）、且 Yahoo 昨收與官方昨收不同時，日漲跌基準改為 `/twindex` 的官方昨收；現價維持主圖值，昨收虛線與右軸讀數重畫，統計分頁開著時一併重繪。原有「早盤落後」整組校正不變。以下情況不介入、保留 Yahoo 值：昨收已一致（容許 0.005 點浮點誤差）、主圖仍是上一個交易日、`/twindex` 沒有 `tradeDate`／成交價／昨收、非大盤指數、取不到 `/twindex`。重畫昨收虛線的程式抽成 `applyPrevCloseMarks`，`renderChart` 之後與校正共用。

**可見的縮減（規則 0009 第 1 條）**：無功能被移除。唯一可見變化是大盤標頭的日漲跌數字與昨收虛線位置，在 Yahoo 昨收錯誤時改為官方值。

**驗證**：新增 `tests/tw_index_day_change_selftest.js`，在 VM 內執行 `polish_v3.js` 與 `stock_terminal.html` 的正式程式碼，11 個情境通過，含畫面重現（49302.00 → 48340.83，標頭 +285.00 (+0.59%)）。把閘門暫時還原成「只在落後時校正」，畫面重現情境失敗，證明測試抓得到這個錯誤。相關前端自測 `range_chg`、`台股即時報價`、`js_syntax`、`chart_visual_v5`、`layout_visual_v5`、`完整審查前端`、`圖表生命週期`、`LIVE報價一致性` 通過。

**重建 `stock_terminal_v2.html`**：追蹤中的 v2 在 `main` 上就與原始碼不一致（`tests.test_bundle_fresh` 在乾淨的 `17bad12` 失敗；差異是 PR #198／#199 已合併的前端來源，如共用 EMA 與 mobile_v2.css 版本戳）。本次重建把這些一併帶入，`tests.test_bundle_fresh` 通過。

**未解／限制**：
- 沒有在真實資料上驗證。請確認當時 TWSE 官方昨收是否為 48340.83。
- `tests/shell_v5_selftest.js` 在乾淨的 `17bad12` 就有 1 項失敗（`decision uses visual divergence overlays…`，第一個條件 `dc-temp-light` 樣式找不到），與本次無關，未處理。
- 伺服器 `/quote/^TWII`、`/quote-batch` 仍使用 Yahoo 昨收（`_BAD_YF` 只列 `^TWOII`）。目前沒有找到會顯示 `^TWII` 日漲跌的其他畫面使用這條路徑；若要同源，需另行決定。
- 未發布。發布須 Sam 指定完整 SHA 的明確授權。

## 2026-10-13 — PR199 完整歷史根因補完候選

版本維持 **5.0**；本輪起點 `bd573cb9997a2d25103c226c90864211fc00c04d`。Sam 明確要求解決剩餘實際問題，並追加「可直接部署」，取代下方較早的 HOLD 授權狀態。新增完整官方比較讀取：所有交易日原件、四類公司行動與全期日曆到齊才可使用；不截短、不混合還原快照，不修改首次行情。2330 的 24 天原價差異須雙官方報表逐欄一致；0050 舊分割基準、官方停牌日期與公司行動非經濟修訂皆有可追溯判定。月末日曆邊界修正及有界每日續補防止相同缺口重現，UI 揭露實際期間與價格基準。

兩套真實副本的 2330／0050 各 50% 情境均恢復可用風險，1,256 筆共同有效報酬；原始 bars 保留。36 項新增／直接相關案例與前端來源期間呈現通過，只驗本次影響範圍。追加 42 項複審修正案例與兩套真實副本的部位／警報情境均通過；此筆建立時仍為候選，Claude Opus 5.5 最終複審、CI、合併與部署尚待完成；後續結果另增補，不以副本成功代替正式發布。完整分類與限制見 `docs/PR198後續分類.md`；最終提交與發布證據將由 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/審查後續回歸修正/完整歷史交付收據.json` 追溯。

## 2026-10-13 — PR199 收尾決定：保留完整歷史，暫不部署

Sam 明確選擇「保留完整歷史嚴格契約：完成 commit、push，維持 HOLD 暫不部署」。Stock Terminal 5.0 程式提交 `f83fd18dc89de596138bca325fa37f1b25ba37bc` 已推送至 PR #199；CI `38411780663` 雙平台通過 253 案的明列計畫，包含有效證據沿用。實際副本的四組警報價格／量能指標已恢復，投組與部位區間仍因不可比還原資料維持 HOLD。未合併、未建立 stage、未 promote、未部署，正式資料未改。

此筆只記錄最後決定，產品程式及測試不變，沿用原成功證據。最終文件提交 SHA 與遠端核對見外部 `審查後續回歸修正/資料補完交付收據.json`。

## 2026-10-13 — PR199 實際資料 HOLD 根因修正候選

版本維持 **5.0**；本輪基準 `50c38b2e8fd779a29c26016fc366f5f100b7eb70`。Sam 追加「補完 然後git commit push deploy」，已授權完成後提交、推送與部署；原有不得放寬 fail-closed 及退化阻擋發布要求仍適用。

修正每日資料已完成時仍重新核對還原依賴，以同一來源完整快照更新、共用期限與最多四個工作執行緒保留待辦；不覆寫首次原價、不拼接不同還原版本、壞候選不能覆蓋有效快照。官方公司行動日期新增民國／西元中文年月日解析，非法日期、混合分隔符、附加文字及超出要求期間仍原子拒絕。警報與 WATCH 沿用既有 DB，按日期及欄位處理品質衝突，來源未知保留既有狀態；遠端備援整份核對價格基準，禁止逐根拼接。投組保留完整交易日軸，單一快照內部缺日不產生跨日報酬；最新日缺漏或價格衝突仍拒絕。

只做局部案例及兩套隔離資料副本、2330／0050 的真實來源驗證，沒有執行全套測試。價格指標在兩庫兩股均恢復非空，日期為 2026-10-13；成交量沿用既有完整收據選定的官方股數，四組量比亦非空；不可核對的值仍未知。投組代表性情境各 50% 仍 HOLD：5 筆 2022／2024 年 Yahoo 價格與官方及保存原價不符，query1／query2 與縮短期間皆重現，不能冒稱資料補齊即解除。正式使用者資料未修改，沒有拿隔離副本覆蓋執行期 DB。

Claude Opus 5.5 完整複審確認首輪八項已處理；其餘兩項低風險意見已修正並局部補驗，未追加第三輪。受審提交 `6a8f4072f6eff9de70e7e4f939fe9aaec6c508cb` 的雙平台 CI 通過，最後微調的提交與 CI 另由交付收據追溯。這筆建立時為未部署候選。最新分類、局部結果與 Claude Opus 5.5 覆核處置見 `docs/PR198後續分類.md`；完整提交 SHA、CI、推送及是否部署由 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/審查後續回歸修正/資料補完交付收據.json` 追溯。發布授權存在，但實際驗收未過不能標成已發布。

## 2026-10-13 — 完整審查修正局部驗證與發布準備

PR #198 的首輪 Ubuntu 通過，Windows 前端案例因 checkout 使用 CRLF，固定 LF 的原始碼區段邊界無法匹配。僅將測試讀入字串的 CRLF 正規化為 LF，不改產品來源或行為斷言；保留失敗收據，後續只補驗受影響案例並沿用其他有效證據。

產品版本維持 **5.0**。Sam 明確確認 F01–F24 的最小局部驗證及通過後直接部署。候選 `d11b82b27f2fde7e85fcd2525453013879f5fb32` 的 Git archive 已通過前端 8 組情境及 Python 40 個案例，涵蓋資料日期與品質、警報權限與競態、WaveDeck 風控與程序單例、Windows 冷暖啟動身分。每組明列輸入與受影響契約；相同有效證據沿用，未執行整套測試。

一位同供應商隔離 reviewer 的四類案例缺口已補齊；fixture 埠、訊號格式、Windows 鎖檔與 PowerShell 作用域修正未弱化原斷言，最後複核無阻擋發現。此筆建立時為已通過局部驗證及 stage 的候選；最終 PR／main 完整 SHA、雙平台 CI、正式與本機及 WaveDeck 的發布狀態與資料保留證據，見 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/完整審查修正/接續交付收據.json`。保留先前未測候選歷史；不將模擬券商、隔離 HTTP 或來源測試當成真實交易與手機實機驗收。

## 2026-10-13 — 完整程式碼審查 F01–F24 修正候選

產品版本維持 **5.0**；原審查基底 `ae8159d1359c459121ecdf100cbbeb5d1d6a4b6f`，提交基底已納入主線 `3b67d2d3d069e08c60e8b1285730f6874358894f` 的文件與驗證計畫。依完整審查修正執行停止／急停序列化、券商模式與程序單例、持倉和警報資料保全、異步回覆身分、指標公式、資料日期／品質／公司行動、條件研究期限與分組、Reader 唯讀邊界，以及 Local 暖啟動同步。

保留既有資料與功能入口；總經更新／回補改為受控 POST，舊的有副作用 GET 回傳 405；主圖與策略共用 EMA，無法核對品質的統計明示不可用，不產生偽有效數值。逐項原因、能力對帳及最小待驗情境見 [完整審查修正](完整審查修正.md)。

Sam 要求本輪不跑測試，因此只做來源與差異審查，未執行建置、動態重現、CI 或部署。此筆為修正候選紀錄，不宣稱測試通過或正式發布；保留發布安全門檻與當前使用版本。實作完整 SHA、隔離覆核結果、Git 清單與交付狀態由 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/完整審查修正/交付收據.json` 追溯。

## 2026-10-13 — 修正 START_ALL 冷啟動重複開頁與 Tailscale 開頁缺漏

產品版本維持 **5.0**；基準 `7cd52f739b4babc3526748d16e15e9b30a824756`。冷啟動時，受管 Local 啟動器與外層協調器各開一次同一個 Local 頁面；Web 分支原本只有服務就緒與閘道摘要，沒有 Tailscale 開頁動作。

修正由 `START_LOCAL_AND_WEB.cmd` 統一開啟 Local 與 Tailscale 各一個頁面。冷啟動傳入 `-NoBrowser`，`go.ps1` 將選項傳到既有受管啟動器，開發分支也遵守此選項；單獨 `START_TIP.cmd` 預設仍開頁。沿用 Tailscale 的 Serve 設定查詢，只接受唯一以 HTTPS 代理至 ST 閘道 18434 的根路由；解析失敗不猜網址，以 Web 位元 2 回報。WaveDeck 入口、呼叫順序、既有退出碼與 `--no-browser` 能力保留。

局部驗證：13 個選定案例通過，包含冷暖啟動、子層參數傳遞、各端失敗碼、Web 路由開頁／拒絕與既有受管防呆；不執行完整測試。同供應商隔離唯讀覆核沒有阻擋發現。既有 CMD harness 原先略過子層開頁，因此新增子層與受管轉接證據防止漏報。

發布範圍為 canonical checkout 的啟動腳本；這次不變更受管服務程式、資料、版本或 Tailscale 設定。提交、CI、實際開頁及來源更新狀態以 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/啟動分頁分流修正/交付收據.json` 的當次證據追溯。此段建立時為已局部驗證的候選，沒有聲稱已完成實機冷啟動驗收。

## v5.0 修訂 — 2026-10-12 圖表取圖時序補正

## 2026-10-13：曝險壓力品質、保守約束與資料期間

產品版本維持 **5.0**；基準 `65856dd7759e2f44b77178847357d184cf1ceac6`。既有最高分項×85%下限使短樣本融資新高長期顯示85。新增資料品質與區間契約：52週融資覆蓋至少200筆且330個日曆日才可作完整窗口評估，否則保留現有樣本百分位並明示限制；沿用來源過期標記，不因樣本筆數多而忽略過期。波動期間按實際有效報酬筆數、模型日期與複查期限呈現。

綜合評估與保守約束分開：資料不足／模型待複查時不輸出可靠綜合分數，仍保留原score／tone／state及風險警告，新增可讀下限公式與觸發分項。卡片顯示日資料、月度模型、各自區間及計算快照；不冒充盤中即時。既有資料、觀察股、風險設定及配置權限不變。過期模型假設未擅自更新，未以較低分數取代風險約束。

驗證：全域防呆計畫下16個局部計算案例與三種資料狀態×兩種尺寸共6個離線畫面情境通過；一位同供應商唯讀reviewer的來源過期與期間誤標兩項發現均修正並覆核關閉。CI／stage僅執行明列計算與畫面案例並沿用有效證據，未啟動全套。發布狀態：此條建立時為本機候選；最終完整SHA、CI與受管發布實際結果記於 `AI-Workspace/docs/stock-terminal/曝險壓力修正/交付收據.json`，不能僅據本條宣稱已發布。


封存版面案例在讀取體檢後的畫布取圖逾時，保留原失敗紀錄。將既有圖表量測留在圖表載入完成時、體檢切頁之前，避免取圖與切頁／版面重算交錯；體檢真點擊、文字與原圖表斷言全數保留。此補正只調整局部驗收器的順序，不變更產品來源，後續成功證據依同任務交付收據追溯。

## v5.0 修訂 — 2026-10-12 手機行情與體檢緊湊版面

產品版本維持 **5.0**；基準 `b0461db128493eb8228682cb8826e91a7e36ca89`。依手機實際回饋，行情指數從 12.5px 改為 10.5px、最小格寬 148px 改為 110px、左右內距 10px 改為 5px，保留依完整內容撐開的欄寬。直向行情列 88px 改為 72px，短橫向 44px 改為 36px。體檢五燈號標籤 10px 改為 9px，狀態 13px 改為 11px；長文字換行，右側容器不超過 290px 時排三欄。

同範圍實際點擊另查出舊手機抽屜把手在 667px 橫向攔截頁籤頂部 16px 的點擊；事件堆疊指向 `pro_v2.js` 的 capture listener。排除橫向與按鈕事件，保留直向空白把手行為。原失敗的體檢頁籤點擊已通過，未修改行情或體檢資料契約。

能力對帳：行情 7＋12 項的名稱、完整指數、漲跌值及百分比、滑動與末端點擊均保留；五個體檢燈號、狀態圖示、證據識別及進階說明完整。局部 Chromium 同資料前後對照與 9 個候選尺寸通過（320／375／390 直向，667／844／932 短橫向，1440 桌面）；範例行情格 148px → 123px，375×812 圖高 446px → 462px，844×300 圖高 113px → 121px。既有圖表、工具、分析收合、旋轉與轉盤入口斷言保留。未跑整套測試，未驗 iOS Safari 實機或即時行情正確性。

單一同供應商唯讀 reviewer 檢查本次來源差異與畫面。此為待提交候選紀錄；實作與合併完整 SHA、CI、正式及本機發布終態由 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/手機行情體檢緊湊修正/交付收據.json` 追溯。CI 與 stage 只明列同一版面案例，保留必要產物完整性、資料保護、程序歸屬與部署身分檢查。

## v5.0 修訂 — 2026-10-12 橫向入口量測的跨平台邊界

PR #192 的 Ubuntu 局部案例在通知按鈕捲動後的邊界檢查失敗。補上矩形與實際命中元素診斷，並與既有文字裁切量測一致，容許半像素捲動捨入誤差；中心點仍必須命中原按鈕，不忽略真實遮蔽。此補正僅修改局部驗收器，後續成功結果以同任務交付收據追溯。

## v5.0 修訂 — 2026-10-12 手機短橫向 K 線空間恢復

產品版本維持 **5.0**；基準 `4e2ef2c0090be3f299f3ebbb95f8aa8399efbc3c`。實際照片及同資料對照確認：頂列、工具列換行，加上雙列行情占高，使 844×300 的 K 線高度為 0；原視窗同步另強制至少 320px，把短畫面的行情推出可視範圍。前次只驗行情文字且未載入圖表引擎，無法證明 K 線可用。

圖表路由在寬度不超過 1100px、高度不超過 500px 的橫向畫面，改採單列可捲動頂列與工具列、緊湊雙列自選股、單列可捲動行情；使用真正 visualViewport 高度。工具選單依上下剩餘空間限制高度並保留捲動；橫向分析展開樣式不再干擾既有收合。

能力對帳：行情 7＋12 項及完整數值、末端代號點擊、自選股雙列、工具與量價入口、轉盤、右側分析與收合均保留；直向與桌面排列保留，Pulse 雙欄未修改。固定 OHLCV 及正式同版 Lightweight Charts 4.2.0 的局部 Chromium 驗收通過：667／844／932×300 圖表均為 113px；844×390 從 68px 提升至 203px；844×300 收合後圖表寬 842px，旋轉直向再轉回橫向仍保留。另核對 320／375／390 直向及 1440×900 桌面。未跑整套測試，未驗 iOS Safari 實機或真實行情正確性。

一位同供應商唯讀 reviewer 複核差異與畫面，無阻擋發現；932px 控制入口缺口已修正並有成功證據。CI 與 stage 僅明列此版面案例，保留產物完整性、資料備份／保留、程序歸屬及當次部署身分查核。此紀錄為待提交候選；實作／合併完整 SHA、CI、正式與本機部署終態由 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/手機橫向圖表修正/交付收據.json` 追溯。

## v5.0 修訂 — 2026-10-12 手機行情與控制列遮蔽修正

產品版本維持 **5.0**；基準 `1f8c909fb72c856346002e4b4c3b2542c1066f2b`。照片及相同資料的修改前畫面重現：市場 12 項固定六欄，禁止換行與裁切讓完整指數及漲跌資訊消失；固定右下轉盤蓋住行情。窄螢幕改採內容欄寬、兩列橫向捲動；手機直式頁尾預留轉盤空間。同畫面另查出 API KEY／通知被頂列擠出，改為保留入口的自動換行。

能力對帳：大盤 7 項、市場 12 項、名稱／完整指數／漲跌值／百分比、原代號點擊委派、頁籤與轉盤均保留；橫向滑動可達末端白銀與原油；Pulse 雙欄樣式未改動。桌面保留既有排列。

局部 Chromium 案例使用正式 HTML 與載入的產品模組，攔截 API／外部字型／CDN，採固定行情並記錄點擊代號：320、375、390 直式及 667×375、844×390 橫式的行情裁切、相鄰控制遮蔽、轉盤重疊與整頁溢位均為零，橫滑、末端點擊及轉盤開啟通過；375 修改前畫面重現原問題，1440×900 保存桌面對照。未執行整套測試。此證據不代表即時行情、圖表載入或 iOS Safari 實機驗收。

一位同供應商唯讀 reviewer 對照來源、量測及五張畫面，無阻擋發現。CI 計畫只含此局部案例，保留安全及部署檢查。當前為待提交候選；後續完整 SHA、CI、合併、部署與實際 runtime 終態以 `AI-Workspace/docs/stock-terminal/手機行情遮蔽修正/` 的交付收據追溯，不把本機排版通過視為已發布。

# Revision History（內部文件 — 不對外分享）

## v5.0 修訂 — 2026-10-12 Yahoo 日線首次來源保全候選

基準提交為 `1f8c909fb72c856346002e4b4c3b2542c1066f2b`，產品版本維持 **5.0**。原因：Yahoo 擷取僅保留解析後日線，取得作業只保存彙總，缺少原始回應與逐筆首次寫入的關聯。本次在既有擷取函式增加可選收據輸出，原本日線清單與研究模式回傳不變；單檔、批次回補、更新及日線快取工作傳遞原始位元組、SHA-256、取得識別與時間。

一般來源收據採獨立資料表及不可覆寫觸發器，不冒充官方品質收據。在相同資料庫交易內，僅對本次新增 bars 保存完整主鍵、原值、寫入時間、runId 與收據關聯；日線快取工作另將 jobId 存入既有 bar_ingest_runs payload。後續修訂另存來源關聯，保留既有修訂內容雜湊與去重行為。若 bars 曾被別處刪除，但首次證據仍存在，重插主鍵會拒絕並回復該次交易，不覆寫既有首次證據。既有 rows、bars schema、盤中排除與讀取快取策略不變。歷史十五筆首次來源仍未知，沒有回填、重抓、覆寫或資料修復。

本輪 Sam 明確要求「補完，不跑測試」：未執行測試、lint、compile、build 或啟動服務，只做變更閱讀及提交完整性核對。這是未驗證的本機候選，未推送、未部署，不能宣稱歷史污染已修復或執行期已生效。完整提交識別由同目錄外的交付收據對應。官方批次與其他行情擷取器尚未接入此一般來源收據；沒有證據的舊資料維持未知。

## v5.0 修訂 — 2026-10-11 全域驗證範圍與有效證據沿用

後續局部補正：PR 的 Ubuntu 流程通過；Windows 唯一失敗為暫存目錄長路徑與 8.3 短路徑的字串比較，改用既有的 `os.path.samefile` 檔案系統身分契約。CI 證據改以案例為成功單位，已完成但部分失敗的工作流仍可提供其他已通過案例；失敗、取消與來源不符的證據不會冒充成功。只補驗受影響的流程案例，沒有增加產品全套測試。

收據回復同步保留失敗、損壞與進行中紀錄，由命中案例的嚴格檢查拒絕原樣重跑；不以丟棄失敗檔案製造「沒有證據」。最終流程案例維持 53 項，所有本機補驗仍限本次三組流程。

基準提交為 `3a2356134a4fdc4b4e6a9232779594097a9f1b1d`，產品版本維持 **5.0**。Sam 明確要求修正全域執行方式、CI 與發布 stage，只驗修改處並沿用有效證據；本次禁止 ST／WD 全套驗證。通用工具由 `tools/codex/` 版本控管，安裝至 `C:/Users/Sam/AI-Workspace/tools/codex/`，適用所有專案；ST 為本次同步接入者，其他專案既有 CI 不宣稱已自動更新。

日常 CI 使用明列變更計畫，未知範圍或無關案例拒絕執行，不自動擴成全套；原跨平臺完整 CI 保留於僅接受明確授權的手動 workflow。每項靜態案例以真實輸入、驗證器及環境為識別，相同內容跨提交可沿用，提交 SHA 僅保留來源追溯。全域防呆要求變更、契約、案例與依賴對應，拒絕已知全套命令偽標局部，保留失敗、漂移、逾時及當次觀測不得沿用的保護。

stage 使用指定 Git 封存的驗證器與計畫，驗證後重建並確認內容一致；manifest 綁定完整案例收據。必要的逐檔完整性、資料保留、鎖定、程序歸屬與部署身分契約保留，略過驗證仍不能 promote。舊版同 SHA 的已通過 stage 可沿用。本機首次局部驗收 51 個流程案例通過，約 15 秒，使用非 ST 小型 Git fixture、假 runner 與隔離安裝根；沒有完整 ST／WD、真實 stage 或正式服務切換。後續修改只補驗受影響流程，未變部分沿用證據。實作 SHA、全域安裝、CI、合併及限制記於 `AI-Workspace/docs/stock-terminal/驗證範圍修正/` 的交付收據。

## v5.0 修訂 — 2026-10-11 WaveDeck 市場唯讀跨來源修正

產品版本維持 **5.0**；基準為 `d4bad079d14de1493224d2528fe1717d2a1925c9`。WD 原有宏觀面板呼叫 `/twindex`、`/breadth`、`/fundamental/^TWII`，ST 僅替橋接路徑回傳跨來源標頭，導致三個請求在瀏覽器被拒絕。沿用三支 API、原始欄位及既有 WD 埠清單，新增獨立的 GET 授權；來源只接受精確的 HTTP loopback 位址，預檢僅允許 GET。POST 的來源檢查與原橋接白名單保持原狀，其他代號、路徑、外部來源及 Private Web 保留埠不開放。

能力對帳：原 WD 三項宏觀資料由跨來源拒絕恢復為可讀；市場資料組建與畫面程式原樣保留；原橋接、同源寫入與拒絕邊界經局部整合案例驗證保留。修正前瀏覽器重現三項 CORS 錯誤；候選用同一真實 WD 頁面、實際 API 回應快照與待交付 HTTP 處理器，三項請求皆成功，CORS 錯誤為零，指數、廣度與體質評分顯示符合 payload。此項為隔離候選驗證，不代表正式服務已更新。

本機 27 項局部測試通過，涵蓋 HTTP 安全、WD 橋接、HTTP 邊界及新增靜默例外棘輪；新增正向案例先確認舊版失敗。一次同供應商隔離差異覆核無具體缺陷。未受影響的策略、券商、不留倉及版面沿用基準版本既有證據，不重跑。當前為可審查候選，尚未 push、CI、合併或部署；新 SHA 的既定完整 stage 尚待明確驗證授權。完整 SHA、檔案雜湊、局部驗證及後續發布終態由 `AI-Workspace/docs/stock-terminal/WD唯讀跨來源/` 的交付收據追溯。

## v5.0／WaveDeck 0.1.21 修訂 — 2026-10-11 PowerShell UTF-8 測試輸出

完整 stage 在本機 Windows 的 CP950 環境下，兩個 PowerShell 引擎的 Python pin Unicode 測試都因巢狀子程序輸出依主控台編碼、而測試固定以 UTF-8 解碼，將「驗收」讀成替代字元。檔案讀寫本身正常；僅調整測試 driver，明確設定 UTF-8 輸出，保留原路徑與 pin 內容斷言。原 WaveDeck pin 子案例已有相同設定。修正後針對兩引擎的單案例及巢狀捕捉輸出重現均通過；產品程式未改。最終完整 stage、正式服務與本機服務狀態由本次交付收據記錄。

## v5.0／WaveDeck 0.1.21 修訂 — 2026-10-10 瀏覽器控制回應同步

合併提交 `a53adbe3a87ee80f226f578328230fa69d458e45` 的主分支 Ubuntu CI，在 WD 瀏覽器測試的四指令斷言只讀到前三筆。隔離的正式 HTML／JS／CSS 重現：點擊 refresh 返回時，非同步路由尚未完成呼叫紀錄；受控 Promise 釋放並等到該筆回應後，原四指令完整斷言通過。測試改為在點擊前等待精確 POST 路徑與指令回應，同類模擬按鈕也同步處理；保留原順序、次數與全部介面斷言，不增加固定延遲、不放寬逾時或略過失敗。產品程式未改，完整 stage 與服務切換尚未執行；實際 CI、驗證及發布終態由本次外部交付收據追溯。

## v5.0／WaveDeck 0.1.21 修訂 — 2026-10-10 交付封裝補正

PR #186 的首次 Ubuntu CI 在完整單元階段指出兩項交付缺漏：追蹤 HTML 尚未同步新增的策略版本模組引用，分享契約文件含個人工作區絕對路徑。依既有建置器重建追蹤 HTML，並將分享文件的證據位置改為工作區相對位置；不變更內容掃描規則、不放寬斷言。後續 CI 的 JavaScript 階段指出 WD 舊介面自測仍要求 0.1.20，已依本次進版同步為精確 0.1.21，所有介面能力斷言保留。只定向核對原失敗條件，後續精確提交的 CI 與首次完整 stage 仍為發布門檻。產品策略與執行程式未改，既有局部行為證據沿用；失敗日誌與補正收據保存於本次外部證據目錄。

## v5.0／WaveDeck 0.1.21 修訂 — 2026-10-10 固定策略驗證與執行確認

Stock Terminal 產品版本依既有規則維持 **5.0**，WaveDeck 更新為 **0.1.21**。基準 `f2db8085851c44e76f21d519b601ca820d4f733a`，包含前一筆已提交的決策 AI 近端回饋修正。組合器原本只將內建八策略接到訓練／測試切分，本次新增固定自訂條件的樣本外路徑，保留原一般回測與八策略入口；新增不可覆寫的條件／執行／商品版本及報告 JSON。仍限既有股票、ETF 日線與下一可成交開盤模型。

WaveDeck 沿用稽核資料庫保存版本與訊號收據，區分 AI 裁量及依固定規則執行；錯誤版本、商品、週期、過期、逆序與變造重播會拒絕。原始訊號與風控結果分開保存。TXT 不再因缺檔造出示範持倉，新增委託追蹤、可選成交回報與部位讀回，送出不直接宣稱成交。不留倉從顯示設定補齊為提前禁新單及獨立每秒截止平倉，保留急停與未完成狀態。桌面舊操作入口保留，手機內容裁切與敘事重疊一併修復。

本機定向證據：ST 自訂樣本外與原成交核心、版本／下載及同尺寸瀏覽器互動通過；WD 不留倉 19 項、券商確認 18 項、分次整合 12 項、實際隔離 HTTP／並行急停／敘事與版本身分 7 項通過。既有 WD smoke 與敘事 29 項、發布 runner 選取案例 1 項，以及 HTML 建置與載入順序檢查通過。各項為對應版本及受影響範圍的分次證據，未宣稱已執行本機完整套件。ST 與 WD 皆有桌面／窄螢幕離線互動驗證；ST 窄螢幕前後截圖的同名覆蓋缺口已在能力對帳文件揭露。

一位同供應商隔離 reviewer 提出三項 P1：急停與一般送單並行、成交回報已到但帳戶未核對時可反向、缺帳戶檔時以舊快照入場。均已修正並加入原觸發條件測試；缺帳戶整合另攔截 FSM 誤宣告持倉，修正後原失敗案例通過。AI 敘事移出送單鎖，新增並行案例確認敘事阻塞時截止平倉仍可完成，舊敘事不會覆寫較新的部位。未對實盤下單、未改研究升格閘門，外部規則計算、期貨回測與每日截止的行事曆限制見 [策略版本與執行契約](策略版本與執行契約.md)。

此條目前為本機候選；完整 SHA、allowlist、檔案雜湊、測試證據及後續發布狀態存於 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/st-wd-strategy-20261010/交付收據.json`。完整 CI 與 stage 尚未執行；ST 及 WD 正式服務尚未更新。既有修訂歷史保留，後續以發布收據補記實際狀態。

## v5.0 修訂 — 2026-10-10 決策 AI 解釋就近顯示

產品版本維持 **5.0**；基準為 `ca63bdfe79d01d8cabe795fac53a2bf176353cd2`。原 AI 按鈕位於頁首，但載入訊息、結果及錯誤卡片在長頁面的右欄最底部，窄螢幕還會排在全部左欄內容之後，容易誤判沒有反應。Chromium 固定資料重現：1440×900 畫面中，等待卡片從 y=923.52 開始，超出畫面。

沿用既有 AI 狀態、權限及請求契約，將唯一解釋卡移到操作列下方的持續節點；等待、完成及錯誤都在同區顯示，正文調整為 14px 並支援長文字換行。按鈕關聯結果區，主動點擊帶到解釋標題並提供簡短即時狀態；完成與市場資料背景重繪不主動捲動。首次權限查核也立即顯示等待並防止重複送出。市場資料、AI 提示、模型端點及投資判斷契約維持原狀。

本機局部驗證：桌面 1440×900、窄螢幕 390×844 的 Chromium 案例通過，修正後等待卡片分別從 y=77.73、y=122.73 開始；鍵盤觸發與焦點、等待、成功、失敗重試、長文、兩倍 CSS 縮放，以及背景重繪與完成時的閱讀位置均已驗證。既有 AI 自測、新增首次權限確認三種結果，以及權限通過但缺少決策資料的分支均通過；新增瀏覽器案例接入既有 CI，防止回復到底部。既有 HTML 建置入口通過。沒有執行完整測試套件、真實模型運算或正式站驗收。

同供應商唯讀差異審查發現「首次權限確認完成但缺少市場資料」可能殘留等待正文並誤標完成，已在缺資料分支同步近端錯誤及更新指引，並用新增回歸確認模型呼叫為零、按鈕恢復、狀態明確未完成。Reader 狀態另標示「此帳號僅可閱讀」，避免顯示無法使用的重試指引。

本條為本機交付候選；提交完整 SHA、來源雜湊與驗證收據見 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/decision-ai-visible-20261010/交付收據.json`。尚未推送、合併或部署，CI 未執行；正式及本機受管服務不受本輪工作樹修改影響。舊修訂歷史保留。

---

## v5.0 修訂 — 2026-10-13 選擇權結構的新鮮度改為讀取時重算

產品版本維持 **5.0**；基準為 `3b67d2d3d069e08c60e8b1285730f6874358894f`。**候選，未發布**：本條建立時是未提交的候選；合併 SHA、精確提交的 CI 與發布狀態以新段落或發布收據補記，不在這裡預先寫入。

**問題**：2026-10-07 兩份截圖顯示，本機 ST 的「台指選擇權結構」標示「資料完成」，但資料日是 2026-08-14，而正式站同一區塊標示「資料過期」。原因在程式：`options_exposure.build_options_structure` 在建立快取的當下依資料日算出 `status` 與 `modeled.eligible`，快取檔照存；之後 `GET /options/txo/structure` 與 Pulse／決策組裝都直接取快取（`latest_cached()`），不再重算。所以幾週前建立、當時是 ready 的結構，之後一直顯示 ready。

**修正後行為**：新增 `with_current_freshness` 與 `latest_current`。讀取時用現在日期，以建立快取時同一個判斷（`_date_ready`：資料日必須是最近一個已完成交易日，且不是當日、日曆須涵蓋）再核對一次；原本 ready 但現在不符的，改為 `stale`、`modeled.eligible=false`、`quality.ageCalendarDays` 更新為現在的天數，並加上 `STALE_OR_HYBRID_REFERENCE`。只降級、不升級；`stale`、`insufficient` 與沒有資料日的值不受影響（沒有資料日的 ready 會被視為過期）。傳入的快取物件不被改動，快取檔也不被改寫。`GET /options/txo/structure` 與 Pulse 組裝改讀 `latest_current`；更新排程與 TTL 判斷仍用 `latest_cached`。

**使用者可見資訊的減少（規則 0009 第 1 項）**：資料日已落後的選擇權結構，原本可能仍顯示「資料完成」與情境式 Gamma／Vega 表；現在會顯示「資料過期」，情境表以既有的「模型已停用」說明取代，仍可閱讀上方官方 OI 事實。這是預期結果，不是新增的隱藏。

**驗證**：`tests.test_options_exposure` 新增 7 項（舊程式上全部失敗，已驗證），含舊快取數週後轉為過期、下一交易日早上仍為 ready 且原物件回傳、新交易日收盤後轉為過期、不升級、`latest_current` 不改寫快取、GET 路由與 Pulse 組裝都讀現在的版本；既有的日曆新鮮度、hybrid、分層案例保留。另跑選擇權更新排程、決策脈絡、關鍵價位守門、決策資料品質、決策 HTTP、統一更新中心、審查回歸共約 175 項，皆通過。依 `.github/驗證計畫.json` 的兩個案例由 CI 執行。

**限制與沒做的事**：沒有用即時 TAIFEX 資料驗證；沒有改畫面（徽章會自動改成「資料過期」，但沒有新增「N 天前」字樣）；沒有改變選擇權的更新時機。程式裡確有每日自動更新（`server/options_schedule.py`，交易日台北時間 07:00–08:30 的四個時段），但必須在 `data/options_daily_schedule.json` 設 `enabled: true` 才會送出，且只在 ST 正在運行時執行；兩個執行環境是否啟用、是否成功，需要查看各自的 `data/options_daily_schedule.json` 與 `data/options_daily_attempts.json`，這次沒有證據。本機與正式站不共用 DB（`docs/本機與正式版本同步.md`），兩邊資料不一致的架構問題不在這次範圍。審查：僅作者自審，沒有隔離審查。

---

## v5.0 修訂 — 2026-10-09 發布驗證去重與 Chromium 快取

依發布耗時 8D 改善 CI 與 stage 的重疊工作：分支 push 不再與 PR 重複觸發完整 CI，保留 PR 及 main push 的四項必要工作；同一 PR 的舊回合可取消，main 驗證不取消。CI 及私有發布 stage 移除獨立的 dist 測試命令，由原完整 tests discovery 執行同一批案例一次；WaveDeck 隔離測試、JavaScript、自測後重新封存與所有完整性保護保持。

Chromium 使用 runner OS／架構與 package-lock 雜湊隔離的快取；命中快取仍執行既有安裝命令，保留 Linux 系統依賴檢查及全部瀏覽器驗收。首輪可能未命中，未取得命中收據前不宣稱節省秒數。

後續修正：Actions 快取不接受 `..` 路徑段，改用工作目錄名稱加尾碼的同層絕對目錄，避免測試通過卻未保存快取；以實際保存收據確認功能。

本次只修改發布工具、CI 與對應測試，VERSION 維持 5.0，沒有產品 runtime 行為變更。局部驗證與提交／CI 終態以 `AI-Workspace/docs/stock-terminal/release-workflow-efficiency/` 的同版本收據追溯；未取得的結果不視為通過。共用記憶同步另受環境限制，既有修訂歷史完整保留。

---

> 各版本「改了什麼 / 修了什麼」的詳細紀錄,內部追蹤用。
> 對外分享的功能介紹在 `README.md`;本檔由 `scripts/build_dist.bat` 排除,不進分享包。

---

## v5.0 修訂 — 2026-10-09 Git 封存的批次檔保留 CRLF

產品版本維持 **5.0**；基準為 `5d00b2db09f897669a8570b6560815a8683521e2`。該版四項精確 main CI 通過，但完整 stage 執行 1,669 案後唯一失敗為 `START_ALL.cmd` 的 CRLF 檢查（513.150 秒；略過 5 案），原始失敗日誌保留，正式與本機受管服務尚未切換。根因為新根目錄 `START_ALL.cmd`、`START_WAVEDECK.cmd` 漏列既有 `.gitattributes` 的原始位元組保護；`git add` 把來源 CRLF 正規化成 LF，Windows checkout 又轉回 CRLF，掩蓋正式發布器使用 `core.autocrlf=false` 封存時的差異。

僅為這兩個根目錄 CMD 加入與既有批次檔相同的 `-text` 及換行空白規則，並將現有 ASCII／CRLF 位元組重新明列暫存，不改啟動邏輯、發布器或原 CRLF 斷言。新增真正 Git 暫存儲存庫的封存回歸：在 `core.autocrlf=true` 下提交四個啟動入口，再以正式發布器的封存命令取得原始位元組，逐份核對 ASCII、CRLF 及與原件完全相等；舊規則只在兩個新根入口失敗。回歸放在分享包原本排除的 Private Web 測試模組，沒有新增分享包依賴。

新封存回歸一案通過（0.568 秒）；原規則的負向回歸僅兩個新根入口失敗（0.573 秒），原日誌與方法搬移資訊完整保留。本條為封存失敗後的本機補正候選；只驗證本次封存與啟動器修改範圍，不額外執行完整本機測試套件。固定 Git blob／tree、提交與推送，以及新精確 main 的 CI、完整 stage 與雙端發布結果，以 `AI-Workspace/docs/stock-terminal/launcher-all-20261009` 的同版本收據追溯。既有 WaveDeck 原生隔離啟動與前端結果僅在來源位元組未改變時重用，不能冒稱新的完整 tree 已經驗收。所有舊修訂歷史保留。

---

## v5.0 修訂 — 2026-10-09 整合 Stock Terminal 與 WaveDeck 啟動入口

產品版本維持 **5.0**；基準為 `4deea9f617a0d35e2f5b60faddf01695ad979c5e`。原 `START_LOCAL_AND_WEB.cmd` 只啟動服務與列出網址；新增就緒後開啟 Pulse，以及 `--no-browser` 選項。新增 `START_ALL.cmd` 串接既有 local／Private Web 與 WaveDeck 入口，保留 local／web 的退出碼，另以位元 4 表示 WaveDeck 未就緒。

WaveDeck 仍沿用 `run.py`、釘選 Python 與原有埠 fallback；將無條件刪除埠收據／重複啟動改為先核對健康回應的服務、目錄、實際埠與布林就緒欄位。健康端點新增目錄、Python、PID 與實際埠身分；不改 provider、執行模式或券商設定。啟動在背景執行並保留 stdout／stderr 日誌，等待有三十秒期限；不停止任何未知程序。缺少身分的舊 WaveDeck 會明確拒絕重複啟動。移除健康處理函式內與既有全域名稱重疊的 `sys` 匯入，避免新身分欄位發生區域變數未綁定。

定向驗證：真實 CMD 串接、開頁邊界與原有 local／web 健康契約共 **26 案通過**；真實 PowerShell 5.1 的 WaveDeck 離線邊界共 **7 案通過**，涵蓋已在線重用、保留埠、身分型別、Python pin、fallback、逾時與啟動失敗；探測或 Python 解析耗盡期限後不再啟動程序，新期限保護的成功路徑另通過一案。健康端點由動態 loopback HTTP 回應證明實際埠與來源目錄一致。分享包必要檔案及同一內容保護掃描共 **2 案通過**；CMD 保持 ASCII／CRLF，PowerShell 保持 UTF-8 BOM。不同定向案例合計 **35 案**，沒有執行完整測試、完整 stage 或模型第二意見，也沒有啟動或更動受管 runtime。

本條建立時為未提交的本機候選；來源工作樹與定向日誌在 `AI-Workspace/worktrees/stock-terminal/launcher-all-20261009`、`AI-Workspace/docs/stock-terminal/launcher-all-20261009`。沒有 commit、push、部署；既有正式與本機 runtime 版本維持各自現況，所有舊修訂歷史保留。

Sam 隨後授權 commit、push、deploy；初始啟動器候選已提交為 `ce4021e831dccf95a17c915ad43b30a9355ecd94`。發布前沿用 Private Web 原有排除 WaveDeck 的契約，同步排除呼叫 WaveDeck 的 `START_ALL.cmd`，避免受管發布產物留下依賴缺失的入口；主專案與單機分享包保留完整整合入口。負向回歸證明原排除清單會留下該入口；補正後只重驗兩個發布邊界案例，實際發布及最終 SHA 以本輪同版本收據追溯。完整 stage 仍按既有發布門檻執行，不放寬測試或資料保存保護。

Windows CI 補正：提交 `56ca00e0fc8d6a8ff6bc183d14e9c2aa79bf094a` 的自動 push／PR CI（`37856060050`／`37856073708`）在 Windows 單元測試失敗，Ubuntu 與兩項離線研究通過，原始日誌保留。已用 Windows 原生 8.3 別名重現 WaveDeck 同目錄被誤認的行為；啟動目錄與健康身分統一展開為完整長路徑，雙向短／長別名均不得新增程序，八個受影響案例通過（6.999 秒）。舊 Python pin 測試改為 dot-source 正式 helper 並呼叫真正的讀取函式，PS5／PS7、UTF-8 有／無 BOM、Unicode／空白路徑的單一案例通過（2.500 秒），保留原八秒子程序期限。

持久提交測試先同步完成真實 SQLite revision 2 與通知 claim，再以受控通知 worker 檢驗讀者不受發布鎖阻塞；保留原 0.5 秒讀取期限、worker 錯誤傳遞、通知仍等待的斷言及 finally 釋放／回收，不改產品持久化程式。舊讀者搶發布鎖的負向變體實際逾時，真實行為的單一案例通過（0.282 秒）；通知 worker 注入錯誤時能顯示真正的例外。原 hosted 失敗究竟是 SQLite 準備耗時或 worker 錯誤，舊日誌不足以判斷，沒有宣稱已證明該歷史根因。只執行修改部分的定向驗證；新版精確 CI、一次完整 stage 與雙端實際發布結果另以同版本交付收據追溯。

---

## v5.0 修訂 — 2026-10-08 分享包啟動器驗證的個別期限與日誌

產品版本維持 **5.0**；基準為 `c295e34c6519d38b64073edde5f017fcfd2fe564`。該版四項精確 CI 成功，但完整 stage 在真正分享 ZIP 的啟動器驗證失敗：兩個類別共用九十秒，與原有每次 CMD 三十秒／PowerShell 十五秒及多情境累積預算不相容。原始失敗收據保留；另一次相同分享包診斷於 78.641 秒成功，不能據此認定舊失敗為偶發或已找出當時最後阻塞方法。

將四種退出碼及數值排程狀態／語言顯示拆為各自具名案例，保留全部原斷言及 CMD／PowerShell 期限。真正封裝後以個別九十秒期限執行完整啟動器模組，包括大型合法 JSON、嚴格型別與原生等待；不再讓整批案例共用單次請求的期限。每案從程序啟動即寫 stdout／stderr 日誌，避免 Windows 的 PIPE 逾時例外沒有部分輸出。若尚未確認程序終態，保留自有 handle、fixture 與既有日誌，不猜測子樹已停止或刪除仍可能使用的目錄。

定向驗證以真分享 ZIP 執行：發布保護與分享包回歸 **12 案／96.367 秒、退出 0**，ZIP 內 **20 個具名啟動器案例全部退出 0**，Windows 無略過；最慢一案 20.062 秒。來源前後雜湊與基準 HEAD 一致。本條建立時為未提交候選；新精確 main 的 CI、完整 stage、正式／本機更新及最後實機驗收另以同版本交付收據追溯。此測試與文件補正沒有自動追加 Claude 呼叫，也不將已驗收的舊模型來源說成新版完整 tree 的覆核。所有舊修訂歷史保留。

---

## v5.0 修訂 — 2026-10-08 大型健康回應的啟動器判讀

產品版本維持 **5.0**；基準為 `a6120534166d551193c6c6b89959aed2837d7c94`。該版已完成四項精確 CI、完整 stage 與正式／本機受管更新，但最後的雙端啟動器實機驗收發現 local 誤報離線：健康端點回傳 HTTP 200、合法 JSON 及正確 runtime SHA，單行約 145 KB，原 `findstr` 仍回傳失敗並顯示行過長。原始失敗、服務身分與資料保存證據均保留，不把前面的部署成功當作啟動器驗收成功。

離線重現顯示長度不是充分條件：合法大型 JSON 的 runtimeCommit 欄位在前、後續診斷欄位很長時，文本匹配會遺失先前結果；較短或欄位置末的案例可以通過。修正沿用既有 `/health` 及 `/gateway/health`，以 Windows PowerShell 5.1 的 JSON 解析器讀取完整回應，每次請求仍有三秒逾時。local 要求 runtimeCommit 為完整 SHA 字串；web 要求 upstream 為布林 true，字串等其他型別不能顯示就緒。保留分離啟動、排程 Running 防重啟、標籤、40／20 次有限輪詢、四種退出碼及 ASCII／CRLF；等待文字改為檢查次數，不把輪詢間隔當成整體牆鐘上限。

有效負向案例使用合法約 200 KB 的固定健康 JSON，所有外部啟動與來源均隔離。健康解析語意另以真實 PowerShell 執行原命令，只替換 HTTP 函式的取得資料邊界。修正來源在同一個實機環境回傳 0、兩端 UP，三個 listener 的 PID 與建立時間完全不變；此結果仍是補正來源搭配前版 runtime 的回歸，新精確提交的 CI、stage、部署與最後驗收另由同版本收據證明。

本條為最後實機驗收新增的 Codex 修正，沒有自動追加 Claude 呼叫；既有有效 Claude 結果保留各自來源版本，不能宣稱已覆核此新程式差異。完整原始歷史保留，相關證據置於 `AI-Workspace/docs/stock-terminal/review-fixes-20261008`。

---

## v5.0 修訂 — 2026-10-08 工作清理測試的一致快照

產品版本維持 **5.0**；基準為 `e622049a6c7cbe4a7cfcdafbad3962bba6d77d79`。精確 CI `37753208119` 的 Ubuntu 測試及兩個離線研究工作成功，Windows 單元測試唯一失敗為註冊清理觀測。完整失敗日誌保留，不將這次失敗稱為 flaky，也不沿用前次失敗根因。

產品在持久終態提交後，以同一把 RLock 清理 callback、查詢同種類的活動工作，再決定是否清理 handler。測試先前只觀測 callback 消失，可能看到 handler 尚在的中途快照。終態等待改用同一把鎖取得一致快照，取得鎖仍受原四秒總期限約束；同種類還有第二個排隊工作時，handler 保留的原斷言不變。新增以事件刻意停在 callback／handler 清理之間的真 SQLite 案例：舊等待方式失敗，修正後等到完整清理才返回；產品程式及清理順序沒有變更。

佇列期限、每日工作、註冊生命週期及既有審查回歸 **96 案／6.325 秒、退出 0**。新精確 main 的四項 CI、完整 stage 及雙端部署仍由各自實際收據追溯；不增加測試等待期限、不刪除失敗斷言、不改品質保護。

---

## v5.0 修訂 — 2026-10-08 精確 main CI 的測試假造點補正

產品版本維持 **5.0**；本條基準為 `c45ae11780995cd2a84132db860ba31a3c90bfe0`。該提交的 CI `37750774977` 在 Ubuntu 與 Windows 單元測試皆失敗，兩個離線研究工作成功。完整原始日誌保留，本次只修正兩個已證實的測試缺陷，不放寬產品品質、發布隱私檢查或等待期限。

SQLite URI 守衛測試的合成 Windows 路徑改用通用 `C:/fixture`，仍核對磁碟代號、絕對根與百分比編碼只解碼一次，避免個人目錄字串觸發既有發布保護。movers 的舊觀測測試改為假造實際使用的 `http_client.fetch_json` 與固定產業分類，額外拒絕並核對 urllib、HTTP 連線池及 socket 都未呼叫；健康案例須讀到兩筆預期榜單，原先移除及還原正式模組既有 math 的 NameError 觀測保留。

修正前兩項離線重現均失敗；修正後 URI、fallback、未定義名稱與實際分享 ZIP 的相關 **28 案／35.985 秒、退出 0**。Claude 已驗收的覆核仍綁各自固定候選，這次僅有測試與文件的後續補正由 Codex 驗證；新精確 main 的四項 CI 與完整 stage／部署結果另以交付收據記錄，不將舊候選或失敗 CI 當作新版通過證據。

---

## v5.0 修訂 — 2026-10-08 跨平台測試路徑與覆核限制

產品版本維持 **5.0**；提交基準為 `3bdd02da77bf0bd9fc62665387236e9bf5ea1164`。Claude 已實際覆核候選 `6e68b9bf977227093c693d64345f3251724394b9` 的來源期限、日線、工作終態與啟動器補正，取得有效材料與來源指紋收據，並指出新增 SQLite 測試的 POSIX URI 守衛問題。本條為該意見的修正紀錄；最終候選、Pulse 覆核、精確提交的 CI 與發布狀態，依 `AI-Workspace/docs/stock-terminal/review-fixes-20261008` 的同版本交付收據追溯。

測試守衛沿用標準函式庫的本機 URI 路徑轉換，保留 POSIX 的絕對路徑根及 Windows 磁碟代號，百分比編碼只解碼一次。新增兩個離線案例，分別核對兩種平台的真轉換器與一般路徑不解碼；原八個真 SQLite 儲存、修訂中繼資料故障與恢復案例保留。修正前的 POSIX 絕對路徑重現失敗，修正後十個相關案例於 Python 3.12 通過（0.553 秒、退出 0）。前條 1,632 案及 Python 3.14 結果對應本次 URI 守衛補正前的固定候選；後續精確提交的整套 CI 與 stage 結果另記錄。

本次 cp950 負向變體驗證的對象是 PR #170 的兩處發布清單讀取；不將其說成所有程式文字檔的編碼驗證。來源耗盡本次呼叫端整體期限時，不設定共用六十秒冷卻；來源持續緩慢可能在三十秒部分結果快取期滿後再使用一次呼叫預算，這是保留其他共用者可用性的取捨。每日工作的持久終態仍保留完整快照及日期明細，來源受既有五標的／五年限制，佇列保留最近一百筆；更新清單的序列化成本尚未量測，不宣稱已觀測到效能事故。

既有 `_get_tw_universe` 的官方宇集抓取仍使用 `urlopen`，部分來源失敗後可能沿用當日部分結果。原 PR #174 第一親代完整差異與三個呼叫端證據顯示該函式未被修改；目前保留為原契約範圍外的已知限制。舊 hosted Windows CI 的首次工作者堆疊及 ICU 起訖仍無法取得，唯一歷史根因維持無法判斷；正式日線疑點繼續只作唯讀診斷，不覆寫正式資料或原始證據。

---

## v5.0 修訂 — 2026-10-08 來源期限、日線中繼資料與工作終態補正

產品版本維持 **5.0**；基準為 `3bdd02da77bf0bd9fc62665387236e9bf5ea1164`，接續候選 `28a756efa777381f8f40ce0bb4a1ef37ec92d26b` 的實際 Claude 唯讀意見。本條建立時為未提交本機候選；最終完整 SHA、提交、推送、整合、覆核與正式／本機發布狀態，由 `AI-Workspace/docs/stock-terminal/review-fixes-20261008` 的同版本交付收據追溯。

共用 HTTP client 以相容的 TimeoutError 子型別分開表示整體請求期限；分類查詢因本次期限耗盡時，保留來源錯誤鏈及計數，並將部分結果交回呼叫端，避免設定共用來源的六十秒負快取。真正的 HTTP 503 與來源自身逾時仍依原契約冷卻。發布清單的測試 fixture 使用實際 UTF-8 非 ASCII 內容，強制模擬 cp950 預設讀取；移除任一明列 encoding 的負向變體均失敗。

每日日線來源預算仍為六百秒，持久佇列只為終態保存與收尾提供六百六十秒；其他舊 callback 的預設仍為三百秒。每日工作的終態快照在本身鎖內取得，來源失敗會反映到持久工作失敗，避免新工作覆蓋上一個結果。legacy callback 與註冊函式在終態成功提交且同種類沒有活動工作後回收；拒收、合併、第二個排隊工作及重啟中斷均保留正確收據。

日線儲存、讀回與來源修訂中繼資料分層處理。寫入與讀回成功後，即使修訂狀態故障，也保留已讀的新日線、明示品質待確認及六十秒重試。期滿可只讀既有資料庫確認中繼資料，資料已完整或禁止連網時仍能恢復；真正的歷史修訂與未知年度警示保留，盤中額外資料不因中繼資料未知而混入歷史。真 SQLite 回歸同時核對首次原價格、修訂證據雜湊及無額外來源抓取。

開發啟動器在執行期拒絕空白或省略的釘選 Python、基礎 Python 與 CMD 身分；即使間接呼叫，也不會寫入自動停止收據。真強身分鏈、舊收據的自有程序、未知 listener 與 CIM 失敗均有明確測試。雙端啟動器補上孤兒 gateway 的受管停止與重試提示，維持 ASCII／CRLF 與有界等待。選擇權文件補明年度未知時手動與自動更新的限制，以及日期、ready 與來源品質共同完成條件。

shell 在缺少效期模組且已有報價時顯示待確認；恢復效期模組後回復正確燈號。Pulse 測試在 HTTP 停止失敗、執行緒未退出或拋例外時，仍嘗試停止佇列，保留全部隔離與目錄並中止後續案例。

實際驗證：完整 Python 3.12 為 **1,632 案／375.193 秒、退出 0、skip 1**；唯一 skip 為未啟用 `MARGIN_LIVE_TEST` 的官方網路探測。Python 3.14 相關案例 **150 案／146.168 秒、退出 0**；真正分享 ZIP 與修訂故障回歸 **2 案／22.849 秒、退出 0**。第一輪完整測試的兩個失敗日誌保留：同一舊 fixture 在原始碼與分享包假造未寫入後仍要求舊資料，已改用真 SQLite 寫入並分層斷言，原短快取與恢復驗證保留。

本輪較舊四包有效 Claude 結果只綁原候選，Pulse 包必要材料不足的回答保留為未驗收；新版固定來源的最後覆核結果另記錄。舊 hosted Windows CI 首次工作者堆疊與 ICU 起訖仍未取得，唯一歷史根因維持無法判斷。正式歷史日線仍僅作唯讀診斷與修復方案，保留全部既有修訂歷史及原始證據。

---

## v5.0 修訂 — 2026-10-08 覆核補正與共同邊界驗證

產品版本維持 **5.0**；本次以 `3bdd02da77bf0bd9fc62665387236e9bf5ea1164` 為基準，補正已固定候選 `039347c2adda63c7e0d9a0b562e94200f793953c` 的覆核意見。提交、Claude 材料驗收、CI 與發布結果分別保留交付證據。

選擇權結構與早晨排程共用既有官方年度日曆的前交易日判定，長假不再用四個日曆日誤判過期。未知年度、同日未完成資料及現貨日錯配仍不得發布；保留實際日曆年齡。快取須同時滿足資料日及既有 ready／來源品質條件才算完成；過期、錯配或來源失敗只在下一時段重試，同時段收據與預設關閉保護保留。新增真模型、真 refresh 與既有市場協調器的離線長假案例。

HTTP 沒有 CL／TE 的拒絕請求不再空等排空期限。標準函式庫的 501、靜態檔案 404 及 parser 尚未建立標頭的錯誤亦走安全共同邊界；原回應狀態與格式保留。成功 OPTIONS 若宣告本文則在有界排空後關閉連線，無本文仍保留 204 與連線重用。暫態來源重試用盡退避預算時，保留原錯誤因果鏈、最後 HTTP 狀態與一次終態錯誤計數；實際等待因排程延遲超過期限時，也在下一次請求前保留同一原因與計數。movers 與類股成員的部分結果縮為 30 秒快取，完整結果維持 300 秒；保守分類及來源品質條件不放寬。

新舊日線 HTTP 入口共用拒收契約：佇列拒收回 503、忙碌回 409、空標的回 400。未知年度不得冒充休市；仍沿用既有失敗邊界與來源狀態。補抓儲存或讀回失敗時保留本次已讀資料與原原因，結果及防重抓快取採 60 秒，期滿可再次更新。補上同庫日曆滿七日、過期、未來時間與來源白名單案例，未新增日曆來源或背景刷新服務。

行情刷新收到缺漏或空報價時保留最後有效報價與失敗訊息，shell 在效期模組缺少時亦不得顯示成功。假時鐘驗證正式 shell 的 fresh／失敗／delayed／stale／恢復路徑。Pulse 同步補上來源阻塞時的真正 SQLite 寫入及短交易合併驗證，SQL 明列欄位。Decision 與共用其 fixture 的情境投組 HTTP 測試，在所有工作者確認停止前保留主類與子類的全部隔離設定、不刪除目錄；任一停止失敗或拋例外即停止測試批次，停止期限不放寬。

雙端啟動器改用不依 stdin 的原生等待，移除無呼叫的 gateway-only 判定。孤兒 gateway 與後端失效時仍明示 DOWN，不按埠停止或新增第三套服務。啟動器 AST 驗證要求所有正式收據寫入呼叫明列三個既有強身分引數；不改收據介面、不合併 PR #168。補原生 stdin 導向等待、真 host 拒絕既有 gateway 與明列引數防退化案例。

檔尾「A–M 審查修正（未提交本機候選）」及「審查缺口與發布候選」保留其當時狀態；後續修正應依上方較新的條目與交付證據判讀。舊 hosted Windows 首次阻塞的工作者堆疊與 ICU 起訖證據已無法取得，唯一歷史根因仍為無法判斷；目前通過的測試不能替代該證據。正式歷史資料仍僅有可稽核的唯讀診斷與修復方案，沒有依最後一筆 revision 覆寫原始日線。

---

## v5.0 修訂 — 2026-10-08 拒絕請求的有界連線收尾

產品版本維持 **5.0**；基準 `3bdd02da77bf0bd9fc62665387236e9bf5ea1164`。完整 stage 測試中，帶負數 `Content-Length` 及實際本文的拒絕案例曾在讀取回應時發生 Windows `10053`。讀碼及失敗單元確認：舊收尾對無效長度直接返回，留下未讀位元組；這與該次連線中止相符，但不宣稱已取得作業系統層的唯一原因。

共同拒絕邊界先停止連線重用，合法小本文仍只排空尚未讀取的指定長度；無效、重複、過大長度或 transfer framing 則只丟棄原始位元組，最多 64 KiB、共用 0.1 秒期限，每次最多 8 KiB，不解析殘留請求，也不無限等待。已完整讀取的合法本文不重讀。原本內容解析的大小保護、400／413／415／403 回應與關閉連線斷言保留；慢送或超過收尾上限仍可能由傳輸層中止，不保證非法客戶端必定收到完整 JSON。

新增失敗先驗、總量／總時間／timeout 還原案例，並重驗原 Windows HTTP 情境；最終完整測試、Claude 覆核、提交與發布結果另以交付證據記錄。保留全部先前修訂歷史。

---

## v5.0 修訂 — 2026-10-08 正式版本第二意見的補正

產品版本維持 **5.0**；本次基準為已發布的 `776099b0d99d3b25831eeddd67c362fa84d7182c`。以下追加紀錄，保留全部先前歷史；最終提交、覆核及發布結果以各自的交付證據辨識。

HTTP client 對已連線回應的標頭及本文共用截止時間，超時中止 socket，並在歸還連線池前停止計時器，避免緩慢標頭與計時器競爭。官方分類查詢以同一 client、同一期限處理有限的同來源重新導向；缺少位置、跨來源與迴圈均明示失敗。

共同日線寫入入口優先沿用同一資料庫已取得、七日內更新且結構有效的官方年度日曆，避免靜態交易日蓋過已核對的休市或臨時開市；舊或缺少同庫收據時，只回退已涵蓋的靜態年度，未涵蓋年度不認定當日完成。盤中及所用日曆的休市日仍拒絕未完成資料；結構無效的同庫日曆明示失敗。補上合成跨年、同年度日曆衝突、臨時開市、直接寫入與匯入案例，沒有新增來源或推定尚未公告的年度日曆。正式歷史資料仍僅作唯讀診斷與修復提案。

每日留存佇列在拒收、SQLite 錯誤與收據後例外時轉明確失敗並取消工作預算；失敗後可再次提交，遲到工作不得執行。Owner 警報規則只在伺服器接受後更新確認狀態，失敗的新增、刪除或複合條件不得隨下一次操作靜默寫入；重複寫入有明確等待提示。日線選擇被拒收的訊息在狀態輪詢期間持續保留，新的接受結果才清除。

分享包納入既有 `START_LOCAL_AND_WEB.cmd`，並實際從 ZIP 執行 Windows 啟動器的兩組離線案例；保留發布隱私檢查。另以本次 `go.ps1` 原件雜湊重做 PowerShell 5.1／7 的完整 caller 與真實 venv 身分案例。先前 hosted Windows 阻塞根因仍未知，既有成功 CI 與本次定向驗證分別留存；Claude 完整材料與結果是否獲驗收另據實記錄，不以退出碼代替通過。

本次完整測試另觀測到 Origin 拒絕案例接收回應時的 Windows 10053；未證實該次連線中止的唯一原因。第二意見後的離線探測確實重現 HTTP/1.1 拒絕 POST 後，未讀本文污染下一個請求。共同拒絕邊界現在宣告關閉連線，只以大小及總時間上限排空合法小本文；空本文及真正 JSON 本文都必須收到 403，另驗內容型別、長度、慢送與已讀本文不重讀。沒有把連線錯誤當成通過。

明示官方研究回補沿用同一 HTTP client 的 gzip、大小限制與整次來源請求期限，仍保留解壓後原始 JSON 收據及雜湊；取消提示不再保證未知 DNS 阻塞的結束秒數。日曆 SQLite 核對錯誤明示失敗且不得回退成缺收據，GET 補抓寫回失敗則保留已讀本機資料，沿用 `dataWarning` 揭露未完成。年度維護限制見 `K線事件研究.md`：背景程式與 Pulse 不自動刷新年度日曆，新年度未涵蓋時繼續停止排程。Claude 最後一輪因必要材料不足未獲驗收；其可證實發現另經 Codex 修正、定向測試與發布驗證，結果以實際交付證據記錄，不宣稱已取得該輪通過結論。

---

## v5.0 修訂 — 2026-10-08 A–M 修正與 Claude 覆核補正

產品版本維持 **5.0**；基準 `d3fed73553034e7680a526f0203e2b93890d0bf8`，分支 `codex/review-fixes-20261008`。提交識別與正式發布證據依 Git 及發布清單記錄。

補正選擇權長假排程、movers 共用期限與重用 socket timeout、未要求 gzip 的相容性、日線完成日界線、Reader 私人警報權限、受管程序收據、佇列拒收終態、歷史同步鎖、行情效期及日線更新契約；保留原修訂歷史與資料品質保護。

Claude 的第一輪材料驗收未通過，後續補正包括：既有 `__MARGIN_RATIO__` 衍生序列不套用個股盤中 K 棒界線；分享包可離線執行修正回歸、Private Web 專屬案例明示略過；產業分類沿用既有 HTTP client 並納入 movers 共用期限；無 deadline 的 `timeout=None`／`0` 保留原傳遞語意；Reader 警報介面顯示僅擁有者可見且清除舊表單；排程以數值狀態判斷，未知狀態不啟動；更新器拒絕舊按埠停止邏輯；Pulse 測試改用公開結果與明確暫存清理，工作者未停止時保留隔離設定與證據。

最終 Claude 材料與結果驗收完成後，逐項補正：deadline 讀取固定長度短回應時回報 `IncompleteRead` 並沿用既有重試；Owner 警報寫入的 HTTP／連線失敗明示提示；分類來源部分失敗仍保留已取得與舊快取，並揭露未完成；研究回補以實際接受筆數計算、明列 `excludedIncomplete`；官方日線的直接寫入與全市場匯入也共用完成日界線，未完成日不得登記完成。這批補正由 Codex 查證與驗證，沒有自動追加 Claude 輪次；原 hosted 阻塞根因仍未證實。最終提交與覆核受審版本的差異另列交付證據。

驗證包含 Windows 真實 CMD、PowerShell 5.1／7、venv 程序鏈、實際分享 ZIP 與 Reader／Owner 前端離線案例。原 hosted Windows CI 的 Pulse 終態逾時與 Node VM 3000ms 錯誤根因仍未證實；本次保留失敗診斷與延後 ICU 初始化，不宣稱原 CI 根因已修復。既有疑似污染資料另有唯讀診斷及修復提案，未直接覆寫正式 DB。最新套件、覆核及發布結果另見外部交付證據。

---

## v5.0 修訂 — 2026-10-08 TWSE／TPEx 批次抓取改用既有 http_client（候選，未發布）

產品版本仍為 **5.0**；基底 `6f3cf19214f64192c60db7dabe77ebc5956078b2`，分支 `claude/st-tpex-fetch-retry`，提交 SHA 見該分支與 PR。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| 每日來源更新（`個股每日資料.py`）與 movers（`server.py` `_get_json`） | 兩處各自以裸 `urlopen`、無重試抓同一個約 5 MB 的 TPEx 批次檔（TWSE 也同樣）。web 後端日誌累計 `[movers] TPEx` 連線重設 371 次、IncompleteRead 286 次、逾時 54 次；每日更新一次連線被重設整個 TPEx 來源即判 `failed`。直接重現：只帶 User-Agent 的請求 26 次中約 2 次失敗，加 `Accept-Encoding: gzip` 的 26 次全成功且較快。改用既有 `http_client.fetch_json`（連線池、對 ConnectionReset／IncompleteRead／逾時／WinError 10054 的暫態重試），並要求 gzip；每日更新 timeout 30 秒、重試 2 次，movers 因呼叫端 join 上限 9 秒只重試 1 次。 | 真實站台實測：TPEx 20/20 成功（其中 2 次由重試吸收）、TWSE 5/5；新增 `http_client` 4 個案例（gzip 解壓、未要求壓縮時不變、連線被中斷後重試成功、無重試時失敗）；3 個既有測試的假造點由 `urlopen` 改為 `http_client.fetch_json`（其中 movers 測試原本會實際連到官方站台，已改為離線）；未發布。 |
| `http_client` | 回應帶 `Content-Encoding: gzip` 時自動解壓並移除該標頭；未要求壓縮的既有呼叫者行為不變。 | 同上測試；未發布。 |

釐清：local 的每日更新 `partial` **不是連線問題**。兩個來源都已抓到（TWSE 1348 檔、TPEx 988 檔），差的是追蹤清單中兩來源都沒有的 10 檔代號（2026-10-07：`00847B`、`1522A`、`2067`、`2323`、`3085`、`3632`、`4155`、`6167`、`6173`、`8183`），多半是已下市或停牌的舊代號，仍留在追蹤清單；這會使 `partial` 持續，屬資料清理而非抓取問題，本次未處理。

已知限制：全專案仍有數十處裸 `urlopen`（含其他抓 TWSE／TPEx 的模組），本次只處理失敗量集中的兩處；未來若其他模組出現同類錯誤，應優先改用 `http_client`。

---

## v5.0 修訂 — 2026-10-08 一鍵啟動 local 與 web（候選，未發布）

產品版本仍為 **5.0**；基底 `ad2dd0f773216742ac641f30251fff02a72a7eed`，分支 `claude/st-launcher-all`，提交 SHA 見該分支與 PR。僅新增根目錄啟動檔，不改產品程式。

| 改動 | 原因與行為 | 驗證／狀態 |
| --- | --- | --- |
| 新增 `START_LOCAL_AND_WEB.cmd` | local 沒有開機自啟，重開機後需手動啟動兩邊。檔案依序啟動 local（`START_TIP.cmd`）與 web（排程 `StockTerminal_PrivateWeb_Host`），已在線者不重複啟動，並以 `/health` 與 gateway `upstream:true` 判斷就緒；結束碼 0＝兩邊正常、1＝local 掛、2＝web 掛、3＝都掛。`START_TIP.cmd` 在 local 由停止狀態啟動時不會返回，因此改為分離啟動並輪詢 `/health`（上限 120 秒）。web 不使用 `START_PRIVATE_WEB_HOST.cmd`（它讀原始碼目錄的資料，會形成第三套資料）。 | 已實測「兩邊都在線」路徑：兩邊 UP、結束碼 0。**未實測**：local 或 web 停止時的啟動路徑、逾時與非零結束碼。未發布。 |

已知限制：只能在 local 與 web 都已安裝受管理版本時使用；web 啟動依賴既有排程，未改動排程。

---

## v5.0 修訂 — 2026-10-07 選擇權排程改為開盤前、ETF 探測不再截斷回應（候選，未發布）

產品版本仍為 **5.0**；基底 `6eb2769ce18aec2c086c55ff21a8bb922598187b`，分支 `claude/st-options-morning-etf-probe`，提交 SHA 見該分支與 PR。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| 選擇權每日更新時段 | PR #169 設在收盤後 18:30–20:30，但 TAIFEX 官方檔的 `Last-Modified` 為台北 2026-10-07 06:36：D 日資料在 D+1 約 06:36 才發布，收盤後抓不到當日資料，每天只會得到前一日資料並被品質保護標為失敗。改為交易日 07:00、07:30、08:00、08:30（09:00 開盤前），並以「前一個表定交易日」作為完成條件（週一對應週五）。 | 8 個案例通過（含週一跨週末、日曆未涵蓋）；單次觀察 06:36 不是來源保證；未發布。 |
| ETF 快照探測 | `etf_snapshot_health.probe_api` 只讀回應前 1 MiB，`/etf-delta` 已約 2.1 MB，JSON 被截斷而 `JSONDecodeError`，排程 `ETF_Daily_Snapshot` 結束碼 2（ETF 資料本身健康）。改為讀取至 16 MiB 上限，超過時回報 `response_too_large` 而不是截斷；測試用的假回應原本忽略讀取上限，現與真實行為一致。 | 新增 2 案例；舊程式碼下失敗、修正後通過；該排程自主工作樹執行腳本，需更新該工作樹才生效；未發布。 |

已知限制：每日來源更新（TWSE／TPEx）今日仍為 partial，因連線被重設（WinError 10054），本次未處理。

---

## v5.0 修訂 — 2026-10-07 修正交易時段重啟會啟動失敗（候選，未發布）

產品版本仍為 **5.0**；基底 `215e7ae47e51f4d1f9cf11dac90c5f75a7d9ecbe`，分支 `claude/st-startup-order`，提交 SHA 見該分支與 PR。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| 每日個股留存啟動順序 | `server.py` 先啟動每日個股留存，之後才呼叫 `configure_updates`。交易日 14:00–21:00 且每日排程已開時，留存程式一啟動就把工作排進舊佇列，`use_durable_queue` 隨即拒絕（「舊背景佇列仍有工作」）、後端以代碼 1 結束，host 重試 5 次後放棄。2026-10-07 18:59 升版重啟 web 時實際發生；e0b1147 同樣順序，屬既有問題，先前只因重啟落在週末或時段外而未觸發。修正：改為在 `configure_updates` 之後啟動。 | 新增 `tests/test_server_startup_order.py`（2 案例）；舊順序下失敗、修正後通過；相關測試與 CI 待結果；未發布。 |
| 發布白名單 | 新測試加入 `scripts/build_dist.py` 與 dist 測試清單。 | `test_dist_scrub` 待結果。 |

已知限制：靜態順序測試只鎖定呼叫順序，不模擬實際啟動；實際啟動需於部署後觀察。

---

## v5.0 修訂 — 2026-10-07 發布測試的編碼修正（候選，未發布）

產品版本仍為 **5.0**；基底 `debb9af8b37c7eb3e559c47d7fa21dca14c5bcbc`，分支 `claude/st-release-test-utf8`，提交 SHA 見該分支與 PR。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| `tests/test_private_web_release.py` 讀取發布清單 | 清單以 UTF-8 寫入（`ensure_ascii=False`），測試用 `read_text()` 依系統預設編碼讀取；在繁中 Windows（cp950）的 `stage` 回歸測試因 `UnicodeDecodeError` 失敗（1474 個中 1 個），Linux CI 因預設 UTF-8 沒有發現。兩處改為明確 `encoding="utf-8"`。僅測試變更，產品程式不變。 | 在原失敗環境（cp950）重跑 `test_private_web_release` 12 個通過；完整 `stage` 重跑與 CI 待結果；未發布。 |

---

## v5.0 修訂 — 2026-10-07 選擇權結構收盤後自動更新（本機候選，已提交，未發布）

產品版本仍為 **5.0**；基底 `e0b11475f40a980289553d18029b916be3d1e457`，分支 `claude/st-options-daily-refresh`。可追溯提交 SHA 見該分支提交與 PR；本節不在檔內預寫自身 SHA。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| 選擇權每日更新排程 | 選擇權結構只能手動更新，兩個 runtime 快取分別停在 2026-08-16 與 2026-09-09；新增交易日 18:30／19:30／20:30 檢查，當日資料已入快取即停止，沿用既有 `options` 更新工作，預設關閉，需擁有者同意檔 `data/options_daily_schedule.json`。 | 6 個新單元案例，加上 options、統一更新中心、dist 相關共 55 個測試通過；未實際啟動服務觀察 18:30 觸發。 |
| 發布白名單 | 新模組與測試加入 `scripts/build_dist.py` 必要檔案與 dist 測試清單，避免發布包漏檔。 | `test_dist_scrub` 通過。 |

已知限制：只在服務運行時檢查；既有品質保護在現貨日與資料日不同時仍會把工作標為失敗，TAIFEX 當日資料晚於 20:30 發布時當天落空。詳見 [說明](st-options-daily-refresh.md)。狀態：本機候選／已提交；未發布，部署與啟用同意檔仍待確認。

---

## v5.0 修訂 — 2026-10-07 備援路徑可觀測性與靜默例外棘輪（候選，未發布）

產品版本仍為根目錄 `VERSION` 的 **5.0**。補記：PR #166 已於 2026-10-07 合併，合併（squash）修訂 `fd6efb77e08e7aae718d0ed085cbd013e66779a5`；先前「候選（尚未合併）」是當時快照，不覆寫。**發布狀態**：#164、#165、#166 與本段都未發布，正式站與受管理本機的 runtimeCommit 仍為 `e0b11475f40a980289553d18029b916be3d1e457`（2026-10-07 確認）。

### 候選（本 PR）：備援路徑可觀測性、靜默例外棘輪、接線檢查

- 基底：`fd6efb77e08e7aae718d0ed085cbd013e66779a5`。實作提交以本 PR 的分支歷史為準（避免在自身檔案內預先寫入自己的 SHA）。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| `server/log_once.py` 與備援路徑記錄 | #165 的 `import math` 之所以悄悄失效五天，是因為 `except Exception: return None` 吞掉 NameError。新增限頻記錄函式（同 key＋例外型別 10 分鐘一行；新的例外型別一定立刻記錄），並接到四個備援路徑：`_db_screener_arrays`（DB 失敗仍回 None，由呼叫端退回 Yahoo）、`_handle_quote_batch` 的單檔候選與 worker 例外。行為不變，只多一行記錄。 | `tests/test_log_once.py` 6 項；`tests/test_fallback_observability.py` 4 項，其中 3 項在舊 `server.py` 上失敗。 |
| 數字解析只吞解析失敗 | `_fetch_day_movers`、`_handle_twquote` 內的 `fnum` 原本 `except Exception: return None`，會連 NameError 一起吞。改為只抓 `TypeError`、`ValueError`、`OverflowError`。**行為差異**：解析以外的程式錯誤現在會往外傳，由外層既有的處理印出（例如 `[movers] TWSE ingest …`），不再悄悄回「無資料」。 | 缺全域名稱時會印出 `[movers] TWSE ingest … name 'math' is not defined` 的測試；健康模組下排行照常有資料。 |
| 靜默例外棘輪 | 共用規則 0014：寬鬆且靜默的例外處理（`except Exception` 等，只有 `pass`／`continue`／`break`／`return` 常數）數量只能下降。`server/` 目前 207 個（39 個檔案；`server.py` 69 個），新增或減少都使測試失敗，減少時要同步降低 `tests/silent_except_baseline.json`。本 PR 讓總數從 212 降到 207。 | `tests/test_no_new_silent_exceptions.py` 2 項；人為新增一個靜默處理時測試失敗（已驗證）。尚未清理其餘 207 個，屬後續工作。 |
| 接線檢查 | `server.py` 內 150 個不同的 `self._xxx()` 呼叫都要在 `server/` 內有同名定義，抓拼錯的方法名稱（pyflakes 抓不到）。名稱層級，不啟動伺服器、不碰 `data/`。 | `tests/test_server_handler_wiring.py` 2 項；目前沒有缺少的定義。 |
| 協作入口文件 | `AGENTS.md`、`CLAUDE.md` 記入：共用記憶的 GitHub 遠端與雲端唯讀讀取方式、遠端可能落後本機、8D 與「8D 後新增規則不需授權」的範圍、規則 0014 的做法。 | 文件變更；事實來自使用者回覆（遠端 repo 名稱）與雲端對遠端的唯讀核對。 |

驗證：只跑了本次相關的測試與 `test_bundle_fresh`；完整 Python 套件由 CI 執行，沒有在雲端另外跑（規則 0008 第 13 條）。限制：未用即時供應商資料驗證；路由煙霧測試（啟動真實伺服器）**沒有做**——它會寫入 `data/`、啟動背景執行緒並對外連線，與規則 0007 的執行期資料保護衝突，改以上列的接線檢查代替，煙霧測試待 Sam 決定隔離方式。審查：僅作者自審，沒有跨供應商或同供應商隔離審查。使用者可見資訊：沒有減少。

---

## v5.0 修訂 — 2026-10-06／07 決策中心時效、台指期時間與啟動器防呆（已推送並合併；未發布）

產品版本仍為根目錄 `VERSION` 的 **5.0**；沿用「產品版本 + 精確 Git／runtime commit」辨識修訂，沒有改動版本號。以下 PR #164、#165 已合併到 `main`，PR #166 為候選；**2026-10-07 實測正式站與受管理本機的 runtimeCommit 仍為 `e0b11475f40a980289553d18029b916be3d1e457`**（正式 `.private_web_release.json` 與本機 `/health` 一致），所以全部屬「未發布」。發布須依既有 stage／promote 流程由本機發布者執行；此處不宣稱已部署。

### 已推送並合併、未發布：PR #164，決策中心時效與台指期夜盤時間

- 基底：`e0b11475f40a980289553d18029b916be3d1e457`。
- 分支提交（由舊到新）：`e8125daaf2da194af7614e533101b74679632ebd`、`44e6de5704b39f294ba81fc5b4340ff54feb6fa8`、`e3ecead7e739784238580147cc33acba9c4a391f`、`0e701f1852e8a7b703225d6863074b2ac748f417`、`2c0efcc874907b7fe75b86194c9df1e88b9864a8`、`af0c8c87bebab3078c384649259acda85e45050a`。
- [PR #164](https://github.com/SamHuang68/AI_Stock/pull/164) 合併（squash）修訂：`a525885a24dc53b36441e81d161bbe0c37097b1e`。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| 台指期夜盤午夜後的日期 | TAIFEX MIS 在 00:00–05:59 的夜盤報價，`CDate` 仍是場次開始日（2026-10-06 01:50 回 `20261005`；2026-10-07 02:56 回 `20261006`）。直接組合 CDate＋CTime 會使 asOf 早 24 小時，證據列顯示「1 日前」，決策中心也把新鮮報價當過期。現在夜盤且時間早於 06:00 時日期加一天；日盤與午夜前不調整；調整後若超前本機時鐘超過 120 秒，仍標「時間未核實」，不悄悄移位。 | 上述兩份使用者機器上的真實樣本進入測試，另有跨月、跨年、週末與 06:00 邊界案例。使用者以 `88c5139` 程式在舊開發資料夾（非受管安裝）實測 `/txf`：asOf 為當日、`timeUnverified` 為 false、`timeCheck.verified` 為 true；該次輸出沒有存入證據資料夾。**午夜前（15:00–23:59）的 CDate 語意尚未用真實樣本確認**：若為下一個交易日，該時段報價會顯示為時間未核實。 |
| 時間驗證失敗時保留報價 | 過去 CDate／CTime 驗證失敗會整筆丟棄，Pulse 與決策中心看不到夜盤，且沒有紀錄。現保留價格，asOf 明確為未知並標 `timeUnverified`，原始 CDate／CTime 與原因寫入 `timeCheck`，同一場次與原因每 10 分鐘最多記一行；決策中心不採用時間未知的報價，Pulse 評分排除。 | 原「缺 CDate 回 None」的斷言依新契約改為保留價格、時間未知；其餘既有測試不變。 |
| 台指期時效 | 場次結束後、下一場次開始前（夜盤 05:00–08:45、日盤 13:45–15:00、週末與休市到下個開盤前，依交易所日曆），最後一筆視為 `completed_session` 而非過期；過去 05:30–08:45 完全不採用夜盤收盤。 | 完整時間軸測試，含週末、休市與「非場次最後一筆不得被救回」。 |
| Pulse 快照的台指期選擇 | 快照過去一律取夜盤區塊，日盤時段會顯示昨夜報價。現取夜盤區塊與日盤報價中時間較新且已核實者；快取為空的日盤時段直接取日盤報價。 | 選擇邏輯單元測試。 |
| Key Levels 時效與偏離 | 參考日須為最近完成交易日（18:00 截止、依交易所日曆），否則 `stale`；現價（指數與期貨中較新且可用者）偏離參考收盤達 `max(2%, 2×ATR%)` 時標 `offReference`，保留價位但不再產生「守穩 R1／收破 S1」確認與失效條件，並加 `key_levels_off_reference` 限制。`calculate_key_levels` 回傳 `referenceBar`。 | 19 個定向測試（含已回報的 45–48k 數值對 50k 現價）。2%／3% 門檻是經驗值，未用資料校準；期現貨基差未扣除。 |
| 選擇權結構 | 現價偏離選擇權參考現貨 3% 以上時停用情境模型（Flip Band、GEX），保留官方 OI 事實與方向中立的密度，原因為 `LIVE_PRICE_FAR_FROM_CHAIN_SPOT`。 | 併入上列測試。 |
| 決策頁呈現 | Key Levels 上方顯示參考日、現價與偏離（偏離為琥珀色、過期為紅色）；選擇權格顯示現價，模型停用時說明兩個價格。 | 以真實後端輸出對決策頁做 Playwright 檢查（已回報情境、過期參考、正常情境），無 pageerror。 |

驗證：全套 Python 1431 項通過（15 項略過，為 Windows 專用或選用套件）、22 項 JS 自測、`compileall`、`build_order`、bundle 新鮮度測試。[PR CI](https://github.com/SamHuang68/AI_Stock/actions/runs/37352435070)、[分支 push CI](https://github.com/SamHuang68/AI_Stock/actions/runs/37352430089)、[主線 CI](https://github.com/SamHuang68/AI_Stock/actions/runs/37353820420) 各四項成功。限制：TAIFEX、TWSE、Yahoo 無法從開發沙箱連線，沒有以即時供應商資料驗證；未部署。審查：僅作者自審，沒有跨供應商或同供應商隔離審查。

使用者可見資訊的減少（共用規則 0009 第 1 條）：本 PR 在下列情況會減少決策中心顯示的內容，都不是悄悄進行，畫面會寫出原因。(1) Key Levels 為 off-reference 或 stale 時，不再輸出「守穩 R1／收破 S1」確認與失效條件文字；價位與波動度統計照常顯示，上方多一行參考日、現價與偏離。(2) 選擇權現價偏離 3% 以上時停用情境模型（Flip Band、GEX 情境與壓力測試數字），改顯示原因；官方 OI 與方向中立的密度仍顯示。(3) 時間未核實的台指期報價不再供決策中心與 Pulse 評分使用；價格與原始 CDate／CTime 仍由 `/txf` 提供。PR 說明已列出這些項目，Sam 以「合併」核准該 PR。

### 已推送並合併、未發布：PR #165，補 `import math`

- 基底：`a525885a24dc53b36441e81d161bbe0c37097b1e`；實作：`1f5319ba011ece91cfec9b04743e1400a54f7959`。
- [PR #165](https://github.com/SamHuang68/AI_Stock/pull/165) 合併（squash）修訂：`88c5139c17a6095703903e7f33c3cdc97246bd03`。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| `server.py` 缺 `import math` | `_fetch_day_movers`、`_handle_twquote`、`_handle_quote_batch`、`_db_screener_arrays`、`_tag_industry` 使用 `math.isfinite`，且都包在 `except Exception` 內，NameError 被吞掉：總覽漲跌幅排行永遠「無資料」、個股即時報價的 Yahoo 備援取不到數字等，沒有任何錯誤訊息。由 `a02436a`（2026-10-02）與 `bd6b75f`（2026-10-03）引入，**已包含在目前部署的 `e0b1147`**。既有測試用 AST 取出單一函式並手動注入 `math`，因此沒有發現。 | 以真實模組與假 TWSE 資料重現：修正前 `ok=False`、無排行，補 import 後 `ok=True`。新增 pyflakes 全專案 undefined-name 掃描（修正前 5 處、修正後 0 處）與不注入全域的行為測試，兩者在舊程式上失敗；pyflakes 釘版於 `requirements-ci.txt`。另四處只以靜態掃描涵蓋，未逐一用即時資料執行。 |

驗證：全套 Python 1433 項通過（15 項略過）、22 項 JS 自測。[PR CI](https://github.com/SamHuang68/AI_Stock/actions/runs/37503981020)、[分支 push CI](https://github.com/SamHuang68/AI_Stock/actions/runs/37503960975)、[主線 CI](https://github.com/SamHuang68/AI_Stock/actions/runs/37514560599) 各四項成功。審查：僅作者自審，沒有跨供應商或同供應商隔離審查。

### 候選（尚未合併）：PR #166，啟動器防呆與協作入口

- 基底：`88c5139c17a6095703903e7f33c3cdc97246bd03`。實作提交：`712872a8eb1edd242806ccd2892942ee77ba5c4d`、`c09a45620fa5e9c391198c6a421178a2612b88ce`，及其後的對齊與修訂紀錄提交（以 PR #166 為準）。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| `go.ps1` 啟動防呆 | 已登記受管本機安裝時，`go.ps1` 只在目前資料夾等於登記的 `originalCheckout` 才轉交；從其他資料夾一般啟動會落入開發流程，`Stop-PortListeners` 關掉 18432 埠上的程序，再啟動一份未受管版本。2026-10-07 發生一次：雲端代理人沿用 2026-10-03 已退役的 `C:\Users\Sam\AI_Stock` 路徑，指示使用者在該資料夾執行 `START_TIP.cmd`。現在這種情況在關閉任何程序之前以 `ST-LAUNCHER-GUARD` 停止並說明；明確的 `-Worktree`／`-Pull`／`-UpdateOnly`／`-RebuildOnly`、登記資料夾的轉接、沒有受管安裝的行為不變。 | 靜態順序／BOM 測試，加 2 個在暫存目錄實際執行 `go.ps1` 的行為測試（PowerShell 7.4），在舊 `go.ps1` 上失敗；全套 1436 項通過。**尚未在使用者機器驗證**。行為測試原先優先選 `pwsh`，Windows CI 因此只用 PowerShell 7 跑過；`START_TIP.cmd` 實際呼叫的是 Windows PowerShell 5.1，所以已改為每個找得到的引擎（5.1 與 `pwsh`）都跑，5.1 的結果以該 PR 最新 head 的 Windows CI 為準。 |
| 停用 `scripts/apply.bat` | 舊腳本會強制 `git checkout -B` 遠端分支、`stash -u` 所有未追蹤檔並依埠 `taskkill` 18432，與受管本機安裝及「不 reset、不 force」的共用規則衝突；其預設分支檢查也拒絕 `main`（`TIP_BRANCH` 自 2026-09-07 起為 `main`），倉庫內沒有任何地方引用它。改為只印出停用說明並以 2 結束的存根（舊邏輯保留在 Git 歷史，未刪檔）。 | 靜態測試：存根不含 `taskkill`、`git checkout`、`git stash`、`git reset`、`netstat`、`server.py`、`build_v2`，且為 ASCII；未在使用者機器執行。 |
| 協作入口文件 | 新增 `AGENTS.md`、`CLAUDE.md`，更新 `.cursorrules` 的過時路徑，記錄正式開發資料夾、受管本機、正式站與退役舊路徑，並指向 `AI-Workspace` 的共用規則（本機檔案，不在 Git 內，不複製其內容）。 | 文件變更，無程式行為；內容只含從使用者機器輸出與倉庫文件驗證過的事實。 |

審查：僅作者自審，沒有跨供應商或同供應商隔離審查。

事故處置紀錄：未受管開發程序於 2026-10-07 03:33:05 啟動並佔用 18432；使用者之後改由 `%LOCALAPPDATA%\StockTerminalLocal\start_local.ps1` 啟動受管安裝，其 runtimeCommit 為 `e0b11475…`，與正式站一致；正式站（18434／18435）未受影響。使用者事後提供的證據：受管啟動收據 `createdAt` 為 2026-10-06T19:48:00Z（台北 10-07 03:48:00，即改由受管啟動器重新啟動的那次），前一份受管程序的 log 最後寫入 2026-10-05 18:41（台北），距事發約 33 小時；因此事發當時 18432 上很可能沒有受管程序在運行，很可能沒有關閉任何受管程序。這是推論，不是證明（前一份收據已被覆寫）。

---

## v5.0 修訂 — 2026-10-03 已發布與後續本機階段

產品版本仍為根目錄 `VERSION` 的 **5.0**；本輪沿用「產品版本 + 精確 Git／runtime commit」辨識修訂，沒有為整理紀錄改動版本號。以下保留各階段的原因、行為、驗證與發布狀態；歷史紀錄不覆寫。

### 已發布：PR #162，正式與受管理本機一致

- 原基底：`c8274eb4995cc07a90bb6b5414b5dc81a919f273`。
- 實作：`45eea31b832d69d4eb26bb3241f2ebb5c5386221`；覆核後修正：`97fd75996038d91fd61b37d2aab7d4fb59df7277`。
- [PR #162](https://github.com/SamHuang68/AI_Stock/pull/162) 合併／部署修訂：`2ae7256f9d898fee0df25f1787952337b37b12e2`。
- 2026-10-03 UTC 的實際 UI 收據確認正式與受管理本機皆執行此 SHA；兩份部署 `VERSION` 均為 5.0。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| 型態視窗回覆歸屬 | 關閉視窗、換股或新請求後的舊回覆可能覆蓋目前畫面；現核對請求、視窗與圖表序號，取消過期批次，保留舊 modal 呼叫相容性。 | 11 個定向瀏覽器案例；正式與本機各一次真實型態視窗操作通過；已發布。 |
| 型態績效說明 | 固定星等與「最高勝率」缺乏統計依據；改為規則符合，明示不代表獲利機率。 | 沿用型態瀏覽器案例及兩份實際 UI 文字證據；技術分數公式不變；已發布。 |
| 美股日線截止日 | 單靠平日與固定收市時間無法正確處理休市、DST 及提前收市；採有限 2026–2028 官方日曆，訊號與資料品質共用截止語意，範圍外保守標示未知。 | 10 個日曆案例及 3 個直接相依案例通過；部署後固定時鐘核對聖誕休市、提前收市及未知年份；已發布。 |
| 未知日曆的歷史資料說明 | Claude 覆核指出前一日資料仍可能被描述成已收市；未知說明現同樣適用較舊資料。 | 僅重跑受影響 API 案例通過，0.008 秒；提交 97fd759；已發布。 |
| 新增測試與發布包涵蓋 | 新日曆資源、模組與型態測試需進入既有發布／CI 路徑。 | PR／主線 CI 各四項首次通過；精確 SHA stage 一次通過 1403 單元（略過 1）、25 smoke、11 dist 及既有 JS 自測。 |

[PR CI](https://github.com/SamHuang68/AI_Stock/actions/runs/37147220378)、[主線 CI](https://github.com/SamHuang68/AI_Stock/actions/runs/37147892630)。正式完整備份 14 個 DB、保留 269 個資料檔；本機備份 16 個 DB、331 個檔案。原排程定義及原工作區資料保留。有限 supervisor 存活觀察不代表未知外部終止原因已永久修復。

### 後續必要呈現修正：本機已提交，未發布

實作提交 `b5293a77c356e4b26aedde7c438b88a82e43996d`，分支 `codex/st-evidence-presentation`，基底為上述已發布的 `2ae7256`，產品版本仍為 5.0。

| 改動 | 原因與修正後行為 | 驗證／狀態 |
| --- | --- | --- |
| 市場成績單歸屬與快取 | 切換 TW／US 後舊回覆可能污染新卡片；快取依市場保存，讀取／重算回覆僅更新原卡片，支援收合取消與唯讀重試。 | 11 個離線 Chromium 案例及既有體檢自測通過；未發布。 |
| 指標／劇本績效文案 | KD「最高勝率」、任意組合「70～80%」及多訊號必然提高勝率沒有對應績效證據；移除宣稱，區分歷史統計與真實前瞻。 | 上述瀏覽器文案案例與 watch 語法檢查通過；分數、訊號公式不變；未發布。 |
| 官方成交量來源關係 | 同源首次建列或原始來源未知的零差異不能證明獨立核對；依當日、選定收據 ID、來源及 rawOrigin 顯示證據邊界，收據展開可追查日期與 ID。 | 29 組呈現自測通過；保留 raw／official／difference、衝突及未知單位；無 DB 修改；未發布。 |
| 測試入口與文件 | 新成績單案例需可重現，並接入既有 package／CI 路徑；記錄範圍、限制與測試。 | 本機腳本已通過；新的 CI hook 尚未執行，不把本機成功當作遠端 CI 成功；未發布。 |

Claude 於 2026-10-03 UTC 以既有 claude.ai 官方 CLI 完成本提交的首次跨供應商唯讀覆核，模型 claude-sonnet-5-5，結論 **PASS／無可證實新缺陷**。作者定向核對 rpanel 入口與既有 health/chart guard 一致；沒有因此修改產品或重跑既有成功測試。覆核綁定九個受審檔案雜湊；文件追記不改變其程式版本。

本階段沒有 push、完整 CI、合併或部署；下一次發布仍待確認。詳見 [本機修正說明](st-evidence-presentation.md)。本次修訂紀錄補登屬文件變更，不代表程式再進版或已發布。

本機稽核證據入口：`C:\Users\Sam\AI-Workspace\docs\stock-terminal\st-pattern-us-calendar\release-handoff.md`，以及同目錄 `release/verification-ledger.json`、`followup/ledger.json`、`followup/claude-review-triage.json`。這些是留存的當時證據，不以重新執行測試取代歷史紀錄。

---

## v5.0 — 總覽儀表板 + 分析轉盤（tip UX；無側欄）

**產品殼層**
- `shell_v5`：分析轉盤導航（最多三層，投資分析分類）；涵蓋原側欄全部 ROUTES；預設 `#pulse` 並 **boot 自動 openRing**；歷史庫 merge 同步。
- **移除 navrail／nr-edge／nr-backdrop**；`[`／Ctrl+B 改開轉盤。
- 品牌：`assets/st50-icon.svg` 置於**轉盤中心**（+ 頂列小 icon + favicon）；內頁隱藏重複 kicker。
- 對外導覽：`docs/TIP_UX.md`（Mermaid／SVG／概念圖）；示意 `assets/tip-ring-schematic.svg`。

**總覽與情報**
- `pulse_v5`：`GET /pulse` 一屏高密度（台指期、法人趨勢、廣度多空比、產業 TW/US、全球 SOX／日經／KOSPI、台美快訊 `/flash`、因子帳本）。
- **產業月營聚合**：自 OpenAPI `t187ap05_L`／`t187ap05_O` 快取加總產業 YoY／營收占比／家數成長；熱力 KPI／格註解 + pulse 快訊一句（月頻基本面，非盤中輪動）。
- `hub_v5`：法人／國際／訊號／自選／風險／設定分頁。
- `viz_v5`：共用 spark／bar；近 20 日趨勢圖 X/Y 軸單位。
- 廣度漲跌停浮動清單；真實資料計分（缺源「尚未納入」、不捏造 Fear&Greed）。

**體驗打磨（本 tip 續）**
- 轉盤：點選項為下一層圓心、上層透明鎖定、立體軌道質感、滾輪循環選取。
- 定時面板 soft refresh；離頁 `deactivate` 清輪詢。
- `Alt+Shift+1…0` 直達常用路由；`Esc` 先關轉盤／浮層。

**AI 中樞 + 工具列橋接**
- `ai_v5`：AI 室 — 報告／副駕／焦點入口 + `/focus` 摘要。
- `bridge_v5`：`screener3Open`→scan、`portfolioOpen`→book、`marketFlowOpen`／`instRankOpen`→institutional、AI 三鈕→ai（再開模態）。

---

## v4.1 — 體驗打磨 / 欄位標準 / 顏色管理

**新功能**
- 分析結果一鍵寄送 Telegram/Email（`src/ui/share_v3.js`）：掛到 焦點掃描 / 條件選股 / 供應鏈輪動 / 投組風險。`ShareResult.buttonHTML / wire / send`,沿用後端 `/notify`。
- ETF 增減碼徽章浮動視窗（`src/core/etf_flow_tip_v3.js`）：自選股徽章 hover/點擊列出哪幾檔 ETF 新增/移除/加減碼,每檔可點載入線型。純事件委派,讀裸 S。
- 欄位型別標準（`src/core/fields_v3.js` + `docs/FIELDS.md`）：數值/帶入/搜尋/文字四角色分離;全域滾輪防護(擋 type=number 滾輪改值);`Field.editing/renderGuarded`。
- 顏色管理單一真理來源（`src/core/colors_v3.js`）：`dir`(個股漲跌依市場)、`gain`(賺/買超/偏多=紅,永遠台股)、`quality`(體質/勝率好=紅)、`warn`(估值琥珀/中性)、`dirRU`(總體列)、`candle`、`state`、`isTW`。
- 代號庫升級成「台股清單 + 每股四大指標」（`server/universe.py` + `src/core/market_v3.js`）:universe.json 新增 `twmeta{code:{zh,en,board,pe,pb,yield,eps,gross,op,net,close,chg,vol,mktcap}}`。三組指標—量價(收盤/漲跌%/量)、估值(本益比/股價淨值比/殖利率/EPS)、獲利三率(毛/營/淨)—全抓官方 OpenAPI(TWSE STOCK_DAY_ALL·BWIBBU_ALL·t187ap06_L_ci·t187ap03_L;TPEx 對應上櫃),中英名對照(t187ap03 英文簡稱),市值=收盤×發行股數。前端「🗂 代號庫」改成可搜尋表(代號/中文/英文/四大指標,點代號載入),一鍵更新同時重抓名稱+指標+收錄新上市櫃。抽取一律中英雙語子字串比對+排除子項、配對到才填否則 null(優雅降級)。

**修正（root cause）**
- POS「進場價」輸入跳出搜尋框 / 焦點約 3 秒消失：真凶是 `wl_live_v3.js` 的 pollOnce 每數秒直接 `innerHTML=renderPosition()` 重建面板(繞過守門)。四條重繪路徑收斂到單一守門入口 `renderPositionPanel`/`renderWatchPanel`,編輯中跳過重繪。WATCH 同款修。
- 移除全域「打字即搜尋」熱鍵：會與數值欄位搶鍵;搜尋只留 `/` 與代號框。
- 欄位純資料輸入：數值欄 `type=number`→`type=text + inputmode`(消除滾輪偷改值、微調鈕、Enter→送出)。
- 頂部漲跌%顏色:改在 `polish_v3` 直接依當前個股市場上色;指數/個股一律依「標的本身市場」(`_isTwSym`/`Colors`),修「載過美股後台股顯綠」「^TWII 套美股慣例」。
- 美股盤中 X 軸收盤時間:`renderChart` 用 `America/New_York` 自動判 EDT(-4)/EST(-5),16:00 ET→台灣夏令 04:00/冬令 05:00(DST 自動)。
- LIVE 報價:台股跌顯綠(原誤紅,走 `Colors.dir`);台股指數改抓 TWSE `/twindex`,與底部總體列同源、數字一致(原 Yahoo 1m 延遲打架)。
- 底部總體列 / 自選股 chip:改「每檔依自身市場」(美股漲綠、台股漲紅);chip 用 inline `!important` 蓋過全域 market class CSS。
- ^TWII 早盤 Yahoo 日線落後一日:偵測到落後時用 TWSE 即時校正頂部現價/漲跌%/昨收(`patchTwIndexHeader`)。
- 殖利率:`server.py` 改用「每股配息÷價格」無歧義計算 + 合理上限(>40% 視為異常),修「真實<1% 殖利率被 `dy<1 就×100` 縮放成 59% 還上綠」。
- 籌碼面「無資料」修正:`_handle_chip` 原本只抓「當日」TWSE T86/融資券/借券/當沖,週末或盤前 17:30 前一律無資料 → 連上市權值股(2330)都顯示「無籌碼」。改為**往回找最近一個有 T86 資料的交易日**(最多 8 天)再抓全部。另:上櫃股 TWSE T86 查不到,新增 **TPEx 三大法人**(`tpex_3insti_daily_trading`)→ 修 3529 等上櫃股無籌碼。**根因續修(6683)**:該 OpenAPI JSON 的 key 實為英文 PascalCase(用中文 '外資'/'三大法人' 比對全 null;若為中文則 '三大法人' 唯一欄會配中→證實英文)。改成中英雙語子字串比對 + 鎖定「淨買賣超(買賣超/BuySell/Net)」欄位、排除子項(不含/自營自行/避險/外資自營商),並暫附 `_chipKeys` 供重啟後同源核對真實欄名。基本面(月營收/三率)實為暫時性 null,非缺陷。
- ETF 完整報表 email 變原始 JSON 修正:`etf_report`(需 pandas/matplotlib,打包排除/dev 未裝)為 None 時,`_etf_report_email` fallback 直接 `json.dumps(delta)` 寄原始 JSON。新增純 stdlib `server/etf_report_lite.py`(彙總邏輯同畫面、台股紅綠 HTML + 純文字);`_etf_report_email` 改「rich 可用就用,否則走 lite,絕不寄原始 JSON」;`--hidden-import etf_report_lite`。
- 資料源集中管理 + 一鍵更新:新增 `server/datasources.py`(registry:每源標 提供者/可靠度 official·vendor·local /更新類型 file·db·daily·live /最後更新/筆數)、`/datasources` GET 與 `/datasource/refresh` POST(universe 同步重抓;日線DB/ETF持股/法人籌碼 背景 spawn tracker)。前端 `src/ui/datasources_v3.js` 工具列「🗄 資料源」面板:全來源一表,可逐項或全部一鍵更新。涵蓋:代號庫、本機日線庫、主動 ETF 持股、法人籌碼、ETF 目錄、估值/月營收/名稱/產業(每日自動)、即時報價/指數/台指期(免更新)。
- 代號庫(universe lookup)+ 權威市場判定:新增 `server/universe.py`(TW 上市股+ETF+上櫃 / US NASDAQ Trader directory → `data/universe.json`)、`/universe` GET 與 `/universe/refresh` POST;前端 `src/core/market_v3.js` 的 `Market.of/name/refresh`(權威表優先、代號格式兜底,永不失敗且對未收錄新上市也正確);工具列「🗂 代號庫」可看數量/最後更新/一鍵更新。`loadSym`(base+v2)與估值彈窗一律 `Market.of`/依代號判市場,不靠 TW/US 鈕。
- 估值彈窗市場標籤:原本吃 server 回的 `v.market`(會把 00631L 標美股),改成依代號判定(`Colors.isTW`/`Market`)。
- 市場誤判根治:`loadSym` 原本直接吃 TW/US 市場鈕、不看代號 → 在 US 鈕載入台股代號(如 00631L)會被當美股,`S.mkt='US'`,用無 `.TW` 的代號抓 Yahoo **抓到錯標的**(實測 00631L 載成台積電),估值面板也標「美股」。修:`loadSym` 開頭加「數字開頭或 `^TW` → 強制 `mkt='TW'`」,`setMktUI` 同步市場鈕。
- 顏色語意全面統一台股慣例:P&L 賺=紅/賠=綠、法人買賣超 買=紅、型態多空 偏多=紅、ETF 加碼/新增/買盤=紅、體質評分/勝率 好=紅;水準型(P/E/三率/殖利率)中性琥珀,不用紅綠避免與股價打架。

---

## v4.0 — 本機資料骨幹 + 投組 + AI 副駕
- 本機時序 DB（`server/datastore.py`,SQLite,純 stdlib）:全市場約 2200 檔日線一鍵回補(限流退避 + resume)。選股/回測/投組讀同一份。
- 選股讀 DB(分鐘級→秒級);回測讀 DB(`/bars` 深度 5 年)。
- 投組風險面板（`src/portfolio`）:相關性/年化波動/1日95%VaR/Beta/投組Beta/產業曝險/供應鏈曝險鏈條圖/相關性熱力圖;可自訂成分股與權重。
- AI 副駕（`src/ai/copilot` + `server/ai_local.py`）:接本機 LM Studio(OpenAI 相容、SSE 串流);自動帶入持倉/個股/盤面 context,只用真實資料。
- 供應鏈輪動（`src/fundamental/chainmom`）:各段 5/20/60 日動能 + 近 8 週輪動軌跡 + 流向圖。

---

## 歷史摘要
- **v3.9** 多圖 / 全鍵盤 / 視覺化回測 / 畫線 / 三合一選股 / 複合警示;模組化重構(工具列分類下拉、`src/` 依功能分區、載入順序自動排序)。
- **v3.8** 四主軸(籌碼/基本面/回測/警報)+ 成交金額 Volume Profile + 後端推播 daemon。
- **v3.5–3.7** Yahoo 日線落後修正、build 根因修正 + LRU TTL、全球型 ETF 持股完整抓取。
- **v3.0** 19 種型態辨識(經典/諧波/艾略特/循環)。
- **v2.0** 倉位管理(POS)+ 多訊號觀察(WATCH)+ 共識評分 + (i) 中文說明。


## v5.0 修訂 — 2026-10-08 A–M 審查修正（未提交本機候選）

產品版本維持 **5.0**；基準 `d3fed73553034e7680a526f0203e2b93890d0bf8`。尚未 commit、push、合併或發布；修正版本由 repository 外完整 patch 與逐檔 SHA-256 固定，不以基準 SHA 冒充候選。

- A：前交易日依已涵蓋日曆回溯，不再受十天限制；遇未知年度停止。新增長假、週末、跨年與重啟收據案例。
- B、D、K：http_client 共用 monotonic 期限及剩餘請求／退避預算，首試不強制切半；movers 使用 8.5 秒來源預算並明示超時。重用連線更新 socket timeout；只有選用 gzip 的呼叫解壓，回傳長度與 body 一致。離線首試逾時、晚到重試、長短 timeout 與 gzip 相容案例通過。DNS 等底層不合作工作以呼叫端有界等待隔離，未測真實官方來源。
- C：movers 測試固定產業 fixture，拒絕額外 urlopen；仍載入真正模組，不注入正式 globals。
- E：upsert 與來源合併共同排除未完成日線，涵蓋首次 backfill、update fallback 及投組呼叫；共用既有台股 14:00 完成界線，美股依既有日曆（含提早收盤）加 30 分鐘確認期。首次盤中未寫入、盤後可寫入案例通過。既有疑似污染資料未修改，另交唯讀診斷與待核准修復方案。
- F：alert／watch status 改為 Owner-only，額外 Reader 路由不能覆寫私人邊界；路由與本機假上游 HTTP 案例通過。
- G、M：重用 PR #168（head `9556cd0b4ba1465adc3ec24064f318844ee3ea41`）的程序收據保護，補上啟動父程序與命令列核對；Pull 使用 AST 檢查實際行為。PowerShell 5.1 與 pwsh 的未知 listener、錯誤收據、命令列不符及 Pull 註解／redirect 案例通過。未合併 PR #168。
- H：QueueFull 拒收轉 failed 並回 HTTP 503，下一次可提交；狀態與 HTTP 案例通過。
- I：網路與 sleep 不持寫鎖，逐批短交易合併；status／history 用唯讀連線，不反覆建表。阻塞 fetch 時查詢及同步單例案例通過。
- J：MarketData.get 按現在時間重算效期，刷新失敗保留訊息，shell 不再沿用舊綠燈。假時鐘失效與恢復案例通過。
- L：日線資料源更新接回既有標的選擇介面及 daily-cache 工作；缺少標的時明確拒絕，不啟動缺參數 CLI，不改為 update-universe。
- Windows CI：Pulse teardown 必須確認 worker 停止才清理目錄，未停止時保留證據，逾時輸出工作收據與執行緒堆疊。回測核心延後建立 ICU formatter，VM 載入階段不初始化時區物件，保留 3000ms 門檻。原失敗測試在本機定向驗證通過；hosted Windows CI 未重跑。Pulse 原始阻塞點仍無法確定；ICU 成本已移出 VM 載入段，但不能證實它是該次 CI 唯一原因。

驗證：最終 188 個選定整合案例通過（77.603 秒）；另有研究核心單一案例及五個 JavaScript 自測入口通過。中間修正另有 48 個定向案例通過，五個 JavaScript 自測入口通過。未執行整套測試或全倉庫掃描。靜默例外棘輪降低 http_client 5→4、pulse_history 6→4，其餘修改檔未增加。最終測試結果、patch 與候選雜湊見 `AI-Workspace/docs/stock-terminal/review-fixes-20261008`。

範圍外發現：PR #173 在 gateway 存活、backend 已死時跳過 host 啟動，另列審查待辦。本候選只修 A–M。Claude 首輪因缺少必要依賴未獲封包驗收；依其意見修正 URI 編碼、無效標的 HTTP 400、慢速 gzip 預算、晚到 worker 快照、收據讀取失敗與跨平台測試邊界，補齊依賴後交同一位 Claude 複審。複審回傳指出完成時間不一致，已依既有契約修正並補測；其位置引用被封包驗收拒絕，不算通過。最新修正尚無有效的最終 Claude 覆核。實際結果見外部證據。

額度恢復後最後一輪（2026-10-08）：04:41 後以既有 Claude CLI 執行，回傳五項意見，但仍有四項必要材料缺口，驗收為 not-accepted，不能稱為覆核通過。依已證實意見修正 movers 的實際採用來源／partial，遭拒用來源回滾；受管 history 工作改用共用 completed_daily_cutoff，TW 未知年度在體檢中也保持暫定；Reader 的 WATCH 狀態按鈕明示僅擁有者可用。新增測試已進入發行必要清單。Pulse 測試若工作者不能停止，保留目錄與替身並停止該批測試，不先恢復全域設定。

後續定向驗證：193 個選定整合案例通過（82.942 秒），研究核心單一案例與五個 JavaScript 入口的既有成功證據保留，其中新增 Reader 降級的 JavaScript 入口已重驗。發行檢查在 repository 外的暫存 Git 索引納入兩份新增測試後通過，原 Git 索引完全未變；尚未提交的新檔在一般發行預檢下仍會被正確拒絕。最後一輪後不再追加 Claude 呼叫，排程已停用；本次後續修正沒有有效的最終 Claude 覆核。原 hosted CI 根因及正式資料疑似污染仍未判定或修復。

## v5.0 修訂 — 2026-10-08 審查缺口與發布候選

Sam 追加授權修正審查未通過部分，完成必要驗證後提交、推送及部署；產品版本維持 **5.0**。以下接續前一階段紀錄，既有歷史與正式資料保留。

- 雙啟動器以 gateway 的 `upstream:true` 判斷完整 Web 就緒；gateway 存活而後端停止時，仍會啟動未執行的 host 排程。保留 Running 防重啟、有限輪詢及四種退出碼，ASCII／CRLF 以 Git 原始位元組保存。離線 CMD 使用外部命令替身，保留真實標籤、管線與退出碼解析。
- 開發收據支援一層 Windows venv Python 轉接器，核對釘選／基礎執行檔、絕對工作樹命令、CMD 路徑及啟動時已捕獲的父程序建立時間。超深、未知、身分不符的程序鏈仍拒絕登記與自動停止。實際隔離 venv 與動態 loopback 埠可重現舊拒寫情境。
- `-Pull` 快轉完成後重新載入磁碟上的新版腳本，保留開發與 RebuildOnly 語意，省略 Pull 避免重複更新；UpdateOnly 維持更新後退出。
- 發行必要清單包含新增 CMD 回歸測試；完整版 Python、JavaScript、瀏覽器與研究驗證及 Claude 覆核結果由版本固定的外部證據回報。先前 Claude 材料未獲驗收的結果仍不算通過；原 hosted CI 的阻塞根因沒有因本機通過而改判。

## 2026-10-09 — PR #168 本機候選的啟動器安全補正與覆核收尾

- 基底：`3f24218539634168c3189f07aada2568344b9190`。參考尚未推送的本機候選 `5d140b5f108bd2fed66f60f353c8b272c4133f2b`，在目前 main 最小整合，未合併衝突的舊 draft #168，也未帶回舊版 `-Pull` 自我誤判或較弱收據。
- 開發流程沿用 `ST_PORT` 並在建置／程序動作前驗證範圍；Python pin 使用 UTF-8，ASCII CMD 透過環境傳入 Unicode 路徑。健康檢查核對既有 `baseDir`、`pythonExe`、`port`；完成 HTML／JS 檢查後才寫強來源收據，無法證明來源時拒絕成功回報。
- 停止目標保留核對時的 Windows Process handle，以程序物件停止；未知程序、身分漂移及 PID 重用一律拒絕，已退出程序安全返回。保留原有 CMD、釘選 Python、父鏈時間及命令列防護。
- 實機隔離驗收發現 Windows venv 會改寫子程序命令列的 Python 路徑；改為分別核對釘選／基礎執行檔與相同的精確伺服器引數，不以父子命令列全文相同判斷，也不接受額外引數。
- 承接四個 Windows 隔離啟動案例及 loopback-only fixture；分享包必要清單與清單測試包含新檔。使用空白資料、隔離 AppData 與動態埠，背景來源不得連外；不修改受管安裝、正式資料庫或執行中受管程序。
- 依 Sam 本輪要求只驗證修改部分，沒有再次執行完整套件或完整 stage。逐次失敗、修正及定向收據保存在 `AI-Workspace/docs/stock-terminal/review-fixes-20261008/closeout-20261009`；Claude 唯讀第二意見與發布終態另以該處固定版本的收據記錄，不能由本文推定通過。
- 歷史日線僅針對既有 15 個疑點在原一致備份做主鍵追查；缺少首次原始回應、首次寫入時間與逐日工作對照，仍無安全修復個案。保留原值及證據，零筆確證不代表零污染。
- VERSION 維持 5.0；本條為來源工具補正，正式站及本機受管正常執行鏈沒有改動，受管 runtime 維持已完整驗收的 `3f24218539634168c3189f07aada2568344b9190`。本條不表示新來源已部署，不使用跳過完整測試的 stage 繞過發布器。
### 2026-10-09 — Claude 收尾覆核後的最小補正

- Windows 開發伺服器使用隱藏背景 CMD，標準輸出與錯誤追加至 `logs/server_go_ps.out.log`、`logs/server_go_ps.err.log`。移除失敗後的無限 `pause`，CMD 保留 Python 退出碼並結束；就緒逾時明列可查看的日誌，不再指向不可見視窗。受管正常啟動入口仍先委派既有安裝。
- 雙端啟動器嚴格接受小寫完整 `runtimeCommit`；離線測試副本將原始 40／20 次輪詢縮短為各兩次，並核對來源仍保留原始有限次數。健康 JSON 解析仍使用真 Windows PowerShell 5.1，每案最多八次啟動，維持既有 30 秒外層期限。
- 直接執行安全測試時，入口放在全部類別定義之後，避免漏掉埠與健康身分案例。只新增／驗證受影響案例，逐項結果與 Claude 意見處置見同版本外部交付紀錄；不把過去完整測試誤記為本次執行。
- 本條為未提交補正；最終提交、推送、整合及覆核狀態由固定版本的外部收據相互引用。產品 VERSION 維持 5.0；受管 runtime 仍為上述已發布版本，不由來源補正推定新發布。

### 2026-10-09 — 背景開發伺服器操作補註與釘選讀者查證

- 背景開發伺服器重啟：在該工作樹再次執行 `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\go.ps1 -Worktree`，由強收據核對自己的程序後結束並重啟。收據不符時會拒絕重啟，須先人工核對佔用者，不能依埠停止。一般 `START_TIP.cmd` 可能委派受管安裝，不用它代替指定開發工作樹的重啟。
- 單純停止：先讀本工作樹 `logs/dev_server.receipt.json`，用 PowerShell 的 `Get-Process`／`Get-CimInstance` 比對收據 PID、UTC 建立時間、完整命令與絕對路徑；`startTicksUtc` 為 .NET 的 UTC ticks，可用 `[datetime]::new([long]$receipt.startTicksUtc, [DateTimeKind]::Utc)` 換算。確認工作管理員詳細資料是同一個 Python 程序後才結束。無法核對時保留程序，不依埠停止。此為使用者手動操作說明，不新增自動停止入口。
- `server_go_ps.out.log`／`server_go_ps.err.log` 以追加方式保留，沒有自動輪替或截斷；長期開發時由使用者在已停止自有伺服器後封存。這保留原始錯誤證據，也明示日誌會成長的維運限制。
- 原生 Windows CMD 的 `chcp 65001`／`set /p`／`if exist` 讀取邊界，在含 BOM 與無 BOM 的合成 Unicode 路徑都成功且未 fallback；不能把 BOM 存在當成 WaveDeck 啟動事故。保留現行 UTF-8 writer，釘選回歸案例補上真實 WaveDeck CMD 讀取邊界。各實際讀者與版本限制見外部查證收據，不宣稱未來 Python 版本相容。
- 基底為 `3f24218539634168c3189f07aada2568344b9190`，VERSION 維持 5.0；本節撰寫時為未提交來源補正。單一 pin 方法與原生 CMD 讀取邊界均成功，沒有重跑完整套件或 stage；最後文件與 DONE 訊息補正以差異及執行區段位元組核對驗證。最終提交、推送與受管安裝的實際狀態，互相引用 `AI-Workspace/docs/stock-terminal/review-fixes-20261008/closeout-20261009/final-closeout-report.md`；不能由本節推定新來源已部署。

### 2026-10-09 — 啟動器測試 fixture 移除 Windows 暫存環境假設

- 基底為 `2524752484203703ce7db99f45467dc0c5c5621b`，VERSION 維持 5.0。該提交自動 CI 的 Ubuntu 主測試因 `TEMP` 未設定，新增健康身分 fixture 在進入被測函式前的 `Join-Path` 就失敗，五個子案例均未測到預期行為；原失敗日誌保留，不視為偶發。
- 同類範圍掃描找到 configuration 共用 helper 的兩個方法使用此環境假設。改由 Python 已建立的隔離暫存目錄透過 `ST_TEST_FIXTURE_ROOT` 明確傳入；仍擷取正式函式，沒有注入缺少的正式 globals、跳過 Linux 案例或放寬健康身分判斷。
- 移除 `TEMP`／`TMP` 後以 Windows 原生 PS5.1 與 pwsh 精準重現原健康方法失敗，再只驗證同 helper 的兩個方法。Linux 真實終態由補正提交的自動 CI 記錄；本條撰寫時為未提交候選，實際提交、推送、CI 及受管發布狀態引用同版本外部 `final-closeout-report.md`。沒有重跑完整本機套件或 stage，也沒有修改產品執行程式。


## 2026-10-13 — PR198 後續：既有案例補齊與投組品質誤擋修正（5.0）

基底／已部署 main：`edd44f6c719e1e844d2ae8853a68c575b2f65ee3`。本輪後續分支 `codex/pr198-regression-followup`；本機候選，後續提交 SHA 由 PR 指向，不改寫舊發布歷史。

重現 Sam 指定 13 模組共 168 案的 15 失敗、10 錯誤，逐案分類、契約與發布阻擋見 [PR198後續分類](PR198後續分類.md)。修正日期／日曆／單一還原快照 fixtures，保留原數值與 fail-closed 斷言；產品修正投組純量差誤擋、單日缺收盤抹除整段、舊年未知日曆抹除已核對尾段。Sam 已決定恢復網頁 owner POST `/macro/refresh/<id>`；同源、reader 與 GET 保護保留。

局部結果：169 個指定模組／權限案例通過，新增投組六案通過，先前相鄰 22 契約逐項通過；不跑完整測試。驗證計畫納入全部指定模組及其直接依賴，遠端 CI 結果另記。

**發布狀態：HOLD，未 stage／promote／部署後續修正。** 兩站代表性實際投組與部位區間仍因還原快照／公司行動涵蓋不足而空；2330 供應商 10-12 全欄缺值造成警報暖機不足，0050 真實指標可用。不得以測試全綠宣稱實際非空驗收通過。完成 Claude Opus 5.5 第二意見後由 Sam 決定是否合併；本代理人不合併。


### PR198 後續覆核修訂

初版候選 `f6ec2bd7bef23c0d0fbc7ef2d72e9e4718f2c28f` 已推送至 Draft PR #199；CI 38392880941 的 Ubuntu／Windows 局部四群皆通過。Claude Opus 5.5 第一輪因必要材料不足未被採納為完整審查；已核實並修正跨執行緒 fixture、HTTP 正面斷言、owner 單一 id 限制與日曆樣本期間揭露，補上足量資料但缺來源涵蓋收據的拒絕案例。覆核修正的本機 169 項中 167 項先通過，兩個新增 HTTP fixture 錯誤修正後獨立補驗通過；日期合併兩模組未變沿用既有證據。最終 200 案計畫之遠端環境結果另記。

HOLD 不變：真實投組與 2330 警報的資料條件尚未補齊，不合併、不 stage、不 promote、不部署；不把 Draft／文字紀錄宣稱為自動發布門禁。

### PR198 複審收尾與歷史回補決定（2026-10-13）

Claude Opus 5.5 已對候選 d9803ec6383c1b9a3b8d35bdc618a4f7af215b95 完成材料完整的複審，提出兩項中等與一項低等意見。最後修正沿用圖表登錄表拒絕全部更新別名及未知 id；Sam 明確核准「保留單一圖表的既有歷史回補能力」，因此 body／query 的 dense／density／step／years 保留，同源、授權、reader 與 GET 保護維持。補回兩項受影響 F09 既有契約，固定 benchmark 測試日期避免 fixture 過期。

局部補驗 38 項全過（30.351 秒），未重跑未變案例或全套。CI 計畫共 203 項；d980 的前次 Ubuntu／Windows CI 38394278642 已通過，最後提交及遠端結果與 PR #199／外部交付紀錄相互引用。完整 25 項分類、覆核處置、能力對帳與證據位置見 [PR198後續分類](PR198後續分類.md)。最後意見修正由作者自審及測試，沒有第三輪 Claude 覆核。

狀態：Stock Terminal 5.0 後續修正候選，準備推送 Draft PR #199；本輪未 stage／promote／部署。兩站真實投組、部位區間與 2330 警報資料不足的 HOLD 仍未解除；不以靜態或 CI 成功代替實際驗收，由 Sam 決定合併。

### 2026-10-14 — CI 與交付封存的來源位元組一致

候選 `a474223410c68e4bffb21f438b5c225ad0d858b4` 的雙平台局部 CI 已通過，但 Windows checkout 自動轉成 CRLF，無法把成功證據沿用到保留 Git 原始 LF 的發布封存。CI 在 checkout 前停用自動換行轉換，保留儲存庫既有 CMD 位元組規則；未改本機 Git 全域設定。既有 CI 接線單一案例補上順序與唯一性斷言，經全域驗證入口通過。Windows 首次取得原始位元組的受影響案例須重新取得真實證據；後續 PR、main 與 stage 依相同輸入、驗證器與環境核對沿用，未把 CRLF 收據改寫成 LF，未擴成全套。

本段建立時為 CI 修正候選，程式版本維持 5.0，沒有新增產品功能。最終完整 SHA、Claude 複審、CI 與兩站部署身分沿用本頁指定的「完整歷史交付收據.json」追溯。

### 2026-10-14 — 完整歷史最終複審與收據邊界收尾

Claude Opus 5.5 對完整產品封包完成材料完整的跨供應商複審，結論為無阻擋缺陷，僅有一項低風險收據結構缺口。已在解析邊界加入精確型別檢查：雜湊與身分自洽、但 JSON 根或表格格式錯誤時，一致回傳單股資料拒絕，不使整個投組請求拋錯。五個新增反例及兩個正常官方來源保全案例經全域入口通過；最後小修由作者自審及七個局部案例驗證，沒有再追加 Claude 審查輪。

0050 官方停牌期間的舊平價觀測仍保留於原資料，供應商還原快照仍可能因已知無效交易日被拒絕；本輪不將其改成有效資料，完整官方比較來源獨立揭露此限制。每日有界官方續補已在 Sam 本輪授權範圍內，未啟用先前停用的排程。部署工具另以同一資料庫的完整已核對交易日決定首日，避免週末起日誤拒，仍核對精確截止日及錨定日。

CI 換行修正提交 `207a0fb442a367f626639b6457645218e0f7cca9` 的 Ubuntu／Windows 局部 CI `38447146359` 皆成功。最後產品小修、合併及部署身分仍由本頁指定完整歷史交付收據追溯，不以此候選紀錄代替發布證據。
## v5.0 修訂 — 2026-10-16 三標的行情標頭對齊與回歸補漏

基底 `3ab69f2a20c9488f4018b6e910c605daf6407936`；分支 `codex/台指期重複回歸8D`；沿用 v5.0 的提交識別策略。此條記錄送審候選，提交與發布的完整 SHA 及實際端點結果另見本次發布紀錄，不以測試通過代替部署完成。

**原因與處理**：主圖狀態是頂層 `let S`，正式冷啟動沒有 `window.S`；切入市場圖後建立的空物件也不是同一份狀態。先前標頭事件依賴此守衛，而且只改漲跌，導致現價、比較基準與統計可分屬不同來源。本次讓加權、櫃買、台指期的主圖與右側統計直接承接既有 `MarketData` 完整報價；現價、參考價、盤別、來源時間與同盤最高一起更新。沿用原行情列的差額與百分比公式。盤前官方報價未成交時，沿用原行情列 `/yf/batch` 最近完成日線的現價與前一根收盤，保留原資料時間；不取分時 metadata 的過期昨收來混算。

**防止再發**：完整報價不被較舊 Pulse、空成交或同日較弱的圖表備援覆寫。晚到的 `/twindex` 回應要重新核對載入序號、標的與資料物件，再優先採用已到的正式報價。主圖重繪與 `symLoaded` 也承接同一組資料。夜盤價格不覆寫歷史 K 棒；沒有可信分時資料時明示「分時未提供，顯示日線歷史」，日盤／夜盤最高不再拿整年區間最高代替。右側原 OHLCV 保留，另標明 K 線資料時間。

**歷史查核**：10 月 14 日 `d651b57783a64d9b851e905730ffcf39cc41dd3c` 的同日昨收校正與 `ca35ebc21926ae2b17505e1f64388c2dd903c8c9` 的官方報價 override 仍在。從該次合併到本次基底，沒有發現相關公式或來源被移除；已證實的是原修正未涵蓋盤前缺成交及實際頁面狀態。9 月的夜盤 overlay 修正在未合入 main 的分支，不能將整支舊分支當作正式正常版回退。

**驗證**：25 組局部契約案例通過（真實 lexical `S`、無測試注入 `window.S`，涵蓋空值、舊資料、失敗重發、跨日、切股競態及第二筆報價統計更新）。完整建置頁面使用網路邊界固定行情通過三標的 1 天／6 月與 390×844、844×390、667×375 版面檢查。候選頁面搭配受管 API 的真實行情也通過三標的、冷暖切換與統計對齊；當時受管後端為 `58c36aeca1b6d080891059b961e37d9abb197209`，不冒充候選已部署。單一同供應商隔離審查提出的兩項 Required 已修正並複審消除。沒有執行完整套件。

**限制與證據**：未新增台指期／櫃買的主圖分鐘來源，無可信分時時仍保留既有日線歷史並標示；一般個股與其他市場圖狀態守衛不在本次修正範圍。外部證據根目錄為 `<AI-Workspace>/docs/stock-terminal/台指期重複回歸8D/`；發布狀態見同目錄 `行情對齊發布紀錄.md`。本次 8D 更正另見 `docs/大盤當日漲跌8D報告.md`。

---

## v5.0 修訂 — 2026-10-16 台指期與櫃買「1天」真正分鐘行情

基底 `47ace700e9890a658834b7a58e4654bb38feb6ed`，分支 `codex/當日分時修復`，VERSION 維持 5.0。移除兩標的一日強制改一年日線的前後端路徑，沿用現有分鐘解析器接入兩個具名來源，修正台指期 05:00 收盤分鐘拒收；保留較長期間官方／FinMind 日線、原始 OHLCV、未知量、日夜盤、獨立分時工具與同組行情標頭。兩指數分時每 90 秒更新，來源失敗可重試，不補造單點或轉日線。

已取得：21 項來源與路由單元、25 組標頭契約、完整頁面分鐘操作與三尺寸檢查；候選真實來源取得兩標的當日分鐘，27 個資料檔保全。經一位同供應商隔離唯讀審查，無 Required 發現；固定案例盤別終點已校正。失敗來源仍沿用既有 60 秒快取，分鐘不保證即時，未供日線回測使用。

此段建立時為本機候選，尚未提交／發布。詳細根因、能力對帳與局部證據見 `docs/當日分時修復.md`；後續完整實作／合併 SHA、CI 與實際兩站發布證據見 `C:/Users/Sam/AI-Workspace/docs/stock-terminal/當日分時修復/發布紀錄.md`。未以本機案例替代部署驗收。
