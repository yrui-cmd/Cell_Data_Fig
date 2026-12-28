"""Cell_Data_Fig reference projects. CLI commands never import a chart module."""
import argparse
import ast
import csv
import hashlib
import io
import json
import math
import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path

SOURCE = "绘图.py"
TABLES = ("数据.csv", "换数验证.csv")
OUTPUTS = ("重绘.svg", "换数重绘.svg")
HERE = Path(__file__).resolve()
SKILL = next((p for p in HERE.parents if (p / "SKILL.md").is_file()), None)
NOTES = """# 参考图重绘记录

## 1 结构
记录原图文件名、单个面板范围、画幅比例、绘图区、坐标轴方向与刻度、数据图元、图例布局。

## 2 样式
记录字体与字号、颜色、标记、线宽、间距、误差线与显著性标注。标出无法确认的部分。

## 3 数据
记录每列含义和单位、数值来源、重复值与统计规则。区分用户数据、读图估计和演示值。
说明换数验证.csv 改了哪个单元格，预期哪个可见图元会改变。

## 4 代码
记录 CHART_ID、各列到坐标或颜色的映射、自动重算内容和源码审核结果。

## 5 逐项对照
比较原图和重绘图，记录偏差与修订。核对两次换数结果是否符合预期。
"""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def external(directory):
    p = Path(directory).expanduser().resolve()
    require(not any((d / "SKILL.md").exists() for d in (p, *p.parents)),
            "请选择技能目录以外的项目路径")
    require(SKILL is None or (p != SKILL and SKILL not in p.parents),
            "请将项目存放在技能目录之外")
    return p


def read(path):
    require(path.is_file() and path.resolve().parent == path.parent,
            f"需要项目内的常规文件 {path.name}")
    return path.read_text(encoding="utf-8-sig")


def table(text, label):
    data = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    require(len(data) >= 2, f"{label} 需要表头和数据")
    header, rows = data[0], data[1:]
    require(header and all(h.strip() for h in header) and len(set(header)) == len(header),
            f"{label} 表头须非空、唯一")
    for i, row in enumerate(rows, start=2):
        require(len(row) == len(header), f"{label} 第 {i} 行列数与表头不一致")
    return header, rows


def init(image, out, data=None):
    p = external(out)
    ref = Path(image).resolve(strict=True)
    suffix = ref.suffix.lower()
    require(ref.is_file() and ref.stat().st_size and suffix in {
        ".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff", ".gif", ".pdf"},
        "请提供本地参考图或 PDF")
    if data:
        text = Path(data).read_text(encoding="utf-8-sig")
        table(text, TABLES[0])
    require(not p.exists(), "请指定一个新项目目录，避免覆盖已有文件")
    p.mkdir(parents=True, exist_ok=False)
    (p / ("原图" + suffix)).write_bytes(ref.read_bytes())
    (p / "重绘记录.md").write_text(NOTES, encoding="utf-8")
    if data:
        (p / TABLES[0]).write_text(text, encoding="utf-8-sig")
    return {"project": str(p), "reference": ref.name, "notes": "重绘记录.md"}


