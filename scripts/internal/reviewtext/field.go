// Package reviewtext 解析審查報告中可公開的單行文字與狀態欄位。
package reviewtext

import (
	"regexp"
	"strconv"
	"strings"
	"unicode/utf8"
)

const Private = "需在本機確認"

var (
	findingID      = regexp.MustCompile(`^F[1-9][0-9]*$`)
	quotedText     = regexp.MustCompile(`^(?:"((?:[^"\\]|\\.)*)"|'((?:[^']|'')*)')(?:\s+#.*)?$`)
	controlOrBreak = regexp.MustCompile(`[\p{Cc}\p{Zl}\p{Zp}]`)
)

// ValidFindingID 只接受 F 加上不含前導零的正整數。
func ValidFindingID(id string) bool {
	return findingID.MatchString(id)
}

// TextField 只接受單行文字，保留引號內的 #，去掉行尾註解。
func TextField(line, prefix string) string {
	s := strings.TrimSpace(strings.TrimPrefix(line, prefix))
	if s == "" || s[0] == '#' {
		return ""
	}
	if s[0] == '"' || s[0] == '\'' {
		match := quotedText.FindStringSubmatch(s)
		if match == nil {
			return ""
		}
		if s[0] == '\'' {
			s = strings.ReplaceAll(match[2], "''", "'")
		} else {
			decoded, err := strconv.Unquote(`"` + match[1] + `"`)
			if err != nil {
				return ""
			}
			s = decoded
		}
	} else {
		s = FieldValue(s, "")
		if strings.IndexAny(s, "|>!&*[{") == 0 || s == "~" || strings.EqualFold(s, "null") {
			return ""
		}
	}
	if !utf8.ValidString(s) || controlOrBreak.MatchString(s) {
		return ""
	}
	return strings.TrimSpace(s)
}

// FieldValue 回傳欄位的值，去掉前綴、前後空白與行尾的 # 註解（模型可能照抄提示裡的註解）。
func FieldValue(line, prefix string) string {
	value := strings.TrimPrefix(line, prefix)
	if i := strings.Index(value, " #"); i >= 0 {
		value = value[:i]
	}
	return strings.TrimSpace(value)
}

// FindingLines 取出報告最後的 findings 清單。每筆發現都要以 - id: 開頭，
// 同一筆的每個欄位只能出現一次，避免判讀與修正採用被後值覆寫的內容。
func FindingLines(front []string) ([]string, bool) {
	start := -1
	empty := false
	var seen map[string]bool
	for i, line := range front {
		text := strings.TrimSpace(line)
		switch {
		case text == "" || strings.HasPrefix(text, "#"):
			continue
		case strings.HasPrefix(text, "findings:"):
			if start >= 0 || !strings.HasPrefix(line, "findings:") {
				return nil, false
			}
			value := FieldValue(line, "findings:")
			if value != "" && value != "[]" {
				return nil, false
			}
			start, empty = i+1, value == "[]"
		case strings.HasPrefix(text, "-"):
			if start < 0 || empty || !strings.HasPrefix(text, "- id:") {
				return nil, false
			}
			seen = map[string]bool{"id": true}
		case start >= 0:
			key, _, ok := strings.Cut(text, ":")
			if seen == nil || !ok || key == "" || key != strings.TrimSpace(key) || seen[key] {
				return nil, false
			}
			seen[key] = true
		}
	}
	if start < 0 {
		return nil, false
	}
	return front[start:], true
}
