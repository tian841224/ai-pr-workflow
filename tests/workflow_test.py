"""Execute workflow steps against disposable event data without GitHub access."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/pr.yml"


def step(job, identifier):
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    return next(s["run"] for s in jobs[job]["steps"] if s.get("id") == identifier)


def run(script, env, cwd, success=True):
    result = subprocess.run(
        [shutil.which("bash"), "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
        cwd=cwd, text=True, capture_output=True, encoding="utf-8",
        env={**os.environ, **env})
    if (result.returncode == 0) != success:
        raise AssertionError((result.returncode, result.stdout, result.stderr))
    return result.stdout


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def route(self, **changes):
        config = dict(GITHUB_OUTPUT="out", GITHUB_REPOSITORY="team/site", SOURCE="team/site",
                      EVENT="pull_request", ACTION="synchronize", MERGED="false",
                      DEFAULT_BRANCH="main", BASE="main", HEAD_REF="feature/ui",
                      LONG_BRANCHES="develop, production", TARGET="main", AUTHOR="sam",
                      TRUSTED_AUTHOR="sam", ASSOCIATION="MEMBER", FIX="true", TRACK="true",
                      MERGE="true", CLEAN="true", WRITE_DIRS="src,tests", VERIFY="npm test")
        output = self.root / "out"
        output.write_text("")
        run(step("route", "policy"), {**config, **changes}, self.root)
        return {line.split("=")[0] for line in output.read_text().splitlines()
                if line.endswith("=true")}

    def test_opt_in_and_trust(self):
        self.assertEqual(self.route(), {"review", "automate"})
        self.assertEqual(self.route(FIX="false", TRACK="false", MERGE="false"), {"review"})
        for values in [dict(AUTHOR="alex"), dict(BASE="release")]:
            self.assertEqual(self.route(**values), {"review"})
        for values in [dict(SOURCE="fork/site"), dict(ASSOCIATION="NONE"),
                       dict(AUTHOR="dependabot[bot]"), dict(EVENT="push")]:
            self.assertEqual(self.route(**values), set())

    def test_cleanup(self):
        event = dict(ACTION="closed", MERGED="true")
        self.assertEqual(self.route(**event), {"cleanup"})
        for values in [dict(HEAD_REF=b) for b in ("main", "develop", "production")] + [
                dict(CLEAN="false"), dict(MERGED="false"), dict(SOURCE="fork/site"),
                dict(HEAD_REF="release", BASE="release"), dict(HEAD_REF="integration", TARGET="integration")]:
            self.assertEqual(self.route(**{**event, **values}), set())

    def test_delete_only_unchanged_ref(self):
        fake = """
        gh() {
          if [[ "$*" == *"mutation("* ]]; then
            [[ "$*" == *"beforeOid: "* && "$*" == *"expected=$HEAD_SHA"* ]] || exit 2
            echo deleted
          else
            echo "$CURRENT"
          fi
        }
        """
        env = dict(GITHUB_REPOSITORY="team/site", HEAD_REF="feature/1", HEAD_SHA="a"*40,
                   REPO_ID="123", CURRENT="b"*40)
        script = fake + step("cleanup", "delete")
        self.assertNotIn("deleted", run(script, env, self.root))
        self.assertIn("deleted", run(script, {**env, "CURRENT": "a"*40}, self.root))

    def test_example(self):
        contract = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))[True]["workflow_call"]
        example = ROOT / "examples/ai-pr.yml"
        job = yaml.safe_load(example.read_text(encoding="utf-8"))["jobs"]["ai"]
        self.assertIn("/.github/workflows/pr.yml@", job["uses"])
        self.assertFalse(set(job["with"]) - set(contract["inputs"]))
        self.assertFalse(set(job["secrets"]) - set(contract["secrets"]))

    def test_failure_notice(self):
        fake = """
        gh() {
          if [[ $2 == view ]]; then
            printf '{"state":"OPEN","headRefOid":"%s","baseRefName":"%s"}' "$CURRENT" "$TARGET"
          else echo "$*"; fi
        }
        """
        env = dict(HEAD_SHA="a"*40, CURRENT="a"*40, REPEATED="false", FIX="success",
                   VERIFY="failure", PUSH="skipped", BASE="main", TARGET="main", PR_NUMBER="43", AUTHOR="owner")
        script = fake + step("notify", "notice")
        self.assertIn("needs-human", run(script, env, self.root))
        self.assertIn("連續四個", run(script, {**env, "REPEATED": "true"}, self.root))
        self.assertNotIn("needs-human", run(script, {**env, "CURRENT": "b"*40}, self.root))

        self.assertNotIn("needs-human", run(script, {**env, "TARGET": "other"}, self.root))

    def github(self):
        return dict(GITHUB_REPOSITORY="team/site", HEAD_SHA="a"*40, BASE="main",
                    PR_NUMBER="9", REPORT="55", RUNNER_TEMP=self.root.as_posix(),
                    CURRENT="a"*40, GITHUB_OUTPUT=(self.root / "out").as_posix())

    def test_outdated_reset(self):
        fake = """
        gh() {
          if [[ $2 == view ]]; then
            echo '{"state":"OPEN","headRefOid":"bbb","baseRefName":"main"}'
          else
            echo "modified" >> "$RUNNER_TEMP/calls"
          fi
        }
        """
        run(fake + step("reset", "fresh"), self.github(), self.root, False)
        self.assertFalse((self.root / "calls").exists())

    def test_changed_artifact(self):
        files = {"autofix.patch": b"diff", "commit-message.txt": b"message"}
        checksums = "".join(f"{hashlib.sha256(data).hexdigest()} *{name}\n"
                            for name, data in files.items())
        env = dict(EXPECTED=hashlib.sha256(checksums.encode()).hexdigest(),
                   RUNNER_TEMP=self.root.as_posix())
        script = 'git() { echo "$1 $2"; exit 0; }\n' + step("verify", "apply")
        for name, data in files.items():
            (self.root / name).write_bytes(data)
        self.assertEqual(run(script, env, self.root).strip(), "apply --index")
        for name, data in files.items():
            (self.root / name).write_bytes(data + b"!")
            run(script, env, self.root, False)
            (self.root / name).write_bytes(data)

    def test_partial_issues_and_new_review(self):
        fake = """
        gh() {
          case "$1 $2" in
            'pr checks') [[ "$CHECKS" == pass ]] ;;
            'pr view') printf '{"state":"OPEN","headRefOid":"%s","baseRefName":"main","isDraft":false,"labels":[]}' "$CURRENT" ;;
            'pr merge') echo merged ;;
            'api --paginate')
              if [[ "$3" == */comments ]]; then
                cat "$RUNNER_TEMP/reports"
              else
                cat "$RUNNER_TEMP/existing"
              fi ;;
            'api --method')
              read -r body
              if [[ "$body" == *"id=F2"* && "$BREAK" == yes ]]; then return 1; fi
              echo "$body" >> "$RUNNER_TEMP/created" ;;
            *) exit 2 ;;
          esac
        }
        """
        report = """<!-- claude-pr-review v=1 commit=%s -->
