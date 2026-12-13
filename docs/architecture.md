---
doc_type: architecture
description: PR 自動化的入口、程式分層與維護位置
---
# AI PR Workflow

## Layers

- 呼叫端選擇 PR 事件、分支、權限、驗證指令和機密。
- 共用 workflow 取用同一提交的工具，負責工作排程、權限隔離與 GitHub 寫入。
- Go 工具以檔案與標準輸入輸出交換資料。審查與修正可連線至 Claude，判讀與開單內容產生器只做本機運算。

## Layout

- `.github/workflows/` 放共用入口與本專案 CI。
- `scripts/` 包含 claudereview、reviewverdict、claudefix 與共用的 internal/reviewtext。
- `examples/` 放呼叫端設定。
- `tests/` 驗證工作流程與範例。

## Placement rules

報告欄位共用規則放在 reviewtext，工具行為測試與 Go 原始碼放在一起。文件、範例和測試資料使用通用情境，不引用其他業務專案的名稱或專屬規則。個別專案的檢查和可寫範圍由呼叫端指定。

## Documents

<!-- agent-workflow:doc-index:start -->
- [PR 自動化](flows/pr.md)：從 PR 審查、修正和開單到合併與分支清理的條件和失敗復原（covers: .github/workflows/pr.yml, scripts/, examples/, tests/）
<!-- agent-workflow:doc-index:end -->

## Unverified

GitHub 託管環境與實際模型帳號需要另行驗證。
