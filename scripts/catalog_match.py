"""Shared page size, aliases and ID ordering for the Codex and native template pickers."""
import unicodedata

PAGE_SIZE = 9
_ALL = {"全部", "全部模板", "所有", "所有模板", "*", "all", ""}
_HORIZONTAL = {"条形图", "条形", "横条", "横条图", "横向柱状图", "横向条形图", "水平条形图",
               "水平柱状图", "hbar", "horizontalbar", "horizontalbarchart"}
_ALIASES = {
    "柱状图": ("柱图", "柱状", "柱形图", "bar", "barchart", "column"),
    "折线图": ("线图", "折线", "曲线图", "line", "linechart"),
    "散点图": ("散点", "scatter", "scatterplot"),
    "箱线图": ("箱型图", "箱形图", "箱线", "box", "boxplot"),
    "小提琴图": ("小提琴", "violin", "violinplot"),
    "直方图": ("频数直方图", "hist", "histogram"),
    "热图": ("热力图", "矩阵热图", "heatmap"),
    "堆积柱状图": ("堆积柱图", "堆叠柱状图", "堆叠柱图", "stackedbar"),
    "ROC 曲线": ("roc",), "精确率召回率曲线": ("精确率召回图", "pr曲线", "prcurve"),
}


def _norm(s):
    return "".join(unicodedata.normalize("NFKC", str(s)).casefold().split())


def _matches(book, query, pick, exclude):
    q = _norm(query or "")
    selected = _norm(pick) if pick is not None else None
    skip = {_norm(k) for k in (exclude or ())}
    cats = {_norm(info["group"]) for info in book.info.values()}
    aliases = {word: _norm(cat) for cat, words in _ALIASES.items() for word in words}
    q = aliases.get(q, q)
    is_id = any(_norm(k) == q for k in book.info)
    for key, row in book.info.items():
        k = _norm(key)
        if k in skip or (selected is not None and k != selected):
            continue
        category, title = _norm(row["group"]), _norm(row["title"])
        if q in _ALL:
            ok = True
        elif is_id:
            ok = k == q
        elif q in _HORIZONTAL or q in {"竖向柱状图", "纵向柱状图"}:
            horizontal = "横向" in title or "水平" in title
            ok = category == "柱状图" and horizontal == (q in _HORIZONTAL)
        elif q in cats:
            ok = category == q
        elif q in ("分组柱图", "分组柱状图", "groupedbar", "groupedbarchart"):
            ok = category == "柱状图" and "分组柱" in title
        else:
            ok = q in title or q in category or q in k
        if ok:
            yield key, row



def filter_label(query, groups):
    q = _norm(query)
    if q in _ALL:
        return "全部模板"
    if q in _HORIZONTAL:
        return "横向条形图"
    for group in groups:
        if q == _norm(group) or q in _ALIASES.get(group, ()):
            return group
    return ""
