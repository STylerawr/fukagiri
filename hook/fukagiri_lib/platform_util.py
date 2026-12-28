"""OS 差異の吸収(標準入出力 UTF-8、パス正規化、権限、ロック、アトミック置換、予約名)。"""

import contextlib
import errno
import ntpath
import os
import posixpath
import re
import sys
import time

try:
    import fcntl
except ImportError:
    fcntl = None

try:
    import msvcrt
except ImportError:
    msvcrt = None

_MSYS_DRIVE = re.compile(r"^/([A-Za-z])(?:/(.*))?$")
_WIN_RESERVED = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {"COM{}".format(n) for n in range(1, 10)}
    | {"LPT{}".format(n) for n in range(1, 10)}
)


def is_windows():
    return os.name == "nt"


def configure_stdio(stdin=None, stdout=None, stderr=None):
    """パイプ接続時の既定コードページ(CP932 等)を避け、標準入出力を UTF-8 にする。"""
    streams = (
        sys.stdin if stdin is None else stdin,
        sys.stdout if stdout is None else stdout,
        sys.stderr if stderr is None else stderr,
    )
    for stream in streams:
        if stream is None or not hasattr(stream, "reconfigure"):
            continue
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError, AttributeError):
            pass


def from_msys_path(path, windows=None):
    """Windows 環境で Git Bash / MSYS 形式の /c/... を C:\\... に変換する。"""
    if not path:
        return path
    win = is_windows() if windows is None else windows
    text = str(path)
    if not win:
        return text
    m = _MSYS_DRIVE.match(text)
    if not m:
        return text
    drive = m.group(1).upper()
    rest = (m.group(2) or "").replace("/", "\\")
    return "{}:\\{}".format(drive, rest)


def _path_mod(windows):
    if windows is None:
        return os.path
    return ntpath if windows else posixpath


def normalize_path(path, cwd=None, windows=None):
    """相対パスを cwd 基準で解決し、MSYS 形式も含めて正規化する。"""
    if path in (None, ""):
        return ""
    win = is_windows() if windows is None else windows
    pmod = _path_mod(windows)
    text = str(path)
    if text.startswith("~"):
        text = pmod.expanduser(text)
    text = from_msys_path(text, windows=win)
    cwd_text = from_msys_path(str(cwd), windows=win) if cwd else ""
    if not pmod.isabs(text) and cwd_text:
        text = pmod.join(cwd_text, text)
    return pmod.normpath(text)


def path_key(path, windows=None):
    """同一ファイルの判定や照合に使う正規化キー。Windows では大文字小文字を揃える。"""
    if path in (None, ""):
        return ""
    win = is_windows() if windows is None else windows
    pmod = _path_mod(windows)
    text = from_msys_path(str(path), windows=win)
    if windows is None:
        text = os.path.realpath(text)
    else:
        text = pmod.normpath(text)
    return pmod.normcase(text)


def is_under(path, base, windows=None):
    """path が base の配下にあるかを判定する。"""
    win = is_windows() if windows is None else windows
    pmod = _path_mod(windows)
    try:
        p = path_key(path, windows=windows)
        b = path_key(base, windows=windows)
        if not p or not b:
            return False
        return pmod.commonpath([p, b]) == b
    except ValueError:
        return False


def display_relpath(path, base, windows=None):
    """警告メッセージ用の相対パスを / 区切りで返す。別ドライブなら元のパスを返す。"""
    win = is_windows() if windows is None else windows
    pmod = _path_mod(windows)
    try:
        p = from_msys_path(str(path), windows=win)
        b = from_msys_path(str(base), windows=win)
        if windows is None:
            p = os.path.realpath(p)
            b = os.path.realpath(b)
        else:
            p = pmod.normpath(p)
            b = pmod.normpath(b)
        rel = pmod.relpath(p, b)
        return rel.replace("\\", "/")
    except ValueError:
        return str(path)


def sanitize_filename(name):
    """セッション ID 等を POSIX / Windows 両方で安全なファイル名にする。"""
    safe = re.sub(r"[^A-Za-z0-9_.\-]", "_", str(name or "unknown"))
    safe = safe.strip(". ") or "unknown"
    stem = safe.split(".", 1)[0].upper()
    if stem in _WIN_RESERVED:
        safe = "_" + safe
    return safe


def ensure_private_dir(path):
    """ディレクトリを作る。POSIX は 700 を強制し、Windows は既定 ACL に委ねる。"""
    os.makedirs(path, mode=0o700, exist_ok=True)
    if not is_windows():
        os.chmod(path, 0o700)


def open_private_append(path):
    """追記用の fd を開く。POSIX は 600 を強制し、Windows はバイナリモードで開く。"""
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o600)
    if not is_windows() and hasattr(os, "fchmod"):
        try:
            os.fchmod(fd, 0o600)
        except Exception:
            os.close(fd)
            raise
    return fd


_LOCK_RETRY_ERRNOS = frozenset(
    {
        None,
        errno.EACCES,
        errno.EAGAIN,
        getattr(errno, "EWOULDBLOCK", errno.EAGAIN),
        getattr(errno, "EDEADLK", errno.EACCES),
    }
)


@contextlib.contextmanager
def file_lock(lock_path, timeout=5.0, poll_interval=0.01):
    """ロックファイルで排他制御する。Windows は msvcrt、POSIX は fcntl を使う。"""
    win = is_windows()
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0)
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock_path, flags, 0o600)
            break
        except PermissionError:
            if not win or time.monotonic() >= deadline:
                raise
            time.sleep(poll_interval)
    locked = False
    try:
        if not win and hasattr(os, "fchmod"):
            os.fchmod(fd, 0o600)
        if win:
            if msvcrt is not None:
                while True:
                    try:
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                        locked = True
                        break
                    except OSError as e:
                        if e.errno not in _LOCK_RETRY_ERRNOS:
                            raise
                        if time.monotonic() >= deadline:
                            raise TimeoutError("file lock timed out: {}".format(lock_path))
                        time.sleep(poll_interval)
        else:
            if fcntl is not None:
                while True:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        locked = True
                        break
                    except OSError as e:
                        if e.errno not in _LOCK_RETRY_ERRNOS:
                            raise
                        if time.monotonic() >= deadline:
                            raise TimeoutError("file lock timed out: {}".format(lock_path))
                        time.sleep(poll_interval)
        yield
    finally:
        try:
            if locked:
                if win:
                    if msvcrt is not None:
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    if fcntl is not None:
                        fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def set_posix_mode(path, mode):
    """POSIX 環境でのみ権限を設定する。"""
    if not is_windows():
        os.chmod(path, mode)


def atomic_replace(tmp, dst, retries=3, delay=0.05, windows=None):
    """ファイルを置換する。Windows の一時的なロック(PermissionError)だけ短く再試行する。"""
    win = is_windows() if windows is None else windows
    attempts = retries + 1 if win else 1
    for n in range(attempts):
        try:
            os.replace(tmp, dst)
            return
        except PermissionError:
            if n + 1 >= attempts:
                raise
            time.sleep(delay)


def strip_bom(text):
    """先頭の UTF-8 BOM を除いた本文と、BOM の有無を返す。"""
    if text.startswith("\ufeff"):
        return text[1:], True
    return text, False


def split_lines(text):
    """CRLF / CR / LF を一貫して行の一覧に分ける。"""
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