def inspect_source(text):
    tree = ast.parse(text, SOURCE)
    names = {"CHART_ID", "TITLE", "WIDTH", "HEIGHT", "COLUMNS"}
    fields = {}
    for stmt in tree.body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
            for target in targets:
                seq = isinstance(target, (ast.List, ast.Tuple))
                keys = target.elts if seq else [target]
                if any(isinstance(k, ast.Name) and k.id in names for k in keys):
                    values = ast.literal_eval(stmt.value) if seq else [ast.literal_eval(stmt.value)]
                    require(len(values) == len(keys), "常量定义不完整")
                    fields.update((k.id, v) for k, v in zip(keys, values) if isinstance(k, ast.Name))
    for key in ("CHART_ID", "TITLE"):
        require(isinstance(fields.get(key), str) and fields[key].strip(), f"请定义非空字符串 {key}")
    for key in ("WIDTH", "HEIGHT"):
        value = fields.get(key)
        require(type(value) in (float, int) and math.isfinite(value) and value > 0,
                f"请用正数定义画布 {key}")
    columns = fields.get("COLUMNS")
    require(isinstance(columns, (list, tuple)) and columns and
            all(isinstance(x, str) and x.strip() for x in columns), "COLUMNS 应为列名列表")
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "render"]
    require(len(funcs) == 1, "请定义一个 render(rows, headers) 函数")
    args = funcs[0].args
    require([a.arg for a in args.posonlyargs + args.args] == ["rows", "headers"] and
            not args.kwonlyargs and not args.vararg and not args.kwarg, "请使用 render(rows, headers)")
    require(any(isinstance(n, ast.Name) and n.id == "rows" and isinstance(n.ctx, ast.Load)
                for n in ast.walk(funcs[0])), "render 未读取 rows")
    # This is a source lint, not a code sandbox. A person or Codex reviews the whole file.
    allowed = set("math statistics html re decimal collections itertools functools operator "
                  "random colorsys typing string dataclasses bisect fractions __future__".split())
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            modules = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            require(not getattr(n, "level", 0) and all(m.split(".")[0] in allowed for m in modules),
                    f"第 {n.lineno} 行含外部模块或非绘图依赖")
        if isinstance(n, ast.Call):
            name = getattr(n.func, "id", getattr(n.func, "attr", ""))
            require(name not in {"open", "exec", "eval", "__import__", "compile", "read_bytes",
                                 "read_text", "write_bytes", "write_text", "input"},
                    f"第 {n.lineno} 行含文件读取、动态执行等操作")
        if isinstance(n, ast.Constant) and isinstance(n.value, (str, bytes)):
            require(not re.search(r"<(?:\w+:)?(?:image|foreignObject|script)\b|data:image|;base64,",
                                  str(n.value), re.I), f"第 {n.lineno} 行疑似嵌图或脚本")
    return fields


def check(directory):
    p = external(directory)
    fields = inspect_source(read(p / SOURCE))
    (head, first), (other, second) = [table(read(p / f), f) for f in TABLES]
    require(list(fields["COLUMNS"]) == head == other and len(first) == len(second),
            "两份 CSV 须与 COLUMNS 列名及次序一致，且数据行数一致")
    changes = []
    for i, (a, b) in enumerate(zip(first, second), 2):
        for key, old, new in zip(head, a, b):
            if old == new:
                continue
            try:
                x, y = Decimal(old), Decimal(new)
            except InvalidOperation:
                raise ValueError(f"换数验证只改数值。请检查第 {i} 行的 {key}") from None
            require(x.is_finite() and y.is_finite(), "换数验证需要有限数值")
            if x != y:
                changes.append([i, key])
    require(changes, "换数验证.csv 至少要修改一个数值")
    return {"id": fields["CHART_ID"], "rows": len(first), "changed_cells": changes,
            "source_sha256": hashlib.sha256((p / SOURCE).read_bytes()).hexdigest()}


GEO = {"rect": "x y width height rx ry", "line": "x1 y1 x2 y2", "circle": "cx cy r",
       "ellipse": "cx cy rx ry", "path": "d", "polygon": "points", "polyline": "points"}
PAINT = "fill stroke stroke-width opacity fill-opacity stroke-opacity"
SAFE = set(GEO) | {"svg", "g", "defs", "title", "desc", "text", "tspan",
                   "linearGradient", "radialGradient", "stop", "clipPath"}
NUMBER = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")


def normalized(value):
    # Treat a numeric spelling change (e.g. cx="2" to cx="2.0") as unchanged.
    return Decimal(value) if NUMBER.fullmatch(value) else value