---
review_version: 1
reviewed_commit: "%s"
verdict: pass
counts: {critical: 0, high: 0, medium: 0, low: 2, suggestion: 0}
findings:
""" % ("a"*40, "a"*40)
        for number in (1, 2):
            report += f"""  - id: F{number}
    severity: Low
    file: src/main.ts
    line: 2
    status: open
    summary: "title"
    background: "context"
    impact: "impact"
    recommendation: "change"
    verification: "result"
"""
        bot = {"login": "github-actions[bot]"}
        comments = [{"id": 55, "user": bot, "body": report + "---\nbody\n"}]
        reports, existing, created = [self.root / n for n in ("reports", "existing", "created")]
        reports.write_text(json.dumps(comments))
        existing.write_text("[]")
        env = dict(**self.github(), CHECKS="pass")
        original = comments[0]["body"]
        snapshot = hashlib.sha256((json.dumps([55, original], separators=(",", ":")) + "\n").encode()).hexdigest()
        env["SNAPSHOT"] = snapshot
        for job in ("fix", "push", "notify"):
            guard = fake + step(job, "guard")
            run(guard, env, ROOT)
            self.assertEqual((self.root / "report.md").read_text().strip(), original.strip())
            reports.write_text(json.dumps([{**comments[0], "body": original.replace("pass", "needs_changes")}]))
            run(guard, env, ROOT, False)
            reports.write_text(json.dumps(comments + [{**comments[0], "id": 56}]))
            run(guard, env, ROOT, False)
            reports.write_text(json.dumps(comments))
        parser = yaml.safe_load((ROOT / "actions/report/action.yml").read_text(encoding="utf-8"))
        setup, parse = parser["runs"]["steps"]
        run(setup["run"], env, ROOT)
        env["PURPOSE"] = "issues"
        issue = "\n".join([fake, step("issues", "required"), step("issues", "guard"),
                           "(\n" + parse["run"] + "\n)", step("issues", "track")])
        merge = fake + step("merge", "enable")
        edited = [{**comments[0], "body": original.replace('"title"', '"edited"', 1)}]
        reports.write_text(json.dumps(edited))
        run(issue, env, ROOT, False)
        self.assertFalse(created.exists())
        reports.write_text(json.dumps(comments))
        run(issue, {**env, "CHECKS": "fail"}, ROOT, False)
        run(issue, {**env, "CURRENT": "b"*40}, ROOT, False)
        self.assertFalse(created.exists())
        run(issue, {**env, "BREAK": "yes"}, ROOT, False)
        first = json.loads(created.read_text(encoding="utf-8"))
        self.assertIn("id=F1", first["body"])
        existing.write_text(json.dumps([{"user": bot, "body": first["body"]}]))
        run(issue, env, ROOT)
        lines = created.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("id=F2", lines[1])
        digest = (self.root / "out").read_text().strip().split("=")[1]
        env["APPROVED"] = digest
        self.assertIn("merged", run(merge, env, ROOT))
        reports.write_text(json.dumps(edited))
        run(merge, env, ROOT, False)
        comments.append({"id": 56, "user": bot, "body": report.replace("pass", "needs_changes")})
        reports.write_text(json.dumps(comments))
        run(merge, env, ROOT, False)

    def model_request(self, configured, status=200, models=(), mode="review"):
        action = yaml.safe_load((ROOT / "actions/claude/action.yml").read_text(encoding="utf-8"))
        (self.root / "action.sh").write_text(
            action["runs"]["steps"][0]["run"], encoding="utf-8", newline="\n")
        fake = self.root / "fetch.mjs"
        fake.write_text("""
        import fs from 'node:fs'
        const { RUNNER_TEMP, MODELS_STATUS, MODELS } = process.env
        globalThis.fetch = async (url, { headers, body }) => {
          if (new URL(url).pathname === '/v1/models') {
            fs.writeFileSync(RUNNER_TEMP + '/lookup.json', JSON.stringify({ url, headers }))
            if (MODELS_STATUS === '0') throw new TypeError('fetch failed')
            return new Response(MODELS, { status: Number(MODELS_STATUS) })
          }
          fs.writeFileSync(RUNNER_TEMP + '/request.json',
            JSON.stringify({ url, version: headers['anthropic-version'], body: JSON.parse(body) }))
          return new Response(JSON.stringify({ stop_reason: 'end_turn', content: [{ type: 'text', text: 'ok' }] }))
        }
        """)
        shutil.copytree(ROOT / "prompts", self.root / "tools/prompts", dirs_exist_ok=True)
        (self.root / "pr").mkdir(exist_ok=True)
        targets = json.dumps({"required": [{"id": "F1", "file": "src/app.py"}], "optional": []})
        for name, content in {"pr.diff": "+change", "history.json": "[]", "rules": "",
                              "targets.json": targets, "report.md": "F1"}.items():
            (self.root / name).write_text(content)
        # 假回應不含修改，修正模式會在送出請求後失敗。
        output = run("source ./action.sh", dict(
            MODE=mode, WRITE_DIRS="src", HEAD_SHA="a"*40, ANTHROPIC_API_KEY="test", AI_MODEL=configured,
            RUNNER_TEMP=self.root.as_posix(), GITHUB_WORKSPACE=self.root.as_posix(),
            NODE_OPTIONS=f"--import={fake.as_uri()}", MODELS_STATUS=str(status),
            MODELS=models if isinstance(models, str) else json.dumps({"data": models})),
            self.root, success=mode == "review")
        return json.loads((self.root / "request.json").read_text(encoding="utf-8")), output

    MODELS = [
        {"id": "claude-opus-6", "line": "opus", "lifecycle": "active"},
        {"id": "claude-sonnet-6-1", "line": "sonnet", "lifecycle": "deprecated"},
        {"id": "claude-sonnet-6", "line": "sonnet", "lifecycle": "active"},
        {"id": "claude-sonnet-5-6", "line": "sonnet", "lifecycle": "active"},
    ]

    def test_default_model_is_latest_active_sonnet(self):
        request, output = self.model_request("", models=self.MODELS)
        body = request["body"]
        self.assertEqual(request["url"], "https://api.anthropic.com/v1/messages")
        self.assertEqual(request["version"], "2026-10-21")
        self.assertEqual((body["model"], body["max_tokens"], body["output_config"], body["fallbacks"]),
                         ("claude-sonnet-6", 16000, {"effort": "high"}, "default"))
        self.assertNotIn("::warning::", output)
        self.assertEqual(json.loads((self.root / "lookup.json").read_text(encoding="utf-8")), {
            "url": "https://api.anthropic.com/v1/models?limit=1000",
            "headers": {"x-api-key": "test", "anthropic-version": "2026-10-21"}})

    def test_fix_uses_latest_active_sonnet(self):
        request, _ = self.model_request("", models=self.MODELS, mode="fix")
        self.assertEqual(request["body"]["model"], "claude-sonnet-6")

    def test_default_model_when_lookup_fails(self):
        for status, models in [(500, "{}"), (0, ""), (200, "not json"), (200, "{}"), (200, self.MODELS[:2])]:
            with self.subTest(status=status, models=models):
                request, output = self.model_request("", status, models)
                self.assertEqual(request["body"]["model"], "claude-sonnet-5-6")
                self.assertIn("::warning::", output)

    def test_configured_model_is_kept(self):
        request, _ = self.model_request(" claude-sonnet-5-5 ", models=self.MODELS)
        self.assertEqual(request["body"]["model"], "claude-sonnet-5-5")
        self.assertFalse((self.root / "lookup.json").exists())

    def test_project_verification(self):
        for cmd, ok in [("printf 'ok' > verified", True), ("false\necho ignored", False), (" ", False)]:
            run(step("verify", "check"), {"VERIFY": cmd}, self.root, ok)
        self.assertEqual((self.root / "verified").read_text(), "ok")


if __name__ == "__main__":
    unittest.main()
