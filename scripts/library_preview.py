"""Search trusted catalog metadata and compose pages of its original JPEG thumbnails."""
from __future__ import annotations

import hashlib
from io import BytesIO
import os
from pathlib import Path
import re
import sys
import tempfile


from catalog_match import PAGE_SIZE, _matches


def _cache(book, folder):
    if folder is not None:
        root = Path(folder).expanduser()
    else:
        if sys.platform == "win32":
            base = os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        elif sys.platform == "darwin":
            base = Path.home() / "Library" / "Caches"
        else:
            base = os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache"
        root = Path(base) / "Cell_Data_Fig" / "previews"
    digest = str(book.meta.get("sha256", "")).lower()
    if not re.fullmatch("[0-9a-f]{64}", digest):
        digest = hashlib.sha256(str(book.meta.get("version", "")).encode()).hexdigest()
    root = root.resolve()
    directory = root / digest[:16]
    if directory.is_symlink() or directory.resolve().parent != root:
        raise ValueError("预览缓存目录不可用。")
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _save(path, content):
    if path.is_symlink():
        raise ValueError("不允许预览文件使用符号链接。")
    if not (path.is_file() and path.stat().st_size == len(content) and path.read_bytes() == content):
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(content)
        try:
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    return str(path)


def _font(size, strong=False):
    from PIL import ImageFont
    files = [
        Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / ("msyhbd.ttc" if strong else "msyh.ttc"),
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/usr/share/fonts/opentype/noto") / ("NotoSansCJK-Bold.ttc" if strong else "NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("DejaVuSans.ttf"),
    ]
    for f in files:
        try:
            return ImageFont.truetype(str(f), size)
        except OSError:
            continue
    return ImageFont.load_default()


def _fit(draw, value, font, width):
    text = " ".join(str(value).split())[:160]
    if draw.textlength(text, font=font) <= width:
        return text
    while text and draw.textlength(text + "…", font=font) > width:
        text = text[:-1]
    return text + "…"


def _contact_sheet(items, query, total, page, pages):
    from PIL import Image, ImageDraw
    n = len(items)
    cols = 1 if n == 1 else 2 if n in (2, 4) else 3
    rows = (n + cols - 1) // cols
    cw, ch = (570, 512) if n == 1 else (440, 357)
    gutter, edge, top = 14, 20, 71
    width = 2 * edge + cols * cw + (cols - 1) * gutter
    height = top + edge + rows * ch + (rows - 1) * gutter
    canvas = Image.new("RGB", (width, height), "#eff3f5")
    d = ImageDraw.Draw(canvas)
    head, note, badge, label = _font(23, True), _font(17), _font(17, True), _font(18)
    status = f"样表预览   ·   共 {total} 份   ·   {page} / {pages} 页"
    rhs = width - edge
    space = rhs - d.textlength(status, font=note) - edge - 15
    d.text((edge, 33), _fit(d, f"小描   /   {query or '全部'}", head, space), fill="#153342", font=head, anchor="lm")
    d.text((rhs, 34), status, fill="#4d6470", font=note, anchor="rm")
    for i, (item, raw) in enumerate(items):
        x = edge + (i % cols) * (cw + gutter)
        y = top + (i // cols) * (ch + gutter)
        d.rounded_rectangle((x, y, x+cw-1, y+ch-1), 10, fill="#ffffff", outline="#dce5e9")
        bw = max(78, int(d.textlength(item["id"], font=badge)) + 25)
        d.rounded_rectangle((x+13, y+11, x+13+bw, y+43), 6, fill="#def2ed")
        d.text((x+13+bw/2, y+26), item["id"], font=badge, fill="#125d56", anchor="mm")
        d.text((x+bw+25, y+26), _fit(d, item["title"], label, cw-bw-38),
               font=label, fill="#1b3441", anchor="lm")
        d.line((x+14, y+54, x+cw-14, y+54), fill="#edf0f1")
        with Image.open(BytesIO(raw)) as source:
            if source.format not in ("JPEG","PNG") or source.width * source.height > 16000000:
                raise ValueError("模板预览不是有效的缩略图。")
            source.thumbnail((cw-30, ch-75), Image.Resampling.LANCZOS)
            canvas.paste(source.convert("RGB"), (x+(cw-source.width)//2, y+59+(ch-64-source.height)//2))
    out = BytesIO()
    canvas.save(out, format="JPEG", quality=91, optimize=True, subsampling=0)
    return out.getvalue()


def present(book, query="全部", page=1, pick=None, folder=None, exclude=()):
    """List at most nine actual catalog entries. A pick is always a stable source ID."""
    page = int(page)
    if page < 1:
        raise ValueError("页码应从 1 开始。")
    matches = list(_matches(book, query, pick, exclude))
    pages = (len(matches) + PAGE_SIZE - 1) // PAGE_SIZE
    if pick is not None:
        page = 1
    result = dict(mode="preview", data="模板样表，仅供选样", preview=None,
                  total=len(matches), page=page, pages=pages, choices=[])
    if not matches:
        return result
    if page > pages:
        raise ValueError(f"当前结果只有 {pages} 页。")
    directory = _cache(book, folder)
    items = []
    for key, row in matches[(page-1)*PAGE_SIZE:page*PAGE_SIZE]:
        if not re.fullmatch("[a-zA-Z0-9_-]{1,80}", key):
            raise ValueError("模板编号无效。")
        raw = book.preview(key)
        target = directory / ("preview_" + key + (".png" if raw.startswith(b"\x89PNG") else ".jpg"))
        item = dict(id=key, title=row["title"], category=row["group"], source=row.get("source",""),
                    preview=_save(target,raw))
        result["choices"].append(item)
        items.append((item, raw))
    sheet = _contact_sheet(items, query, len(matches), page, pages)
    result["preview"] = _save(directory / ("sheet_" + hashlib.sha256(sheet).hexdigest()[:20]+".jpg"), sheet)
    return result
