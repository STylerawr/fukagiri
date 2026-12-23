#!/usr/bin/env python3
"""fukagiri の入口。Claude Code の hook から呼ばれる。

    python3 fukagiri.py record   # PostToolUse / PostToolUseFailure
    python3 fukagiri.py check    # Stop
    python3 fukagiri.py stats

どの場合も終了コードは0である。故障で利用者の作業を止めない。
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def _emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False))
    sys.stdout.flush()


def _warn(msg):
    try:
        sys.stderr.write("fukagiri: {}\n".format(msg))
    except Exception:
        pass


def main(argv):
    env = os.environ
    if env.get("FUKAGIRI_INNER"):
        return 0
    sub = argv[1] if len(argv) > 1 else ""
    os_name = env.get("FUKAGIRI_TEST_OS_NAME") or os.name
    if os_name == "nt":
        # Windows ネイティブは v1 の対象外(FR-062)。何もせずに終わる。
        return 0
    try:
        from fukagiri_lib import hook
    except Exception as e:  # 読み込みの失敗でも止めない
        if sub == "check":
            _emit({"systemMessage": "fukagiri: 内部エラーのため検査を省きました({})".format(type(e).__name__)})
        else:
            _warn("読み込みに失敗しました({})".format(type(e).__name__))
        return 0
    try:
        if sub == "record":
            hook.run_record(sys.stdin, env)
        elif sub == "check":
            result = hook.run_check(sys.stdin, env)
            if result:
                _emit(result)
        elif sub == "stats":
            hook.run_stats(sys.stdout, env)
        else:
            _warn("未知のサブコマンドです: {}".format(sub))
    except Exception as e:
        if sub == "check":
            _emit({"systemMessage": "fukagiri: 内部エラーのため検査を省きました({}: {})".format(
                type(e).__name__, str(e)[:200])})
        else:
            _warn("内部エラー({})".format(type(e).__name__))
    return 0


if __name__ == "__main__":
    try:
        code = main(sys.argv)
    except BaseException:
        code = 0
    sys.exit(0)
