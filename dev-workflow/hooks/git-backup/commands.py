"""Recognize literal shell commands. Never execute shell input."""

import ast
import os
import re
import shlex
import subprocess
from pathlib import Path

RISK = re.compile(r"\b(?:restore|checkout|clean|reset)\b")
UNSAFE = re.compile(r"[;&|<>\n`$*?\[{}()]")


def parse(command, cwd):
    if not RISK.search(command) or "git" not in command:
        return
    # Split operators outside quotes. A command quoted inside a commit
    # message or diagnostic is not a command being executed.
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.whitespace = " \t\r\n"
    lexer.commenters = ""
    try:
        words = list(lexer)
    except ValueError:
        if re.search(r"\bgit\s+(restore|checkout|reset|clean)\b", command):
            raise
        return
    if not any(
        Path(word).name == "git"
        and any(w in {"clean", "restore", "reset", "checkout"} for w in words[i + 1 :])
        for i, word in enumerate(words)
    ):
        return
    # Quoted literal filenames can include spaces, glob characters and '&'.
    scan = re.sub(r"""'[^']*'|"[^"$`]*"(?=\s|$)""", "Q", command.strip())
    if (
        UNSAFE.search(scan)
        or any(w.startswith("~") for w in words)
        or Path(words[0]).name != "git"
    ):
        raise ValueError("请拆分命令并使用字面路径和 git -C")
    words = shlex.split(command, comments=False)
    words.pop(0)
    cwd = Path(cwd)
    while words and words[0] == "-C":
        words.pop(0)
        cwd = cwd / words.pop(0)
    if not words or words[0].startswith("-"):
        raise ValueError("无法确定 Git 全局选项的影响")
    verb = words.pop(0)
    if verb not in ("restore", "checkout", "clean", "reset"):
        return
    opts, paths = [], []
    positional = False
    for w in words:
        if w == "--" and not positional:
            positional = True
        elif not positional and w.startswith("-"):
            opts.append(w)
        else:
            paths.append(w)
    if verb == "clean":
        if any(
            w == "--dry-run" or re.fullmatch("-[fdnqxX]*n[fdnqxX]*", w) for w in opts
        ):
            return
        if not all(
            re.fullmatch("-[fdq]+", w) or w in ("--force", "--quiet") for w in opts
        ):
            raise ValueError("仅支持普通 git clean -f / -fd，拒绝扩大删除范围")
        flags = "".join(
            w[1:] if not w.startswith("--") else "f" if w == "--force" else ""
            for w in opts
        )
        if flags.count("f") != 1:
            raise ValueError("需要单个 -f")
        return cwd, verb, paths, "d" in flags
    if verb == "reset":
        if not opts or set(opts) <= {"--soft", "--mixed", "-q", "--quiet"}:
            return
        if (
            "--hard" not in opts
            or set(opts) - {"--hard", "-q", "--quiet"}
            or len(paths) > 1
        ):
            raise ValueError("无法确认 reset 影响范围")
        return cwd, verb, [], paths[0] if paths else "HEAD"
    # Normal branch creation and switching do not discard tracked changes.
    if verb == "checkout" and not positional and paths:
        if "-b" in opts and set(opts) <= {"-b", "--track", "-q", "--quiet"}:
            return
        if (
            len(paths) == 1
            and set(opts) <= {"--detach", "-q", "--quiet"}
            and "--detach" in opts
        ):
            return
    # A branch checkout can also be a path checkout. Resolve in Git.
    if (
        verb == "checkout"
        and not positional
        and len(paths) == 1
        and set(opts) <= {"-q", "--quiet"}
        and git(
            cwd,
            "rev-parse",
            "--verify",
            "--quiet",
            "--end-of-options",
            paths[0] + "^{commit}",
            optional=True,
        )
    ):
        return
    if verb == "checkout" and positional and words.index("--") > len(opts):
        raise ValueError("不支持带来源版本的 checkout，请使用 git restore --source=...")
    if not paths or not all(
        w in ("-q", "--quiet", "--staged", "--worktree", "-S", "-W", "-SW", "-WS")
        or (verb == "restore" and w.startswith("--source="))
        for w in opts
    ):
        raise ValueError("无法确认还原范围，请指定路径")
    return (
        cwd,
        verb,
        paths,
        next((w.split("=", 1)[1] for w in opts if w.startswith("--source=")), None),
    )


def git(cwd, *args, optional=False, output=None):
    p = subprocess.run(
        ["git", "-c", "core.quotePath=true", "-c", "color.ui=false", *args],
        cwd=cwd,
        env=dict(
            os.environ, LC_ALL="C", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0"
        ),
        check=False,
        stdout=output or subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=6,
    )
    if p.returncode and not (optional and p.returncode == 1):
        raise ValueError(os.fsdecode(p.stderr)[:300] or "Git 查询失败")
    return p.stdout


def names(cwd, *args):
    return {os.fsdecode(s) for s in git(cwd, *args).split(b"\0") if s}


def clean_paths(cwd, root, paths, directories):
    raw = git(cwd, "clean", "-nd" if directories else "-n", "--", *paths)
    for line in raw.split(b"\n"):
        if not line or line == b"Would refuse to remove current working directory":
            continue
        if not line.startswith(b"Would remove "):
            raise ValueError("无法确认 clean 预览结果")
        value = line[len(b"Would remove ") :]
        if value.startswith(b'"'):
            value = ast.literal_eval("b" + value.decode("ascii"))
        f = Path(os.path.abspath(cwd / os.fsdecode(value)))
        yield str(f.relative_to(root))
