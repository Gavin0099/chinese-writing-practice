# 版本穩定與交付

私人站部署版本以本機封存清單追溯。當時由 Wrangler 上傳，部署紀錄沒有 Git commit 註記。整合分支首個提交是事後重建的應用程式來源。實際部署的雲端設定由環境另外提供。

## #39 第二批候選範圍

在第一批 2f3c9d0 的輸出修復上，補齊本機 v3 分頁隔離、v2 家庭備份與 v1 相容、批改時的孩子核對、重開後離線重送。對應 [備份操作](data-backup-and-device-qa.md) 與 [集中實機驗收](product39-device-check.md)。雲端契約維持 v1。只在遠端版本正好加一，而且三個資料區塊與原送出內容相符時確認同步，無法證明是哪個請求所寫。其他衝突保留草稿。

測試使用 node --test tests/*.test.mjs 及 python tests/product_chrome.py。加上 --storage-only 可略過依賴外部 CDN 的 PDF 測試。瀏覽器測試使用隔離資料與受控伺服器回應。新舊版混用、儲存配額、兩位孩子、並行選擇與批改、遺失回應及衝突是獨立案例。

回退時先另存 v2 備份，保留原瀏覽器資料，核對上版私人站部署識別，再按原發布程序切換。舊程式無法讀 v3，不能用舊版畫面推定新版資料已消失。保留 v3 以供修復版讀取。恢復服務後核對訪客、登入、出卷與批改。禁止把舊儲存區直接蓋回 v3。

## 2026-12-13　#39 第一批 2f3c9d0 驗收（歷史）

基線為 main 的 9377494。兩個 Pages 入口的 script.js、exam.mjs、vocabularyData.mjs 與基線相同，受保護 Worker 只取得重新導向，私人站完整版本待確認。以下修正在獨立工作目錄，尚未部署。

| 路徑 | Windows Chrome 158 與合成測試結果 | 尚待驗證 |
| --- | --- | --- |
| P01～02 練習、查詢 | 更改文字、課次或格線後撤下舊輸出，轉檔中修改也不再下載舊卷。方格、米字、田字及 375、820 px 預覽已檢查。補回「木」四筆後共 3,017 字。查詢、兩次習寫狀態、重開與選課出卷可接續。 | iPhone Safari、黑白 A4 實印。仍有舊教材字未收錄筆順。 |
| P03～04 私人考卷 | 合成班級以種子 39001 抽 15 題，國字、注音、混合均有孩子卷與答案。校正刪題後重開 14 題，兩頁逐頁轉圖一致。舊校正拒寫，v1 讀取與首寫切換、無鎖拒寫已檢查。 | 同版刪兩卷基線 15 次都遺失一筆，候選 15 次均保留兩次操作。可見的新舊佇列兩種順序各 10 次拒寫後重試成功。無法阻止檢查後才進入的舊版，部署前須處理版本切換。 |
| P05～07 家庭、離線與交換 | 受控雲端回應下，快速恢復連線能依排程補送，衝突保留。離線預設不變。合成雙孩子錯詞分開，跨課複習與匯入衝突預覽後可重開。還原前後均指出備份不含孩子清單、批改與錯題。 | 真實 Google 自動連結、雙家庭隔離、跨裝置重印與手機詞庫交換。 |
| P08～11 交付 | 保留既有產品階段與教材隔離。 | 需凍結版本、獨立複核及私人站驗收。EX-03/04、OCR 依原相依順序，八筆教材差異未解禁。 |

重跑：安裝 Python Playwright 及 Chrome 後，執行 python tests/product_chrome.py。腳本在隨機 loopback 埠使用新瀏覽器資料，需能存取既有 CDN。另依下節執行 Node 回歸。人工檢查用隔離瀏覽器，先儲存三份私人考卷，兩分頁各刪一份後重載，應只剩第三份。用舊頁時若顯示未寫入，保留原操作內容，關掉舊頁後重載再試。切勿用真實家庭資料測試覆蓋還原。

## 從乾淨工作目錄驗證

1. 使用 Node.js 22 或以上執行 `node --test tests/*.test.mjs`。
2. 執行 `python scripts/preview.py`，在同一個 loopback origin 開啟 `/index.html?local=1`。首頁、自訂練習、詞庫、考卷、錯題複習和國字查詢皆可在本機使用。
3. 依 [Supabase 本機驗收方法](supabase-family-sync.md#本機驗收方法) 使用 CLI 3.1.0，並按 `supabase/migrations/` 的時間順序建立資料庫。在獨立測試資料庫執行 `psql -v ON_ERROR_STOP=1 -f scripts/test-family-sync.sql` 和 `psql -v ON_ERROR_STOP=1 -f scripts/test-review-sync.sql`。兩個腳本使用合成帳號並在交易結束時回滾。這次 SQL 驗收使用全新 PostgreSQL 18.4 及合成 Auth fixture。
4. 需要驗證 Google 登入及 OCR 時，由授權操作者在獨立測試環境的 `cloudConfig.mjs` 提供瀏覽器 publishable 設定、設定 Google callback，並以 `photoImport: true` 開啟匯入。模型組裝方式見下節。雲端測試使用獨立測試帳號與合成樣本。

## 重建裝置端 OCR 資產

從 [RapidOCR v3.10.0](https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv5/rec/ch_PP-OCRv5_rec_mobile.onnx) 下載模型。組裝腳本會驗證 SHA-256 `5825fc7ebf84ae7a412be049820b4d86d77620f204a041697b0494669b1742c5`。

```powershell
python -m pip install onnxruntime==1.31.1
npm install --prefix <dependency-directory> --save-exact onnxruntime-web@1.22.0
python scripts/prepare-photo-ocr-assets.py <model.onnx> <dependency-directory>/node_modules/onnxruntime-web photo-ocr-assets
```

把 [ONNX Runtime MIT License](https://raw.githubusercontent.com/microsoft/onnxruntime/v1.22.0/LICENSE) 與 [PaddleOCR Apache-2.0 License](https://raw.githubusercontent.com/PaddlePaddle/PaddleOCR/dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf/LICENSE) 放到資產目錄，名稱為 `onnxruntime-license.txt` 和 `paddleocr-license.txt`。模型、字表和 WASM 由測試環境組裝。兩份授權檔的雜湊如下。

| 檔案 | SHA-256 |
| --- | --- |
| `onnxruntime-license.txt` | `2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c` |
| `paddleocr-license.txt` | `3840c5c0c61c294264d2dd77b8777be6ddd90121ef4e0e64abcd22edea581d6e` |

## 交付界線

整合 Draft PR 供審查。PDF 裁切修正另走獨立分支。私人試用的驗收證據包含本機與雲端功能回歸，iPhone Safari 備份還原及實體紙本須另記實機結果。公開發布另需教材公開授權、公開環境設定、家庭資料隱私檢核及回滾方案。

私人站 v18 可備份與還原單字習寫紀錄，國字查詢的查看及編輯入口暫停。F-04 在整合草稿恢復「查看習寫紀錄」及逐字編輯，沿用原備份與雲端同步格式。

F-04 回歸以合成 v1 備份驗證「天」的兩筆舊紀錄、修改後重開，以及詞語批改和單字習寫同時顯示。Chrome 和 iPhone 尺寸 WebKit 均驗證本機配額不足及資料格式異常時不覆寫。模擬雲端驗證成功儲存、409 回復與下載未同步備份。私人站新版本與實機 iPhone 尚待驗證。
