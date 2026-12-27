# -*- coding: utf-8 -*-
# C0086_R  单轴散点小提琴图 · 选择性    小提琴图
# 运行  python 绘图.py
# 打开数据表和画板  python 绘图.py --live
# 样表为版式试稿。图形、刻度和数据标签由本表驱动。
CHART_ID = 'C0086_R'
TITLE = '小提琴图叠加散点'
WIDTH, HEIGHT = (143, 217)
COLUMNS = ['Group', 'Value']

import csv
import math
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_CSV = SCRIPT_DIR / "数据.csv"
_NAN, _INF = math.nan, math.inf


def read_table(path=DEFAULT_CSV):
    """读取 UTF-8 CSV 或制表符表格，保留第一列的文字和数值精度。"""
    with Path(path).open("r", encoding="utf-8-sig", newline="") as fp:
        sep = "\t" if "\t" in fp.readline() else ","
        fp.seek(0)
        data = [[v.strip() for v in row] for row in csv.reader(fp, delimiter=sep) if row]
    if len(data) < 2:
        raise ValueError("数据表需要表头和至少一行数据。")
    for line, row in enumerate(data[1:], 2):
        if len(row) != len(data[0]):
            raise ValueError(f"第 {line} 行有 {len(row)} 列，表头为 {len(data[0])} 列。")
    return data[0], data[1:]


def _unpack(values, size):
    return values[:size] if len(values) >= size else list(values) + [None] * (size - len(values))


def _array(*args):
    return _new("Array", *args)


def _parse_int(value, radix=10, *_):
    return int(_str(value), int(radix))


def render(rows=None, headers=None):
    """从当前数据重算并生成 SVG。也可以直接传入二维列表和列名。"""
    if rows is None:
        headers, rows = read_table(DEFAULT_CSV)
    elif headers is None:
        headers = COLUMNS
    table = [list(headers)] + [list(row) for row in rows]
    return _make_chart()(table)


def _optional(obj, name, *args):
    return _call(obj, name, *args) if obj is not None else None


def _distance(*coords):
    # 归一化后求距离，保持散点避让时的相同舍入顺序。
    peak = max(map(abs, coords), default=0)
    if not peak or math.isinf(peak):
        return peak
    value = correction = 0.0
    for coord in coords:
        scaled = coord / peak
        term = scaled * scaled - correction
        total = value + term
        correction = (total - value) - term
        value = total
    return math.sqrt(value) * peak

# 单图绘制过程

def _scale_values(values, intervals=5, zero=False):
    a,b = min(values),max(values)
    if zero: a,b=min(0,a),max(0,b)
    if not b>a:
        margin = abs(a)*0.1 or 1
        a,b = (0,1) if zero and a==0 else (a-margin,b+margin)
    unit = (b-a)/intervals
    scale = 10 ** math.floor(math.log10(unit))
    step = next(i*scale for i in (1,2,2.5,5,10,20) if i*scale >= unit*0.999999)
    i,j = math.floor(a/step), math.ceil(b/step)
    ticks = [float(f'{u*step:.12g}') for u in range(i,j+1)]
    return [ticks[0],ticks[-1]],ticks

