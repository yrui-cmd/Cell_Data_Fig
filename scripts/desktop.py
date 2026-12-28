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

        def amount(self, batch, index, moment):
            frac = (moment - ends[batch]) / (ends[batch+1] - ends[batch])
            frac = min(1., max(0., frac))
            return frac + (.18 * index) * frac * (1 - frac)

        def pen_at(self, batch, index, progress, sweep):
            # Match ink_mark's native coordinates. If the mark is complete
            # at arrival, follow a short section of the existing geometry.
            m = batches[batch][index]
            data = m.data
            moment = progress * ends[-1]
            t = self.amount(batch, index, moment)
            if ends[batch+1] <= moment and sweep is not None:
                t = .38 + .30 * sweep*sweep*(3.-2.*sweep)
            if m.kind == "bar":
                x,y,w,h = data
                if w > h * 1.45:
                    return x+w*t, y+h/2
                return x+w/2, y+h*(1-t)
            if m.kind == "dot":
                x,y,rx,ry = data
                if m.style[1].style() == Qt.NoBrush:
                    return x+rx*math.sin(t*math.tau), y-ry*math.cos(t*math.tau)
                return x,y
            pts,dist = data[:2]
            return position(pts, *segment(dist,t))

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
            group = batches[current]
            frame = self.ink.copy()
            p = painter(frame)
            try:
                for j, m in enumerate(group):
                    t = self.amount(current, j, moment)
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
                         "/System/Library/Fonts/Supplemental/" + {"arial":"Arial","arialbd":"Arial Bold","ariali":"Arial Italic","arialbi":"Arial Bold Italic"}[stem]+".ttf",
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
_APP_BOARD = None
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
            self.runtime = _APP_BOARD.parents[2] if _APP_BOARD else Path(sys.executable)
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
        if source.startswith("# Cell_Data_Fig replacement notes\n"):
            source=source.partition("# End replacement notes\n")[2]
        if key not in self.loaded and _digest(source) != self.info[key].get("sha256"):
            raise ValueError("模板已变更，请核对本地模板。")
        return source

    def get(self, key):
        if key not in self.info:
            raise ValueError(f"没有找到该模板 {key}。请检查本机已入库的模板版本。")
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
            expected = _digest(self.lib.source(c.key))
            book = getattr(self.lib, "book", None)
            if book and book.verified_external(c.key):
                doc["sources"][c.key] = expected
            if doc["sources"].get(c.key) != expected:
                raise ValueError("当前绘图代码与画板程序版本不同。请导出 Python 源码与数据，保留你的修改。")
            charts.append({"key": c.key, "headers": c.headers, "rows": c.rows})
        doc["page"] = {"charts": charts, "active": self.active,
                       "landscape": self.landscape, "columns": self.columns}
        return _write_project(base, size, path, doc)

    def code(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as z:
            import guidance
            helpers={name+".py":guidance.module_source(name,__file__) for name in ("guidance","motion","calculations")}
            for name,data in helpers.items():z.writestr(name,data)
            dirs = []
            for i, c in enumerate(self.charts, 1):
                folder = f"{i:02d}_{_safe_name(c.title)}"
                dirs.append(folder)
                review=guidance.for_chart(self,c)
                intro="# Cell_Data_Fig replacement notes\n"+guidance.export_header(review)+"# End replacement notes\n"
                txt=guidance.body(review)
                offset=intro.count("\n")
                for item in review['check_code']:
                    line=item['line']
                    txt=txt.replace(f"第 {line} 行    {item['text']}",f"第 {line+offset} 行    {item['text']}")
                z.writestr(folder+"/00_换数必读.md","# "+txt+"\n")
                for name,data in helpers.items():z.writestr(folder+"/"+name,data)
                z.writestr(folder + "/绘图.py", intro + self.lib.source(c.key) + self.lib.desktop)
                z.writestr(folder + "/数据.csv", _table_bytes(c.headers, c.rows))
            z.writestr("整页.py", _PAGE_START.format(dirs=repr(dirs), cols=self.columns,
                                                  horizontal=self.landscape, active=self.active))
            z.writestr("requirements.txt", "PyQt5>=5.15\nresvg-py==0.5.0\nPillow>=10\n")
            z.writestr("说明.txt", "⚠ 先看各图目录的 00_换数必读.md。样例组名和统计结果不能直接沿用。\n用 Python 3.10 或以上版本执行 python -m pip install -r requirements.txt。\n"
                       "双击整页.py 打开可编辑的 A4 页面。替换各文件夹中的数据.csv 后，运行 python 整页.py --formats svg,png,tif,pdf --out 结果。\n"
                       "每个子目录中的绘图.py 都包含实际绘图代码，可以单独执行。按原来列顺序换表，统计标注请自行核对。\n"
                       "导出可编辑应用时请用同版 Skill 载入数据，在 Windows 选择 EXE，在 macOS 选择 APP。")
        return path


_PAGE_START = '''# -*- coding: utf-8 -*-
# ⚠ 换数前，逐图阅读 00_换数必读.md，核对固定标注和计算口径。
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
        finished = QC.pyqtSignal()
        lead_in = 0.26
        colours = ["#2563eb", "#e64785", "#00a681", "#854ae8"]

        def __init__(self):
            super().__init__()
            self.timer = QC.QTimer(self)
            self.timer.setTimerType(Qt.PreciseTimer)
            self.timer.timeout.connect(self.advance)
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
            count = len(self.tracks)
            # One drawing clock for the A4 sheet. Each plot gets two complete
            # table trips. Larger sheets play slightly faster per plot.
            if count == 1:
                self.duration = self.tracks[0][1].duration
            else:
                self.duration = count * max(2.12, 2.94 - .11 * count)
            for box, p, w, h in self.tracks:
                p.reset()
            self.tips = []
            self.start = time.monotonic()
            self.timer.start(16)
            self.update()

        def playback_time(self):
            return self.lead_in + self.duration

        def drawing_at(self, elapsed):
            """Page-order index and local progress, shared by paint and pointers."""
            count = len(self.tracks)
            step = max(0., (elapsed - self.lead_in) / self.duration) * count
            index = min(count - 1, int(step))
            return index, min(1., step - index)

        def finish(self):
            if self.timer.isActive():
                self.timer.stop()
                self.finished.emit()

        def advance(self):
            # A minimized window may skip paintEvent. End playback on the same clock.
            if time.monotonic() - self.start >= self.playback_time():
                self.finish()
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
            current, progress = self.drawing_at(now-self.start)
            cursors = []
            if current == len(self.tracks)-1 and progress >= 1:
                self.finish()
                p.drawImage(QC.QRectF(0,0,area.width(),area.height()),self.image)
            else:
                # Finished tracks keep their ink. Do not paint future tracks,
                # including their labels, axes or backgrounds.
                for i,(box,track,cw,ch) in enumerate(self.tracks):
                    if i > current or (i == current and not progress):
                        break
                    frame, tips = track.frame(1. if i < current else progress)
                    dx, dy = box.x()*scale, box.y()*scale
                    width, height = box.width()*scale, box.height()*scale
                    p.drawImage(QC.QRectF(dx,dy,width,height),frame)
                    for j,(mx,my) in enumerate(tips[:4 if len(self.tracks)<=2 else 2]):
                        if 0<=mx<=cw and 0<=my<=ch:
                            cursors.append((dx+mx*width/cw,dy+my*height/ch,self.colours[(i+j)%4]))
            if (now < self.focus_until and page.active < len(self.tracks) and
                    (not self.timer.isActive() or page.active <= current)):
                b = self.tracks[page.active][0]
                p.setPen(QG.QPen(QG.QColor("#9cbcf4"),1.3))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QC.QRectF(b.x()*scale,b.y()*scale,b.width()*scale,b.height()*scale).adjusted(-2,-2,2,2),3,3)
            self.tips = cursors

    class Window(QW.QWidget):
        def __init__(self):
            super().__init__()
            self.page = page
            self.last_dir = Path(folder)
            self.setStyleSheet("""
                QWidget { color:#223653; font-family:Arial,'PingFang SC','Microsoft YaHei'; font-size:12pt; }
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
            app_action = ("app","整页应用 APP") if _APP_BOARD else ("exe","整页应用 EXE")
            for ext,label in [app_action,("code","Python 绘图代码与数据 ZIP"),("csv","当前数据 CSV"),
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
            import motion
            self.motion=motion.install(self,panes)
            self.canvas.finished.connect(self.motion.stop)
            lm.addSeparator()
            self.motion_action=lm.addAction("多鼠标往返与拖尾")
            self.motion_action.setCheckable(True)
            self.motion_action.setChecked(True)
            self.motion_action.setShortcut(QG.QKeySequence("Ctrl+Shift+M"))
            self.motion_action.setShortcutContext(Qt.WindowShortcut)
            self.addAction(self.motion_action)
            self.motion_action.toggled.connect(self.motion.toggle)
            self.table.horizontalHeader().sectionDoubleClicked.connect(self.rename_column)
            self.table.horizontalHeader().setToolTip("双击表头，可替换指标、单位或图例。")
            self.debounce = QC.QTimer(self)
            self.debounce.setSingleShot(True)
            self.debounce.timeout.connect(self.redraw)
            self.model.dataChanged.connect(self.changed)
            self.setAcceptDrops(True)
            QW.QShortcut(QG.QKeySequence.Save, self, activated=lambda: self.save("app" if _APP_BOARD else "exe"))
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

        def rename_column(self,col):
            if not 0<=col<len(headers):return
            name,ok=QW.QInputDialog.getText(self,"替换表头","列名、指标或单位（保留必要的格式前缀）",text=headers[col])
            if not ok or not name.strip() or name.strip()==headers[col]:return
            old=headers[col]
            headers[col]=name.strip()
            page.current.svg=None
            try:
                page.current.image()
            except Exception as exc:
                headers[col]=old
                page.current.svg=None
                QW.QMessageBox.warning(self,"表头与模板不匹配",str(exc))
                return
            self.model.headerDataChanged.emit(Qt.Horizontal,col,col)
            self.fit_columns()
            self.redraw()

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
                self.motion.restart()
                # Keep the full first flight even when preparing dense plots.
                if len(self.canvas.tracks)>1:
                    self.canvas.start = time.monotonic()
                return True
            except Exception as exc:
                self.motion.stop()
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
            if getattr(page.lib, "book", None) and hasattr(page.lib.book,"refresh"):
                page.lib.book.refresh()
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
                        item = QW.QListWidgetItem(key + "     " + info["title"])
                        item.setData(Qt.UserRole,key)
                        left.addItem(item)
                left.setCurrentRow(0)
                button.setEnabled(bool(left.count()))
            def show():
                item = left.currentItem()
                if item is not None:
                    try:
                        key = item.data(Qt.UserRole)
                        image = QG.QPixmap()
                        book = getattr(page.lib,"book",None)
                        if book and book.verified_external(key):
                            png = book.external.preview(key)
                        else:
                            chart = page.lib.add(key)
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
            if ext in ("exe","app","code","svg","png","tif","pdf"):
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
    if _APP_BOARD:
        window.raise_()
        window.activateWindow()
    return app.exec_()

def _save_item(page, fmt, path, dpi):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt=="csv":
        path.write_bytes(_table_bytes(page.current.headers,page.current.rows))
        return path
    svg = page.assemble()[0]
    if fmt=="app":
        from mac_project import save_app
        return save_app(page,path)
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
    parser.add_argument("output",nargs="?",type=Path,help="单个图文件、APP、EXE 或源码 ZIP")
    parser.add_argument("--add",action="append",default=[],help="同页添加 编号 或 编号=表格路径")
    parser.add_argument("--columns",type=int,default=None,help="每行图数，0 自动")
    parser.add_argument("--landscape",action="store_true")
    parser.add_argument("--portrait",action="store_true")
    parser.add_argument("--a4",action="store_true",help="按 A4 纸张尺寸导出")
    parser.add_argument("--formats",help="app,exe,code,svg,png,tif,tiff,pdf,csv")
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
            stems = {"code":"绘图源码与数据.zip","exe":"可编辑画板.exe","app":"可编辑画板.app","csv":"当前数据.csv"}
            pairs = [(f,args.out/stems.get(f,"重绘."+f)) for f in formats]
        for fmt, path in pairs:
            if fmt=="exe" and _APP_BOARD:
                raise ValueError("Mac 请使用 --formats app 保存可编辑画板。")
            if fmt not in ("exe","app","code","csv","svg","png","tif","tiff","pdf"):
                raise ValueError("可导出 APP 或 EXE、源码 ZIP、CSV、SVG、PNG、TIF 或 PDF。")
            if fmt in ("exe","app","code","csv") or sheet:
                _save_item(page,fmt,path,args.dpi)
            else:
                export_svg(page.current.image(),path,args.dpi)
            if sys.stdout:
                print(path)
    if args.live or (not direct and not args.output and not args.formats):
        page.assemble()
        return _open_page(page,args.out,args.dpi)


def _choose_chart(lib, managed=False):
    from chooser import choose_chart
    return choose_chart(lib, managed=managed)


def main(argv=None):
    lib = _Library()
    if _PORTABLE:
        if _APP_BOARD:
            from mac_project import read_project
            data = read_project(_APP_BOARD)
        else:
            _, data = _project_part(Path(sys.executable))
        state = data.get("page")
        if state:
            for entry in state["charts"]:
                k = entry["key"]
                if k not in lib.info:
                    raise ValueError("当前电脑缺少这张图的官网模板包，请先在本机恢复已领取的完整库。")
                if _digest(lib.source(k)) != data["sources"].get(k):
                    raise ValueError("项目模板版本已变化，请使用该项目对应的模板版本或源码包。")
            charts = [lib.add(c["key"],values=(c["headers"],c["rows"])) for c in state["charts"]]
            page = _Page(lib,charts,state["columns"],state["landscape"],state["active"])
        else:
            key = next(iter(lib.info))
            options = list(sys.argv[1:] if argv is None else argv)
            managed = options == ["--preview"]
            if len(lib.info)>1 and (not options or managed):
                from PyQt5 import QtWidgets as QW
                app = QW.QApplication.instance() or QW.QApplication([])
                key = _choose_chart(lib,managed=managed)
                if not key:
                    return
                # A click chooses the original template. Do not forward the preview switch to
                # the chart parser or take a supplied data file from a preview message.
                argv = []
            page = _Page(lib,[lib.add(key)])
        folder = Path.home() if _APP_BOARD else Path(sys.executable).parent
    else:
        # The parser resolves explicit input tables once all options have been read.
        chart = _Chart(globals(), COLUMNS, [])
        page = _Page(lib,[chart])
        folder = SCRIPT_DIR
    return _page_main(page,folder,argv)


if __name__ == "__main__":
    main()
