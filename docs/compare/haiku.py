"""before.md に fix モードの整形と Haiku の分割をかけ、haiku.md を作る。

claude へのログインが要る。リポジトリのルートで実行する: python3 docs/compare/haiku.py
"""

import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "docs/examples/evidence-maker")
sys.path.insert(0, os.path.join(ROOT, "hook"))

from fukagiri_lib import hook  # noqa: E402
from fukagiri_lib.checks import check_format  # noqa: E402
from fukagiri_lib.config import DEFAULTS  # noqa: E402


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SRC, "haiku.md")
    path = os.path.join(SRC, "before.md")
    with open(path, "rb") as f:
        raw = f.read()
    # hook の fix モードと同じ関数を使う。before.md には書き込まない。
    text, msgs, fix = hook._apply_fixes(path, "before.md", raw.decode("utf-8"),
                                        hashlib.sha256(raw).hexdigest(), dict(DEFAULTS),
                                        dict(os.environ), hook.CheckResult())
    for m in msgs:
        print(m)
    if fix is None or not fix.split_count:
        print("分割は採用されませんでした。haiku.md は書きません。")
        return 1
    with open(out, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print("採用した分割: {}件、残る違反: {}件".format(fix.split_count, len(check_format(text, 80))))
    print("保存先: " + out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
