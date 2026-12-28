import unittest

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib import matching as M

CWD = "/repo"


def bash(cmd, cwd=CWD):
    return {"tool": "Bash", "cwd": cwd, "digests": M.command_digests(cmd)}


def grep(pattern, path=None, glob=None, type_=None, cwd=CWD):
    filters = [f for f in (glob, type_) if f] or [None]
    return {"tool": "Grep", "cwd": cwd,
            "digests": [M.search_digest("Grep", pattern, path, f, cwd) for f in filters]}


def globr(pattern, path=None, cwd=CWD):
    return {"tool": "Glob", "cwd": cwd, "digests": [M.search_digest("Glob", pattern, path, None, cwd)]}


def doc(body, heading="## 確認方法"):
    return ("# 結論\n本文。\n\n" + heading + "\n\n" + body + "\n## 次の節\n").split("\n")


class SplitTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(M.normalize("$ grep  -rn \\\n  foo src "), "grep -rn foo src")

    def test_segments(self):
        self.assertEqual(M.split_segments("cd src && grep x | wc -l; echo 'a;b' || true"),
                         ["cd src", "grep x | wc -l", "echo 'a;b'", "true"])
        self.assertEqual(M.split_segments("echo $(a && b) && c"), ["echo $(a && b)", "c"])
        self.assertEqual(M.split_segments('echo "x && y"'), ['echo "x && y"'])


