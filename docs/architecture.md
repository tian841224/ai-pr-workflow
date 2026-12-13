---
doc_type: architecture
description: PR 自動化的入口、程式分層與維護位置
---
# AI PR Workflow

從[流程圖](../README.md#pr-自動化流程圖)查看 PR 的處理路徑。要對照 GitHub Actions 的執行紀錄，請參閱[各階段的工作名稱與執行條件](flows/pr.md#steps)。

## Layers

- 呼叫端選擇 PR 事件、分支、權限、驗證指令和機密。
- 共用 workflow 取用同一提交的工具，負責工作排程、權限隔離與 GitHub 寫入。
- 兩個複合動作在 YAML 內執行 JavaScript。審查和修正呼叫 Claude，報告判讀與 Issue 內容組合不呼叫模型。

## Layout

- [使用端範本](../examples/ai-pr.yml)是唯一要複製的檔案。它接收 PR 事件，將儲存庫變數與指定的機密傳給共用工作流程。
- [共用工作流程](../.github/workflows/pr.yml)分開處理審查、修正、驗證、推送、開單、合併與分支清理，以工作權限和內容摘要限制各步驟的操作。
- `actions/claude/action.yml` 組合提示詞，呼叫模型，限制檔案操作與提交訊息。
- `actions/report/action.yml` 核對版本、提交、五級數量和發現狀態，計算重複問題並產生修正清單或 Issue 內容。它在 runner 暫存目錄下載固定版本的 YAML 解析器，核對 SHA-512 後使用。
- `prompts/` 存放審查、分級和修正的 Markdown。
- `.github/workflows/ci.yml` 與 `tests/` 只供此儲存庫維護使用，使用端不必安裝其相依套件。

## Placement rules

共用動作與提示詞一律取自執行工作流程的提交，與 PR 原始碼放在不同目錄。特定專案的規範由目標分支提供。允許及排除的路徑、驗證指令與分支由呼叫端指定。五級名稱或自動化門檻變更時，同步調整判準、報告判讀和使用說明。

## Documents

<!-- agent-workflow:doc-index:start -->
- [PR 自動化](flows/pr.md)：從 PR 審查、修正和開單到合併與分支清理的條件和失敗復原（covers: .github/workflows/pr.yml, actions/, prompts/, examples/, tests/）
<!-- agent-workflow:doc-index:end -->

## Unverified

GitHub 託管環境與實際模型帳號需要另行驗證。
