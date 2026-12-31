import os
import shutil
import tempfile
from pathlib import Path

from backup import checked, digest
from retention import manifest


def restore(root, folder, names, staged=False, output=None):
    data = manifest(folder)
    target = Path(output).resolve() if output else root
    layer = "index" if staged else data["layer"]
    entries = data["index"] if staged else data["items"]
    todo = []
    for name in names:
        if name not in entries:
            raise ValueError(f"备份中无此版本 {name!r}")
        dest = checked(target, name)
        item = entries[name]
        if staged and not output:
            raise ValueError("请用 --output 指定暂存版本的导出目录，避免覆盖当前索引")
        if os.path.lexists(dest):
            raise ValueError(f"目标已存在，使用 --output 导出到空目录 {name!r}")
        src = checked(folder, layer + "/" + name)
        kind = item.get("type", "file")
        if kind == "absent":
            raise ValueError("当时该文件不存在")
        if kind == "file" and (
            src.is_symlink() or not src.is_file() or digest(src) != item["sha256"]
        ):
            raise ValueError("备份校验失败")
        todo.append((dest, src, item, kind))
    for dest, src, item, kind in todo:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if kind == "link":
            os.symlink(item["target"], dest)
        elif kind == "directory":
            dest.mkdir()
        elif kind == "file":
            with tempfile.NamedTemporaryFile(dir=dest.parent) as tmp:
                with src.open("rb") as f:
                    shutil.copyfileobj(f, tmp)
                tmp.flush()
                if digest(Path(tmp.name)) != item["sha256"]:
                    raise ValueError("导出校验失败")
                mode = int(item["mode"], 8) if staged else item["mode"]
                os.fchmod(tmp.fileno(), mode & 0o777)
                os.link(tmp.name, dest)
        else:
            raise ValueError("未知备份类型")
