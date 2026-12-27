"""Save an independent macOS board. A project contains template IDs and rows, never code from the user."""
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

LIMIT = 48 * 1024 * 1024

def read_project(folder):
    path = Path(folder) / "project.json"
    if not path.exists():
        return {"version": 1}
    if not path.is_file() or path.is_symlink() or path.stat().st_size > LIMIT:
        raise ValueError("画板项目文件异常。")
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("请使用与此项目匹配的画板。")
    state = data.get("page")
    if not isinstance(state, dict) or not isinstance(data.get("sources"), dict):
        raise ValueError("项目缺少画板信息。")
    charts = state.get("charts")
    if (not isinstance(charts, list) or not charts or
            not isinstance(state.get("active"), int) or not 0 <= state["active"] < len(charts) or
            not isinstance(state.get("columns"), int) or state["columns"] < 0 or
            not isinstance(state.get("landscape"), bool)):
        raise ValueError("无效的项目布局。")
    for c in charts:
        if (not isinstance(c, dict) or not isinstance(c.get("key"), str) or
                not isinstance(c.get("headers"), list) or not isinstance(c.get("rows"), list)
                or not all(isinstance(r, list) for r in c["rows"])):
            raise ValueError("项目表格不完整。")
    return data

def snapshot(page):
    sources = {}
    charts = []
    for chart in page.charts:
        sources[chart.key] = hashlib.sha256(page.lib.source(chart.key).encode("utf-8")).hexdigest()
        charts.append({"key": chart.key, "headers": chart.headers, "rows": chart.rows})
    doc = {"version": 1, "sources": sources, "page": {"charts": charts, "active": page.active,
           "landscape": bool(page.landscape), "columns": page.columns}}
    raw = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(raw) > LIMIT:
        raise ValueError("项目数据过大，请单独导出源码与数据。")
    return raw

def seal(bundle):
    # An exported document has different resources. Seal only this fresh copy with a local ad hoc signature.
    for args in (["--force", "--sign", "-", "--timestamp=none"], ["--verify", "--strict"]):
        result = subprocess.run(["/usr/bin/codesign", *args, str(bundle)], capture_output=True, timeout=180)
        if result.returncode:
            raise ValueError("无法完成 Mac 项目签名或校验。"+result.stderr.decode("utf-8","replace")[-380:])

def save_app(page, dest):
    if sys.platform != "darwin":
        raise ValueError("请在 Mac 上导出可编辑 APP。")
    base = Path(page.lib.runtime).resolve()
    dest = Path(dest).expanduser().absolute()
    if (base.suffix.lower() != ".app" or
            not (base/"Contents/MacOS/Cell_Data_Fig").is_file() or
            not (base/"Contents/Resources/board/main.py").is_file()):
        raise ValueError("未找到 Mac 画板，请从完整安装包恢复。")
    if (dest.suffix.lower() != ".app" or dest.exists() or dest.is_symlink()
            or dest.resolve().is_relative_to(base)):
        raise ValueError("请选择新的 .app 名称，保留原有项目。")
    raw = snapshot(page)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".cdf-export-") as t:
        bundle = Path(t)/"Cell_Data_Fig.app"
        shutil.copytree(base, bundle, symlinks=True, copy_function=shutil.copy)
        folder = bundle/"Contents/Resources/board"
        project = folder/"project.json"
        if project.is_symlink() or not project.resolve().is_relative_to(bundle.resolve()):
            raise ValueError("项目目录异常。")
        project.write_bytes(raw)
        read_project(folder)
        seal(bundle)
        if dest.exists() or dest.is_symlink():
            raise ValueError("该文件已存在，请选择其他名称。")
        bundle.rename(dest)
    return dest