def _make_chart():
    """本图的数值变换、图层、标注与输出函数。"""

    def validateRows(rows=None, *_extra):
        if _bool(
            (_v1 if _bool(_v1 := (not _bool(_static("Array", "isArray", rows)))) else (len(rows) < 3))
        ):
            return "请按示例提供至少 3 行数据。"
        for _row2 in _call(rows, "entries"):
            i, r = _unpack(_row2, 2)
            if _bool(
                (
                    _v3
                    if _bool(_v3 := (not _bool(_static("Array", "isArray", r))))
                    else (not _eq(len(r), len(headers)))
                )
            ):
                return _add(_add(_add(_add("第 ", _add(i, 1)), " 行需要 "), len(headers)), " 列。")
            if _bool(
                (
                    _v5
                    if _bool(
                        _v5 := _eq(_call(_str(("" if (_v4 := _get(r, 0)) is None else _v4)), "trim"), "")
                    )
                    else _call(
                        _call(r, "slice", 1),
                        "some",
                        (lambda v=None, *_extra: not _bool(_static("Number", "isFinite", v))),
                    )
                )
            ):
                return _add(_add("请检查第 ", _add(i, 1)), " 行的数值。")
        return ""

    def stepFor(span=None, n=None, *_extra):
        if n is None:
            n = 5
        unit = max(1e-13, _div(span, max(1, n)))
        dec = 10 ** math.floor(math.log10(unit))
        return (
            _call([1, 2, 2.5, 5, 10], "find", (lambda a=None, *_extra: a >= (_div(unit, dec) - 1e-10)))
            * dec
        )

    def spanOf(lo=None, hi=None, x=None, pad=None, *_extra):
        if pad is None:
            pad = 0.035
        l = _static("Math", "min", lo, *x)
        h = _static("Math", "max", hi, *x)
        if _bool((_eq(h, hi) if _bool(_v6 := _eq(l, lo)) else _v6)):
            return [lo, hi]
        d = stepFor((h - l), 8)
        return [
            ((math.floor(_div((l - ((h - l) * pad)), d)) * d) if _bool((l < lo)) else lo),
            ((math.ceil(_div(_add(h, ((h - l) * pad)), d)) * d) if _bool((h > hi)) else hi),
        ]

    def graduations(domain=None, ticks=None, n=None, *_extra):
        if n is None:
            n = len(ticks) - 1
        a, b = _unpack(domain, 2)
        if _bool(
            (
                (b < _add(_call(ticks, "at", (-1)), ((_get(ticks, 1) - _get(ticks, 0)) * 0.99)))
                if _bool(
                    _v8 := (
                        (a > (_get(ticks, 0) - ((_get(ticks, 1) - _get(ticks, 0)) * 0.99)))
                        if _bool(_v7 := (len(ticks) > 1))
                        else _v7
                    )
                )
                else _v8
            )
        ):
            return ticks
        d = stepFor((b - a), n)
        m = math.ceil((_div(a, d) - 1e-9))
        return range_(
            max(1, (_add(1, math.floor(_add(_div(b, d), 1e-9))) - m)),
            (lambda i=None, *_extra: fmt((_add(m, i) * d), 10)),
        )

    def labelNumber(v=None, d=None, *_extra):
        if d is None:
            d = 2
        if _bool((not _bool(v))):
            return "0"
        if _bool((_v9 if _bool(_v9 := (abs(v) >= 100000)) else (abs(v) < 0.0001))):
            return _call(v, "toExponential", 1)
        return _str(fmt(v, d))

    def quantile(s=None, p=None, *_extra):
        f = clamp(p, 0, 1) * (len(s) - 1)
        i = math.floor(f)
        return mix(_get(s, i), _get(s, min(_add(i, 1), (len(s) - 1))), (f - i))

    def density(s=None, h=None, *_extra):
        k = _div(1, ((_static("Math", "sqrt", TAU) * h) * len(s)))
        return lambda x=None, *_extra: (
            k
            * sum_(_call(s, "map", (lambda v=None, *_extra: math.exp(((-0.5) * (_div((x - v), h) ** 2))))))
        )

    def dodge(items=None, distance=None, half=None, *_extra):
        sorted_ = _call([*items], "sort", (lambda a=None, b=None, *_extra: _get(a, "y") - _get(b, "y")))
        result = []
        i = 0
        while _bool((i < len(sorted_))):
            j = _add(i, 1)
            while _bool(
                (
                    ((_get(_get(sorted_, j), "y") - _get(_get(sorted_, i), "y")) < distance)
                    if _bool(_v10 := (j < len(sorted_)))
                    else _v10
                )
            ):
                j = _add(j, 1)
            band = _call(
                _call(sorted_, "slice", i, j),
                "sort",
                (lambda a=None, b=None, *_extra: _get(a, "index") - _get(b, "index")),
            )
            u = 0
            while _bool((u < len(band))):
                _call(
                    result,
                    "push",
                    {
                        **_get(band, u),
                        "dx": (
                            0 if _bool(_eq(len(band), 1)) else (half * (_div((u * 2), (len(band) - 1)) - 1))
                        ),
                    },
                )
                u = _add(u, 1)
            i = j
        return result

    def scene(rows=None, head=None, *_extra):
        if head is None:
            head = headers

        def layer(color=None, fn=None, motion=None, *_extra):
            nonlocal active, list_
            if motion is None:
                motion = "sweep"
            old = list_
            prev = active
            active = {"kind": "layer", "color": color, "motion": motion, "points": [], "children": []}
            _call(list_, "push", active)
            list_ = _get(active, "children")
            fn()
            list_ = old
            active = prev

        def mark(x=None, y=None, row=None, *_extra):
            if row is None:
                row = 0
            if _bool(active):
                _call(
                    _get(active, "points"),
                    "push",
                    [
                        x,
                        y,
                        clamp(
                            (
                                row
                                if _bool(_eq(_type(row), "number"))
                                else (0 if (_v11 := _call(index, "get", row)) is None else _v11)
                            ),
                            0,
                            (len(rows) - 1),
                        ),
                    ],
                )

        def line(
            x1=None, y1=None, x2=None, y2=None, color=None, weight_2=None, dash=None, alpha=None, *_extra
        ):
            if color is None:
                color = ink
            if weight_2 is None:
                weight_2 = 1
            if dash is None:
                dash = []
            if alpha is None:
                alpha = 1
            _call(
                list_,
                "push",
                {
                    "kind": "line",
                    "x1": x1,
                    "y1": y1,
                    "x2": x2,
                    "y2": y2,
                    "stroke": color,
                    "weight": weight_2,
                    "dash": dash,
                    "alpha": alpha,
                },
            )

        def rect(
            x=None, y=None, w_2=None, h=None, fill=None, stroke=None, weight_2=None, alpha=None, *_extra
        ):
            if stroke is None:
                stroke = "none"
            if weight_2 is None:
                weight_2 = 0
            if alpha is None:
                alpha = 1
            if _bool((w_2 < 0)):
                x = _add(x, w_2)
                w_2 = -w_2
            if _bool((h < 0)):
                y = _add(y, h)
                h = -h
            _call(
                list_,
                "push",
                {
                    "kind": "rect",
                    "x": x,
                    "y": y,
                    "w": w_2,
                    "h": h,
                    "fill": fill,
                    "stroke": stroke,
                    "weight": weight_2,
                    "alpha": alpha,
                },
            )

        def dot(x=None, y=None, r=None, fill=None, stroke=None, weight_2=None, alpha=None, *_extra):
            if stroke is None:
                stroke = "none"
            if weight_2 is None:
                weight_2 = 0
            if alpha is None:
                alpha = 1
            if _bool((r > 0)):
                _call(
                    list_,
                    "push",
                    {
                        "kind": "circle",
                        "x": x,
                        "y": y,
                        "r": r,
                        "fill": fill,
                        "stroke": stroke,
                        "weight": weight_2,
                        "alpha": alpha,
                    },
                )

        def text(
            x=None,
            y=None,
            s=None,
            size=None,
            align=None,
            angle=None,
            fill=None,
            bold=None,
            italic=None,
            font_2=None,
            *_extra,
        ):
            if size is None:
                size = 14
            if align is None:
                align = "middle"
            if angle is None:
                angle = 0
            if fill is None:
                fill = ink
            if bold is None:
                bold = False
            if italic is None:
                italic = False
            if font_2 is None:
                font_2 = "Arial"
            if _bool(((s is not None) if _bool(_v12 := (not _eq(s, ""))) else _v12)):
                _call(
                    list_,
                    "push",
                    {
                        "kind": "text",
                        "x": x,
                        "y": y,
                        "s": _str(s),
                        "size": size,
                        "align": align,
                        "angle": angle,
                        "fill": fill,
                        "bold": bold,
                        "italic": italic,
                        "font": font_2,
                    },
                )

        def path(
            points=None, stroke=None, weight_2=None, fill=None, closed=None, alpha=None, dash=None, *_extra
        ):
            if stroke is None:
                stroke = ink
            if weight_2 is None:
                weight_2 = 1
            if fill is None:
                fill = "none"
            if closed is None:
                closed = False
            if alpha is None:
                alpha = 1
            if dash is None:
                dash = []
            if _bool((len(points) > 1)):
                _call(
                    list_,
                    "push",
                    {
                        "kind": ("polygon" if _bool(closed) else "polyline"),
                        "points": points,
                        "stroke": stroke,
                        "weight": weight_2,
                        "fill": fill,
                        "alpha": alpha,
                        "dash": dash,
                    },
                )

        def poly(points=None, fill=None, stroke=None, weight_2=None, alpha=None, *_extra):
            if stroke is None:
                stroke = "none"
            if weight_2 is None:
                weight_2 = 0
            if alpha is None:
                alpha = 1
            path(points, stroke, weight_2, fill, True, alpha)

        def gradient(stops=None, *args):
            args = list(args)
            id = _add("gC0086_R_", len(result))
            _call(result, "push", {"kind": "gradient", "id": id, "stops": stops, "args": args})
            return _add(_add("url(#", id), ")")

        error = validateRows(rows)
        if _bool(error):
            raise ValueError(error)
        result = []
        index = _new("Map", _call(rows, "map", (lambda row=None, i=None, *_extra: [row, i])))
        list_ = result
        active = None
        cfg = {
            "frame": [50, 12, 133, 136],
            "range": [0, 1],
            "ticks": [0, 0.5, 1],
            "font": 11.1,
            "ylabel": head[1],
            "yx": 22,
            "ys": 10.0,
            "angle": (-45),
            "xshift": 4,
            "xgap": 10,
            "xs": 12.1,
            "places": None,
            "stroke": 0.62,
            "sw": 0.45,
            "edge": "#665453",
            "at": [62, 87, 112],
            "smooth": 0.071,
            "bw": 20,
            "points": True,
            "opacity": 0.45,
            "jitter": 2.18,
            "radius": 0.78,
            "fill": "#a04436",
            "note": [],
        }
        _parts13 = _get(cfg, "frame")
        L, T, R, B = _unpack(_parts13, 4)
        _parts14 = _get(cfg, "range")
        minY, maxY = _unpack(_parts14, 2)
        font = _get(cfg, "font")
        weight = _get(cfg, "stroke")
        axis = _v15 if _bool(_v15 := _get(cfg, "axis")) else "#282828"
        tfont = _v16 if _bool(_v16 := _get(cfg, "tick")) else font
        by = groups(rows)
        n = len(by)
        if n > 8: raise ValueError("请将超过八组的数据分图。")
        cfg["at"] = [L+(R-L)*(i+0.5)/n for i in range(n)]
        cfg["bw"] = min(cfg["bw"], (R-L)/n*0.78)
        cfg["xs"] = min(cfg["xs"],(R-L)/n*0.84)
        cfg["ylabel"] = head[1]
        if "xlabel" in cfg: cfg["xlabel"][2] = head[0]
        values = col(rows,1)
        low,high = min(values),max(values)
        gap = ((high-low) or abs(low) or 1)*.045
        (minY,maxY),cfg["ticks"] = _scale_values([low-gap,high+gap],4)
        if "smooth" in cfg and low>=0 and high<=1 and high-low>=.55:
            minY,maxY,cfg["ticks"] = 0,1,[0,.5,1]
        cfg["places"] = None
        if "smooth" in cfg:
            cfg["smooth"] = .071 * (maxY-minY)
            cfg["jitter"] = min(cfg["jitter"],cfg["bw"]*.12)
            cfg["font"] = min(10, 50/max(4, max(len(f"{x:.4g}") for x in cfg["ticks"])))
        names = _call(by, "map", (lambda q=None, *_extra: _get(q, 0)))
        transform = (
            (lambda v=None, *_extra: math.log10(v))
            if _bool(_get(cfg, "log"))
            else (lambda v=None, *_extra: v)
        )
        vals = _call(col(rows, 1), "map", transform)
        dy = spanOf(minY, maxY, vals, (0.07 if (_v17 := _get(cfg, "pad")) is None else _v17))
        Y = scale(*dy, B, T)

        def fy(v=None, *_extra):
            return Y(transform(v))

        labels = _get(cfg, "ticks")
        ext = _v18 if _bool(_v18 := (not _eq(_get(dy, 0), minY))) else (not _eq(_get(dy, 1), maxY))
        levels = graduations(dy, labels, min(6, len(labels))) if _bool(ext) else labels
        pitch = _div((R - L), n)

        def cx(i=None, *_extra):
            return _add(L, (pitch * _add(i, 0.5))) if (_v19 := _get(_get(cfg, "at"), i)) is None else _v19

        mid = _div(_add(L, R), 2)

        def colour(i=None, *_extra):
            return _get(palette, _mod(i, len(palette)))

        def small(v=None, places=None, *_extra):
            return (
                _call(v, "toFixed", places)
                if _bool(((abs(v) < 10000) if _bool(_v20 := _eq(_type(places), "number")) else _v20))
                else labelNumber(v, 4)
            )

        def fmtTick(v=None, i=None, *_extra):
            return (
                _get(_get(cfg, "strings"), i)
                if _bool(((not _bool(ext)) if _bool(_v21 := _get(cfg, "strings")) else _v21))
                else (
                    _add(
                        "10",
                        _call(
                            _call(
                                _call(_str(v), "split", ""),
                                "map",
                                (
                                    lambda d=None, *_extra: (
                                        _v22 if _bool(_v22 := _get("⁰¹²³⁴⁵⁶⁷⁸⁹", d)) else "⁻"
                                    )
                                ),
                            ),
                            "join",
                            "",
                        ),
                    )
                    if _bool(_get(cfg, "log"))
                    else small(v, _get(cfg, "places"))
                )
            )

        if _bool(_get(cfg, "title")):
            text(*_get(cfg, "title"))
        if _bool(_get(cfg, "ylabel")):
            lines = _call(_get(cfg, "ylabel"), "split", "|")
            s = _v23 if _bool(_v23 := _get(cfg, "ys")) else font
            x = _v24 if _bool(_v24 := _get(cfg, "yx")) else (s * 1.05)
            y = _v25 if _bool(_v25 := _get(cfg, "yy")) else _div(_add(T, B), 2)
            _call(
                lines,
                "forEach",
                (
                    lambda label=None, i=None, *_extra: text(
                        _add(x, ((i * s) * 1.12)),
                        y,
                        label,
                        s,
                        "middle",
                        (-90),
                        ink,
                        (not _bool((not _bool(_get(cfg, "ybold"))))),
                    )
                ),
            )
        if _bool(_get(cfg, "xlabel")):
            text(*_get(cfg, "xlabel"))
        if _bool(_get(cfg, "note")):
            _call(_get(cfg, "note"), "forEach", (lambda p=None, *_extra: text(*p)))
        if _bool(_get(cfg, "rules")):
            _call(_get(cfg, "rules"), "forEach", (lambda p=None, *_extra: line(*p)))
        if _bool((not _bool(_get(cfg, "hideAxis")))):
            if _bool(_get(cfg, "frameBox")):
                rect(L, T, (R - L), (B - T), "none", axis, weight)
            else:
                if _bool((not _bool(_get(cfg, "noY")))):
                    line(L, T, L, B, axis, weight)
                if _bool((not _bool(_get(cfg, "noX")))):
                    line(L, B, R, B, axis, weight)

            def _fn29(v=None, i=None, *_extra):
                y_2 = Y(v)
                label = fmtTick(v, i)
                len_ = (font * 0.31) if (_v26 := _get(cfg, "ytick")) is None else _v26
                if _bool(_get(cfg, "grid")):
                    line(
                        L,
                        y_2,
                        R,
                        y_2,
                        _get(cfg, "grid"),
                        ((weight * 0.8) if (_v27 := _get(cfg, "gw")) is None else _v27),
                    )
                if _bool(_get(cfg, "noLabels")):
                    return
                if _bool(len_):
                    line((L - len_), y_2, L, y_2, axis, weight)
                gap = (font * 0.25) if (_v28 := _get(cfg, "ygap")) is None else _v28
                if _bool((not _eq(label, ""))):
                    text(
                        ((L - len_) - gap),
                        _add(y_2, (tfont * 0.34)),
                        label,
                        min(tfont, _div((((L - len_) - gap) - 1), (0.57 * len(label)))),
                        "end",
                    )

            _call(levels, "forEach", _fn29)
            if _bool((_get(cfg, "ref") is not None)):
                line(
                    L,
                    Y(_get(cfg, "ref")),
                    R,
                    Y(_get(cfg, "ref")),
                    (_v30 if _bool(_v30 := _get(cfg, "refColor")) else ink),
                    (_v31 if _bool(_v31 := _get(cfg, "refWidth")) else weight),
                    (_v32 if _bool(_v32 := _get(cfg, "refDash")) else [(3 * weight), (3 * weight)]),
                )
            i = 0
            while _bool((i < n)):
                x_2 = cx(i)
                angle = _v33 if _bool(_v33 := _get(cfg, "angle")) else 0
                h = (font * 0.31) if (_v34 := _get(cfg, "xtick")) is None else _v34
                if _bool(_get(cfg, "xgrid")):
                    line(x_2, T, x_2, B, _get(cfg, "xgrid"), (weight * 0.6))
                if _bool(h):
                    line(x_2, B, x_2, _add(B, h), axis, weight)
                if _bool((not _bool(_get(cfg, "noNames")))):
                    lab = _call(_str(_get(names, i)), "split", "|")
                    s_2 = _v35 if _bool(_v35 := _get(cfg, "xs")) else font

                    def _fn38(v=None, j=None, *_extra):
                        return text(
                            _add(x_2, (_v36 if _bool(_v36 := _get(cfg, "xshift")) else 0)),
                            _add(
                                _add(
                                    B,
                                    (
                                        _add(h, (1.08 * s_2))
                                        if (_v37 := _get(cfg, "xgap")) is None
                                        else _v37
                                    ),
                                ),
                                ((j * s_2) * 1.06),
                            ),
                            v,
                            s_2,
                            ("end" if _bool(angle) else "middle"),
                            angle,
                            (colour(i) if _bool(_get(cfg, "xcolors")) else ink),
                            (not _bool((not _bool(_get(cfg, "xbold"))))),
                            (not _bool((not _bool(_get(cfg, "xitalic"))))),
                        )

                    _call(lab, "forEach", _fn38)
                i = _add(i, 1)
        if _bool(_get(cfg, "compare")):
            for _row39 in _get(cfg, "compare"):
                a = _get(_row39, 0)
                b = _get(_row39, 1)
                y_2 = _get(_row39, 2)
                s_3 = _get(_row39, 3)
                _arg40 = _get(_row39, 4)
                h_2 = 0 if _arg40 is None else _arg40
                _arg41 = _get(_row39, 5)
                fs = font if _arg41 is None else _arg41
                _arg42 = _get(_row39, 6)
                bold = False if _arg42 is None else _arg42
                _arg43 = _get(_row39, 7)
                w_2 = weight if _arg43 is None else _arg43
                _arg44 = _get(_row39, 8)
                dh = (0.37 * fs) if _arg44 is None else _arg44
                x_3 = cx(a)
                z = cx(b)
                path([[x_3, _add(y_2, h_2)], [x_3, y_2], [z, y_2], [z, _add(y_2, h_2)]], axis, w_2)
                text(_div(_add(x_3, z), 2), (y_2 - dh), s_3, fs, "middle", 0, ink, bold)

        def jitter(i_2=None, r=None, *_extra):
            if r is None:
                r = 1
            return (math.sin(_add((i_2 * 158.3413), 1.731)) * math.sin(_add((i_2 * 31.5538), 1.831))) * r

        def stats(s_4=None, *_extra):
            a_2 = _call(_call(s_4, "slice"), "sort", (lambda a_3=None, b_2=None, *_extra: a_3 - b_2))
            return [
                _get(a_2, 0),
                quantile(a_2, 0.25),
                quantile(a_2, 0.5),
                quantile(a_2, 0.75),
                _call(a_2, "at", (-1)),
            ]

        half = _div((_v45 if _bool(_v45 := _get(cfg, "bw")) else (pitch * 0.78)), 2)
        w = weight if (_v46 := _get(cfg, "sw")) is None else _v46
        span = _get(dy, 1) - _get(dy, 0)
        smoothFactor = _static("Math", "pow", _div(span, (maxY - minY)), 0.5)

        def thickness(a_2=None, i_2=None, *_extra):
            return a_2 if _bool(_eq(_type(a_2), "number")) else _get(a_2, i_2)

        if _bool(_get(cfg, "tiles")):
            for p in _get(cfg, "tiles"):
                rect(*p)
        count = min(n, 6)
        j = 0
        while _bool((j < count)):

            def _fn73(*_extra):
                i_2 = j
                while _bool((i_2 < n)):

                    def amp(v=None, *_extra):
                        return _div((half * kde(v)), peak)

                    _parts47 = _get(by, i_2)
                    name, s_4 = _unpack(_parts47, 2)
                    x_4 = cx(i_2)
                    c = colour(i_2)
                    values = _call(
                        _call(col(s_4, 1), "map", transform),
                        "sort",
                        (lambda a_3=None, b_3=None, *_extra: a_3 - b_3),
                    )
                    h_3 = max((span * 0.001), (thickness(_get(cfg, "smooth"), i_2) * smoothFactor))
                    _parts48 = stats(values)
                    a_2, q1, m, q3, b_2 = _unpack(_parts48, 5)
                    kde = density(values, h_3)
                    low = max(
                        _get(dy, 0), (a_2 - (h_3 * (0 if (_v49 := _get(cfg, "cut")) is None else _v49)))
                    )
                    high = min(
                        _get(dy, 1), _add(b_2, (h_3 * (0 if (_v50 := _get(cfg, "cut")) is None else _v50)))
                    )
                    knots = range_(161, (lambda l=None, *_extra: mix(low, high, _div(l, 160))))
                    peak = _static("Math", "max", *_call(knots, "map", kde), 1e-15)
                    edge = (
                        c
                        if _bool(_eq(_get(cfg, "edge"), "series"))
                        else (_v51 if _bool(_v51 := _get(cfg, "edge")) else axis)
                    )

                    def side(sgn=None, *_extra):
                        return _call(
                            knots, "map", (lambda v=None, *_extra: [_add(x_4, (sgn * amp(v))), Y(v)])
                        )

                    hull = _call(side(1), "concat", _call(side((-1)), "reverse"))
                    if _bool((not _bool(_optional(_get(cfg, "blank"), "includes", i_2)))):
                        if _bool((not _bool(_get(cfg, "open")))):
                            poly(
                                hull, c, "none", 0, (0.91 if (_v52 := _get(cfg, "alpha")) is None else _v52)
                            )
                        if _bool(w):
                            path(
                                hull,
                                edge,
                                w,
                                "none",
                                True,
                                (1 if (_v53 := _get(cfg, "edgeAlpha")) is None else _v53),
                            )
                    obs = (
                        dodge(
                            _call(
                                s_4,
                                "map",
                                (lambda r=None, t=None, *_extra: {"index": t, "y": fy(_get(r, 1))}),
                            ),
                            (_get(cfg, "radius") * 2.2),
                            (half * 0.79),
                        )
                        if _bool(_get(cfg, "dodge"))
                        else None
                    )
                    map_ = (
                        _new(
                            "Map",
                            _call(obs, "map", (lambda e=None, *_extra: [_get(e, "index"), _get(e, "dx")])),
                        )
                        if _bool(_v54 := obs)
                        else _v54
                    )
                    if _bool(_get(cfg, "points")):
                        for _row55 in _call(s_4, "entries"):
                            id, r = _unpack(_row55, 2)
                            v = transform(_get(r, 1))
                            px = _add(
                                x_4,
                                (
                                    _call(map_, "get", id)
                                    if _bool(map_)
                                    else jitter(
                                        _add((id * 2), (i_2 * 53)),
                                        thickness(
                                            (
                                                (half * 0.87)
                                                if (_v56 := _get(cfg, "jitter")) is None
                                                else _v56
                                            ),
                                            i_2,
                                        ),
                                    )
                                ),
                            )
                            dot(
                                px,
                                Y(v),
                                ((font * 0.125) if (_v57 := _get(cfg, "radius")) is None else _v57),
                                (_v58 if _bool(_v58 := _get(cfg, "fill")) else c),
                                (_v59 if _bool(_v59 := _get(cfg, "rim")) else "none"),
                                (0.5 if (_v60 := _get(cfg, "rw")) is None else _v60),
                                (0.83 if (_v61 := _get(cfg, "opacity")) is None else _v61),
                            )
                    for r_2 in s_4:
                        mark(x_4, fy(_get(r_2, 1)), r_2)
                    inner = _v62 if _bool(_v62 := _get(cfg, "inner")) else ""
                    bar = _v63 if _bool(_v63 := _get(cfg, "inside")) else ink
                    bw = _v64 if _bool(_v64 := _get(cfg, "bar")) else w
                    if _bool((_v65 if _bool(_v65 := _eq(inner, "bands")) else _eq(inner, "middle"))):
                        for z_2 in [m] if _bool(_eq(inner, "middle")) else [q1, m, q3]:
                            a_3 = amp(z_2)
                            line(
                                (x_4 - a_3),
                                Y(z_2),
                                _add(x_4, a_3),
                                Y(z_2),
                                bar,
                                (bw * (1.16 if _bool(_eq(z_2, m)) else 0.72)),
                                (
                                    (_v66 if _bool(_v66 := _get(cfg, "dash")) else [])
                                    if _bool(_eq(z_2, m))
                                    else (
                                        _v67
                                        if _bool(_v67 := _get(cfg, "qdash"))
                                        else [(1.3 * bw), (1.3 * bw)]
                                    )
                                ),
                            )
                    if _bool((_v68 if _bool(_v68 := _eq(inner, "box")) else _eq(inner, "tick"))):
                        tw = _v69 if _bool(_v69 := _get(cfg, "boxw")) else (half * 0.65)
                        if _bool(_eq(inner, "box")):
                            line(x_4, Y(b_2), x_4, Y(a_2), bar, (bw * 0.76))
                        rect(
                            (x_4 - _div(tw, 2)),
                            Y(q3),
                            tw,
                            (Y(q1) - Y(q3)),
                            (_v70 if _bool(_v70 := _get(cfg, "boxfill")) else white),
                            bar,
                            bw,
                        )
                        line((x_4 - _div(tw, 2)), Y(m), _add(x_4, _div(tw, 2)), Y(m), bar, (bw * 1.9))
                    if _bool((_v71 if _bool(_v71 := _eq(inner, "point")) else _eq(inner, "stick"))):
                        line(x_4, Y(q1), x_4, Y(q3), bar, bw)
                        dot(x_4, Y(m), (_v72 if _bool(_v72 := _get(cfg, "mr")) else bw), bar)
                    if _bool(_eq(inner, "median")):
                        line(x_4, Y(a_2), x_4, Y(b_2), bar, (bw * 0.41))
                        line(x_4, Y(q1), x_4, Y(q3), bar, (bw * 2.4))
                        dot(x_4, Y(m), (bw * 0.69), white)
                        text(
                            _add(x_4, (1.75 * bw)),
                            _add(Y(m), (font * 0.19)),
                            _call(m, "toFixed", 2),
                            font,
                            "start",
                        )
                    if _bool(_get(cfg, "numbers")):
                        text(x_4, _get(cfg, "ny"), len(s_4), _get(cfg, "ns"))
                    i_2 = _add(i_2, count)

            layer(colour(j), _fn73, "rise")
            j = _add(j, 1)
        return result

    def plot(rows=None, add=None, head=None, *_extra):
        if add is None:
            add = lambda _=None, s=None, *_extra: s
        if head is None:
            head = headers

        def render(p=None, *_extra):
            nonlocal seq
            k = _get(p, "kind")
            x = _get(p, "x")
            y = _get(p, "y")
            points = _get(p, "points")
            fill = _get(p, "fill")
            stroke = _get(p, "stroke")
            weight = _get(p, "weight")
            alpha = _get(p, "alpha")
            dash = _get(p, "dash")
            if _bool(_eq(k, "layer")):
                return add(
                    ((seq, (seq := _add(seq, 1)))[0]),
                    _call(_call(_get(p, "children"), "map", render), "join", ""),
                    _get(p, "points"),
                    _get(p, "motion"),
                    _get(p, "color"),
                )
            if _bool(_eq(k, "gradient")):
                _parts74 = _get(p, "args")
                a, b, c, d = _unpack(_parts74, 4)
                n = "radialGradient" if _bool((d is None)) else "linearGradient"
                attr = (
                    ('cx="' + _str(a) + '" cy="' + _str(b) + '" r="' + _str(c) + '"')
                    if _bool((d is None))
                    else (
                        'x1="'
                        + _str(a)
                        + '" y1="'
                        + _str(b)
                        + '" x2="'
                        + _str(c)
                        + '" y2="'
                        + _str(d)
                        + '"'
                    )
                )

                def _fn77(_item75=None, *_extra):
                    pos = _get(_item75, 0)
                    col_2 = _get(_item75, 1)
                    _arg76 = _get(_item75, 2)
                    op = 1 if _arg76 is None else _arg76
                    return (
                        '<stop offset="'
                        + _str(pos)
                        + '" stop-color="'
                        + _str(col_2)
                        + '" stop-opacity="'
                        + _str(op)
                        + '"/>'
                    )

                return _add(
                    _add(
                        (
                            "<defs><"
                            + _str(n)
                            + ' id="'
                            + _str(_get(p, "id"))
                            + '" gradientUnits="userSpaceOnUse" '
                            + _str(attr)
                            + ">"
                        ),
                        _call(_call(_get(p, "stops"), "map", _fn77), "join", ""),
                    ),
                    ("</" + _str(n) + "></defs>"),
                )
            if _bool(_eq(k, "text")):
                return (
                    '<text transform="translate('
                    + _str(fmt(x))
                    + " "
                    + _str(fmt(y))
                    + ") rotate("
                    + _str(fmt(_get(p, "angle")))
                    + ')" font-family="'
                    + _str(_get(p, "font"))
                    + ', Microsoft YaHei, sans-serif" font-size="'
                    + _str(fmt(_get(p, "size")))
                    + '" font-weight="'
                    + _str((700 if _bool(_get(p, "bold")) else 400))
                    + '" font-style="'
                    + _str(("italic" if _bool(_get(p, "italic")) else "normal"))
                    + '" text-anchor="'
                    + _str(_get(p, "align"))
                    + '" fill="'
                    + _str(fill)
                    + '">'
                    + _str(xml(_get(p, "s")))
                    + "</text>"
                )
            attrs = _add(
                _add(
                    _add(
                        ('fill="' + _str((_v78 if _bool(_v78 := fill) else "none")) + '"'),
                        (
                            (
                                ' stroke="'
                                + _str(stroke)
                                + '" stroke-width="'
                                + _str(fmt(weight))
                                + '" stroke-linejoin="round"'
                            )
                            if _bool(((not _eq(stroke, "none")) if _bool(_v79 := stroke) else _v79))
                            else ""
                        ),
                    ),
                    ((' opacity="' + _str(fmt(alpha)) + '"') if _bool((alpha < 1)) else ""),
                ),
                (
                    (' stroke-dasharray="' + _str(_call(dash, "join", " ")) + '"')
                    if _bool(_get(dash, "length"))
                    else ""
                ),
            )
            if _bool(_eq(k, "line")):
                return (
                    '<line x1="'
                    + _str(fmt(_get(p, "x1")))
                    + '" y1="'
                    + _str(fmt(_get(p, "y1")))
                    + '" x2="'
                    + _str(fmt(_get(p, "x2")))
                    + '" y2="'
                    + _str(fmt(_get(p, "y2")))
                    + '" '
                    + _str(attrs)
                    + "/>"
                )
            if _bool(_eq(k, "circle")):
                return (
                    '<circle cx="'
                    + _str(fmt(x))
                    + '" cy="'
                    + _str(fmt(y))
                    + '" r="'
                    + _str(fmt(_get(p, "r")))
                    + '" '
                    + _str(attrs)
                    + "/>"
                )
            if _bool(_eq(k, "rect")):
                return (
                    '<rect x="'
                    + _str(fmt(x))
                    + '" y="'
                    + _str(fmt(y))
                    + '" width="'
                    + _str(fmt(_get(p, "w")))
                    + '" height="'
                    + _str(fmt(_get(p, "h")))
                    + '" '
                    + _str(attrs)
                    + "/>"
                )
            return (
                "<"
                + _str(k)
                + ' points="'
                + _str(
                    _call(
                        _call(
                            points,
                            "map",
                            (lambda q=None, *_extra: _add(_add(fmt(_get(q, 0)), ","), fmt(_get(q, 1)))),
                        ),
                        "join",
                        " ",
                    )
                )
                + '" '
                + _str(attrs)
                + "/>"
            )

        seq = 0
        return _call(_call(scene(rows, head), "map", render), "join", "")

    def draw(grid=None, *_extra):
        rows = table(grid)
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="'
            + _str(width)
            + '" height="'
            + _str(height)
            + '" viewBox="0 0 '
            + _str(width)
            + " "
            + _str(height)
            + '" font-family="Arial, Microsoft YaHei, PingFang SC, sans-serif" ><rect x="0" y="0" width="'
            + _str(width)
            + '" height="'
            + _str(height)
            + '" fill="#fff" />'
            + _str(plot(rows, None, _get(grid, 0)))
            + "</svg>"
        )

    def table(grid=None, *_extra):
        requireThat(
            (
                _eq(len(_get(grid, 0)), len(headers))
                if _bool(
                    _v81 := ((len(grid) >= 2) if _bool(_v80 := _static("Array", "isArray", grid)) else _v80)
                )
                else _v81
            ),
            "首行应包含本图的表头。",
        )

        def _fn85(row=None, *_extra):

            def _fn84(v=None, j=None, *_extra):
                if _bool((_v82 if _bool(_v82 := (v is None)) else _eq(_call(_str(v), "trim"), ""))):
                    return "" if _bool(_eq(j, 0)) else _NAN
                return (
                    _call(_str(v), "trim")
                    if _bool(
                        (
                            (not _bool(_static("Number", "isFinite", _num(v))))
                            if _bool(_v83 := _eq(j, 0))
                            else _v83
                        )
                    )
                    else _num(v)
                )

            return _call(row, "map", _fn84)

        return _call(_call(grid, "slice", 1), "map", _fn85)

    width = 143
    height = 217
    headers = ["Group", "Value"]
    palette = ["#f7ded3", "#f9bbaa", "#d7525d"]
    PI = math.pi
    TAU = 2 * PI
    ink = "#161616"
    white = "#ffffff"

    def range_(n=None, fn=None, *_extra):
        return _static(
            "Array", "from", {"length": n}, (lambda _=None, i=None, *_extra: fn(i) if _bool(fn) else i)
        )

    def clamp(v=None, lo=None, hi=None, *_extra):
        return min(hi, max(lo, v))

    def mix(a=None, b=None, t=None, *_extra):
        return _add(a, ((b - a) * t))

    def scale(lo=None, hi=None, a=None, b=None, *_extra):
        return lambda v=None, *_extra: mix(a, b, _div((v - lo), (_v86 if _bool(_v86 := (hi - lo)) else 1)))

    def sum_(xs=None, *_extra):
        return _call(xs, "reduce", (lambda a=None, b=None, *_extra: _add(a, b)), 0)

    def mean(xs=None, *_extra):
        return _div(sum_(xs), len(xs))

    def sd(xs=None, *_extra):
        m = mean(xs)
        return _static(
            "Math",
            "sqrt",
            _div(sum_(_call(xs, "map", (lambda v=None, *_extra: (v - m) ** 2))), max(1, (len(xs) - 1))),
        )

    def col(a=None, i=None, *_extra):
        return _call(a, "map", (lambda v=None, *_extra: _get(v, i)))

    def unique(a=None, *_extra):
        return _static("Array", "from", _new("Set", a))

    def groups(a=None, idx=None, *_extra):
        if idx is None:
            idx = 0
        return _call(
            unique(col(a, idx)),
            "map",
            (
                lambda k=None, *_extra: [
                    k,
                    _call(a, "filter", (lambda v=None, *_extra: _eq(_get(v, idx), k))),
                ]
            ),
        )

    def polar(cx=None, cy=None, r=None, a=None, *_extra):
        return [_add(cx, (r * math.cos(a))), _add(cy, (r * math.sin(a)))]

    def fmt(x=None, n=None, *_extra):
        if n is None:
            n = 4
        return _num(_call(x, "toFixed", n))

    def requireThat(ok=None, message=None, *_extra):
        if _bool((not _bool(ok))):
            raise ValueError(message)

    def xml(s=None, *_extra):
        return _call(
            _str(s),
            "replace",
            _rx("[&<>\"']", "g"),
            (
                lambda c=None, *_extra: _get(
                    {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;"}, c
                )
            ),
        )

    return draw

# 数值、序列和标签的通用计算。本图的坐标和绘图逻辑见上方 _make_chart。
import math as _math
import json as _json
import re as _re
from functools import cmp_to_key as _cmpkey, lru_cache as _cache


def _num(x=None, *_):
    if type(x) in (int, float):
        return x
    if x is None or type(x) is bool:
        return int(bool(x))
    s = (x if type(x) is str else _str(x)).strip().strip("\ufeff")
    if not s:
        return 0
    try:
        if s[:2].lower() in ("0x", "0b", "0o"):
            return int(s, 0)
        return float(s)
    except (ValueError, OverflowError):
        return _math.nan


def _str(x=None, *_):
    if type(x) is str:
        return x
    if type(x) is int:
        return str(x)
    if type(x) is float:
        if x == 0:
            return "0"
        if not _math.isfinite(x):
            return "NaN" if _math.isnan(x) else "Infinity" if x > 0 else "-Infinity"
        s = str(x)
        if "e" not in s:
            return s[:-2] if s.endswith(".0") else s
        mant, exp = s.split("e")
        exp = int(exp)
        if exp < -6 or exp >= 21:
            return mant + "e" + format(exp, "+d")
        digits = mant.lstrip("-").replace(".", "")
        sign = "-" if x < 0 else ""
        if exp < 0:
            return sign + "0." + "0" * (-exp - 1) + digits
        return sign + digits.ljust(exp + 1, "0")
    if x is None:
        return "undefined"
    if type(x) is bool:
        return "true" if x else "false"
    if isinstance(x, (list, tuple)):
        return ",".join("" if v is None else _str(v) for v in x)
    return "[object Object]" if isinstance(x, dict) else str(x)


def _type(x):
    if x is None:
        return "undefined"
    if type(x) in (float, int):
        return "number"
    if type(x) is bool:
        return "boolean"
    if type(x) is str:
        return "string"
    return "function" if callable(x) else "object"


def _bool(x, *_):
    if type(x) is float:
        return x != 0 and x == x
    if type(x) in (str, int, bool):
        return bool(x)
    return x is not None


def _eq(a, b):
    if type(a) in (int, float):
        return type(b) in (int, float) and a == b
    return a == b if type(a) is str else a is b


def _add(a, b):
    if type(a) in (int, float) and type(b) in (int, float):
        return a + b
    if isinstance(a, (str, list, dict, tuple)) or isinstance(b, (str, list, dict, tuple)):
        return _str(a) + _str(b)
    return _num(a) + _num(b)


def _div(a, b):
    try:
        return a / b
    except TypeError:
        return _div(_num(a), _num(b))
    except ZeroDivisionError:
        if not a or a != a:
            return _math.nan
        return _math.copysign(_math.inf, a * _math.copysign(1, b))


def _mod(a, b):
    if type(a) is int and type(b) is int and a >= 0 and b > 0:
        return a % b
    try:
        return _math.fmod(_num(a), _num(b))
    except ValueError:
        return _math.nan


# 分组和标签集合按录入顺序保留，观测行作键时区分内容相同的两行。
def _key(x):
    if type(x) in (int, float):
        return x if x == x else ("nan",)
    if type(x) in (str, type(None)):
        return x
    if type(x) is bool:
        return (bool, x)
    return (id(x),)


class _Ordered:
    def __init__(self, kind, items=None):
        self.mapping = kind == "Map"
        self.items = {}
        self.order = []
        if items is not None:
            for pair in items:
                k, v = pair[:2] if self.mapping else (pair, pair)
                self.put(k, v)

    def put(self, key, value):
        token = _key(key)
        if token in self.items:
            self.items[token][1] = value
        else:
            pair = [key, value]
            self.items[token] = pair
            self.order.append((token, pair))

    def pairs(self):
        # 遍历等值线的邻接表时，已连接的点会被移除，新点可能追加在末尾。
        for token, pair in self.order:
            if self.items.get(token) is pair:
                yield pair

    def __len__(self):
        return len(self.items)

    def __iter__(self):
        if self.mapping:
            return ([k, v] for k, v in self.pairs())
        return (k for k, _ in self.pairs())


def _as_list(o):
    if type(o) is list:
        return o
    if o is None:
        return []
    if isinstance(o, dict) and "length" in o:
        return [_get(o, j) for j in range(max(0, int(o["length"])))]
    return list(o)


def _index(k):
    if type(k) is int:
        return k
    if type(k) is float and k.is_integer():
        return int(k)
    if type(k) is str and k.isdecimal():
        return int(k)
    return -1


def _get(o, k):
    if type(o) is dict:
        if k in o:
            return o[k]
        if type(k) in (float, int):
            return o.get(_str(k))
        if type(k) is str and k.isdecimal():
            return o.get(int(k))
        return None
    if type(o) in (list, str, tuple):
        if type(k) is int:
            return o[k] if 0 <= k < len(o) else None
        if k == "length":
            return len(o)
        i = _index(k)
        return o[i] if 0 <= i < len(o) else None
    if isinstance(o, _Ordered) and k == "size":
        return len(o)
    return None


def _set(o, k, v):
    if type(o) is list:
        if k == "length":
            end = max(0, int(v))
            del o[end:]
            o.extend([None] * (end - len(o)))
        else:
            i = _index(k)
            if i >= len(o):
                o.extend([None] * (i + 1 - len(o)))
            if i >= 0:
                o[i] = v
    elif isinstance(o, dict):
        if type(k) in (int, float) and k not in o:
            k = _str(k)
        o[k] = v
    return v


@_cache(maxsize=128)
def _rx(pattern, flags=""):
    opts = (_re.I if "i" in flags else 0) | (_re.M if "m" in flags else 0) | (_re.S if "s" in flags else 0)
    return (_re.compile(pattern, opts), "g" in flags)


def _new(kind, *args):
    x = args[0] if args else None
    if kind in ("Set", "Map"):
        return _Ordered(kind, x)
    if kind in ("Array", "Float64Array"):
        if len(args) == 1 and type(x) in (int, float):
            return ([0.0] if kind == "Float64Array" else [None]) * max(0, int(x))
        return list(args) if kind == "Array" else [float(a) for a in _as_list(x)]
    if kind == "Error":
        return ValueError(_str(x))
    if kind == "RegExp":
        return _rx(*args)
    if kind == "Object":
        return {}
    raise ValueError("不支持的构造类型 " + str(kind))


def _static(kind, method, *args):
    x = args[0] if args else None
    if kind == "Math":
        if method in ("min", "max"):
            if not args:
                return _math.inf if method == "min" else -_math.inf
            fn = min if method == "min" else max
            if len(args) == 2 and type(x) in (int, float) and type(args[1]) in (int, float):
                return fn(args) if args[1] == args[1] else _math.nan
            nums = [_num(a) for a in args]
            return _math.nan if any(v != v for v in nums) else fn(nums)
        if method == "abs":
            return abs(_num(x))
        if method == "round":
            if not _math.isfinite(x):
                return x
            i = _math.floor(x)
            return -0.0 if -0.5 <= x < 0 else i + (x - i >= 0.5)
        if method == "sign":
            return x if not x or x != x else (1 if x > 0 else -1)
        if method == "imul":
            return (int(x) * int(args[1]) + 2**31) % 2**32 - 2**31
        if method.startswith("log") and x == 0:
            return -_math.inf
        try:
            return getattr(_math, method)(*args)
        except ValueError:
            return x if method in ("ceil", "floor", "trunc") else _math.nan
        except OverflowError:
            return x if method in ("ceil", "floor", "trunc") else _math.inf
    if kind == "Number":
        if method == "isFinite":
            return type(x) in (int, float) and _math.isfinite(x)
        if method == "isInteger":
            return type(x) is int or type(x) is float and x.is_integer()
        if method == "isNaN":
            return type(x) is float and _math.isnan(x)
        if method == "parseInt":
            return int(_str(x), int(args[1]) if len(args) > 1 else 10)
    if kind == "Array":
        if method == "isArray":
            return type(x) is list
        if method == "from":
            fn = args[1] if len(args) > 1 else None
            if type(x) is dict and len(x) == 1 and "length" in x:
                n = max(0, int(x["length"]))
                return [fn(None, i) for i in range(n)] if fn else [None] * n
            return [fn(a, i) for i, a in enumerate(x)] if fn else list(_as_list(x))
    if kind == "Object":
        entries = x.items() if isinstance(x, dict) else enumerate(x)
        if method == "entries":
            return [[_str(k), v] for k, v in entries]
        if method == "keys":
            return [_str(k) for k, v in entries]
        if method == "values":
            return [v for k, v in entries]
        if method == "fromEntries":
            return dict(x)
        if method == "assign":
            for part in args[1:]:
                x.update(part)
            return x
    if kind == "String" and method in ("fromCodePoint", "fromCharCode"):
        return "".join(chr(int(a)) for a in args)
    if kind == "JSON":
        if method == "stringify":
            return _json.dumps(_json_numbers(x), ensure_ascii=False, separators=(",", ":"))
        if method == "parse":
            return _json.loads(x)
    raise ValueError(f"不支持的运算 {kind}.{method}")


def _json_numbers(value):
    if isinstance(value, (list, tuple)):
        return [_json_numbers(v) for v in value]
    if type(value) is dict:
        return {k: _json_numbers(v) for k, v in value.items()}
    if type(value) is float:
        if not _math.isfinite(value):
            return None
        if value.is_integer():
            return int(value)
    return value


# 先根据浮点值的精确分数舍入，避免浮点乘法影响末位。
def _fixed(x, places):
    if not _math.isfinite(x) or abs(x) >= 1e21:
        return _str(x)
    a, b = abs(x).as_integer_ratio()
    q, r = divmod(a * 10**places, b)
    digits = str(q + (2 * r >= b)).zfill(places + 1)
    if places:
        digits = digits[:-places] + "." + digits[-places:]
    return ("-" if x < 0 else "") + digits


def _significant(x, places, exp_only):
    if not _math.isfinite(x):
        return _str(x)
    from decimal import Decimal, ROUND_HALF_UP, localcontext

    val = Decimal.from_float(float(abs(x)))
    if places is None:
        if not exp_only:
            return _str(x)
        val = Decimal(_str(abs(x))).normalize()
    else:
        with localcontext() as ctx:
            ctx.prec = max(110, places + 4)
            exponent = val.adjusted() if x else 0
            val = val.quantize(Decimal(1).scaleb(exponent + 1 - places), rounding=ROUND_HALF_UP)
            if x and val.adjusted() > exponent:
                val = val.quantize(Decimal(1).scaleb(exponent + 2 - places))
    exponent = val.adjusted() if x else 0
    sign = "-" if x < 0 else ""
    if exp_only or exponent < -6 or exponent >= places:
        return sign + format(val.scaleb(-exponent), "f") + "e" + format(exponent, "+d")
    return sign + format(val, "f")


def _format_number(x, method, args):
    p = int(args[0]) if args and type(args[0]) in (int, float) else None
    if method == "toFixed":
        return _fixed(x, p or 0)
    if method == "toPrecision":
        return _significant(x, p, False)
    if method == "toExponential":
        return _significant(x, None if p is None else p + 1, True)
    if method == "toString":
        if not p or p == 10 or not _math.isfinite(x):
            return _str(x)
        if not 2 <= p <= 36:
            raise ValueError("进制应在 2 到 36 之间")
        a, digits = int(abs(x)), ""
        while a:
            a, b = divmod(a, p)
            digits = "0123456789abcdefghijklmnopqrstuvwxyz"[b] + digits
        return ("-" if x < 0 else "") + (digits or "0")
    if method == "toLocaleString":
        if not _math.isfinite(x):
            return _str(x)
        opts = args[-1] if args and isinstance(args[-1], dict) else {}
        lo = int(opts.get("minimumFractionDigits", 0))
        hi = int(opts.get("maximumFractionDigits", max(lo, 3)))
        from decimal import Decimal, ROUND_HALF_UP

        num = Decimal(_str(x)).quantize(Decimal(1).scaleb(-hi), rounding=ROUND_HALF_UP)
        whole, _, frac = format(num, ",f" if opts.get("useGrouping", True) else "f").partition(".")
        frac = frac.rstrip("0").ljust(lo, "0")
        return whole + ("." + frac if frac else "")
    raise ValueError(f"未知数字格式 {method}")


def _flat(items, depth=1):
    for x in items:
        if depth and isinstance(x, (list, tuple)):
            if depth == 1:
                yield from x
            else:
                yield from _flat(x, depth - 1)
        else:
            yield x


def _call(o, method, *args):
    if isinstance(o, dict) or not isinstance(method, str):
        fn = _get(o, method)
        if callable(fn):
            return fn(*args)
    x = args[0] if args else None
    if method == "map":
        return [x(v, i, o) for i, v in enumerate(o)]
    if method == "forEach" and not isinstance(o, _Ordered):
        for i, v in enumerate(o):
            x(v, i, o)
        return None
    if method == "flatMap":
        return list(_flat(x(v, i, o) for i, v in enumerate(o)))
    if method == "reduce":
        start = 0 if len(args) > 1 else 1
        val = args[1] if not start else o[0]
        for i in range(start, len(o)):
            val = x(val, o[i], i, o)
        return val
    if method == "some":
        return any(_bool(x(v, i, o)) for i, v in enumerate(o))
    if method == "every":
        return all(_bool(x(v, i, o)) for i, v in enumerate(o))
    if method == "filter":
        return [v for i, v in enumerate(o) if _bool(x(v, i, o))]
    if method in ("find", "findIndex"):
        for i, v in enumerate(o):
            if _bool(x(v, i, o)):
                return v if method == "find" else i
        return None if method == "find" else -1
    if method == "slice":
        stop = int(args[1]) if len(args) > 1 and args[1] is not None else None
        return o[int(x or 0) : stop]
    if method == "at":
        i = int(x or 0)
        return o[i] if -len(o) <= i < len(o) else None
    if method == "push":
        o.extend(args)
        return len(o)
    if method == "pop":
        return o.pop() if o else None
    if method == "sort":
        o.sort(key=_cmpkey(x) if x else _str)
        return o
    if method == "reverse":
        o.reverse()
        return o
    if method == "fill":
        begin, end, _ = slice(
            *([int(args[1]) if len(args) > 1 else 0, int(args[2]) if len(args) > 2 else None])
        ).indices(len(o))
        o[begin:end] = [x] * (end - begin)
        return o
    if method == "splice":
        start = slice(int(x or 0), None).indices(len(o))[0]
        stop = start + max(0, int(args[1])) if len(args) > 1 else len(o)
        deleted = o[start:stop]
        o[start:stop] = args[2:]
        return deleted
    if method == "flat":
        return list(_flat(o, max(0, int(x)) if args else 1))
    if method == "concat":
        return o + "".join(map(_str, args)) if type(o) is str else [*o, *_flat(args)]
    if method == "join":
        sep = _str(x) if args else ","
        return sep.join("" if v is None else _str(v) for v in o)
    if method in ("includes", "indexOf", "lastIndexOf"):
        last = method == "lastIndexOf"
        start = int(args[1]) if len(args) > 1 else (len(o) if last else 0)
        if type(o) is str:
            val = _str(x)
            if last:
                return o.rfind(val, 0, max(0, start) + len(val))
            j = o.find(val, max(0, start))
            return j >= 0 if method == "includes" else j
        if start < 0:
            start += len(o)
        indices = range(min(start, len(o) - 1), -1, -1) if last else range(max(0, start), len(o))
        for j in indices:
            v = o[j]
            if _eq(v, x) or (method == "includes" and x != x and v != v):
                return True if method == "includes" else j
        return False if method == "includes" else -1
    if isinstance(o, _Ordered):
        d = o.items
        if method == "get":
            return d.get(_key(x), (None, None))[1]
        if method == "has":
            return _key(x) in d
        if method in ("set", "add"):
            o.put(x, args[1] if method == "set" else x)
            return o
        if method == "delete":
            return d.pop(_key(x), None) is not None
        if method == "clear":
            d.clear()
            return None
        if method == "forEach":
            for k, v in o.pairs():
                x(v, k, o)
            return None
        if method in ("keys", "values"):
            index = int(method == "values")
            return (pair[index] for pair in o.pairs())
        if method == "entries":
            return ([k, v] for k, v in o.pairs())
    if method == "entries":
        return ([k, v] for k, v in enumerate(o))
    if method == "values":
        return iter(o)
    if method == "keys":
        return iter(range(len(o)))
    if method == "next":
        try:
            return {"value": next(o), "done": False}
        except StopIteration:
            return {"value": None, "done": True}
    if method == "test":
        return o[0].search(_str(x)) is not None
    if method == "trim":
        return o.strip().strip("\ufeff")
    if method == "split":
        if not args:
            return [o]
        result = x[0].split(o) if isinstance(x, tuple) else list(o) if x == "" else o.split(x)
        return result[: int(args[1])] if len(args) > 1 else result
    if method == "repeat":
        return o * int(x)
    if method == "endsWith":
        return o.endswith(_str(x), 0, int(args[1]) if len(args) > 1 else len(o))
    if method == "padStart":
        pad = _str(args[1]) if len(args) > 1 else " "
        room = max(0, int(x) - len(o))
        return (pad * ((room + len(pad) - 1) // len(pad)))[:room] + o if pad else o
    if method in ("replace", "replaceAll"):
        repl = args[1]
        whole = method == "replaceAll"
        if type(x) is str and not callable(repl):
            return o.replace(x, _str(repl), -1 if whole else 1)
        pat, multi = x if isinstance(x, tuple) else (_re.compile(_re.escape(x)), False)

        def apply(m):
            if callable(repl):
                return _str(repl(m[0], *m.groups(), m.start(), o))
            return _str(repl).replace("$&", m[0])

        return pat.sub(apply, o, count=0 if whole or multi else 1)
    if method == "toString" and type(o) not in (float, int):
        return _str(o)
    if method in ("toFixed", "toPrecision", "toExponential", "toString", "toLocaleString"):
        return _format_number(o, method, args)
    raise ValueError(f"未知序列方法 {method}")

# ---- Standalone Python export and interactive board ----


def preview_png(svg, width=1300, height=1300):
    """Render into a bounded white rectangle. Return PNG bytes, without cursors."""
    try:
        import resvg_py
    except ImportError as exc:
        raise RuntimeError("请先运行 python -m pip install resvg-py") from exc
    size = (
        {"width": max(1, round(width))}
        if width * HEIGHT <= height * WIDTH
        else {"height": max(1, round(height))}
    )
    return resvg_py.svg_to_bytes(
        svg_string=svg,
        background="#ffffff",
        **size,
        font_family="Arial",
        sans_serif_family="Arial",
        text_rendering="geometric_precision",
    )


def _save_rgb_pdf(image, path, dpi):
    """Single-page PDF with lossless RGB pixels and physical print dimensions."""
    import zlib

    w, h = image.size
    size = f"{w * 72 / dpi:.5f} {h * 72 / dpi:.5f}"
    pixels = zlib.compress(image.tobytes(), 5)
    cmd = f"q {w * 72 / dpi:.5f} 0 0 {h * 72 / dpi:.5f} 0 0 cm /Fig Do Q".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {size}] "
            "/Resources << /XObject << /Fig 4 0 R >> >> /Contents 5 0 R >>"
        ).encode(),
        (
            f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} "
            f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length {len(pixels)} >>"
        ).encode()
        + b"\nstream\n"
        + pixels
        + b"\nendstream",
        f"<< /Length {len(cmd)} >>\nstream\n".encode() + cmd + b"\nendstream",
    ]
    with path.open("wb") as f:
        f.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for index, obj in enumerate(objects, 1):
            offsets.append(f.tell())
            f.write(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
        start = f.tell()
        f.write(b"xref\n0 6\n0000000000 65535 f \n")
        for offset in offsets:
            f.write(f"{offset:010d} 00000 n \n".encode())
        f.write(f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())


def export_svg(svg, path, dpi=600):
    """Preserve editable SVG. Raster exports fit within 180 by 270 mm."""
    import io
    from pathlib import Path

    out = Path(path)
    fmt = out.suffix.lower().lstrip(".")
    if fmt not in {"svg", "png", "tif", "tiff", "pdf"}:
        raise ValueError("请选择 SVG、PNG、TIF、TIFF 或 PDF。")
    out.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "svg":
        out.write_bytes(svg.encode("utf-8"))
        return out
    if not 1 <= dpi <= 1200:
        raise ValueError("DPI 应在 1 到 1200 之间。")
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("请先运行 python -m pip install Pillow") from exc
    png = preview_png(svg, 180 * dpi / 25.4, 270 * dpi / 25.4)
    with Image.open(io.BytesIO(png)) as source:
        image = source.convert("RGB")
    if fmt == "pdf":
        _save_rgb_pdf(image, out, dpi)
    elif fmt == "png":
        image.save(out, "PNG", dpi=(dpi, dpi), compress_level=4)
    else:
        image.save(out, "TIFF", compression="tiff_lzw", dpi=(dpi, dpi))
    return out


def _svg_subpaths(d, tolerance=0.25):
    """将 SVG 路径拆成 (折线点列表, 是否闭合)，误差按原始坐标单位计。"""
    import cmath
    import math
    import re

    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("路径容差必须为正的有限数")
    number = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
    flag = re.compile("[01]")
    sep = re.compile(r"[\s,]*")
    result, points = [], []
    i, cmd, previous = 0, "", ""
    p = control = 0j

    def take(pattern=number):
        nonlocal i
        m = pattern.match(d, sep.match(d, i).end())
        if not m or not math.isfinite(float(m[0])):
            raise ValueError(f"路径第 {i + 1} 位附近缺少有效参数")
        i = m.end()
        return float(m[0])

    def pair():
        return base + complex(take(), take())

    def finish(closed=False):
        if closed and points and points[-1] == points[0]:
            points.pop()
        if len(points) > 1:
            result.append(([(z.real, z.imag) for z in points], closed))
        points.clear()

    def sample(fn, bound, minimum=1):
        # 二阶导数上界为 bound 时，等分 n 段的线性插值误差不超过 bound/(8*n²)。
        n = max(minimum, math.ceil(math.sqrt(bound / (8 * tolerance))))
        for j in range(1, n):
            z = fn(j / n)
            if z != points[-1]:
                points.append(z)

    def arc(q, rx, ry, rotation, large, sweep):
        if p == q or not rx or not ry:
            return
        # 转入单位圆坐标系，先扩大过小的半径，再用两个标志确定圆心和方向。
        v = cmath.rect(1, math.radians(rotation % 360))
        half = (p - q) / (2 * v)
        unit = complex(half.real / rx, half.imag / ry)
        radius = abs(unit)
        if radius > 1:
            rx, ry, unit, radius = rx * radius, ry * radius, unit / radius, 1
        offset = (-1j if large != sweep else 1j) * unit / radius * math.sqrt(1 - radius**2)
        start = cmath.phase(unit - offset)
        angle = cmath.phase((-unit - offset) / (unit - offset))
        if sweep and angle < 0:
            angle += math.tau
        elif not sweep and angle > 0:
            angle -= math.tau

        def at(t):
            z = offset + cmath.rect(1, start + t * angle)
            return (p + q) / 2 + v * complex(rx * z.real, ry * z.imag)

        sample(at, max(rx, ry) * angle**2, math.ceil(abs(angle) * 2 / math.pi))

    while True:
        i = sep.match(d, i).end()
        if i == len(d):
            break
        if d[i].isalpha():
            cmd, i = d[i], i + 1
        op, base = cmd.upper(), p if cmd.islower() else 0j
        if not cmd or (not previous and op != "M"):
            raise ValueError(f"路径第 {i + 1} 位附近缺少移动命令")
        if op == "Z":
            if points:
                p = points[0]
            finish(True)
            cmd, previous = "", op
            continue
        if op == "M":
            finish()
            cmd = "l" if cmd == "m" else "L"
        elif not points:
            points.append(p)
        if op in ("M", "L"):
            q = pair()
        elif op == "H":
            q = complex(base.real + take(), p.imag)
        elif op == "V":
            q = complex(p.real, base.imag + take())
        elif op in ("Q", "T"):
            control = pair() if op == "Q" else 2 * p - control if previous in ("Q", "T") else p
            q = pair()
            sample(
                lambda t: (1 - t) ** 2 * p + 2 * t * (1 - t) * control + t * t * q,
                2 * abs(p - 2 * control + q),
            )
        elif op in ("C", "S"):
            a = pair() if op == "C" else 2 * p - control if previous in ("C", "S") else p
            control, q = pair(), pair()
            bound = 6 * max(abs(p - 2 * a + control), abs(a - 2 * control + q))
            sample(
                lambda t: (1 - t) ** 3 * p + 3 * t * (1 - t) * ((1 - t) * a + t * control) + t**3 * q, bound
            )
        elif op == "A":
            rx, ry, rot = abs(take()), abs(take()), take()
            large, sweep, q = take(flag), take(flag), pair()
            arc(q, rx, ry, rot, large, sweep)
        else:
            raise ValueError(f"未知路径命令 {cmd}")
        if not points or q != points[-1]:
            points.append(q)
        p, previous = q, op
    finish()
    return result


def _svg_playback(svg, width, height, resolution=1600):
    """把内存中的 SVG 解析为矢量图元，按原绘制顺序排成并行笔画。"""
    import bisect
    import math
    import re
    import xml.etree.ElementTree as ET
    from collections import namedtuple
    from PyQt5 import QtCore as QC, QtGui as QG

    Qt = QC.Qt
    Point, Rect, Path = QC.QPointF, QC.QRectF, QG.QPainterPath
    Mark = namedtuple("Mark", "kind data style weight")
    root = ET.fromstring(svg)
    tag = lambda e: e.tag.rsplit("}", 1)[-1]
    scale = resolution / max(width, height)
    unit = min(width, height)
    gradients = {}

    def coords(node, names):
        return tuple(float(node.get(name, 0)) for name in names.split())

    def numbers(value):
        return [float(v) for v in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[Ee][-+]?\d+)?", value)]

    for g in root.iter():
        typ = tag(g)
        if typ not in ("linearGradient", "radialGradient"):
            continue
        if typ == "linearGradient":
            gradient = QG.QLinearGradient(*coords(g, "x1 y1 x2 y2"))
        else:
            gradient = QG.QRadialGradient(*coords(g, "cx cy r"))
        for stop in g:
            c = QG.QColor(stop.get("stop-color", "#000"))
            c.setAlphaF(min(1, max(0, float(stop.get("stop-opacity", 1)))))
            pct = stop.get("offset", "0")
            gradient.setColorAt(float(pct[:-1]) / 100 if pct.endswith("%") else float(pct), c)
        gradients["url(#" + g.get("id", "") + ")"] = QG.QBrush(gradient)

    def brush(colour):
        if colour in gradients:
            return gradients[colour]
        if colour == "none":
            return QG.QBrush(Qt.NoBrush)
        if colour.startswith("rgb"):
            v = numbers(colour)
            return QG.QBrush(QG.QColor(*map(int, v[:3]), round(255 * v[3]) if len(v) > 3 else 255))
        return QG.QBrush(QG.QColor(colour))

    styles = {}

    def style(el):
        fill = el.get("fill", "none" if tag(el) == "line" else "black")
        edge = el.get("stroke", "none")
        size = float(el.get("stroke-width", 1))
        alpha = max(0.0, min(1.0, float(el.get("opacity", 1))))
        dash = el.get("stroke-dasharray", "")
        cap = el.get("stroke-linecap", "butt")
        joint = el.get("stroke-linejoin", "miter")
        key = (fill, edge, size, alpha, dash, cap, joint)
        if key not in styles:
            pen = QG.QPen(Qt.NoPen)
            if edge != "none" and size > 0:
                pen = QG.QPen(brush(edge), size)
                pen.setCapStyle({"round": Qt.RoundCap, "square": Qt.SquareCap}.get(cap, Qt.FlatCap))
                pen.setJoinStyle({"round": Qt.RoundJoin, "bevel": Qt.BevelJoin}.get(joint, Qt.SvgMiterJoin))
                if dash and dash != "none":
                    pattern = [max(0.001, v / size) for v in numbers(dash)]
                    if pattern:
                        pen.setDashPattern(pattern * 2 if len(pattern) % 2 else pattern)
            styles[key] = (pen, brush(fill), alpha)
        return styles[key]

    # 累计弧长用于精确定位当前笔尖。只切分笔尖所在的那一段。
    def measure(points):
        dist = [0.0]
        for (x, y), (u, v) in zip(points, points[1:]):
            dist.append(dist[-1] + math.hypot(u - x, v - y))
        return dist

    def position(points, i, t):
        x, y = points[i]
        u, v = points[i + 1]
        return x + (u - x) * t, y + (v - y) * t

    def prefix(points, i, t):
        return points[: i + 1] + [position(points, i, t)]

    def segment(dist, p):
        d = dist[-1] * p
        i = max(0, min(len(dist) - 2, bisect.bisect_right(dist, d) - 1))
        return i, min(1.0, max(0.0, (d - dist[i]) / (dist[i + 1] - dist[i] or 1.0)))

    def curve(points, closed, ink):
        if len(points) < 2:
            return
        paired = None
        if closed and len(points) >= 6 and len(points) % 2 == 0:
            count = len(points) // 2
            left = points[:count]
            right = points[count:][::-1]
            if any(all(abs(a[axis] - b[axis]) < 0.001 for a, b in zip(left, right)) for axis in (0, 1)):
                paired = (left, right)
                mid = [((x + u) / 2, (y + v) / 2) for (x, y), (u, v) in zip(left, right)]
                dist = measure(mid)
                if dist[-1] > 0:
                    return Mark("band", (mid, dist, paired, None), ink, 0.2 + min(1.6, dist[-1] / unit))
        if closed and ink[1].style() != Qt.NoBrush and len(points) > 2:
            # 扇区的最后一个顶点是圆心，绘制弧的同时逐渐填充分区。
            anchor = points[-1]
            rim = points[:-1]
            dist = measure(rim)
            return Mark("area", (rim, dist, anchor), ink, 0.08 + min(1.4, dist[-1] / unit))
        route = points + [points[0]] if closed else points
        dist = measure(route)
        weight = 0.04 + min(1.4, dist[-1] / unit)
        if len(route) == 2:
            weight = 0.04 + 0.4 * min(1.0, dist[-1] / unit)
        return Mark("stroke", (route, dist), ink, weight)

    def label(el, ink):
        x, y, angle = (numbers(el.get("transform", "")) + [0, 0, 0])[:3]
        if not el.get("transform"):
            x, y = coords(el, "x y")
        text = "".join(el.itertext())
        size = float(el.get("font-size", 12))
        face = el.get("font-family", "Arial").split(",")[0].strip()
        font = QG.QFont(face)
        font.setPixelSize(128)
        font.setBold(el.get("font-weight", "400") in ("bold", "600", "700", "800", "900"))
        font.setItalic(el.get("font-style") == "italic")
        font.setHintingPreference(QG.QFont.PreferNoHinting)
        metric = QG.QFontMetricsF(font)
        length = metric.horizontalAdvance(text)
        anchor = {"middle": 0.5, "end": 1.0}.get(el.get("text-anchor"), 0.0)
        trans = QG.QTransform()
        trans.translate(x, y)
        trans.rotate(angle)
        trans.scale(size / 128, size / 128)
        trans.translate(-length * anchor, 0)
        return Mark("label", (trans, font, text, length), ink, 0.07 + min(0.17, len(text) * 0.009))

    marks = []

    def add(m):
        if m is None:
            return
        # 区间边界和中心线共用同一个进度，曲线不会先于色带显示。
        if m.kind == "stroke" and marks and marks[-1].kind == "band":
            prev = marks[-1]
            mid, dist, sides, edge = prev.data
            pts, arc = m.data
            if (
                edge is None
                and len(pts) == len(mid)
                and any(all(abs(a[axis] - b[axis]) < 0.001 for a, b in zip(pts, mid)) for axis in (0, 1))
            ):
                marks[-1] = Mark("band", (pts, arc, sides, m.style), prev.style, prev.weight)
                return
        marks.append(m)

    for el in root:
        typ = tag(el)
        if typ in ("defs", "title", "desc", "metadata"):
            continue
        ink = style(el)
        if typ == "line":
            x, y, u, v = coords(el, "x1 y1 x2 y2")
            add(curve([(x, y), (u, v)], False, ink))
        elif typ in ("polygon", "polyline"):
            pts = numbers(el.get("points", ""))
            add(curve(list(zip(pts[::2], pts[1::2])), typ == "polygon", ink))
        elif typ == "path":
            for pts, closed in _svg_subpaths(el.get("d", ""), max(0.015, 0.26 / scale)):
                add(curve(pts, closed, ink))
        elif typ == "rect":
            x, y, w, h = coords(el, "x y width height")
            if (
                not marks
                and x == y == 0
                and w == width
                and h == height
                and el.get("fill") in ("#fff", "#ffffff", "white")
            ):
                continue
            if ink[1].style() == Qt.NoBrush:
                add(curve([(x, y + h), (x, y), (x + w, y), (x + w, y + h)], True, ink))
            else:
                add(Mark("bar", (x, y, w, h), ink, 0.07 + min(0.85, max(w, h) / unit)))
        elif typ in ("circle", "ellipse"):
            x, y = coords(el, "cx cy")
            rx, ry = coords(el, "rx ry") if typ == "ellipse" else (float(el.get("r", 0)),) * 2
            add(Mark("dot", (x, y, rx, ry), ink, 0.045 + min(0.32, 2 * max(rx, ry) / unit)))
        elif typ == "text":
            add(label(el, ink))
        else:
            raise ValueError("画板无法绘制该 SVG 元素 " + typ)

    def set_style(p, ink):
        pen, fill, opacity = ink
        p.setPen(pen)
        p.setBrush(fill)
        p.setOpacity(opacity)

    def plotline(p, points, closed=False):
        path = Path(Point(*points[0]))
        path.setFillRule(Qt.WindingFill)
        for x, y in points[1:]:
            path.lineTo(x, y)
        if closed:
            path.closeSubpath()
        p.drawPath(path)

    def ink_mark(p, mark, t):
        kind, data, ink, weight = mark
        set_style(p, ink)
        if kind == "bar":
            x, y, w, h = data
            if w > h * 1.45:
                p.drawRect(Rect(x, y, w * t, h))
                return x + w * t, y + h / 2
            p.drawRect(Rect(x, y + h * (1 - t), w, h * t))
            return x + w / 2, y + h * (1 - t)
        if kind == "dot":
            x, y, rx, ry = data
            if t < 1 and ink[1].style() == Qt.NoBrush:
                p.drawArc(Rect(x - rx, y - ry, 2 * rx, 2 * ry), 90 * 16, -round(t * 5760))
                return x + rx * math.sin(t * math.tau), y - ry * math.cos(t * math.tau)
            p.drawEllipse(Point(x, y), rx * t, ry * t)
            return x, y
        if kind == "label":
            trans, font, text, length = data
            # 使用完整字形逐字写入，保留旋转、字重和对齐方式。
            count = min(len(text), max(1, math.ceil(t * len(text))))
            glyphs = Path()
            glyphs.addText(Point(), font, text[:count])
            p.drawPath(trans.map(glyphs))
            pos = trans.map(Point(length * t, 0))
            return pos.x(), pos.y()
        points, dist = data[:2]
        i, u = segment(dist, t)
        pts = points if t >= 1 else prefix(points, i, u)
        if kind == "band":
            a, b = data[2]
            left, right = (a, b) if t >= 1 else (prefix(a, i, u), prefix(b, i, u))
            plotline(p, left + right[::-1], True)
            if data[3] is not None:
                set_style(p, data[3])
                plotline(p, pts)
        elif kind == "area":
            if t >= 1:
                plotline(p, pts + [data[2]], True)
            else:
                p.setPen(Qt.NoPen)
                plotline(p, pts + [data[2]], True)
                if ink[0].style() != Qt.NoPen:
                    p.setPen(ink[0])
                    p.setBrush(Qt.NoBrush)
                    plotline(p, pts)
        else:
            plotline(p, pts)
        return pts[-1]

    # 同类笔画分组并行，完成的笔画仅绘制一次。大量散点按时间批量提交。
    batches = []
    for m in marks:
        if not batches or len(batches[-1]) >= 4 or batches[-1][0].kind != m.kind:
            batches.append([])
        batches[-1].append(m)
    # 合并交错出现的单个数据标记与注释，避免一次只剩下一支笔。
    groups = []
    for block in batches:
        if groups and (len(groups[-1]) == 1 or len(block) == 1) and len(groups[-1]) + len(block) <= 4:
            groups[-1].extend(block)
        else:
            groups.append(block)
    batches = []
    for block in groups:
        if len(block) == 1 and batches:
            if len(batches[-1]) == 4:
                block.insert(0, batches[-1].pop())
            else:
                batches[-1].extend(block)
                continue
        if batches and len(batches[-1]) == 1 and len(block) > 2:
            batches[-1].append(block.pop(0))
        batches.append(block)
    ends = [0.0]

    def interval(m):
        pen, fill, alpha = m.style
        if pen.style() == Qt.NoPen and fill.style() == Qt.SolidPattern:
            # 白色背景单元仍按原叠放顺序绘制，只缩短在这些位置的停留。
            colour = fill.color()
            strength = alpha * (255 - min(colour.red(), colour.green(), colour.blue()))
            if strength < 8:
                return m.weight * (0.018 + 0.1 * strength)
        return m.weight

    for group in batches:
        ends.append(ends[-1] + max(interval(m) for m in group))
    if not batches:
        raise ValueError("SVG 中没有可播放的笔画。")

    class Playback:
        def __init__(self):
            self.duration = min(6.5, 2.95 + 0.28 * math.log2(max(2, len(marks))))
            self.count = len(marks)
            self.ends = ends
            self.batches = batches
            self.ink = QG.QImage(
                max(1, round(width * scale)),
                max(1, round(height * scale)),
                QG.QImage.Format_ARGB32_Premultiplied,
            )
            self.reset()

        def reset(self):
            self.ink.fill(Qt.white)
            self.complete = 0

        def frame(self, progress):
            """返回实时绘制的画面和各光标在 SVG 坐标系中的笔尖位置。"""
            moment = min(1, max(0, progress)) * ends[-1]
            current = min(len(batches), bisect.bisect_right(ends, moment) - 1)
            if current < self.complete:
                self.reset()

            def painter(image):
                p = QG.QPainter(image)
                p.setRenderHint(QG.QPainter.Antialiasing)
                p.scale(scale, scale)
                return p

            if current > self.complete:
                p = painter(self.ink)
                try:
                    for group in batches[self.complete : current]:
                        for mark in group:
                            ink_mark(p, mark, 1.0)
                finally:
                    p.end()
                self.complete = current
            tips = []
            if progress <= 0 or current >= len(batches):
                return self.ink, tips
            frac = (moment - ends[current]) / (ends[current + 1] - ends[current])
            group = batches[current]
            frame = self.ink.copy()
            p = painter(frame)
            try:
                for j, m in enumerate(group):
                    t = frac + (0.18 * j) * frac * (1 - frac)
                    tips.append(ink_mark(p, m, t))
            finally:
                p.end()
            return frame, tips

    return Playback()

# ---- A4 figure assembly. All layout coordinates below are in print points. ----

def page_points(landscape=False):
    """A4 in 1/72 inch units, independent of display scale and export resolution."""
    size = 210 * 72 / 25.4, 297 * 72 / 25.4
    return size[::-1] if landscape else size


def _a4_rows(aspects, columns, width, height):
    """Fit ordered rows, testing several balanced breaks for uneven aspect ratios."""
    from math import log, sqrt

    n = len(aspects)
    if not n:
        return []
    gap = min(4 * 72 / 25.4, width / (4 * (columns or sqrt(n))), height / (4 * n ** 0.5))
    candidates = set()
    if columns:
        candidates.add(tuple(range(0, n, columns)) + (n,))
    else:
        # Balanced line breaks by number, by width, and by sqrt(width).
        for power in (0, 0.5, 1):
            from bisect import bisect_left
            from itertools import accumulate
            prefix = [0] + list(accumulate(a ** power for a in aspects))
            for rows in range(1, min(n, int(4 * sqrt(n * height / width)) + 6) + 1):
                cuts = [0]
                for j in range(1, rows):
                    goal = j * prefix[-1] / rows
                    p = bisect_left(prefix, goal)
                    if prefix[p] - goal >= goal - prefix[p - 1]:
                        p -= 1
                    cuts.append(min(n - rows + j, max(cuts[-1] + 1, p)))
                candidates.add(tuple(cuts) + (n,))

    def fit(cuts):
        ranges = list(zip(cuts, cuts[1:]))
        gx = min(gap, width / (4 * max(b - a for a, b in ranges)))
        gy = min(gap, height / (4 * len(ranges)))
        # A short, wide row needs less than its equal share of page height.
        # Share its spare space between the remaining rows.
        ideal = [(width - gx * (b - a - 1)) / sum(aspects[a:b]) for a, b in ranges]
        left = height - gy * (len(ranges) - 1)
        for i, h in enumerate(sorted(ideal)):
            level = left / (len(ideal) - i)
            if h >= level:
                break
            left -= h
        heights = [min(level, h) for h in ideal]
        y = (height - sum(heights) - gy * (len(heights) - 1)) / 2
        boxes = []
        for (a, b), h in zip(ranges, heights):
            x = (width - sum(aspects[a:b]) * h - gx * (b - a - 1)) / 2
            for ratio in aspects[a:b]:
                w = ratio * h
                boxes.append((x, y, w, h))
                x += w + gx
            y += h + gy
        areas = [w * h for x, y, w, h in boxes]
        score = sum(map(log, areas)) / n + 0.35 * sum(areas) / (width * height)
        return score, boxes

    return max((fit(c) for c in sorted(candidates)), key=lambda p: p[0])[1]


def _a4_font_metrics():
    """Measure Arial in em units without creating a GUI or relying on screen DPI."""
    import os
    import unicodedata
    from functools import lru_cache

    @lru_cache(None)
    def font(bold, italic):
        stem = "arial" + ("bi" if bold and italic else "bd" if bold else "i" if italic else "")
        alt = "LiberationSans-" + ("BoldItalic" if bold and italic else "Bold" if bold else "Italic" if italic else "Regular")
        try:
            from PIL import ImageFont
            for name in (os.path.join(os.getenv("WINDIR", "C:/Windows"), "Fonts", stem + ".ttf"),
                         stem + ".ttf", alt + ".ttf", "DejaVuSans.ttf"):
                try:
                    return ImageFont.truetype(name, 128)
                except OSError:
                    pass
        except ImportError:
            pass
        return None

    @lru_cache(4096)
    def extents(text, bold, italic):
        face = font(bold, italic)
        wide = sum(unicodedata.east_asian_width(c) in "WF" for c in text)
        if face:
            l, t, r, b = face.getbbox(text, anchor="ls")
            adv = face.getlength(text) / 128
            extra = max(0, wide * (1 - face.getlength("中") / 128)) if wide else 0
            return (adv + extra, min(0, l / 128), min(t / 128, -0.9 if wide else -0.5),
                    max(r / 128, adv) + extra, max(b / 128, 0.15 if wide else 0.02))
        adv = wide + (len(text) - wide) * (0.63 if bold else 0.59)
        return adv, 0, -0.91, adv, 0.24

    return extents


def _a4_obstacles(svg, w, h):
    """Keep growing labels clear of bars, legend markers and axis segments."""
    import re
    cells = {}

    def grid(x, y):
        return min(15, max(0, int(16*x/w))), min(15, max(0, int(16*y/h)))

    def keys(x, y, r, b):
        i, j = grid(x, y)
        p, q = grid(r, b)
        for col in range(i, p + 1):
            for row in range(j, q + 1):
                yield col, row

    def add(x, y, r, b):
        for key in keys(x, y, r, b):
            cells.setdefault(key, set()).add((x, y, r, b))

    for m in re.finditer(r'<(rect|line)\b([^>]*)>', svg):
        a = dict(re.findall(r'([\w:-]+)="([^"]*)"', m[2]))
        try:
            if m[1] == 'line':
                x, y, r, b = [float(a.get(k, 0)) for k in ('x1','y1','x2','y2')]
                if x == r or y == b:
                    add(min(x,r), min(y,b), max(x,r), max(y,b))
            else:
                x, y, dx, dy = [float(a.get(k, 0)) for k in ('x','y','width','height')]
                r, b = x + dx, y + dy
                if a.get('fill') == 'none':
                    add(x, y, x, b)
                    add(r, y, r, b)
                    add(x, y, r, y)
                    add(x, b, r, b)
                elif dx * dy < .5 * w * h:
                    add(x, y, r, b)
        except ValueError:
            continue

    def nearby(x, y, r, b):
        return set().union(*(cells.get(key, ()) for key in keys(x, y, r, b)))
    return nearby


def _a4_labels(svg, w, h, scale, index, metrics):
    """Keep the chart coordinate system; fit point-size labels at their native anchors."""
    import html
    import math
    import re

    # A chart may appear twice on a sheet with different data but identical IDs.
    if 'id="' in svg:
        prefix = "cf" + str(index) + "_"
        svg = re.sub(r'(\bid="|\burl\(#|\bhref="#)([^")]+)', lambda m: m[1] + prefix + m[2], svg)

    family = 'Arial, Microsoft YaHei, PingFang SC, sans-serif'
    svg = re.sub(r'font-family="[^"]*"', 'font-family="' + family + '"', svg)
    matches = list(re.finditer(r'<text\b([^>]*)>(.*?)</text>', svg, re.S))
    if not matches:
        return svg
    labels = []
    target = 12 / scale
    nearby = _a4_obstacles(svg, w, h)
    for m in matches:
        attr = dict(re.findall(r'([\w:-]+)="([^"]*)"', m[1]))
        text = html.unescape(re.sub('<[^>]*>', '', m[2]))
        size = float(attr.get("font-size", 12))
        transform = attr.get("transform", "")
        if transform:
            v = [float(s) for s in re.findall(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', transform)]
            x, y, degree = (v + [0, 0, 0])[:3]
        else:
            x, y, degree = float(attr.get("x", 0)), float(attr.get("y", 0)), 0
        bold = attr.get("font-weight", "") in ("bold", "600", "700", "800", "900")
        italic = attr.get("font-style", "") == "italic"
        adv, l, t, r, b = metrics(text, bold, italic)
        origin = adv * {"end": 1, "middle": 0.5}.get(attr.get("text-anchor"), 0)
        l, r, t, b = l - origin - .045, r - origin + .045, t - .04, b + .04
        u, v = math.cos(math.radians(degree)), math.sin(math.radians(degree))
        # An oriented box (including baseline and anchor) allows oblique ticks
        # to sit next to each other without reserving a large empty rectangle.
        corners = [(i * u - j * v, i * v + j * u) for i in (l, r) for j in (t, b)]
        left, right = min(p[0] for p in corners), max(p[0] for p in corners)
        top, bottom = min(p[1] for p in corners), max(p[1] for p in corners)
        fs = min(target, w / (right - left), h / (bottom - top))
        # Allow slight inward correction near crop edges instead of making a
        # label unreadably small because its anchor touches the page boundary.
        slack = .18 * min(size, target)
        for d, a in [(x, -left), (w-x, right), (y, -top), (h-y, bottom)]:
            if a > 1e-8:
                fs = min(fs, max(size * .65, (d + slack) / a))
        x = min(max(x, -left * fs), w - right * fs)
        y = min(max(y, -top * fs), h - bottom * fs)
        if fs > size:
            for x0, y0, x1, y1 in nearby(x + fs*left, y + fs*top, x + fs*right, y + fs*bottom):
                if x0 <= x <= x1 and y0 <= y <= y1:
                    continue
                limit = max((x0-x) / right, (x1-x) / left, (y0-y) / bottom, (y1-y) / top)
                if limit >= fs:
                    continue
                for c, d in ((u,v), (-v,u)):
                    low = min((x0-x)*c, (x1-x)*c) + min((y0-y)*d, (y1-y)*d)
                    high = max((x0-x)*c, (x1-x)*c) + max((y0-y)*d, (y1-y)*d)
                    if low > 0:
                        limit = max(limit, low / max(i*c + j*d for i,j in corners))
                    elif high < 0:
                        limit = max(limit, high / min(i*c + j*d for i,j in corners))
                fs = min(fs, max(limit, size))
        labels.append([x, y, degree, fs, fs, (u, v), corners,
                       (x + left * fs, y + top * fs, x + right * fs, y + bottom * fs),
                       (round(size, 3), degree, attr.get("text-anchor"), bold)])

    # Broad phase on x, then exact separation along each label's two axes.
    active = []
    for a in sorted(labels, key=lambda a: a[7][0]):
        x0, y0, x1, y1 = a[7]
        active = [z for z in active if z[7][2] > x0]
        for b in active:
            if b[7][3] <= y0 or b[7][1] >= y1:
                continue
            fit = 0
            for u, v in (a[5], b[5]):
                for c, d in ((u, v), (-v, u)):
                    sep = (b[0] - a[0]) * c + (b[1] - a[1]) * d
                    if sep < 0:
                        sep, c, d = -sep, -c, -d
                    reach = (max(i*c + j*d for i,j in a[6]) * a[3] -
                             min(i*c + j*d for i,j in b[6]) * b[3])
                    fit = max(fit, sep / max(reach, 1e-9))
            if .001 < fit < 1:
                a[4] = min(a[4], max(a[3] * fit, min(a[3],a[8][0]) * .60))
                b[4] = min(b[4], max(b[3] * fit, min(b[3],b[8][0]) * .60))
        active.append(a)

    groups = {}
    for a in labels:
        groups.setdefault(a[8], []).append(a[4])
    caps = {k: sorted(v)[len(v) // 3] for k, v in groups.items() if len(v) >= 3}
    # Ticks sharing a baseline or column use one size whenever possible.
    aligned = {}
    for a in labels:
        for axis in (0,1):
            aligned.setdefault((a[8], axis, round(a[axis], 2)), []).append(a)
    for group in aligned.values():
        if len(group) >= 3:
            sizes = sorted(a[4] for a in group)
            common = sizes[0] if sizes[0] > .65 * sizes[-1] else sizes[len(sizes)//4]
            for a in group:
                a[4] = min(a[4], common)
    parts = []
    pos = 0
    for m, a in zip(matches, labels):
        x, y, degree, _, fs = a[:5]
        fs = min(fs, caps.get(a[8], fs))
        attrs = re.sub(r'\s+(?:x|y|font-size|transform|font-family)="[^"]*"', '', m[1])
        tag = (f'<text transform="translate({x:.7f} {y:.7f}) rotate({degree:g})" '
               f'font-family="{family}" font-size="{fs:.7f}"{attrs}>')
        parts.extend((svg[pos:m.start()], tag, m[2], '</text>'))
        pos = m.end()
    return ''.join(parts) + svg[pos:]


def compose_page(items, columns=0, landscape=False):
    """Place (SVG, width, height) charts in reading order and return SVG and hit boxes."""
    import math
    import re

    items = list(items)
    if int(columns) != columns or columns < 0:
        raise ValueError("列数应为非负整数，0 表示自动排版。")
    columns = min(int(columns), len(items))
    pw, ph = page_points(landscape)
    mw, mh = (297, 210) if landscape else (210, 297)
    margin = 7 * 72 / 25.4
    if any(not (math.isfinite(a) and a > 0) for _, w, h in items for a in (w, h)):
        raise ValueError("图的宽高应为正数。")
    boxes = _a4_rows([w / h for _, w, h in items], columns, pw - 2 * margin, ph - 2 * margin)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{mw}mm" height="{mh}mm" '
             f'viewBox="0 0 {pw:.9f} {ph:.9f}" font-family="Arial, Microsoft YaHei, sans-serif">',
             '<rect width="100%" height="100%" fill="white"/>']
    placements = []
    metrics = _a4_font_metrics()
    for i, ((svg, w, h), (x, y, width, height)) in enumerate(zip(items, boxes)):
        x, y = x + margin, y + margin
        adjusted = _a4_labels(svg, w, h, width/w, i, metrics)
        m = re.search(r'<svg\b[^>]*>(.*)</svg\s*>', adjusted, re.S)
        if not m:
            raise ValueError(f"第 {i+1} 张图的 SVG 不完整。")
        placements.append((x, y, width, height, adjusted))
        parts.extend([f'<svg x="{x:.8f}" y="{y:.8f}" width="{width:.8f}" height="{height:.8f}" '
                      f'viewBox="0 0 {w} {h}" overflow="hidden">', m[1], '</svg>'])
    return ''.join(parts) + '</svg>', placements


def _a4_landscape(svg):
    import re
    m = re.search(r'<svg\b[^>]*\bviewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    if not m:
        raise ValueError("请先调用 compose_page 生成 A4 页面。")
    return float(m[1]) > float(m[2])


def page_png(svg, width=1300, height=1300):
    """Return a white page preview bounded by width and height in screen pixels."""
    try:
        import resvg_py
    except ImportError as exc:
        raise RuntimeError("请先运行 python -m pip install resvg-py") from exc
    import re
    w, h = page_points(_a4_landscape(svg))
    # resvg-py expects unitless outer dimensions, even when a viewBox is present.
    svg = re.sub(r'width="\d+mm" height="\d+mm"', f'width="{w:.9f}" height="{h:.9f}"', svg, count=1)
    size = {"width": max(1, round(width))} if width*h <= height*w else {"height": max(1, round(height))}
    return resvg_py.svg_to_bytes(svg_string=svg, background="#ffffff", **size,
                                 font_family="Arial", sans_serif_family="Arial",
                                 text_rendering="geometric_precision")


def _a4_pdf(image, path, points):
    """Stream lossless RGB strips into an exact physical A4 MediaBox."""
    import zlib
    w, h = image.size
    pw, ph = (f"{v:.9f}" for v in points)
    content = f"q {pw} 0 0 {ph} 0 0 cm /Fig Do Q".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw} {ph}] "
         "/Resources << /XObject << /Fig 4 0 R >> >> /Contents 5 0 R >>").encode(),
        (f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceRGB "
         "/BitsPerComponent 8 /Filter /FlateDecode /Length 6 0 R >>\nstream\n").encode(),
        f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream",
    ]
    with path.open("wb") as f:
        f.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for i, obj in enumerate(objects, 1):
            offsets.append(f.tell())
            f.write(f"{i} 0 obj\n".encode() + obj)
            if i == 4:
                start = f.tell()
                z = zlib.compressobj(5)
                for y in range(0, h, 128):
                    f.write(z.compress(image.crop((0, y, w, min(h, y+128))).tobytes()))
                f.write(z.flush())
                objects.append(str(f.tell() - start).encode())
                f.write(b"\nendstream")
            f.write(b"\nendobj\n")
        pos = f.tell()
        f.write(b"xref\n0 7\n0000000000 65535 f \n")
        for offset in offsets:
            f.write(f"{offset:010d} 00000 n \n".encode())
        f.write(f"trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n".encode())


def export_page(svg, path, dpi=600):
    """Save an editable A4 SVG or a print-resolution A4 PNG, TIFF or PDF."""
    import io
    from pathlib import Path

    path = Path(path)
    fmt = path.suffix.lower()
    if fmt not in {".svg", ".png", ".tif", ".tiff", ".pdf"}:
        raise ValueError("请选择 SVG、PNG、TIF、TIFF 或 PDF。")
    points = page_points(_a4_landscape(svg))
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == ".svg":
        path.write_bytes(svg.encode("utf-8"))
        return path
    if not 1 <= dpi <= 1200:
        raise ValueError("DPI 应在 1 到 1200 之间。")
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("请先运行 python -m pip install Pillow") from exc
    w, h = (round(v * dpi / 72) for v in points)
    raw = page_png(svg, w, h)
    with Image.open(io.BytesIO(raw)) as source:
        image = source.convert("RGB")
    # resvg may round the unconstrained edge by one pixel. Keep strokes intact.
    if image.size != (w, h):
        exact = Image.new("RGB", (w, h), "white")
        exact.paste(image, ((w-image.width)//2, (h-image.height)//2))
        image = exact
    if fmt == ".pdf":
        _a4_pdf(image, path, points)
    elif fmt == ".png":
        image.save(path, "PNG", dpi=(dpi, dpi), compress_level=4)
    else:
        image.save(path, "TIFF", compression="tiff_lzw", dpi=(dpi, dpi))
    return path

# ---- Editable A4 projects. Project data is JSON. The bundled Python modules
# are fixed at build time. No code is loaded from input tables or project data.
import hashlib
import io
import csv
import json
import os
import sys
import re
import zipfile
import zlib
import tempfile
from pathlib import Path

_DESKTOP = "# ---- Standalone " + "Python export and interactive board ----"
_PROJECT_MARK = b"Cell_Data_Fig.sheet.v1\r\n"
_PORTABLE = bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))
_RUNTIME_NAME = "Cell_Data_Fig.exe"
_ALLOWED = ('V006', 'C0074_D', 'C0059_K', 'C0009_F', 'C0004_B', 'C0086_R', 'C0218_E', 'C0086_T')


def _digest(source):
    return hashlib.sha256(source.encode("utf8")).hexdigest()


def _safe_name(title):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title).strip(" .")[:60] or "绘图"


def _table_bytes(headers, rows):
    buf = io.StringIO(newline="")
    wr = csv.writer(buf)
    wr.writerow(headers)
    wr.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def _project_part(path):
    """Read the data-only snapshot at the end of a distributed Windows app."""
    with Path(path).open("rb") as fp:
        fp.seek(-len(_PROJECT_MARK)-8, 2)
        end = fp.tell()
        size = int.from_bytes(fp.read(8), "little")
        if fp.read() != _PROJECT_MARK or not 0 < size < end:
            raise ValueError("请使用配套的新版画板程序。")
        fp.seek(end - size)
        data = json.loads(zlib.decompress(fp.read(size)))
        if data.get("version") != 1:
            raise ValueError("请更新画板程序。")
        return end - size, data


def _write_project(base, size, dest, data):
    dest = Path(dest).resolve()
    if base.resolve() == dest:
        raise ValueError("请另存为新的 EXE 名称，保留正在运行的画板。")
    dest.parent.mkdir(parents=True, exist_ok=True)
    raw = zlib.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf8"), 5)
    tmp = None
    try:
        with base.open("rb") as fp, tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
            tmp = Path(out.name)
            left = size
            while left:
                chunk = fp.read(min(1024 * 1024, left))
                if not chunk:
                    raise OSError("画板程序不完整，请重新解压。")
                out.write(chunk)
                left -= len(chunk)
            out.write(raw)
            out.write(len(raw).to_bytes(8, "little"))
            out.write(_PROJECT_MARK)
        os.replace(tmp, dest)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return dest


class _Library:
    """Resolve approved templates from the local gallery or the frozen application."""
    def __init__(self):
        self.entries = {}
        self.loaded = {}
        self.info = {}
        if _PORTABLE:
            from catalog_read import Catalog
            root = Path(sys._MEIPASS)
            self.book = Catalog(root / "templates.zip")
            self.info = self.book.info
            self.desktop = (root / "board_source.txt").read_text("utf-8-sig")
            self.runtime = Path(sys.executable)
        else:
            here = Path(__file__).resolve()
            self.desktop = _DESKTOP + here.read_text("utf-8-sig").split(_DESKTOP, 1)[1]
            self.runtime = None
            # The local catalog is an explicit allowlist. No environment or legacy lookups.
            if here.parent.parent.name == "图件" and len(here.parents)>2:
                root = here.parents[2]
                manifest = root / "Cell_Data_Fig.json"
                if manifest.is_file():
                    doc = json.loads(manifest.read_text("utf-8-sig"))
                    if doc.get("name") != "Cell_Data_Fig" or tuple(doc["templates"]) != _ALLOWED:
                        raise ValueError("本地独立模板目录不匹配。")
                    for key, item in doc["templates"].items():
                        path = (root/item["code"]).resolve()
                        if not path.is_relative_to(root/"图件") or path.name != "绘图.py":
                            raise ValueError("模板路径无效。")
                        self.entries[key] = path
                        self.info[key] = item
                    self.runtime = root / _RUNTIME_NAME
            if self.runtime is None:
                for directory in (here.parent,here.parent.parent):
                    app = directory/_RUNTIME_NAME
                    if app.is_file():
                        self.runtime = app
                        break
            self.register(here, globals())

    def register(self, file, scope):
        key = scope["CHART_ID"]
        self.info.setdefault(key, {"title": scope["TITLE"], "group": "当前图"})
        self.entries[key] = Path(file)
        self.loaded[key] = scope

    def source(self, key):
        if _PORTABLE:
            return self.book.source(key)
        source = self.entries[key].read_text("utf-8-sig").split(_DESKTOP, 1)[0]
        if key not in self.loaded and _digest(source) != self.info[key].get("sha256"):
            raise ValueError("模板已变更，请核对本地模板。")
        return source

    def get(self, key):
        if key not in self.info:
            raise ValueError(f"没有找到该模板 {key}。")
        if key not in self.loaded:
            origin = str(Path(sys._MEIPASS) / (key + ".py")) if _PORTABLE else str(self.entries[key])
            scope = {"__name__": "cell_chart", "__file__": origin}
            # Only the internal, verified library or the installed Python template is loaded.
            exec(compile(self.source(key), origin, "exec"), scope)
            if scope["CHART_ID"] != key:
                raise ValueError("模板与索引不匹配。")
            self.loaded[key] = scope
        return self.loaded[key]

    def table(self, key):
        if _PORTABLE:
            return self.book.table(key)
        return self.get(key)["read_table"](self.entries[key].with_name("数据.csv"))

    def add(self, key, path=None, values=None, svg=None):
        sc = self.get(key)
        if values is None:
            values = sc["read_table"](path) if path else self.table(key)
        h, r = values
        if len(h) != len(sc["COLUMNS"]):
            raise ValueError(f"该画法要求 {len(sc['COLUMNS'])} 列，当前表有 {len(h)} 列。\n请按照原表的列顺序整理数据。")
        return _Chart(sc, h, r, svg)


class _Chart:
    def __init__(self, scope, headers, rows, svg=None):
        self.scope = scope
        self.key = scope["CHART_ID"]
        self.title = scope["TITLE"]
        self.w, self.h = scope["WIDTH"], scope["HEIGHT"]
        self.headers = list(headers)
        self.rows = [list(map(str, r)) for r in rows]
        self.svg = svg

    def image(self):
        if self.svg is None:
            self.svg = self.scope["render"](self.rows, self.headers)
        return self.svg

    def copy(self):
        return _Chart(self.scope, self.headers, self.rows, self.svg)


class _Page:
    def __init__(self, library, charts, columns=0, landscape=False, active=0):
        self.lib = library
        self.charts = charts
        self.columns, self.landscape = columns, landscape
        self.active = active
        self.cache = None
        self.last_key = None

    @property
    def current(self):
        return self.charts[self.active]

    def assemble(self):
        items = [(c.image(), c.w, c.h) for c in self.charts]
        k = (self.columns, self.landscape, items)
        if k != self.last_key:
            self.cache = compose_page(items, self.columns, self.landscape)
            self.last_key = k
        return self.cache

    def exe(self, path):
        base = self.lib.runtime
        if base is None or not base.is_file():
            raise ValueError("此画板需要与当前绘图代码匹配的 Cell_Data_Fig.exe。参考图项目可单独打包，或导出源码 ZIP。")
        size, doc = _project_part(base)
        charts = []
        for c in self.charts:
            if doc["sources"].get(c.key) != _digest(self.lib.source(c.key)):
                raise ValueError("当前绘图代码与画板程序版本不同。请导出 Python 源码与数据，保留你的修改。")
            charts.append({"key": c.key, "headers": c.headers, "rows": c.rows})
        doc["page"] = {"charts": charts, "active": self.active,
                       "landscape": self.landscape, "columns": self.columns}
        return _write_project(base, size, path, doc)

    def code(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as z:
            dirs = []
            for i, c in enumerate(self.charts, 1):
                folder = f"{i:02d}_{_safe_name(c.title)}"
                dirs.append(folder)
                z.writestr(folder + "/绘图.py", self.lib.source(c.key) + self.lib.desktop)
                z.writestr(folder + "/数据.csv", _table_bytes(c.headers, c.rows))
            z.writestr("整页.py", _PAGE_START.format(dirs=repr(dirs), cols=self.columns,
                                                  horizontal=self.landscape, active=self.active))
            z.writestr("requirements.txt", "PyQt5>=5.15\nresvg-py==0.5.0\nPillow>=10\n")
            z.writestr("说明.txt", "用 Python 3.10 或以上版本执行 python -m pip install -r requirements.txt。\n"
                       "双击整页.py 打开可编辑的 A4 页面。替换各文件夹中的数据.csv 后，运行 python 整页.py --formats svg,png,tif,pdf --out 结果。\n"
                       "每个子目录中的绘图.py 都包含实际绘图代码，可以单独执行。按原来列顺序换表，统计标注请自行核对。\n"
                       "如果需要从源码再导出 EXE，请将配套的Cell_Data_Fig.exe 放到整页.py 旁边。")
        return path


_PAGE_START = '''# -*- coding: utf-8 -*-
from pathlib import Path
import runpy

def main():
    base = Path(__file__).resolve().parent
    folders = {dirs}
    scripts = [base / name / "绘图.py" for name in folders]
    first = runpy.run_path(str(scripts[0]))
    library = first["_Library"]()
    charts = []
    for file in scripts:
        code = runpy.run_path(str(file))
        library.register(file, code)
        h, r = code["read_table"](file.with_name("数据.csv"))
        charts.append(first["_Chart"](code, h, r))
    page = first["_Page"](library, charts, {cols}, {horizontal}, {active})
    return first["_page_main"](page, base)

if __name__ == "__main__":
    main()
'''

def open_board(headers, rows, folder, dpi=600, svg=None):
    lib = _Library()
    return _open_page(_Page(lib, [lib.add(CHART_ID, values=(headers, rows), svg=svg)]), folder, dpi)


def _open_page(page, folder, dpi=600):
    import time
    import math
    from PyQt5 import QtCore as QC, QtGui as QG, QtWidgets as QW
    Qt = QC.Qt
    headers, rows = page.current.headers, page.current.rows

    class TableModel(QC.QAbstractTableModel):
        def rowCount(self, parent=QC.QModelIndex()):
            return 0 if parent.isValid() else len(rows)

        def columnCount(self, parent=QC.QModelIndex()):
            return 0 if parent.isValid() else len(headers)

        def headerData(self, i, orientation, role=Qt.DisplayRole):
            if role == Qt.DisplayRole:
                return headers[i] if orientation == Qt.Horizontal else str(i + 1)

        def data(self, index, role=Qt.DisplayRole):
            if index.isValid() and role in (Qt.DisplayRole, Qt.EditRole, Qt.ToolTipRole):
                value = rows[index.row()][index.column()]
                if role == Qt.DisplayRole and len(value) > 10 and "." in value:
                    try:
                        return format(float(value), ".8g")
                    except ValueError:
                        pass
                return value

        def flags(self, index):
            return super().flags(index) | Qt.ItemIsEditable

        def setData(self, index, value, role=Qt.EditRole):
            if not index.isValid() or role != Qt.EditRole:
                return False
            value = str(value).strip()
            if not value:
                return False
            r, c = index.row(), index.column()
            if rows[r][c] != value:
                rows[r][c] = value
                self.dataChanged.emit(index, index)
            return True

    class Table(QW.QTableView):
        def keyPressEvent(self, event):
            idx = self.currentIndex()
            if idx.isValid() and event.matches(QG.QKeySequence.Paste):
                lines = QW.QApplication.clipboard().text().rstrip("\r\n").splitlines()
                cells = [line.split("\t") for line in lines]
                if not cells:
                    return
                r, c = idx.row(), idx.column()
                width = len(cells[0])
                if (
                    r + len(cells) > len(rows)
                    or c + width > len(headers)
                    or any(len(row) != width or not all(s.strip() for s in row) for row in cells)
                ):
                    QW.QMessageBox.information(self, "粘贴", "粘贴区域超出表格，或包含空白单元格。")
                    return
                for n, row in enumerate(cells):
                    rows[r + n][c : c + width] = [s.strip() for s in row]
                end = self.model().index(r + len(cells) - 1, c + width - 1)
                self.model().dataChanged.emit(idx, end)
            elif event.matches(QG.QKeySequence.Copy):
                choice = sorted(self.selectedIndexes(), key=lambda i: (i.row(), i.column()))
                block = {}
                for i in choice:
                    block.setdefault(i.row(), []).append(i.data(Qt.EditRole))
                QW.QApplication.clipboard().setText("\n".join("\t".join(s) for s in block.values()))
            else:
                super().keyPressEvent(event)

    class Canvas(QW.QWidget):
        chosen = QC.pyqtSignal(int)
        colours = ["#2563eb", "#e64785", "#00a681", "#854ae8"]

        def __init__(self):
            super().__init__()
            self.timer = QC.QTimer(self)
            self.timer.setTimerType(Qt.PreciseTimer)
            self.timer.timeout.connect(self.update)
            self.image = self.svg = None
            self.tracks = []
            self.tips = []
            self.focus_until = 0
            self.setMouseTracking(True)

        def play(self):
            svg, boxes = page.assemble()
            if self.svg != svg:
                programs = []
                n = len(boxes)
                for i, (x, y, w, h, single) in enumerate(boxes):
                    c = page.charts[i]
                    rate = int(max(250, min(1600, max(w, h) * 3, 2500 / math.sqrt(n))))
                    program = _svg_playback(single, c.w, c.h, resolution=rate)
                    programs.append((QC.QRectF(x,y,w,h), program, c.w, c.h))
                image = QG.QImage.fromData(page_png(svg, 2100, 2100), "PNG")
                if image.isNull():
                    raise ValueError("无法生成 A4 预览。")
                self.tracks, self.image, self.svg = programs, image, svg
                self.pw, self.ph = page_points(page.landscape)
            self.duration = max(p.duration for box,p,w,h in self.tracks)
            for box, p, w, h in self.tracks:
                p.reset()
            self.tips = []
            self.start = time.monotonic()
            self.timer.start(16)
            self.update()

        def frame_rect(self):
            scale = min(max(1, self.width()-32)/self.pw, max(1,self.height()-32)/self.ph)
            w,h = self.pw*scale, self.ph*scale
            return QC.QRectF((self.width()-w)/2,(self.height()-h)/2,w,h),scale

        def find_chart(self, pos):
            if self.svg is None:
                return -1
            rect, s = self.frame_rect()
            p = (QC.QPointF(pos)-rect.topLeft())/s
            return next((i for i,(r,*_) in enumerate(self.tracks) if r.contains(p)), -1)

        def mouseMoveEvent(self, event):
            self.setCursor(Qt.PointingHandCursor if self.find_chart(event.pos())>=0 else Qt.ArrowCursor)

        def mousePressEvent(self, event):
            i = self.find_chart(event.pos())
            if i >= 0 and i<len(page.charts):
                self.chosen.emit(i)
                self.flash()

        def flash(self):
            self.focus_until = time.monotonic()+0.9
            self.update()
            QC.QTimer.singleShot(950, self.update)

        def paintEvent(self, event):
            p = QG.QPainter(self)
            p.fillRect(self.rect(), QG.QColor("#e6ebf2"))
            if self.svg is None:
                return
            area, scale = self.frame_rect()
            p.fillRect(area.adjusted(0,2,1,3),QG.QColor("#cfd7e2"))
            p.fillRect(area, Qt.white)
            p.setRenderHint(QG.QPainter.Antialiasing)
            p.setRenderHint(QG.QPainter.SmoothPixmapTransform)
            p.translate(area.topLeft())
            now = time.monotonic()
            elapsed = now-self.start-0.26
            progress = elapsed/self.duration
            cursors = []
            if progress >= 1:
                self.timer.stop()
                p.drawImage(QC.QRectF(0,0,area.width(),area.height()),self.image)
            elif progress > 0:
                for i,(box,track,cw,ch) in enumerate(self.tracks):
                    frame, tips = track.frame(progress)
                    dx, dy = box.x()*scale, box.y()*scale
                    width, height = box.width()*scale, box.height()*scale
                    p.drawImage(QC.QRectF(dx,dy,width,height),frame)
                    for j,(mx,my) in enumerate(tips[:4 if len(self.tracks)<=2 else 2]):
                        if 0<=mx<=cw and 0<=my<=ch:
                            cursors.append((dx+mx*width/cw,dy+my*height/ch,self.colours[(i+j)%4]))
            if now < self.focus_until and page.active < len(self.tracks):
                b = self.tracks[page.active][0]
                p.setPen(QG.QPen(QG.QColor("#9cbcf4"),1.3))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QC.QRectF(b.x()*scale,b.y()*scale,b.width()*scale,b.height()*scale).adjusted(-2,-2,2,2),3,3)
            self.tips = cursors
            for x, y, colour in cursors:
                p.save()
                p.translate(x, y)
                halo = QG.QRadialGradient(0, 0, 23)
                halo.setColorAt(0, QG.QColor("#55" + colour[1:]))
                halo.setColorAt(1, Qt.transparent)
                p.setPen(Qt.NoPen)
                p.setBrush(halo)
                p.drawEllipse(QC.QPointF(), 23, 23)
                p.setPen(QG.QPen(Qt.white, 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(QG.QColor(colour))
                p.drawPolygon(
                    QG.QPolygon(
                        [
                            QC.QPoint(a, b)
                            for a, b in [(0, 0), (3, 20), (8, 15), (12, 23), (16, 21), (12, 13), (20, 13)]
                        ]
                    )
                )
                p.restore()

    class Window(QW.QWidget):
        def __init__(self):
            super().__init__()
            self.page = page
            self.last_dir = Path(folder)
            self.setStyleSheet("""
                QWidget { color:#223653; font-family:Arial,'Microsoft YaHei'; font-size:12pt; }
                QWidget#studio { background:#f7f9fc; }
                QPushButton { background:white; border:1px solid #d7dfe9; border-radius:6px; padding:7px 14px; }
                QPushButton:hover { background:#f2f6fd; border-color:#b6cbeb; }
                QPushButton::menu-indicator { subcontrol-position:right center; right:4px; }
                QPushButton#draw { background:#185ae2; color:white; border-color:#185ae2; }
                QPushButton#draw:hover { background:#124dc0; }
                QTableView { background:white; gridline-color:#e4eaf1; border:0; selection-background-color:#dceaff; selection-color:#113c7d; }
                QHeaderView::section { border:0; border-bottom:1px solid #dce4ee; border-right:1px solid #dce4ee; padding:6px; background:#f2f6fa; }
                QSplitter::handle { background:#dfe7f1; }
                QLineEdit { border:1px solid #3178ed; background:white; padding:2px; }
                QLabel#title { font-weight:bold; }
                QMenu { background:white; border:1px solid #d5dfec; }
                QMenu::item { padding:8px 22px; }
                QMenu::separator {height:1px;background:#e5eaf1;margin:4px 8px;}
                QMenu::item:selected { background:#e6f1ff; }
                QMenu::item:disabled { color:#9aa6b5; }
                QListWidget { background:white; border:1px solid #dfe6ef; outline:none; }
                QListWidget::item { padding:5px; }
                QListWidget::item:selected { background:#e8f0fe; color:#1757c2; }
            """)
            self.setObjectName("studio")
            layout = QW.QVBoxLayout(self)
            layout.setContentsMargins(12,10,12,12)
            layout.setSpacing(10)
            bar = QW.QHBoxLayout()
            bar.setSpacing(8)
            self.title = QW.QLabel()
            self.title.setTextFormat(Qt.PlainText)
            self.title.setObjectName("title")
            self.title.setSizePolicy(QW.QSizePolicy.Ignored,QW.QSizePolicy.Preferred)
            bar.addWidget(self.title,1)
            self.replace_button = QW.QPushButton("换数据")
            self.replace_button.clicked.connect(self.replace_table)
            bar.addWidget(self.replace_button)
            self.add_button = QW.QPushButton("添加图")
            self.add_menu = QW.QMenu(self)
            self.add_menu.addAction("复制当前图",self.duplicate)
            self.add_menu.addAction("从图库添加…",self.pick)
            self.add_menu.addSeparator()
            self.prev = self.add_menu.addAction("当前图前移",lambda: self.move_chart(-1))
            self.next = self.add_menu.addAction("当前图后移",lambda: self.move_chart(1))
            self.remove = self.add_menu.addAction("移除当前图",self.remove_chart)
            self.add_button.setMenu(self.add_menu)
            bar.addWidget(self.add_button)
            self.layout_button = QW.QPushButton()
            lm = QW.QMenu(self)
            lm.addAction("A4 纵向",lambda: self.arrange(False,page.columns))
            lm.addAction("A4 横向",lambda: self.arrange(True,page.columns))
            lm.addSeparator()
            for cols in range(5):
                lm.addAction(f"每行 {cols} 张" if cols else "自动排版",
                             lambda checked=False,c=cols:self.arrange(page.landscape,c))
            self.layout_button.setMenu(lm)
            bar.addWidget(self.layout_button)
            self.draw = QW.QPushButton("重新绘制")
            self.draw.setObjectName("draw")
            self.draw.clicked.connect(self.redraw)
            bar.addWidget(self.draw)
            self.export = QW.QPushButton("导出")
            menu = QW.QMenu(self)
            for ext,label in [("exe","整页应用 EXE"),("code","Python 绘图代码与数据 ZIP"),("csv","当前数据 CSV"),
                              (None,""),("svg","A4 矢量图 SVG"),("png","A4 图片 PNG"),("tif","A4 图片 TIF"),("pdf","A4 文档 PDF")]:
                if ext is None:
                    menu.addSeparator()
                else:
                    menu.addAction(label,lambda checked=False,x=ext:self.save(x))
            self.export.setMenu(menu)
            bar.addWidget(self.export)
            layout.addLayout(bar)
            panes = QW.QSplitter(Qt.Horizontal)
            panes.setChildrenCollapsible(False)
            panes.setHandleWidth(4)
            self.table = Table()
            self.model = TableModel(self)
            self.table.setModel(self.model)
            self.table.setSelectionMode(QW.QAbstractItemView.ContiguousSelection)
            self.table.setEditTriggers(QW.QAbstractItemView.DoubleClicked | QW.QAbstractItemView.SelectedClicked |
                                       QW.QAbstractItemView.EditKeyPressed | QW.QAbstractItemView.AnyKeyPressed)
            self.table.setWordWrap(False)
            self.table.setHorizontalScrollMode(QW.QAbstractItemView.ScrollPerPixel)
            self.table.verticalHeader().setDefaultSectionSize(34)
            self.table.horizontalHeader().setStretchLastSection(True)
            self.table.setMinimumWidth(165)
            self.canvas = Canvas()
            self.canvas.setMinimumWidth(205)
            self.canvas.chosen.connect(self.select)
            panes.addWidget(self.table)
            panes.addWidget(self.canvas)
            panes.setSizes([510,750])
            layout.addWidget(panes,1)
            self.debounce = QC.QTimer(self)
            self.debounce.setSingleShot(True)
            self.debounce.timeout.connect(self.redraw)
            self.model.dataChanged.connect(self.changed)
            self.setAcceptDrops(True)
            QW.QShortcut(QG.QKeySequence.Save, self, activated=lambda: self.save("exe"))
            QW.QShortcut(QG.QKeySequence.Open, self, activated=self.replace_table)
            available = self.screen().availableGeometry()
            self.resize(min(1320,int(available.width()*0.91)),min(890,int(available.height()*0.9)))
            self.select(page.active)
            QC.QTimer.singleShot(0, self.fit_columns)
            QC.QTimer.singleShot(0,self.redraw)

        def select(self, index):
            nonlocal headers, rows
            self.canvas.setFocus()
            self.model.beginResetModel()
            page.active = index
            headers, rows = page.current.headers, page.current.rows
            self.model.endResetModel()
            self.table.clearSelection()
            self.fit_columns()
            n = len(page.charts)
            title = page.current.title or "数据图"
            self.setWindowTitle("Cell_Data_Fig  ·  "+title)
            self.title.setText((f"{index+1} / {n}    " if n>1 else "") + title)
            self.title.setToolTip(title)
            self.prev.setEnabled(index>0)
            self.next.setEnabled(index+1<n)
            self.remove.setEnabled(n>1)
            self.layout_button.setText("A4 横向" if page.landscape else "A4 纵向")

        def fit_columns(self):
            fm = self.table.fontMetrics()
            space = self.table.viewport().width()-2
            sizes = [max(64, min(245, max(fm.horizontalAdvance(str(s)) for s in [key] + [r[c] for r in rows[:40]]) + 18))
                     for c,key in enumerate(headers)]
            preferred = sum(sizes)
            if preferred > space and len(sizes)*66 < space and preferred < 1.32 * space:
                sizes = [int(50+(n-50)*(space-len(sizes)*50)/(preferred-len(sizes)*50)) for n in sizes]
            for c,width in enumerate(sizes):
                self.table.setColumnWidth(c,width)

        def changed(self, *_):
            page.current.svg = None
            self.debounce.start(400)

        def redraw(self):
            self.debounce.stop()
            try:
                self.canvas.play()
                return True
            except Exception as exc:
                self.canvas.timer.stop()
                self.canvas.svg = None
                self.canvas.update()
                QW.QMessageBox.warning(self,"请检查数据", str(exc))
                return False

        def arrange(self, landscape, cols):
            page.landscape, page.columns = landscape, cols
            self.layout_button.setText("A4 横向" if landscape else "A4 纵向")
            self.redraw()

        def duplicate(self):
            page.charts.insert(page.active+1,page.current.copy())
            self.select(page.active+1)
            self.redraw()
            self.canvas.flash()

        def move_chart(self, change):
            i = page.active
            j = i+change
            if 0<=j<len(page.charts):
                page.charts[i],page.charts[j] = page.charts[j],page.charts[i]
                self.select(j)
                self.redraw()
                self.canvas.flash()

        def remove_chart(self):
            if len(page.charts)<=1:
                return
            if QW.QMessageBox.question(self,"移除当前图","从当前页面移除选中的图和对应表格？",
                    QW.QMessageBox.Yes|QW.QMessageBox.No,QW.QMessageBox.No)!=QW.QMessageBox.Yes:
                return
            page.charts.pop(page.active)
            self.select(min(page.active,len(page.charts)-1))
            self.redraw()

        def use_table(self, path):
            c = page.current
            try:
                new = page.lib.add(c.key,path=path)
                new.image()
            except Exception as e:
                QW.QMessageBox.warning(self,"换数据失败", str(e))
                return False
            page.charts[page.active] = new
            self.select(page.active)
            if not self.redraw():
                page.charts[page.active] = c
                self.select(page.active)
                self.redraw()
                return False
            return True

        def replace_table(self):
            path,_ = QW.QFileDialog.getOpenFileName(self,"选择当前图的新数据",str(self.last_dir),
                                                    "数据表 (*.csv *.tsv *.txt)")
            if path:
                self.use_table(path)

        def dragEnterEvent(self, e):
            if e.mimeData().hasUrls() and any(Path(t.toLocalFile()).suffix.lower() in (".csv",".tsv",".txt") for t in e.mimeData().urls()):
                e.acceptProposedAction()

        def dropEvent(self, e):
            target = self.canvas.find_chart(self.canvas.mapFrom(self,e.pos()))
            if target>=0:
                self.select(target)
            for url in e.mimeData().urls():
                if Path(url.toLocalFile()).suffix.lower() in (".csv",".tsv",".txt"):
                    self.use_table(url.toLocalFile())
                    e.acceptProposedAction()
                    return


        def pick(self):
            d = QW.QDialog(self)
            d.setWindowTitle("从图库添加")
            d.resize(840,550)
            box = QW.QVBoxLayout(d)
            field = QW.QLineEdit()
            field.setPlaceholderText("搜索图型、名称或模板编号")
            field.setClearButtonEnabled(True)
            box.addWidget(field)
            h = QW.QHBoxLayout()
            left = QW.QListWidget()
            left.setMinimumWidth(320)
            right = QW.QLabel()
            right.setMinimumWidth(320)
            right.setAlignment(Qt.AlignCenter)
            right.setStyleSheet("background:white;")
            h.addWidget(left,1)
            h.addWidget(right,1)
            box.addLayout(h,1)
            button = QW.QPushButton("添加到本页")
            button.setObjectName("draw")
            box.addWidget(button,0,Qt.AlignRight)
            delay = QC.QTimer(d)
            delay.setSingleShot(True)
            def search(s):
                left.clear()
                right.clear()
                s = s.casefold().strip()
                for key,info in page.lib.info.items():
                    if s in (key+" "+info["title"]+" "+info["group"]).casefold():
                        item = QW.QListWidgetItem(info["title"])
                        item.setData(Qt.UserRole,key)
                        left.addItem(item)
                left.setCurrentRow(0)
                button.setEnabled(bool(left.count()))
            def show():
                item = left.currentItem()
                if item is not None:
                    try:
                        chart = page.lib.add(item.data(Qt.UserRole))
                        image = QG.QPixmap()
                        import resvg_py
                        png = resvg_py.svg_to_bytes(svg_string=chart.image(),background="#ffffff", **({"width":720} if chart.w>=chart.h else {"height":720}))
                        image.loadFromData(png)
                        right.setPixmap(image.scaled(360,394,Qt.KeepAspectRatio,Qt.SmoothTransformation))
                    except Exception as exc:
                        right.setText(str(exc))
            left.currentRowChanged.connect(lambda:delay.start(125))
            delay.timeout.connect(show)
            field.textChanged.connect(search)
            button.clicked.connect(d.accept)
            left.itemDoubleClicked.connect(d.accept)
            search("")
            field.setFocus()
            if d.exec_() and left.currentItem():
                key = left.currentItem().data(Qt.UserRole)
                try:
                    new = page.lib.add(key)
                    new.image()
                except Exception as exc:
                    QW.QMessageBox.warning(self,"无法添加",str(exc))
                else:
                    page.charts.append(new)
                    self.select(len(page.charts)-1)
                    self.redraw()
                    self.canvas.flash()
            delay.stop()
            d.deleteLater()

        def save(self, ext):
            self.export.setFocus()
            stem = _safe_name(page.current.title) if len(page.charts)==1 else "A4 组合图"
            if ext=="csv":
                stem = _safe_name(page.current.title)+" 数据"
            if ext=="code":
                stem += " 源码与数据"
            suffix = "zip" if ext=="code" else ext
            dest = self.last_dir/(stem+"."+suffix)
            if ext in ("exe","code","svg","png","tif","pdf"):
                i = 2
                while dest.exists():
                    dest = self.last_dir/(stem+f" ({i})."+suffix)
                    i+=1
            file,_ = QW.QFileDialog.getSaveFileName(self,"导出",str(dest),f"{suffix.upper()} (*.{suffix})")
            if not file:
                return
            path = Path(file)
            if path.suffix.lower() != "."+suffix:
                path = Path(file+"."+suffix)
            QW.QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                _save_item(page,ext,path,dpi)
                self.last_dir = path.parent
            except Exception as exc:
                QW.QApplication.restoreOverrideCursor()
                QW.QMessageBox.warning(self,"导出失败",str(exc))
                return
            QW.QApplication.restoreOverrideCursor()
            if ext!="csv" and self.canvas.svg != page.assemble()[0]:
                self.redraw()

    app = QW.QApplication.instance()
    if app is None:
        QW.QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
        app = QW.QApplication([])
    if not QG.QFontDatabase().families():
        import os

        fonts = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
        for name in (
            "arial.ttf",
            "arialbd.ttf",
            "ariali.ttf",
            "arialbi.ttf",
            "msyh.ttc",
            "msyhbd.ttc",
            "times.ttf",
            "verdana.ttf",
        ):
            if (fonts / name).is_file():
                QG.QFontDatabase.addApplicationFont(str(fonts / name))
    window = Window()
    window.show()
    return app.exec_()

def _save_item(page, fmt, path, dpi):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt=="csv":
        path.write_bytes(_table_bytes(page.current.headers,page.current.rows))
        return path
    svg = page.assemble()[0]
    if fmt=="exe":
        return page.exe(path)
    if fmt=="code":
        return page.code(path)
    return export_page(svg,path,dpi)


def _page_main(page, folder, argv=None):
    """Load input tables into the selected style. A4 is always used in the editor."""
    import argparse
    parser = argparse.ArgumentParser(description="Cell_Data_Fig  ·  A4")
    parser.add_argument("input",nargs="?",type=Path,help="当前图的数据 CSV")
    parser.add_argument("output",nargs="?",type=Path,help="单个图文件、EXE 或源码 ZIP")
    parser.add_argument("--add",action="append",default=[],help="同页添加 编号 或 编号=表格路径")
    parser.add_argument("--columns",type=int,default=None,help="每行图数，0 自动")
    parser.add_argument("--landscape",action="store_true")
    parser.add_argument("--portrait",action="store_true")
    parser.add_argument("--a4",action="store_true",help="按 A4 纸张尺寸导出")
    parser.add_argument("--formats",help="exe,code,svg,png,tif,tiff,pdf,csv")
    parser.add_argument("--out",type=Path,default=folder)
    parser.add_argument("--dpi",type=int,default=600)
    parser.add_argument("--live",action="store_true")
    if _PORTABLE:
        parser.add_argument("--layout",help="选择内置画法")
    args = parser.parse_args(argv)
    if args.output and args.formats:
        raise ValueError("请指定单个输出文件或使用 --formats。")
    def choice(value):
        if value.isdigit() and 1 <= int(value) <= len(page.lib.info):
            return list(page.lib.info)[int(value)-1]
        return next((k for k in page.lib.info if k.casefold()==value.casefold()), value)
    if getattr(args,"layout",None):
        page = _Page(page.lib,[page.lib.add(choice(args.layout))])
    if args.input:
        page.charts[page.active] = page.lib.add(page.current.key,path=args.input)
    elif not _PORTABLE and not page.current.rows and DEFAULT_CSV.exists():
        page.charts[page.active] = page.lib.add(page.current.key)
    if not page.current.rows:
        raise ValueError("请在绘图.py 同目录放置数据.csv，或传入新表路径。")
    if args.columns is not None:
        if args.columns < 0:
            raise ValueError("列数不能为负数。")
        page.columns = args.columns
    if args.landscape or args.portrait:
        page.landscape = bool(args.landscape)
    for extra in args.add:
        key,_,path = extra.partition("=")
        page.charts.append(page.lib.add(choice(key),path=path or None))
    direct = not _PORTABLE and globals().get("__name__")=="__main__"
    sheet = (not direct or args.a4 or len(page.charts)>1 or args.landscape or args.portrait or
             args.columns is not None or "exe" in (args.formats or "").lower())
    if args.output or args.formats or (direct and not args.live):
        if args.output:
            fmt = args.output.suffix[1:].lower()
            pairs = [("code" if fmt=="zip" else fmt,args.output)]
        else:
            formats = dict.fromkeys(s.strip().lower() for s in (args.formats or "svg,png").split(","))
            stems = {"code":"绘图源码与数据.zip","exe":"可编辑画板.exe","csv":"当前数据.csv"}
            pairs = [(f,args.out/stems.get(f,"重绘."+f)) for f in formats]
        for fmt, path in pairs:
            if fmt not in ("exe","code","csv","svg","png","tif","tiff","pdf"):
                raise ValueError("可导出 EXE、源码 ZIP、CSV、SVG、PNG、TIF 或 PDF。")
            if fmt in ("exe","code","csv") or sheet:
                _save_item(page,fmt,path,args.dpi)
            else:
                export_svg(page.current.image(),path,args.dpi)
            if sys.stdout:
                print(path)
    if args.live or (not direct and not args.output and not args.formats):
        page.assemble()
        return _open_page(page,args.out,args.dpi)


def main(argv=None):
    lib = _Library()
    if _PORTABLE:
        _, data = _project_part(Path(sys.executable))
        state = data.get("page")
        if state:
            charts = [lib.add(c["key"],values=(c["headers"],c["rows"])) for c in state["charts"]]
            page = _Page(lib,charts,state["columns"],state["landscape"],state["active"])
        else:
            key = next(iter(lib.info))
            if len(lib.info)>1 and not (sys.argv[1:] if argv is None else argv):
                from PyQt5 import QtGui as QG, QtWidgets as QW, QtCore as QC
                import resvg_py
                app = QW.QApplication.instance() or QW.QApplication([])
                dlg = QW.QDialog()
                dlg.setWindowTitle("Cell_Data_Fig  ·  选择画法")
                grid = QW.QGridLayout(dlg)
                selected = []
                def pick(item):
                    selected.append(item)
                    dlg.accept()
                for i,(item,rec) in enumerate(lib.info.items()):
                    chart=lib.add(item)
                    png=resvg_py.svg_to_bytes(svg_string=chart.image(),background="#ffffff",width=500)
                    pix=QG.QPixmap()
                    pix.loadFromData(png)
                    button=QW.QToolButton()
                    button.setIcon(QG.QIcon(pix))
                    button.setText(str(i+1)+"   "+rec["group"])
                    button.setToolButtonStyle(QC.Qt.ToolButtonTextUnderIcon)
                    button.setIconSize(QC.QSize(193,156))
                    button.setMinimumSize(215,203)
                    button.clicked.connect(lambda checked=False,k=item: pick(k))
                    grid.addWidget(button,i//4,i%4)
                if not dlg.exec_() or not selected:
                    return
                key=selected[0]
            page = _Page(lib,[lib.add(key)])
        folder = Path(sys.executable).parent
    else:
        # The parser resolves explicit input tables once all options have been read.
        chart = _Chart(globals(), COLUMNS, [])
        page = _Page(lib,[chart])
        folder = SCRIPT_DIR
    return _page_main(page,folder,argv)


if __name__ == "__main__":
    main()