def marks(svg):
    require(isinstance(svg, str), "render 必须返回 SVG 字符串")
    require(not re.search(r"<!DOCTYPE|<!ENTITY|<\?(?!xml\s)", svg, re.I), "禁止文档声明或外部内容")
    root = ET.fromstring(svg)
    prefix = "{http://www.w3.org/2000/svg}"
    require(root.tag in {"svg", prefix + "svg"}, "需要以 svg 为根元素")
    shapes = []
    for node in root.iter():
        tag = node.tag.removeprefix(prefix)
        require(tag in SAFE, f"不支持 SVG 元素 {tag}，请以图元和文字绘制")
        for name, value in node.attrib.items():
            key = name.rsplit("}", 1)[-1].lower()
            require(not key.startswith("on") and key not in {"src", "href", "style", "base"}
                    and not re.search(r"data\s*:|javascript\s*:|url\s*\((?!\s*#[-\w]+\s*\))|\\|/\*",
                                      value, re.I), "禁止图片、外部引用、脚本或内联 CSS")
    def walk(node, inherited=()):
        tag = node.tag.removeprefix(prefix)
        if tag not in GEO and tag not in {"svg", "g"}:
            return
        if node.get("display") == "none" or node.get("visibility") == "hidden" or node.get("opacity") == "0":
            return
        attrs = inherited + tuple(normalized(node.get(k, "")) for k in ("transform " + PAINT).split())
        if tag in GEO:
            shapes.append((tag, tuple(normalized(node.get(k, "")) for k in GEO[tag].split()), attrs))
        else:
            for child in node:
                walk(child, attrs)
    walk(root)
    require(shapes, "缺少可比较的非文字图元")
    return shapes


def verify(directory):
    p = external(directory)
    summary = check(p)
    rendered=[read(p / f) for f in OUTPUTS]
    if (p / "模板核查.json").exists():
        import style_review
        style_review.validate_project(p,*rendered)
    a, b = [marks(svg) for svg in rendered]
    require(a != b, "换数后非文字图元未改变。请核对数值到图元的映射")
    return {**summary, "mark_counts": [len(a), len(b)], "non_text_changed": True}


def render_pair(directory, render):
    """Call explicitly with an already reviewed Python function. No dynamic imports."""
    p = external(directory)
    check(p)
    results = []
    outlines = []
    for name in TABLES:
        header, rows = table(read(p / name), name)
        svg = render([r[:] for r in rows], header[:])
        outlines.append(marks(svg))
        require(outlines[-1] == marks(render(rows, header)),
                "相同数据重复绘制时图元变化。请固定随机种子或去掉不稳定因素")
        results.append(svg)
    require(outlines[0] != outlines[1], "仅文字变化或图形未变，请检查数据映射")
    if (p / "模板核查.json").exists():
        import style_review
        style_review.validate_project(p,*results)
    for name in OUTPUTS:
        path = p / name
        require(not path.is_symlink() and (not path.exists() or path.stat().st_nlink == 1),
                f"禁止写入链接文件 {name}")
    for name, svg in zip(OUTPUTS, results):
        (p / name).write_bytes(svg.encode("utf-8"))
    return verify(p)


def main():
    parser = argparse.ArgumentParser(description="管理参考图重绘项目，命令行检查不会执行绘图源码")
    commands = parser.add_subparsers(dest="action", required=True)
    start = commands.add_parser("init", help="创建外部项目")
    start.add_argument("image")
    start.add_argument("--out", required=True)
    start.add_argument("--csv")
    for cmd in ("check", "verify"):
        commands.add_parser(cmd).add_argument("project")
    args = parser.parse_args()
    try:
        if args.action == "init":
            result = init(args.image, args.out, args.csv)
        else:
            result = {"check": check, "verify": verify}[args.action](args.project)
    except (OSError, ValueError, SyntaxError, TypeError, csv.Error, ET.ParseError, OverflowError) as ex:
        parser.exit(1, f"检查未通过，{ex}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
