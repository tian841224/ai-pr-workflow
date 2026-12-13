package main

import (
	"os"
	"path/filepath"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestProjectWriteDirs(t *testing.T) {
	root, report := repo(t, map[string]string{"web/src/main.ts": "old"})
	t.Setenv("AI_WRITE_DIRS", "web/src/, docs")
	require.NoError(t, os.WriteFile(report, []byte(reportText("F1|High|web/src/main.ts|open", "F2|Low|docs/info.md|open", "F3|Low|internal/a.go|open")), 0600))
	server, api := startAPI(t, step{tools: []toolCall{
		edit("web/src/main.ts", "old", "new"),
		write("docs/info.md", "ok"),
		write("internal/a.go", "no"),
		write("web/src2/no.ts", "no"),
		write("web/src/.github/test.yml", "no"),
		write("web/src/.git/config", "no"),
		write("web/src/sqlcgen/main.go", "no"),
		write("web/src/AGENTS.md", "no"),
		write("web/src/claude.md", "no"),
		write("web/src/SKILL.md", "no"),
		write("web/src/.claude/settings.json", "no"),
	}})
	res, err := runFix(t, server.URL, root, report)
	require.NoError(t, err)
	require.Equal(t, []string{"web/src/main.ts", "docs/info.md"}, res.Changed)
	require.NoFileExists(t, filepath.Join(root, "internal/a.go"))
	req := api.requests[0]
	require.Contains(t, req["system"], "web/src/")
	require.NotContains(t, req["system"], "internal/")
	for _, item := range req["tools"].([]any) {
		tool := item.(map[string]any)
		if tool["name"] == "write_file" || tool["name"] == "edit_file" {
			require.Contains(t, tool["description"], "web/src/")
		}
	}
	user := req["messages"].([]any)[0].(map[string]any)["content"]
	require.Contains(t, user, "要修的編號：F1、F2\n")
}

func TestInvalidWriteDirsStopBeforeAPI(t *testing.T) {
	for _, value := range []string{"", "  ", ".", "internal,", "internal,../src", "internal,.git", ".github/workflows", ".agents", "src/../docs", "src//docs", "src/sqlcgen", "**", "/tmp", "C:/foo", "src\ndocs"} {
		t.Run(value, func(t *testing.T) {
			root, report := repo(t, nil)
			t.Setenv("AI_WRITE_DIRS", value)
			server, api := startAPI(t, step{tools: []toolCall{write("internal/x.go", "no")}})
			_, err := runFix(t, server.URL, root, report)
			require.ErrorContains(t, err, "AI_WRITE_DIRS")
			require.Empty(t, api.requests)
			require.NoFileExists(t, filepath.Join(root, "internal/x.go"))
		})
	}
}

func TestConfiguredModel(t *testing.T) {
	for name, want := range map[string]string{"": "claude-sonnet-5-5", "other-model": "other-model"} {
		root, report := repo(t, nil)
		t.Setenv("AI_MODEL", name)
		server, api := startAPI(t)
		_, err := runFix(t, server.URL, root, report)
		require.NoError(t, err)
		require.Equal(t, want, api.requests[0]["model"])
	}
}
