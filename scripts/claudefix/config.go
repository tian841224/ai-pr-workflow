package main

import (
	"fmt"
	"regexp"
	"strings"
)

type writeDirs []string

var directoryName = regexp.MustCompile(`^[\p{L}\p{N}_@-][\p{L}\p{N}_@. -]*$`)

// parseWriteDirs 要求每個項目都是明確的相對目錄，任何錯誤都要在請求模型前停止。
func parseWriteDirs(value string) (writeDirs, error) {
	var dirs writeDirs
	for _, item := range strings.Split(value, ",") {
		dir := strings.TrimSuffix(strings.Trim(item, " "), "/")
		for _, part := range strings.Split(dir, "/") {
			if !directoryName.MatchString(part) || protectedName(part) {
				return nil, fmt.Errorf("AI_WRITE_DIRS 含有空白或不允許的目錄 %q", item)
			}
		}
		dirs = append(dirs, dir+"/")
	}
	return dirs, nil
}

func protectedName(part string) bool {
	if strings.HasPrefix(part, ".") || strings.HasSuffix(part, ".") || strings.HasSuffix(part, " ") {
		return true
	}
	switch strings.ToLower(part) {
	case "agents.md", "claude.md", "gemini.md", "skill.md", "sqlcgen":
		return true
	}
	return false
}

func (dirs writeDirs) allows(file string) bool {
	for _, part := range strings.Split(file, "/") {
		if protectedName(part) {
			return false
		}
	}
	for _, prefix := range dirs {
		if strings.HasPrefix(file, prefix) {
			return true
		}
	}
	return false
}
