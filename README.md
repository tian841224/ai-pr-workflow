# AI PR Workflow

讓 GitHub.com 專案共用 Claude PR 審查、自動修正、Issue 追蹤、自動合併和分支清理。各專案只要複製一份 YAML，提示詞與工具會由工作流程自動取得。

## 快速開始

1. 複製 [examples/ai-pr.yml](examples/ai-pr.yml) 到使用端的 `.github/workflows/ai-pr.yml`。使用端只需這個檔案。範本引用 `tian841224/ai-pr-workflow/.github/workflows/pr.yml@v1`，也可以鎖定已發布的完整提交 SHA。
2. 在使用端的 **Settings → Secrets and variables → Actions → Secrets** 設定 `ANTHROPIC_API_KEY`。若已有組織共用金鑰，確認這個儲存庫有使用權限。
3. 從同一儲存庫的分支送出 PR。預設會審查並以繁體中文留言，再次推送會追蹤前次發現。預設不會改檔、開單、合併或刪分支。

工作流程在 GitHub.com 的 Ubuntu runner 執行。使用端不必增加套件或建置檔。自動修正後需要哪些工具、服務及檢查，交由使用端的驗證指令決定。

## PR 自動化流程圖

預設流程在 Claude 留言後結束。下圖以符合[授權條件](#權限與使用條件)的非草稿 PR 為例，示範開啟[所有自動化功能](#用儲存庫變數啟用功能)後的處理方式。

```mermaid
flowchart TD
    PR["建立、重開、更新 PR 或轉為待審查"] --> Review["Claude 審查差異、追蹤舊問題並留言"]
    Review --> Verdict{"審查結果"}
    Verdict -->|needs_changes| Retry{"同一問題連續四筆提交都未解決？"}
    Retry -->|否| Fix["產生修正並執行專案驗證"]
    Fix -->|驗證通過| Push["推送修正"]
    Push -->|新提交| Review
    Retry -->|是| Human["標記 needs-human，通知作者處理"]
    Fix -->|修正或驗證失敗| Human
    Push -->|推送失敗| Human

    Verdict -->|unknown| Stop["停止本輪自動化"]
    Verdict -->|pass| Checks["等待必要檢查"]
    Checks -->|失敗| Stop
    Checks -->|通過| Issues["為未追蹤的 Low 和 Suggestion 逐項開單"]
    Issues -->|開單失敗| Stop
    Issues -->|已完成或無須開單| Merge["核對提交與報告，啟用自動合併"]
    Merge -. PR 合併後 .-> Cleanup{"來源分支可刪除？"}
    Cleanup -->|是| Delete["刪除來源分支"]
    Cleanup -->|否| Keep["保留來源分支"]
```

判定是否轉交人工時，工作流程會比對問題編號、檔案和等級。同一筆提交重跑多次，只採用最後一份報告。若 PR 被標記為 `needs-human`，請參閱[如何恢復自動化](docs/flows/pr.md#failure-modes)。

**分支清理獨立觸發**，手動合併也適用。只有同一儲存庫的來源分支不在保留清單內，且仍指向合併時的來源提交，才會刪除。直接關閉未合併的 PR 會保留分支。

## PR 審查分級

**只要還有一項未解決的 Critical、High 或 Medium，審查就不通過。** Low 和 Suggestion 不影響審查是否通過。預設只審查及留言，以下自動化動作需另行啟用。

| 等級 | 判準與例子 | 自動處理 |
|---|---|---|
| **Critical（必修）** | 存取控制失效、機密外洩、資料永久損壞或違反核心規則 | 阻擋自動合併，列入修正 |
| **High（應修）** | 特定條件下結果錯誤，例如重試造成重複寫入 | 阻擋自動合併，列入修正 |
| **Medium（建議修）** | 契約、測試或架構有缺口，例如測試移除了關鍵斷言 | 阻擋自動合併，列入修正 |
| **Low（可選）** | 現有程式有維護問題，例如命名不清或重複邏輯 | 可順帶修正，未解決則逐項開 Issue |
| **Suggestion（純建議）** | 目前已符合需求，另有可考慮的設計或擴充方向 | 可順帶修正，未解決則逐項開 Issue |

例如，一支 PR 有一項 Medium 和兩項 Low。啟用自動修正後，會處理 Medium，並可一併修正 Low。若重審只剩一項 Low，就能通過審查。啟用自動合併時，還要等必要檢查通過並為該項 Low 建立 Issue。開單失敗會暫停自動合併。

[完整五級判準](prompts/severity.md)會直接提供給 Claude，首審和重審都使用同一份內容。可透過 `AGENTS.md` 或 `rules_file` 補充專案規範。詳見[判定結果與後續處理](docs/flows/pr.md#審查結果與後續處理)。

## 用儲存庫變數啟用功能

在 **Settings → Secrets and variables → Actions → Variables** 設定下列變數即可沿用同一份範本。所有開關留空時都關閉，填入 `true` 才會啟用。

| 功能 | 開關 | 需要的設定 |
|---|---|---|
| 自動修正 | `AI_PR_AUTOFIX` | GitHub App、可寫範圍與 `AI_PR_VERIFY` |
| 逐項開單 | `AI_PR_TRACK_ISSUES` | 啟用 Issues 並設定必要檢查 |
| 自動合併 | `AI_PR_AUTO_MERGE` | 同時開啟逐項開單、設定 GitHub App 和自動合併 |
| 合併後刪分支 | `AI_PR_DELETE_BRANCH` | 先確認 `AI_PR_PROTECTED_BRANCHES` 已涵蓋所有長期分支 |

| 變數 | 用途 |
|---|---|
| `AI_PR_MODEL`、`AI_PR_RULES_FILE`、`AI_PR_EXCLUDE` | 選填的模型、規範檔及審查排除清單。格式見下方的參數說明 |
| `AI_PR_BRANCH`、`AI_PR_AUTHOR` | 可自動修正、開單和合併的目標分支與 PR 作者。預設為預設分支和儲存庫擁有者。組織儲存庫請填入實際帳號 |
| `AI_PR_WRITE_DIRS` | 可寫的相對目錄，例如 `src,tests`。可和個別檔名擇一或合併使用 |
| `AI_PR_WRITE_FILES` | 明確允許的個別檔案，例如根目錄的 `app.py`。不開放整個根目錄 |
| `AI_PR_PROTECTED_PATHS` | 排除檔案或目錄，例如 `src/generated,src/vendor`。優先於可寫清單 |
| `AI_PR_OPTIONAL_FIX_EXCLUDE` | 預設留空，照常順帶修正 Low 和 Suggestion。只有要略過特定路徑時才填寫，[每行一個樣式](#順帶修正的例外清單) |
| `AI_PR_VERIFY` | 在套用修正後執行的 Bash 指令，可分行安裝相依套件、建置和驗證。必須能在乾淨的 Ubuntu runner 執行，失敗時結束碼須為非零 |
| `AI_PR_PROTECTED_BRANCHES` | 預設 `main,master,develop,demo`。指定時取代預設清單。預設分支、目標分支與自動化分支一律保留 |

例如，程式都放在 `lib` 的專案可以設定 `AI_PR_WRITE_DIRS=lib`、`AI_PR_PROTECTED_PATHS=lib/generated`，並將 `AI_PR_VERIFY` 設為專案既有的 `make check`。另一個專案若只允許修改根目錄的 `index.js`，可只填 `AI_PR_WRITE_FILES=index.js`，驗證指令改用 `npm ci && npm test`。兩者都使用同一份範本。

## 權限與使用條件

- **授權範圍**　只有同一儲存庫的 OWNER、MEMBER、COLLABORATOR 可觸發審查，略過 Dependabot。自動修正、開單與合併再限制為一位作者和一個目標分支。
- **修正與合併**　在使用端安裝 GitHub App。修正需要 Contents 寫入，合併另需 Pull requests 寫入。將 App ID 和 PEM 私鑰分別存成 Actions Secrets 的 `AUTOFIX_APP_ID`、`AUTOFIX_APP_PRIVATE_KEY`。App 身分推送可觸發下一輪 CI。使用端需要允許 App 推送短期分支。
- **開單與合併**　啟用 Issues，在目標分支設定必要檢查。不要把等待必要檢查的工作或依賴它的工作也設為必要檢查。自動合併另須啟用 Allow auto-merge 和 merge commits。流程會在審查前停用先前的自動合併。
- **分支清理**　事件需包含 `closed`。啟用前先列出所有應保留的長期分支，並檢查 GitHub 自己的自動刪除分支設定。這項功能與 PR 作者、是否透過本工具合併無關。
- **費用與資料**　差異、規範、前一份報告和修正工具讀到的專案內容可能送交 Anthropic。請先確認資料可提供給該服務，設定用量上限。未固定模型時，單價會隨採用的 Sonnet 版本變動。寫入清單不限制讀取。不同問題可持續觸發新一輪修正。
- **權限**　範例在呼叫端宣告共用流程各工作所需的權限上限，每項工作另行縮減。只有審查時會執行分流、審查與留言。限制可修改呼叫端 workflow 的人員，保護規範檔和分支。勿將機密寫在輸入或驗證指令中。

## 直接設定 workflow 輸入

也可以在 `with` 直接填入 [pr.yml](.github/workflows/pr.yml) 的參數，沿用既有的 `automation_branch`、`automation_author`、`autofix`、`write_dirs`、`verify`、`track_issues`、`auto_merge`、`delete_branch` 和 `protected_branches`。另可指定下列選項。

| 參數 | 用途 |
|---|---|
| `write_files`、`protected_paths` | 個別允許的檔案與禁止寫入的路徑。若未指定，從使用端的 `AI_PR_WRITE_FILES` 與 `AI_PR_PROTECTED_PATHS` 讀取。以逗號分隔相對路徑。`write_files` 只接受個別檔案，`protected_paths` 也接受含 `*` 或 `**` 的 glob，例如 `**/generated/**` |
| `model` | 未指定時採用目前最新的 Sonnet，查詢失敗則使用 `claude-sonnet-5-6`。填入模型 ID 可固定版本，該模型須為帳號可用且支援目前的請求格式 |
| `review_max_tokens` | 審查輸出上限，預設 16,000。請依模型支援的上限調整，PR 留言仍限制在約 65,000 個字元 |
| `review_timeout_seconds` | 單次審查請求的逾時秒數，預設 1,200，接受 1 到 1,499 的整數 |
| `reset_on_review` | 預設關閉。開啟時，所有符合審查條件的 PR 都會[重設上一輪狀態](docs/flows/pr.md#steps)，不會擴大修正、開單或合併權限 |
| `rules_file` | 預設讀取目標提交的 `AGENTS.md`，缺檔仍審查。自行指定時檔案必須存在 |
| `exclude` | 每行一個 Git glob，只排除審查差異。限制修正範圍請使用可寫清單與保護清單 |
| `optional_fix_exclude` | 只從順帶修正清單排除符合路徑的 Low 和 Suggestion。未填時使用 `AI_PR_OPTIONAL_FIX_EXCLUDE` |

共用版本與工具取自同一提交。若共用儲存庫是私有的，須允許使用端呼叫，並在呼叫端的 `secrets` 加上 `WORKFLOW_READ_TOKEN: ${{ secrets.WORKFLOW_READ_TOKEN }}`，提供只可讀取共用儲存庫內容的憑證。公開的共用儲存庫不需要這項設定。適用 GitHub.com，參見 [GitHub 共用工作流程](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)與 [job 欄位](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context)。

## 順帶修正的例外清單

**預設不用設定。** 啟用自動修正後，只要有未解決的 Critical、High 或 Medium，就會按報告順序選出最多五項可寫的 Low 或 Suggestion 一起處理。只剩 Low 或 Suggestion 時，不會單獨啟動修正。

假設同一支 PR 有一項 Medium、一項 Low 和一項 Suggestion。若只想讓資料庫遷移檔和產生碼略過順帶修正，可在原本的 `with` 加入下列設定。

```yaml
optional_fix_exclude: |
  db/migrations/**
  **/generated/**
```

| 審查發現（假設路徑皆可寫） | 預設 | 套用上述設定 |
|---|---|---|
| `db/migrations/001.sql` 的 Medium | 列入修正 | 仍列入修正 |
| `src/app.js` 的 Low | 順帶修正 | 仍順帶修正 |
| `db/migrations/002.sql` 的 Suggestion | 順帶修正 | 略過，不占五項名額 |

每行一個相對於儲存庫根目錄的樣式。`*` 比對單層名稱，`?` 比對單一字元，單獨一層的 `**` 可跨零到多層目錄。以 `/` 結尾會涵蓋該目錄下的所有檔案。

略過的項目仍會出現在審查報告。若重審通過時仍未解決，啟用追蹤後會照常開 Issue。若要禁止所有等級修改某個檔案或目錄，請用 `protected_paths`。

## 變更與停用

若先前依賴內建的產生碼或資料庫目錄排除規則，請將需要保留的路徑列在 `protected_paths`。檢查專案特有的測試規則時，請把相應檢查納入 `verify`。詳見[自動化流程](docs/flows/pr.md)。

使用一次性分支確認修正推送後會重新審查、Issue 重跑不重複建立、合併後只清除該分支。停用前取消進行中的工作和已排定的自動合併，再關閉使用端 workflow 或切回前一個 SHA。已推送的提交與已開的 Issue 需要另外處理。誤刪分支時可依合併 PR 的來源 SHA 重建。

[架構](docs/architecture.md) · [處理流程與失敗復原](docs/flows/pr.md)