class VerifyTest(unittest.TestCase):
    def unverified(self, lines, records):
        return [d for _, d in M.unverified_items(lines, records)]

    def test_exact_command(self):
        lines = doc("```bash\ngrep -rnw \"legacyLogin\" src tests --include=\"*.ts\"\n```\n")
        recs = [bash('grep -rnw "legacyLogin" src tests --include="*.ts"')]
        self.assertEqual(self.unverified(lines, recs), [])

    def test_missing_command(self):
        lines = doc("```bash\ngrep -rn foo tests\n```\n")
        self.assertEqual(self.unverified(lines, [bash("grep -rn foo src")]), ["grep -rn foo tests"])

    def test_us2_and_segment_ok(self):
        lines = doc("```bash\ngrep x\n```\n")
        self.assertEqual(self.unverified(lines, [bash("cd src && grep x")]), [])

    def test_us2_pipe_part_not_ok(self):
        lines = doc("```bash\ngrep x\n```\n")
        self.assertEqual(self.unverified(lines, [bash("grep x | wc -l")]), ["grep x"])
        lines = doc("```bash\ngrep x | wc -l\n```\n")
        self.assertEqual(self.unverified(lines, [bash("grep x | wc -l")]), [])

    def test_continuation_and_multiple_commands(self):
        body = "```bash\n$ grep -rn foo \\\n    src\n# コメント\n\nls docs\n```\n"
        recs = [bash("grep -rn foo src"), bash("ls docs")]
        self.assertEqual(self.unverified(doc(body), recs), [])
        self.assertEqual(self.unverified(doc(body), recs[:1]), ["ls docs"])

    def test_heredoc_block_matches_whole(self):
        cmd = "python3 - <<'EOF'\nprint(1)\nEOF"
        lines = doc("```bash\n" + cmd + "\n```\n")
        self.assertEqual(self.unverified(lines, [bash(cmd)]), [])

    def test_us2_only_verification_section(self):
        lines = ("# 結論\n\n## テスト手順\n\n```bash\nnpm test\n```\n\n## 確認方法\n\n"
                 "```bash\nls\n```\n").split("\n")
        self.assertEqual(self.unverified(lines, [bash("ls")]), [])

    def test_text_block_is_ignored(self):
        lines = doc("```text\n1 match\n```\n")
        self.assertEqual(self.unverified(lines, []), [])

    def test_subsections_are_included(self):
        lines = ("# 結論\n## 確認方法\n### [確認1] 参照\n```bash\ngrep -rn a src\n```\n").split("\n")
        self.assertEqual(self.unverified(lines, []), ["grep -rn a src"])

    def test_grep_triple(self):
        body = "- パターン: `legacyLogin`\n- パス: `src`\n- 絞り込み: `*.ts`\n"
        self.assertEqual(self.unverified(doc(body), [grep("legacyLogin", "/repo/src", "*.ts")]), [])
        self.assertEqual(self.unverified(doc(body), [grep("legacyLogin", "src", "*.ts")]), [])
        self.assertEqual(len(self.unverified(doc(body), [grep("legacyLogin", "src")])), 1)

    def test_grep_triple_type_filter(self):
        body = "- パターン: `foo`\n- 絞り込み: `py`\n"
        self.assertEqual(self.unverified(doc(body), [grep("foo", type_="py")]), [])

    def test_grep_pattern_only(self):
        body = "- パターン: `TODO.*fix`\n"
        self.assertEqual(self.unverified(doc(body), [grep("TODO.*fix")]), [])
        self.assertEqual(self.unverified(doc(body), [grep("TODO.*fix", path="/repo")]), [])
        self.assertEqual(len(self.unverified(doc(body), [grep("TODO")])), 1)

    def test_glob_triple(self):
        body = "- パターン: `**/*.md`\n- パス: `docs`\n"
        self.assertEqual(self.unverified(doc(body), [globr("**/*.md", "docs")]), [])
        body2 = "- パターン: `**/*.md`\n- パス: `docs`\n- 絞り込み: `x`\n"
        self.assertEqual(len(self.unverified(doc(body2), [globr("**/*.md", "docs")])), 1)

    def test_has_section(self):
        self.assertTrue(M.has_verification_section(doc("x")))
        self.assertTrue(M.has_verification_section("# a\n### 確認方法\n".split("\n")))
        self.assertFalse(M.has_verification_section("# a\n確認方法は省く。\n".split("\n")))

    def test_windows_case_and_msys_search_digest(self):
        d1 = M.search_digest("Grep", "foo", "C:\\Repo\\Src\\Auth", "*.py", "C:\\Repo", windows=True)
        d2 = M.search_digest("Grep", "foo", "src/auth", "*.py", "c:/repo", windows=True)
        d3 = M.search_digest("Grep", "foo", "/c/repo/src/auth", "*.py", "/c/Repo", windows=True)
        self.assertEqual(d1, d2)
        self.assertEqual(d2, d3)
        # cwd と一致するパスは空扱い(ケース違いでも一致)
        d_root1 = M.search_digest("Grep", "foo", None, None, "C:\\Repo", windows=True)
        d_root2 = M.search_digest("Grep", "foo", "c:/repo", None, "C:\\Repo", windows=True)
        self.assertEqual(d_root1, d_root2)

    def test_powershell_segments_and_backtick_continuation(self):
        self.assertEqual(
            M.split_segments("Get-ChildItem C:\\src\\; git status && echo 'a;b'", shell="powershell"),
            ["Get-ChildItem C:\\src\\", "git status", "echo 'a;b'"],
        )
        self.assertEqual(
            M.normalize("PS> Get-ChildItem `\n  -Path C:\\src", shell="powershell"),
            "Get-ChildItem -Path C:\\src",
        )

    def test_powershell_code_blocks_verified(self):
        ps_rec = {"tool": "PowerShell", "cwd": CWD,
                  "digests": M.command_digests("Get-ChildItem C:\\src\\; Select-String foo C:\\src\\a.py",
                                               shell="powershell")}
        body = "```powershell\nGet-ChildItem `\n  C:\\src\\\nSelect-String foo C:\\src\\a.py\n```\n"
        self.assertEqual(self.unverified(doc(body), [ps_rec]), [])
        body_pwsh = "```pwsh\nGet-ChildItem C:\\other\\\n```\n"
        self.assertEqual(self.unverified(doc(body_pwsh), [ps_rec]), ["Get-ChildItem C:\\other\\"])
        # パイプの部分一致は引き続き禁止
        ps_pipe = {"tool": "PowerShell", "cwd": CWD,
                   "digests": M.command_digests("Get-ChildItem C:\\src | Measure-Object", shell="powershell")}
        self.assertEqual(self.unverified(doc("```ps1\nGet-ChildItem C:\\src\n```\n"), [ps_pipe]),
                         ["Get-ChildItem C:\\src"])


