# Windows 原生 Codex 收尾

原本的 Windows 原生 Codex 驗收基線為 consumer `5eb3432050d562628a6cd42f3d79dc1f30ebc94a` 與 framework `fe39ff48f43ba53a2a9cd6a38f433683df3217a7`。2026-12-13 的[本輪 A/B 證據](../artifacts/evidence/native-codex/2026-12-13-fe39ff48/README.md)涵蓋兩次獨立原生 SessionStart、Stop 回執、正式收尾、所有權釋放及 B 對 A 交接的讀回。A 寫入每日記錄，B 依框架去重沿用 A 的記錄。證據限於所列工作目錄、版本及兩次工作階段。套件測試核對快照及雜湊，不能取代原生驗收，也不代表其他環境、未來工作階段或全面強制執行均已驗證。

先前 consumer `45e469bb4a5e201b9da7e0b29126cd44cd324732` 與 framework `4b3db29f45b22d969a411e017a12af7fe7e9dcd4` 的[歷史 A/B 證據](../artifacts/evidence/native-codex/2026-12-13-4b3db29f/README.md)保留供查閱。

2026-12-11 的[原生驗收](../artifacts/evidence/native-codex/2026-12-11/README.md)保留供查閱。

## 接續、嚴格驗收與中斷處理

[2026-12-13 原生實驗](../artifacts/evidence/native-codex/2026-12-13-nlc/README.md)在兩份隔離副本驗證了無提示接續、相同原生 ID 復原及同 SHA 分支切換。信任只涵蓋獲准的工作目錄與 Hook 定義。使用原生介面確認兩個 Hook 後，從框架目錄執行 `python -B -m governance_tools.codex_hook_trust_status --repo .. --json`，分開確認 SessionStart 和 Stop 均為 installed_trusted。記憶傳遞須由各副本自願啟用。沒有設定本機開關時，經核准也可以只對單一 CLI 子程序設定 `AI_GOVERNANCE_ENABLE_MEMORY_DELIVERY=1`。

接續時以目前 Owner 核准範圍為限。若原生啟動提供 WORKING_STATE_DATA，先確認來源為 canonical_closeout，核對所引專案內收尾檔的 SHA-256，再比對最新任務與已完成項目。不要把上一輪的文字當成本輪的合併或發布授權。若引文缺失、過期或不符，保留狀態並採用一般專案讀取流程。

本專案的嚴格驗收需要本次執行的測試結果。在隔離副本根目錄，於準備收尾前執行下列命令。測試或匯入失敗都須先核對原因。這批測試包含無效輸入、邊界及失敗路徑，僅適用本輪治理驗收。

```powershell
python -B -X utf8 -m pytest -p no:cacheprovider -q tests/test_native_adoption.py tests/test_curriculum_publication.py artifacts/evidence/native-codex/2026-12-11/test_native_summary.py --junitxml=artifacts/runtime/nlc-results.xml
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
python -B -X utf8 ai-governance-framework/governance_tools/test_result_ingestor.py --kind junit-xml --file artifacts/runtime/nlc-results.xml --out artifacts/runtime/test-results/latest.json
if ($LASTEXITCODE -ne 0) { throw "Test evidence rejected" }
```

若已得 PREPARED 後原生 CLI 意外終止，先查看 closeout_status 及該次候選檔、所有權與完成標記。只有在同一副本、原生 ID、世代、候選檔雜湊吻合，仍是 OWNED 且沒有收尾完成或回執時，才考慮 `codex exec resume <原生ID>`，依原授權確認該工作階段結束，交由原生 Stop 收尾。不要改用最新工作階段、重做準備或自行重設 HOLD。若已產生回執或處於 HOLD，依框架復原手冊判定。

在後續工作階段從同一副本根目錄執行 `python -B scripts/check_native_release.py <原生ID> <世代>`。工具唯讀，檢查指定回執與候選檔綁定、正式收尾、完成標記及 hook_outcome。退出碼 0 只代表該組證據符合檢查條件。記憶是否正確讀回、是否重做、真實信任是否持久，須另依原生觀察判定。

## 2026-12-13 e63db109 歷史驗收

[該次 A/B 驗收證據](../artifacts/evidence/native-codex/2026-12-13/README.md)使用獨立 primary 工作目錄，framework gitlink 為 `e63db109`。驗收使用 Codex CLI 0.177.1，兩個原生 hooks 的信任狀態均已確認。信任依工作目錄分開管理，啟動後可用 `/hooks` 檢查目前目錄的狀態。

從新的 Windows 終端機啟動，可避免承接桌面程序的工作階段身分與 Git 環境覆寫：

```powershell
Set-Location -LiteralPath (Join-Path $HOME '.codex\worktrees\cwp-f7-e63db109\chinese-writing-practice')
codex --no-daemon
```

2026-12-11 的歷史驗收使用 `cwp-ab-1211/chinese-writing-practice`，保留其紀錄供查閱。兩次新驗收的 recovery probe 為 `UNKNOWN/REQUEST_MISSING`，應與另行驗證的回執及所有權釋放分開判讀。

一般開發先看 [PLAN](../PLAN.md) 與[目前任務](../memory/01_active_task.md)。需要交接時，再讀每日紀錄及對應的 `artifacts/runtime/closeouts/<session-id>.json`。同一天的每日紀錄可能去重，每次正式收尾仍有自己的回執。

