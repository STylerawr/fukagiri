import unittest

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib.redact import redact


class RedactTest(unittest.TestCase):
    def assertHidden(self, text, secret):
        out = redact(text)
        self.assertNotIn(secret, out)
        self.assertIn("***", out)
        return out

    def test_assignment(self):
        self.assertHidden("API_TOKEN=abc123def", "abc123def")
        self.assertHidden("export PASSWORD='hunter22'", "hunter22")
        self.assertHidden('client_secret: "s3cr3t"', "s3cr3t")
        self.assertHidden("OPENAI_API_KEY=xyz987", "xyz987")
        self.assertHidden("apikey=xyz987", "xyz987")

    def test_flag(self):
        self.assertHidden("mysql --password hunter22 -u root", "hunter22")
        self.assertHidden("tool --api-key=qwe456", "qwe456")

    def test_bearer(self):
        self.assertHidden('curl -H "Authorization: Bearer eyJhbGciOi.abc"', "eyJhbGciOi.abc")

    def test_url_credentials(self):
        out = self.assertHidden("git clone https://user:pa55@github.com/x/y", "pa55")
        self.assertNotIn("user:", out)
        self.assertIn("github.com/x/y", out)

    def test_key_prefixes(self):
        for key in ["sk-ant-api03-AbCdEf0123456789", "ghp_ABCDEFGHIJKLMNOPQRSTUV1234",
                    "github_pat_11ABCDEF_xyz", "xoxb-1234-5678-abcd", "AKIAABCDEFGHIJKLMNOP",
                    "AIzaSyA1234567890abcdefghijklmnopqrstu", "glpat-abcdefghij",
                    "sk-proj-abcdefghijklmnopqrstuv"]:
            self.assertHidden("echo " + key, key)

    def test_keeps_ordinary_text(self):
        for text in ["grep -rn token src", "grep -rnw legacyLogin src tests",
                     "cat docs/password-policy.md", "ls -la"]:
            self.assertEqual(redact(text), text)

    def test_none(self):
        self.assertIsNone(redact(None))
