# AI PR Workflow

讓 GitHub.com 專案共用 Claude PR 審查、自動修正、Issue 追蹤、自動合併和分支清理。呼叫端只需一份 YAML。工具在 runner 執行，專案本身可以使用任何語言。

## 快速開始

1. 選擇下方範例，使用 `tian841224/ai-pr-workflow/.github/workflows/pr.yml@v1`。需要鎖定版本時，請把 `v1` 換成完整的提交 SHA。
2. 在使用端把下方任一份範例複製到 `.github/workflows/ai-pr.yml`。修改 `branches` 以符合要審查的目標分支。
3. 在使用端的 **Settings → Secrets and variables → Actions** 加入 `ANTHROPIC_API_KEY`。先用僅審查範例送一支小 PR，確認有繁中留言。再推送一次，確認有追蹤上一版的結果。
4. 要啟用寫入功能時，先完成下方設定，再改用完整範例。避免與同一專案既有的審查、自動合併或刪分支流程重複執行。

| 範例 | 用途 |
|---|---|
| [僅審查](examples/review.yml) | 預設只審查與留言，無須 GitHub App |
| [Node.js](examples/node.yml) | 完整流程，以 `npm ci` 和 `npm test` 驗證 |
| [Go](examples/go.yml) | 完整流程，以 `go build`、`go vet` 和 `go test` 驗證 |

共用版本與工具取自同一提交。若共用儲存庫是私有的，須允許使用端呼叫，並在呼叫端的 `secrets` 加上 `WORKFLOW_READ_TOKEN: ${{ secrets.WORKFLOW_READ_TOKEN }}`，提供只可讀取共用儲存庫內容的憑證。公開的共用儲存庫不需要這項設定。適用 GitHub.com，參見 [GitHub 共用工作流程](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)與 [job 欄位](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context)。

## 啟用自動化

- **授權範圍**　只有同一儲存庫的 OWNER、MEMBER、COLLABORATOR 可觸發審查，略過 Dependabot。自動修正、開單與合併再限制為一位作者和一個目標分支。組織儲存庫務必設定 `automation_author` 為實際 GitHub 帳號。
- **修正與合併**　在使用端安裝 GitHub App。修正需要 Contents 寫入，合併另需 Pull requests 寫入。將 App ID 和 PEM 私鑰分別存成 `AUTOFIX_APP_ID`、`AUTOFIX_APP_PRIVATE_KEY`。App 身分推送可觸發下一輪 CI。使用端需要允許 App 推送短期分支。
- **開單與合併**　啟用 Issues，在目標分支設定必要檢查。不要把等待必要檢查的工作或依賴它的工作也設為必要檢查。自動合併另須啟用 Allow auto-merge 和 merge commits。流程會在審查前停用先前的自動合併。
- **分支清理**　事件需包含 `closed`。啟用前先列出所有應保留的長期分支，並檢查 GitHub 自己的自動刪除分支設定。這項功能與 PR 作者、是否透過本工具合併無關。
- **費用與資料**　差異、規範、前一份報告和修正工具讀到的專案內容可能送交 Anthropic。請先確認資料可提供給該服務，設定用量上限。寫入清單不限制讀取。不同問題可持續觸發新一輪修正。
- **權限**　範例在呼叫端宣告共用流程各工作所需的權限上限，每項工作另行縮減。只有審查時會執行分流、審查與留言。限制可修改呼叫端 workflow 的人員，保護規範檔和分支。勿將機密寫在輸入或驗證指令中。

## 參數

| 參數 | 預設值與作用 |
|---|---|
| `automation_branch`、`automation_author` | 儲存庫預設分支、擁有者 |
| `model` | 沿用 `claude-sonnet-5-5`，可指定帳號可用且支援目前 API 請求格式的模型 |
| `rules_file` | 自動讀取目標提交的 `AGENTS.md`，缺檔仍審查。若指定路徑則必須存在 |
| `exclude` | 預設無排除，每行一個 Git glob，只影響審查差異 |
| `autofix` | 預設關閉。開啟時須設定 `write_dirs` 和 `verify` |
| `write_dirs` | 以逗號分隔的相對目錄，如 `src,tests`。不可寫根目錄、隱藏路徑、sqlcgen 或 agent 規則檔 |
| `verify` | 在獨立 Ubuntu runner 的專案根目錄執行 Bash，可包含安裝工具與測試指令。須能在沒有私鑰的環境完成 |
| `track_issues` | 預設關閉。必要檢查通過後，逐筆追蹤尚未解決的 Low 與 Suggestion |
| `auto_merge` | 預設關閉，必須搭配 `track_issues` |
| `delete_branch` | 預設關閉。只刪除同儲存庫已合併且提交未變的來源分支 |
| `protected_branches` | 預設 `main,master,develop,demo`。以逗號分隔完整名稱，指定時取代預設清單。預設分支、PR 目標分支和自動化目標分支一律保留 |

## 驗證與停用

使用一次性分支確認修正推送後會重新審查、Issue 重跑不重複建立、合併後只清除該分支。停用前取消進行中的工作和已排定的自動合併，再關閉使用端 workflow 或切回前一個 SHA。已推送的提交與已開的 Issue 需要另外處理。誤刪分支時可依合併 PR 的來源 SHA 重建。

本機檢查見 [CI](.github/workflows/ci.yml)，需要 Go、Bash、Python 及 PyYAML、jq、Node.js 和 npm。Windows 請將 Git Bash 的 bin 放在 PATH 前端，並提供 jq.exe。完整測試包含 Linux 的符號連結與換行檔名案例。

[架構](docs/architecture.md) · [處理流程與失敗復原](docs/flows/pr.md)
