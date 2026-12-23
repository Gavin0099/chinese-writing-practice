# 中文書寫練習開發計畫

> **最後更新**: 2026-12-13
> **Owner**: Gavin0099
> **Freshness**: Phase (30d)

## Current Phase

- Release Stabilization 聚焦首頁下載 PDF 與私人站可重建的交付版本。暫緩 OCR 新功能、額外 UI 改版與 OCR 實機效能測試。
- 2026-11-27 狀態核對以 main `f45968b6` 為準：PR #21～#28 的合併內容及既有 Node 測試已核對；合併不代表實機、紙本或發布驗收完成。以下僅同步已發生的事實，原階段與執行順序不變。
- [x] 完成 AI Governance 初始導入與本機驗證。
- [x] 國字查詢 MVP 已通過本機使用流程驗收。
- [x] M1 checkpoint `eb9670f` 已建立，含國字查詢程式、測試與工單。
- [ ] M2 老師詞庫與出卷已完成本機流程與 Windows 虛擬印表機驗收，紙本待驗。
- [ ] 115 上教材等候明確授權，符合公開門檻後接入網站。
- 專案是一個讓家長與老師製作中文練習紙的靜態網站。既有工單保留在 `work/tickets/`。

## Active Sprint

- 2026-11-29 EX-02：`feat/ex02-manual-question-correction` 已實作考卷人工校正／刪題、乾淨 A4 考卷與解答即時重排及選擇儲存；沿用 EX-01 本機 v2 exclusive Web Lock／雲端 v1 expected-revision 邊界。新增 13 項 EX-02 測試，全套 `node --test tests/*.test.mjs` **195 通過、0 失敗、0 跳過**；[測試 receipt](artifacts/evidence/test-results/ex02-full.json) 與壓縮原始輸出保留。屬 Node／VM DOM／儲存／RPC doubles 證據，未宣稱真實桌面 Chrome／PDF／紙本／iPhone Safari 或真實雲端驗收；獨立審查由 Orchestrator 另啟，未提交／推送、未改框架。
- [x] PDF-01／PDF-02 的裁切修正與桌面 Chrome 驗證紀錄已由 PR #17（`ceff1a4`）整合；main 保留 A4 擷取、等比縮放與置中。iPhone Safari 與紙本仍待驗。[PDF 工單](work/tickets/pdf-download-crop.md)
- [x] REL-01／REL-02 的私人站來源封存、重建說明及審查紀錄已由 PR #17 整合；來源 `72f4be2` 已在 main 歷史中。此為來源交付狀態，非正式發布或實機 QA 完成。[交付工單](work/tickets/release-stabilization.md)
- QA-01 驗證實體紙本與 iPhone Safari 備份還原，紀錄實機結果。
- [x] 固定共用框架版本，套用框架 baseline 與專案規則。
- [x] 初始導入時安裝 Git hooks，驗證治理設定、版本一致性及 runtime fixtures；2026-11-27 integrator 已在本次 checkout 安裝 pre-commit／pre-push hooks 與 framework-root 設定，無 tracked-file 變更；本次重跑 hook validator 通過（exit 0，無 errors／warnings），見 Known Risks。
- [x] Owner 確認契約領域為中文書寫練習與列印教材生成，repo 風險分級為低風險。
- [x] D-01 取得並解析中研院 20260723 工作簿，以年度和學期欄位選取 115 上。
- [x] D-02 建立以學年度、出版社、年級、學期與課次識別的本機候選資料。
- [x] D-03 已逐課比對教育百科，194 組一致、7 組字表差異及 1 組未編號單元缺漏。
- [x] [D-03R](work/tickets/d-03r-curriculum-dispositions.md) 完成八筆差異的處置。八筆證據不足，均已隔離。
- [x] [D-04](work/tickets/d-04-curriculum-redistribution.md) 完成授權盤點並記錄公開門檻。2026-11-12 已向中研院與教育百科寄出詢問，115 上候選字表等待明確授權。
- [x] [D-05 開發驗收](work/tickets/d-05-curriculum-catalog.md)：115 上三家共 18 組、194 課已存入專用開發資料庫，僅供指定帳號載入；教學進度先選出版社。
- [x] [首頁練習簿](work/tickets/d-05-curriculum-catalog.md#首頁練習簿)：依帳號已確認的教材與課次準備習寫字練習簿，可另選同版本課次複習。
- [x] [UX 任務 2 排版](docs/UX_REVIEW.md#任務-2-排版驗收)：由 `4da5e86` 整合首頁、手機導覽和詞庫出卷排版，通過 Windows Chrome 390px、1280px 驗收。
- [ ] UX 任務 2 配色待驗證；下載 PDF 裁切修正已整合，實機與紙本驗收仍待完成。
- [ ] D-05 正式發布：確認准用欄位及署名後才開放其他使用者查詢。
- [x] [F-00](work/tickets/f-00-separate-worksheet-history.md) 分開練習紙輸出紀錄及教學進度，完成本機遷移與 Chrome 驗證。實機 iOS Safari 待驗。
- [x] [F-02](work/tickets/f-02-character-lookup-core.md) 以合成教材驗證純查詢核心。
- [x] F-01／F-03／F-04 在本機 Chrome 驗收確認進度、逐字查詢、習寫紀錄和重開保留，見 [國字學習查詢工單](work/tickets/2026-11-11-character-learning-lookup.md)。
- [x] V-01／V-02 建立班級詞庫與手動／批次管理，分開保存各班級與課次的詞語。
- [x] PRINT-FIX 修正 Chrome 練字紙多出空白頁，單頁與四頁練字紙均已回歸驗證。
- [x] V-03 驗證 30 抽 15、題目不足、種子重現、重開後重印與 Windows A4 PDF 列印。
- [x] M2 checkpoint `bba8c4e` 已建立，未納入候選教材與測試產物。
- [x] DATA-Backup 已驗證 30 筆詞語、原考卷、教學進度及習寫紀錄在清除網站資料後可還原。[備份與實機驗收](work/tickets/data-backup-and-device-qa.md)
- [ ] P-QA-01 實體紙本與 iPhone Safari 待驗，使用功能驗收班備份重現流程。
- [x] DB-01 Supabase migration 已在本機 PostgreSQL 驗證，家庭隔離與交易測試通過。
- [ ] DB-03R 專用 Supabase 開發環境已通過 migration、真實 Auth 工作階段、雙帳號 RLS 和兩個 Chrome 設定檔的同步出卷。六位數 Email 收碼與實機跨裝置同步待驗。[Supabase 同步工單](work/tickets/supabase-family-sync.md)
- [x] DB-03M 首次匯入可重試且保護既有雲端資料，習寫紀錄隨獨立 child ID 升級。不同課次的版本衝突已在真實 API 驗證，備份下載已在 Chrome 驗證。
- [ ] QA-DEVICE／M3-Closeout 待 iPhone Safari、Windows 紙本與真實雲端結果，再建立 checkpoint。
- [x] AUTH-07 Google 開發環境驗收通過。真實 Google 手動連結保留原家庭資料；iPhone 儲存第 8 課詞語後，Windows Chrome 同步並產生 15 題考卷與解答。原考卷也可重開。同 Email 自動連結的實測與正式發布審查另列於工單。[AUTH 工單](work/tickets/google-auth.md)
- [ ] DB-04 已合併離線佇列（#21 `abffba0`）、IndexedDB 與衝突處置（#22 `62585fe`）、家庭同步協調（#24 `ba32c29`）、多分頁鎖與應用整合（#25 `55a17b3`）。佇列、儲存、同步及 cloudStorage 測試通過；`offlineSync` 預設關閉，真實瀏覽器離線／重連、跨裝置與備份復原驗收待確認。
- [ ] V-05 多孩子共用班級詞庫、分開錯詞與優先出題已合併（#26 `2f1284a`），既有測試涵蓋孩子隔離、跨課複習與去重；孩子切換介面及實機同步驗收未確認。
- [ ] 國字／注音／混合測驗已合併（#27 `cf3c2df`），出題、備份相容性與批改測試通過；新增題型的瀏覽器列印、iPhone 與紙本驗收未確認。
- [ ] OCR 圈詞分割、黑藍印字與紅筆混合處理、右側題號配對已合併（#28 `f45968b6`），幾何及題號回歸測試通過；未據此宣稱真實圈詞作業或 iPhone 效能驗收完成。[實機驗收條件](work/tickets/data-backup-and-device-qa.md#ocr-01v-04-真實圈詞驗收)
- [ ] V-06 匯出／匯入已隨私人站來源 `b6e079e` 經 #17 整合。C334-S2 WI2 補測後，6 項分享單元與 8 項 Node VM DOM 接縫測試通過：選詞產生 JSON Blob、來源班級／版次／衝突預覽、確認後保存與模擬頁面重載、僅輸出所選詞條與教材欄位、不含原圖或孩子紀錄、錯檔／大小邊界／換檔競態／儲存失敗拒寫。本次未修改產品程式。DOM／下載／儲存使用 doubles；本機 Playwright／headless Chrome 啟動失敗，真實瀏覽器下載／選檔／確認／重開、iPhone Safari 與跨裝置交換仍待驗，不列完整完成。[驗收表與 Owner 清單](work/tickets/teacher-vocabulary-worksheets.md#v-06-匯出匯入驗收c334-s2-wi22026-11-27)
- [ ] EX-01 私人保存考卷：C334-S2/S3 WI3 已先建立[規格與 Owner 實機清單](work/tickets/ex-01-private-exam-save.md)，沿用 V-03 的自動保存快照、清單／重開、備份 v1 與家庭同步；本分支增加私人提示、空清單／份數及確認刪除。獨立審查發現 F1 本機跨分頁覆寫可恢復已刪考卷；2026-11-27 第 1 輪返修將詞庫更新、錯詞複習出卷與備份還原納入共用 Web Lock，鎖內重讀／比對，無鎖拒寫並顯示提示。新增 10 項回歸（原 8 項保留），全套 `node --test tests/*.test.mjs` 為 160 通過、0 失敗、0 跳過；F2 三個刪除突變及移除鎖皆被新測試捕獲。以上均使用 VM／儲存／RPC／鎖 doubles；未改 schema／RLS、相依或資料／備份格式。本機真實雙分頁清單已補入工單，Chrome／iPhone Safari、跨裝置／離線及返修後獨立複核仍待完成，未列完整驗收。
- 2026-11-29 EX-01 Option A：Owner 核准本機 `write_practice_vocabulary_v1` → `write_practice_vocabulary_v2` 單向切換。唯讀時先讀 v2，僅在 v2 不存在時讀 v1；首次成功修改／還原在 v2 exclusive Web Lock 內重讀並只寫 v2，不刪除或覆寫 v1。v2 建立後，未重載舊分頁直接寫 v1 不會恢復新版已刪考卷，舊分頁本機覆寫風險已有實體 key 隔離的技術緩解。雲端及 `backupSections.vocabulary` 仍為 v1，備份 JSON version 1、schema／migration／RLS 均不變。新增 8 項回歸，全套 `node --test tests/*.test.mjs` 為 **182 通過、0 失敗、0 跳過**（exit 0）；屬 Node／VM doubles 證據，iPhone Safari、真正同時點擊、原生確認視窗、真實雲端、混合版本實機部署切換、L2 獨立複核及正式發布仍未完成。未提交／推送或修改框架。
- 2026-11-27 在上述 main 基線執行 `node --test tests/*.test.mjs`，132 項通過、0 失敗。這是本次本機測試證據；GitHub PR 本文、checks 與 review 因網路限制未能取得，不推定各 PR 的歷史驗收或兩次獨立審查均已完成。
- PR #23（`a74c8e2`）實際更新框架指標、lock 與 receipt 至 `5073bcf2`；receipt 為 `partially_updated`，不能視為完整治理採用證明。

### Slice Backlog

| 階段 | Slice | 交付條件 |
| --- | --- | --- |
| M0 教材 | D-03R、D-04、D-05 | 個別裁決與授權證據齊備後，以獨立版本接入准用的 115 上資料，保留 113 版列印。 |
| M1 國字查詢 | F-00、F-01、F-02、F-03、F-04 | 本機 MVP 與 checkpoint 已完成；F-04 習寫入口恢復已整合，實機回歸待驗。分開輸出與教學進度，家長可設定教材、手動查詢並記錄孩子習寫。[國字學習查詢工單](work/tickets/2026-11-11-character-learning-lookup.md) |
| M2 老師詞庫與出卷 | V-01、V-02、PRINT-FIX、V-03 | 本機及 Windows 虛擬列印已有驗收，紙本待驗；#27 新題型已有自動測試，列印驗收未確認。私人班級詞庫、手動輸入與批次貼上、從確認的詞語抽題及輸出 A4 考卷與解答。[老師詞庫與出卷規格](work/tickets/teacher-vocabulary-worksheets.md) |
| M3 雲端同步 | DATA-Backup、DB-01～DB-03、DB-03R、DB-03M、QA-DEVICE、M3-Closeout、P-03、P-04 | 備份可還原，兩個真實帳號可驗證家庭隔離。同一帳號可從 iPhone 建詞到 Windows 出卷和列印紙本。 |
| Google 登入 MVP | AUTH-00、AUTH-01、AUTH-02、AUTH-03、AUTH-07 | 開發環境手動連結及 iPhone → Windows 出卷已有驗收；同 Email 自動連結與正式發布審查待辦。沿用 Supabase Auth 使用者 ID，驗證 Google 登入、既有帳號連結、家庭隔離及實機同步出卷。 |
| 登入擴充 | AUTH-04、AUTH-05、AUTH-06、AUTH-07 | LINE 先完成 Go／No-Go，Email OTP 備援可並行準備。每次啟用重新執行回歸。 |
| 離線同步 | DB-04 | #21／#22／#24／#25 已整合且自動測試通過，預設關閉；實機離線、重送、衝突及復原驗收待確認。IndexedDB 離線佇列、重送與衝突處理。 |
| 拍照辨識 | OCR-01、OCR-02、V-04 | 匯入實作與 #28 分割／題號修正已在 main，自動測試通過；真實圈詞與實機效能驗收未確認。原順序保留：雲端同步驗收後接入拍照及匯入。家長確認後走同一查詢引擎或詞庫。 |
| 詞語複習與交換 | V-05、V-06 | V-05 多孩子隔離已有自動測試，介面與實機驗收未確認。V-06 分享單元與 DOM 接縫共 14 項通過，真實瀏覽器及 iPhone／跨裝置交換待驗，見工單驗收表。優先抽錯詞、跨課複習及避免重複；匯出／匯入由家長自願分享同班詞庫。 |
| 照片與分享 | DB-05、DB-06 | 經同意的照片存入私有儲存區，詞庫由家長明確發起分享。 |
| M4 考卷 | EX-01、EX-02、EX-03、EX-04 | EX-01 規格與最小實作含 2026-11-29 Option A 本機 key 切換已有自動測試；實機與返修後獨立複核待驗，見 [EX-01 工單](work/tickets/ex-01-private-exam-save.md)。後續仍為人工校正題目、乾淨版 A4 重組，並將已確認的測驗結果寫回學習紀錄。 |

M1 驗收由家長確認課次、輸入詞語、查看教材收錄和推估教學狀態、記下不會寫的字，重開網站後仍可查看。驗收可使用本機比對一致的教材。D-04 授權與 D-05 公開教材接入獨立處理。

V-01～V-03 排在國字查詢 MVP 之後，先交付手動存詞、選課次抽題及列印考卷與解答，再接入 OCR。V-04 依賴共用 OCR。V-05、V-06 依賴詞庫基礎流程，可與完整考卷辨識分開驗收。

M2 凍結出卷功能。M3 依專用開發環境的 Auth、雙家庭權限測試、同帳號跨裝置出卷及紙本證據收尾。OCR-01／V-04 隨後以真實圈詞作業驗收辨識、人工確認及同步後出卷。

各 Slice 保留兩次獨立審查，分別確認實作和驗收證據。

## Decision Log

- 2026-11-29 WI-3 EX-01：Owner 明確核准 Option A（One-Way Local Storage Key Cutover v1 → v2），取代僅要求舊分頁重載的部署風險處置。本機儲存與鎖改用 v2，v2 尚不存在時透明讀取 legacy v1，首個成功寫入／還原才切換；v2 存在即永不回退 v1，包括空集合或損壞資料。legacy v1 保留但不再同步，舊分頁須重載才能操作 v2；雲端 key 與備份 v1 格式不變，不新增 schema／migration／RLS 或相依。Orchestrator 在 sandbox 外提交並安排 L2 獨立複核；此輪不提交／推送、不部署、不改框架。
- 2026-11-27 WI-3 F3 follow-up：Owner 決定 Web Locks 支援門檻僅適用於本機模式，本機不加入未加鎖的 fallback；一般雲端模式缺少 Web Locks 仍可寫入，由伺服器 expected-revision 檢查拒絕過期寫入。支援與否以執行時 API 偵測決定，詳見下方支援表與 [EX-01 工單](work/tickets/ex-01-private-exam-save.md)。本切片僅文件與驗證，發現產品缺陷即停止回報。
- 2026-11-11 採用 Git submodule 固定共用治理框架版本，既有專案事實沿用 `memory/` 中的文件。
- 2026-11-11 採用 owner 確認的低風險契約，依變更內容保留各工單的驗收要求。
- 2026-11-11 國字查詢分別呈現教材收錄、家長確認的教學進度與孩子的習寫表現。先驗證資料與手動查詢，再接入拍照辨識。
- 2026-11-11 老師指定詞語依班級、教材版本與課次獨立儲存。官方生字表與孩子學習紀錄各有自己的資料來源。
- 2026-11-11 採用 Supabase 作為已登入帳號的同步來源。首版保留既有本機模式，雲端寫入檢查版本。IndexedDB 離線能力、照片儲存與分享各自驗收。
- 2026-11-11 登入首版優先 Google。家庭歸屬沿用 Supabase Auth 使用者 ID。既有帳號透過 Supabase 身份連結保留原家庭，Email OTP 備援列入 AUTH-06。

## Known Risks

- [ ] **#39 交付前的跨分頁與還原風險（2026-12-13）**：9377494 同版兩頁可能同時顯示刪除成功卻遺失其中一筆變更。候選版首次成功寫入本機 v3 後隔離舊版寫入。舊版後續修改不自動匯回，切換前請關閉舊分頁。本機 v2 備份可還原家庭與批改，舊版或雲端 v1 備份未包含這些欄位。回退程式前另存 v2 備份並保留瀏覽器資料，舊版看不到 v3 新紀錄。詳見 [交付驗收](work/tickets/release-stabilization.md)。

- [x] **WI-3 F3 舊分頁本機覆寫風險已有技術緩解（2026-11-29，非發布驗收）**：Owner 核准的 Option A 已以 v2 儲存／鎖與 legacy v1 實體隔離。v2 建立後舊分頁無鎖寫 v1 被新版完全忽略，刪卷不復活；不依賴舊分頁參與鎖。尚未切換時仍透明讀取 v1，舊分頁須重載才能操作 v2，舊分頁後續 v1 修改不匯回。
- [ ] **EX-01 實機與正式發布仍待辦**：保留工單 2026-11-27 Windows Chrome S1–S4 既有結果；本輪未執行真實 Chrome／iPhone Safari、真正同時點擊、原生確認視窗、雲端模式或混合版本部署切換驗收。v2 key 隔離與無鎖拒寫的 Node doubles 證據不能代替上述實機結果、返修後 L2 獨立複核或正式發布核准。

- 2026-12-11 原工作目錄的 Codex Stop 已建立正式收尾檔，但缺少預留回執，R2 保留 `EARLY_HOLD_UNKNOWN`。Owner 選定 `codex/governance-runtime-20261211` 工作目錄繼續，原檔原位保留。新目錄的兩個原生工作階段均通過收尾及交接驗收。見[驗收紀錄](artifacts/evidence/native-codex/2026-12-11/README.md)及[日常收尾說明](governance/CODEX_NATIVE_WINDOWS.md)。

- Windows Chrome 自訂文字列印的空白頁已修復。iOS Safari 與實體印表機仍須驗證，見 [列印工單](work/tickets/2026-02-03-stabilize-print.md)。
- 更新課綱字表、筆順與字型時，須依各來源核對授權和署名。
- 115 上候選資料仍須處理跨來源差異及確認公開再散布條件。生字欄位和詞語欄位有不同用途，看注音填國字需要核對語境下的讀音。
- 作業、考卷照片與老師詞庫預設為私人。分享前需由家長確認內容及接收對象，辨識成功本身不提供教材再散布授權。
- Supabase 開發專案的 Free 預設寄信服務不接受自訂驗證碼範本。Email 收碼驗收等候該專案的自訂 SMTP。
- Google Provider 已於 2026-11-12 啟用，手動身份連結及 iPhone → Windows 同步出卷已有工單證據；同 Email 自動連結未實測，正式發布仍需 Owner review。[AUTH 工單](work/tickets/google-auth.md)
- 離線同步僅明確啟用且有 IndexedDB／Web Locks 時走新路徑；目前測試使用注入的儲存、鎖與雲端介面，不能取代真實瀏覽器多分頁、離線重連或跨裝置驗收。新增出卷題型與 OCR 修正也仍須各自的實機／輸出證據。
- #23 receipt 僅記錄 `partially_updated`，不能視為完整治理採用證明；本次治理漂移檢查通過，2026-11-27 integrator 已在此 checkout 安裝 pre-commit／pre-push hooks 與 framework-root 設定，無 tracked-file 變更；本次重跑 hook validator 通過（exit 0，無 errors／warnings）。其他 clone 仍可能未安裝 hooks，初始導入與本次驗證不代表所有 clone 均已安裝。
- 舊 Draft PR #10／#11 的來源均已由 #17 納入 main；依 Owner 提供的 PR 資訊，base 為 `codex/ux-review`，非 main。即時 PR 狀態與驗收討論未能連線核對，保留／關閉由 Owner 決定，不以來源已整合推定草稿已關閉或實機 QA 已完成。

### Web Locks 支援門檻（Owner 2026-11-27 核准）

| 環境 | 行為 |
| --- | --- |
| HTTPS + 支援 Web Locks 的瀏覽器 | 正常讀寫 |
| localhost / 127.0.0.1 | 正常讀寫（本機模式仍須 Web Locks；一般雲端寫入由伺服器 revision 檢查保護） |
| iOS Safari 15.4+ | 支援，仍由執行時 API 偵測決定 |
| iOS Safari ≤15.3 | 本機模式唯讀並顯示明確提示，保留備份下載；一般雲端模式仍可寫入，伺服器 revision 檢查拒絕過期寫入 |
| 區域網路 HTTP 或缺少 Web Locks | 本機模式唯讀並顯示明確提示；一般雲端模式仍可寫入，伺服器 revision 檢查拒絕過期寫入 |
| `file://` | 不支援／不作保證 |

無 Web Locks 時，本機模式仍須可讀資料、開啟考卷及下載備份；所有本機寫入須有可見拒寫提示，且原資料不變。本機不加入未加鎖的 fallback；一般雲端模式只透過既有 expected-revision RPC 寫入，版本衝突顯示提示，不回落到本機保存。

DB-04 離線同步預設關閉；頁面入口須明確啟用且 IndexedDB／Web Locks 均可用才啟動離線佇列。缺少能力時改走一般雲端路徑，連線寫入仍受 revision 檢查保護，但不提供離線暫存／重送。直接以 `requireLocks: true` 開啟離線儲存而缺少 Web Locks 時，會拒絕初始化。

## Anti-Goals

- M2 專注私人班級詞庫、看注音寫國字出卷與列印。正式教材接入、拍照、同步、PWA 與考卷重製依各自階段驗收。