## 正式收尾

遵循 [AGENTS.md](../AGENTS.md) 的 Formal Closeout on Request。Owner 明確要求結束工作階段時，用該原生工作階段的 `CODEX_THREAD_ID` 核對 SessionStart 識別檔與 schema 1.1 信封。準備輸入時，`work_summary` 應包含實際檔名，`checks_run` 應包含真正執行的指令與結果。要在下次從每日記憶找回的工作目的和交接事項，請清楚寫進 `task_intent`。尚待處理的風險放在 `open_risks`。詳見[框架 wrap-up 說明](../ai-governance-framework/.agents/skills/wrap-up/SKILL.md)。

正常環境可從框架目錄直接執行 `governance_tools/prepare_closeout_candidate.py`。本次使用的 Windows 沙箱帳號與簽出檔案的擁有者不同。如果 Git 拒絕這兩個已確認信任的路徑，可在原生工作階段自己的 shell 使用下例。它只為該子程序指定兩個 Git 路徑，使用者設定、檔案擁有者與 Codex hook 信任均維持原樣。從桌面啟動獨立 CLI 時，請使用新終端機的環境，以免承接上一個工作階段的身分或 Git 設定。

從專案根目錄執行，將最後一行的路徑換成這個工作階段已寫好的 UTF-8 JSON。這個輔助準備步驟僅用於 Owner 另行明確要求結束目前工作階段，並已授權正式收尾的情況。

```powershell
$prepare = @'
import json, os, subprocess, sys, tempfile
from pathlib import Path
repo = Path.cwd().resolve()
framework = repo / "ai-governance-framework"
runtime = repo / "artifacts/runtime"
sid = os.environ["CODEX_THREAD_ID"]
pointer = json.loads((runtime / ".current-session-id").read_text(encoding="utf-8-sig"))
if pointer.get("session_id") != sid:
    raise SystemExit("Native session ID differs from SessionStart.")
envelope = json.loads((runtime / "sessions" / sid / "session-envelope.json").read_text(encoding="utf-8-sig"))
if (envelope.get("session_id"), envelope.get("provider"), envelope.get("schema_version")) != (sid, "codex", "1.1"):
    raise SystemExit("Unqualified Codex session.")
env = {k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
input_file = Path(sys.argv[1]).resolve(strict=True)
with tempfile.TemporaryDirectory() as temp:
    env["HOME"] = temp
    config = str(Path(temp) / ".gitconfig")
    subprocess.run(["git", "config", "--file", config, "core.longpaths", "true"], env=env, check=True)
    for worktree in (repo, framework):
        subprocess.run(["git", "config", "--file", config, "--add", "safe.directory", worktree.as_posix()], env=env, check=True)
    result = subprocess.run([sys.executable, "-B", str(framework / "governance_tools/prepare_closeout_candidate.py"),
        "--consumer-root", str(repo), "--framework-root", str(framework), "--session-id", sid,
        "--input", str(input_file)], cwd=framework, env=env)
raise SystemExit(result.returncode)
'@
$prepare | python -X utf8 -B - 'artifacts/runtime/my-closeout-input.json'
```

收到 `PREPARED` 後結束該原生回合，由 Stop 接手。後續工作階段可檢查 `artifacts/runtime/closeout-receipts/` 裡相符的回執及 `artifacts/runtime/shared-closeout/releases/` 裡相符的 generation。驗收時核對 `trigger_mode=native_hook`、退出碼 0、正式收尾 `valid`、`hook_outcome.ok=true`、`gate_blocked=false`、記憶寫入結果與所有權 `RELEASED`。

若回執缺失，可從框架目錄用 `python -B -m governance_tools.closeout_status --consumer-root <專案絕對路徑> --session-id <本次原生ID>` 查閱狀態。遇到 `EARLY_HOLD_UNKNOWN` 時保留證據，依[官方復原條件](../ai-governance-framework/docs/governance/shared-closeout-ownership.md)處理。

### PR #38 複核補充

每個副本都有自己的 Hook 信任與記憶傳遞設定。先在該副本的框架目錄執行 `python -B -m governance_tools.adoption_doctor --repo .. --framework-root . --hooks --json`。檢查 `hook_diagnostics.memory_delivery_enabled` 及來源是否包含 Codex；另用原生 hooks/list 驗證 SessionStart、Stop 的信任狀態。靜態診斷出現 UNKNOWN 時，對照實際 SessionStart 身分、第一個工具前的投遞內容、正式收尾及釋放回執，不能單靠是否安裝下結論。

`scripts/check_native_release.py` 是本專案針對記憶驗收的唯讀查核。它需要本機保留該次的 Git 歷史及原始 runtime 檔案。可在同一工作階段新增提交，啟動 HEAD 必須是收尾提交本身或其祖先。工具比對收尾提交的 gitlink、註冊檔、lock 與政策，以及同一 session 的候選、正式收尾和記憶結果。缺檔、證據不符或 Gate 被擋時，不應重跑已消費的收尾來重造證據。若需要後續驗收，建立新的獨立測試工作階段。

[獨立複核](../artifacts/evidence/native-codex/2026-12-13-nlc/README.md)確認本機三個指定副本的狀態。跨版本結果只涵蓋 Hook 定義相同的兩個版本。更換路徑、變更 Hook 定義或使用新的原生環境時，仍須遵循平台信任流程。
