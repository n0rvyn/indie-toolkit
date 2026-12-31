"""Snapshot worktree bytes and staged blobs without touching Git refs or index."""

import hashlib
import json
import os
import secrets
import stat
import time
from pathlib import Path

from commands import clean_paths, git, names
from retention import maintain


def location(cwd):
    def path(*args):
        return Path(
            os.fsdecode(git(cwd, "rev-parse", *args).removesuffix(b"\n"))
        ).resolve()

    root = path("--show-toplevel")
    base = path("--absolute-git-dir") / "undo-checkout"
    if (
        base.is_symlink()
        or base.resolve().is_relative_to(root)
        and ".git" not in base.parts
    ):
        raise ValueError("不安全的备份路径")
    return root, base


def checked(root, name):
    rel = Path(name)
    if (
        not rel.parts
        or rel.is_absolute()
        or ".." in rel.parts
        or any(x.casefold() == ".git" for x in rel.parts)
    ):
        raise ValueError(f"非法路径 {name!r}")
    p = root / rel
    if p.parent.resolve() != p.parent:
        raise ValueError(f"父路径不是普通目录 {name!r}")
    return p


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def copy_item(root, rel, dest, items):
    p = checked(root, rel)
    try:
        info = p.lstat()
    except (FileNotFoundError, NotADirectoryError):
        items[rel] = {"type": "absent"}
        return
    entry = items[rel] = {"mode": stat.S_IMODE(info.st_mode)}
    if stat.S_ISLNK(info.st_mode):
        entry.update(type="link", target=os.readlink(p))
    elif stat.S_ISDIR(info.st_mode):
        entry.update(type="directory")
        for child in sorted(p.iterdir()):
            copy_item(root, str(child.relative_to(root)), dest, items)
    elif stat.S_ISREG(info.st_mode):
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        with (
            os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW), "rb") as src,
            out.open("xb") as dst,
        ):
            h = hashlib.sha256()
            for block in iter(lambda: src.read(1024 * 1024), b""):
                h.update(block)
                dst.write(block)
        if h.hexdigest() != digest(out) or info.st_mtime_ns != p.lstat().st_mtime_ns:
            raise ValueError(f"文件校验失败 {rel!r}")
        entry.update(type="file", sha256=h.hexdigest())
    else:
        raise ValueError(f"特殊文件 {rel!r}")


def impact(cwd, root, verb, paths, arg, head):
    if verb == "clean":
        return set(clean_paths(cwd, root, paths, arg)), {}
    if git(root, "ls-files", "-u", "-z"):
        raise ValueError("有未合并的索引条目")
    if (
        git(root, "config", "--bool", "core.sparseCheckout", optional=True).strip()
        == b"true"
    ):
        raise ValueError("不支持稀疏检出")
    flags = git(cwd, "ls-files", "-v", "-z", "--", *paths).split(b"\0")
    if any(rec and (rec[:1].islower() or rec[:1] == b"S") for rec in flags):
        raise ValueError("存在 assume-unchanged 或 skip-worktree 路径，无法确认变更")
    if not head:
        raise ValueError("仓库尚无 HEAD")

    # Use separate diffs: staged and unstaged changes can cancel each other.
    def changed(*opts):
        return names(
            cwd,
            "diff",
            "--no-ext-diff",
            "--no-renames",
            "--name-only",
            "-z",
            *opts,
            "--",
            *paths,
        )

    staged = changed("--cached", "HEAD")
    affected = staged | changed()
    if arg:
        target = (
            git(root, "rev-parse", "--verify", "--end-of-options", arg + "^{tree}")
            .strip()
            .decode()
        )
        affected |= changed("--cached", target)
    index = {}
    for rec in git(cwd, "ls-files", "--full-name", "--stage", "-z", "--", *paths).split(
        b"\0"
    ):
        if not rec:
            continue
        attrs, raw = rec.split(b"\t", 1)
        mode, oid, _stage = attrs.decode().split()
        name = os.fsdecode(raw)
        if name in affected:
            if mode == "160000":
                raise ValueError("拒绝覆盖子模块")
            index[name] = {"mode": mode, "oid": oid}
    # A target path might be obstructed by an untracked ancestor.
    for rel in list(affected):
        for parent in reversed(Path(rel).parents):
            p = root / parent
            if p.is_symlink() or (p.exists() and not p.is_dir()):
                affected.add(str(parent))
                break
    return affected, index


def snapshot(plan, command):
    cwd, verb, paths, arg = plan
    cwd = cwd.resolve(strict=True)
    root, base = location(cwd)
    head = (
        git(root, "rev-parse", "--verify", "--quiet", "HEAD", optional=True)
        .strip()
        .decode()
    )
    affected, index = impact(cwd, root, verb, paths, arg, head)
    if not affected:
        return
    base.mkdir(mode=0o700, exist_ok=True)
    if base.stat().st_uid != os.getuid():
        raise ValueError("备份目录所有者异常")
    stamp = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(8)
    tmp = base / (".partial-" + stamp)
    tmp.mkdir(mode=0o700)
    (tmp / ".incomplete").write_text(stamp)
    layer = "untracked" if verb == "clean" else "worktree"
    items = {}
    for name in sorted(affected):
        if any(str(a) in items for a in Path(name).parents):
            continue
        copy_item(root, name, tmp / layer, items)
    for name, record in index.items():
        out = checked(tmp / "index", name)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as f:
            git(root, "cat-file", "blob", record["oid"], output=f)
        if (
            git(root, "hash-object", "--no-filters", "--", str(out)).strip().decode()
            != record["oid"]
        ):
            raise ValueError("暂存区校验失败")
        record["sha256"] = digest(out)
    data = {
        "format": "git-backup-v1",
        "id": stamp,
        "time": time.time(),
        "head": head,
        "command": command,
        "root": str(root),
        "layer": layer,
        "items": items,
        "index": index,
        "index_absent": sorted(affected - index.keys()) if verb != "clean" else [],
    }
    f = tmp / "manifest.json"
    f.write_text(json.dumps(data, sort_keys=True, indent=2))
    if json.loads(f.read_bytes()) != data:
        raise ValueError("备份清单校验失败")
    latest = (
        git(root, "rev-parse", "--verify", "--quiet", "HEAD", optional=True)
        .strip()
        .decode()
    )
    before = {k: (v["mode"], v["oid"]) for k, v in index.items()}
    current, records = impact(cwd, root, verb, paths, arg, head)
    after = {k: (v["mode"], v["oid"]) for k, v in records.items()}
    if head != latest or current != affected or before != after:
        raise ValueError("备份期间仓库发生变化")
    for name, entry in items.items():
        src = checked(root, name)
        kind = entry["type"]
        if kind == "absent":
            same = not os.path.lexists(src)
        elif kind == "link":
            same = src.is_symlink() and os.readlink(src) == entry["target"]
        elif kind == "directory":
            same = not src.is_symlink() and all(
                str(c.relative_to(root)) in items for c in src.iterdir()
            )
        else:
            same = not src.is_symlink() and digest(src) == entry["sha256"]
        if not same:
            raise ValueError(f"备份期间文件发生变化 {name!r}")
    tmp.rename(base / stamp)
    (base / stamp / ".incomplete").unlink()
    maintain(base)
    return base / stamp
