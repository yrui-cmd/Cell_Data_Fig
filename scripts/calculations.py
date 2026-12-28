"""为 Cell_Data_Fig 生成换数表。只处理真实输入，不添加任何图元。

输入 UTF-8 CSV，首行写实际列名和单位，列顺序如下。
  01、03  组名，类别或横坐标，原始观测。每份独立重复一行。
  02      项目名，原始观测。每份独立重复一行。
  07      单列原始观测，--bins 指定等宽分箱数，至少 3。
  08      行名，列名，计数。需完整矩阵，0 也要显式写出。
技术重复应先按独立样本归并。已汇总的均值与误差直接使用模板表，不应当作原始重复。
示例  python scripts/calculations.py 03 原始.csv --error sem --out 绘图表.csv
"""
import argparse
import csv
import math
from fractions import Fraction
from pathlib import Path
from statistics import correlation, fmean, linear_regression, stdev


def number(value):
    """只接受有限数值。缺失不补零，缺失处理方案由研究者指定。"""
    try:
        x = float(value)
        if math.isfinite(x):
            return x
    except (ValueError, TypeError, OverflowError):
        pass
    raise ValueError(f"需有限数值，收到 {value!r}。")


def mean_error(values, *, error):
    """独立重复的均值与对称半宽。sd 为样本 SD，sem 为 SD/√n，none 的 0 只用于不画线。"""
    xs = [number(x) for x in values]
    if not xs or error not in ("sd", "sem", "none"):
        raise ValueError("至少需要一条观测，并明确指定 sd、sem 或 none。")
    if error != "none" and len(xs) < 2:
        raise ValueError("不足两份独立重复，不能估计样本 SD 或 SEM。若不画线，明确指定 --error none。")
    width = 0 if error == "none" else stdev(xs) / (math.sqrt(len(xs)) if error == "sem" else 1)
    return number(fmean(xs)), number(width)


def mean_contrast(a, b, *, design):
    """返回 A−B 均值差和标准误，不返回 P。independent 输入两组独立观测，组间不合并方差。
    paired 输入两份以受试者 ID 为键的字典，每个 ID 一对，按 ID 对齐，不按行号推断配对。
    """
    if design == "paired":
        if not isinstance(a, dict) or not isinstance(b, dict) or a.keys() != b.keys():
            raise ValueError("配对分析需两份 ID 完全匹配的字典。")
        return mean_error((number(a[k]) - number(b[k]) for k in a), error="sem")
    if design != "independent" or isinstance(a, dict) or isinstance(b, dict):
        raise ValueError("请明确独立样本 independent 或按 ID 配对 paired。")
    ma, ea = mean_error(a, error="sem")
    mb, eb = mean_error(b, error="sem")
    return number(ma - mb), number(math.hypot(ea, eb))


def linear_summary(pairs):
    """对同一对齐尺度的 (x,y) 做含截距的一元 OLS 和 Pearson 相关。
    按分析方案决定原始或变换尺度。不会根据对数坐标自动变换，常量列不计算相关。
    """
    xy = [(number(x), number(y)) for x, y in pairs]
    if len(xy) < 3:
        raise ValueError("线性汇总至少需要三个成对数据点。")
    x, y = zip(*xy)
    if min(x) == max(x) or min(y) == max(y):
        raise ValueError("常量列没有定义 Pearson 相关。")
    slope, intercept = linear_regression(x, y)
    r = correlation(x, y)
    return {"n": len(x), "slope": number(slope), "intercept": number(intercept),
            "r": number(r), "r_squared": number(r * r)}


def _repeats(layout, header, rows, error):
    if error not in ("sd", "sem", "none"):
        raise ValueError("必须指定 --error sd、sem 或 none。01 只支持 sem。")
    if layout == "01" and error != "sem":
        raise ValueError("01 按原始重复自动画均值和 SEM，只支持 --error sem。")
    cells = {}
    for row in rows:
        label = row[0]
        x = None if layout == "02" else (number(row[1]) if layout == "03" else row[1])
        cells.setdefault((label, x), []).append(number(row[-1]))
    groups = list(dict.fromkeys(g for g, _ in cells))
    if layout == "01":
        if len(groups) > 3:
            raise ValueError("01 最多三个系列，请分图。")
        result = []
        for x in dict.fromkeys(x for _, x in cells):
            columns = [cells.get((g, x), []) for g in groups]
            if len(set(map(len, columns))) != 1:
                raise ValueError(f"{x} 各组重复数不齐。01 不支持在启用的系列中留空，不补零或删样本。")
            if len(columns[0]) < 2:
                raise ValueError(f"{x} 不足两份重复，不能估计 SEM。单次观测可直接用原模板，不报告误差。")
            for obs in zip(*columns):
                # 只依据类别并排原始重复，不推断配对关系。末两列 0 是模板隐藏开关。
                result.append([x, *obs, *([""] * (3 - len(groups))), 0, 0])
        return [header[1], *groups, *([""] * (3 - len(groups))), "P2", "P3"], result
    result = []
    if layout == "02":
        palette = (5, 4, 2, 3, 1, 6, 7, 8, 9)
        for i, g in enumerate(groups):
            result.append([g, *mean_error(cells[g, None], error=error), palette[i % len(palette)]])
        return [header[0], "Mean", "Error", "Group"], result
    for g in groups:
        points = sorted(x for group, x in cells if group == g)
        if len(points) < 2:
            raise ValueError(f"03 每组至少需两个不同横坐标，请检查 {g}。")
        for x in points:
            result.append([g, x, *mean_error(cells[g, x], error=error)])
    return [*header, "Error"], result


def _histogram(header, rows, bins):
    """将原始观测按最小至最大值等宽分箱。左闭右开，最后一箱包括最大值。"""
    if bins is None or bins < 3:
        raise ValueError("07 需要指定 --bins，至少三个等宽箱。")
    xs = [Fraction(str(number(row[0]))) for row in rows]
    start, end = min(xs), max(xs)
    if start == end:
        raise ValueError("常量数据需另行指定箱宽与区间。")
    width = (end - start) / bins
    counts = [0] * bins
    for x in xs:
        counts[min((x - start) // width, bins - 1)] += 1
    centers = [number(start + (i + Fraction(1, 2)) * width) for i in range(bins)]
    if any(abs(right - left - float(width)) > float(width) * .001 or right <= left
           for left, right in zip(centers, centers[1:])):
        raise ValueError("当前数值精度不足以表示分箱中心，请调整单位。")
    return [header[0], "Count"], [list(pair) for pair in zip(centers, counts)]


def _matrix(header, rows, percent):
    """完整计数矩阵。百分比按指定分母计算，拒绝重复单元、缺格和零分母。"""
    if percent not in ("row", "column", "all", "none"):
        raise ValueError("08 需指定 --percent row、column、all 或 none。")
    data = {}
    for a, b, raw in rows:
        if " / " in a or " / " in b or (a, b) in data:
            raise ValueError("行列名不可含分隔符“ / ”，每个单元格仅允许一条计数。")
        count = number(raw)
        if not count.is_integer() or count < 0:
            raise ValueError("输入应为非负整数计数。若已给定百分比，请直接使用 08 模板表。")
        data[a, b] = int(count)
    r = list(dict.fromkeys(a for a, _ in data))
    c = list(dict.fromkeys(b for _, b in data))
    if len(data) < 3 or len(data) != len(r) * len(c):
        raise ValueError("08 需要完整矩阵且至少三个单元格，不自动补零。")
    total = sum(data.values())
    rt = {a: sum(data[a, b] for b in c) for a in r}
    ct = {b: sum(data[a, b] for a in r) for b in c}
    result = []
    for a in r:
        for b in c:
            v = data[a, b]
            if percent != "none":
                base = {"row": rt[a], "column": ct[b], "all": total}[percent]
                if not base:
                    raise ValueError(f"{a} / {b} 的百分比分母为 0，无法计算。")
                v = 100 * v / base
            result.append([f"{a} / {b}", v])
    label = "Count" if percent == "none" else f"{percent.capitalize()} (%)"
    return [f"{header[0]} / {header[1]}", label], result


def convert(path, layout, *, error=None, bins=None, percent=None):
    """按列位置读原始观测并返回目标表头、行。正式输出前核对组别、单位和统计口径。"""
    ncols = {"01": 3, "02": 2, "03": 3, "07": 1, "08": 3}
    if layout not in ncols:
        raise ValueError("仅支持 01、02、03、07 和 08。")
    with Path(path).open("r", encoding="utf-8-sig", newline="") as f:
        table = [[v.strip() for v in r] for r in csv.reader(f, strict=True) if r]
    if len(table) < 2:
        raise ValueError("缺少表头或数据。")
    for i, row in enumerate(table, 1):
        if len(row) != ncols[layout] or not all(row):
            raise ValueError(f"第 {i} 行须有 {ncols[layout]} 个非空字段，请核对输入列和缺失值。")
    header, *rows = table
    if (error is not None and layout not in ("01","02","03") or
            bins is not None and layout != "07" or percent is not None and layout != "08"):
        raise ValueError("01 至 03 只用 --error，07 只用 --bins，08 只用 --percent。")
    if layout == "07":
        return _histogram(header, rows, bins)
    if layout == "08":
        return _matrix(header, rows, percent)
    return _repeats(layout, header, rows, error)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("layout", choices=("01","02","03","07","08"))
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", required=True, type=Path, help="新建的绘图 CSV，不覆盖已有文件")
    parser.add_argument("--error", choices=("sd","sem","none"), help="样本 SD、SEM 或不画误差")
    parser.add_argument("--bins", type=int, help="箱数，至少 3")
    parser.add_argument("--percent", choices=("row","column","all","none"), help="行、列、全部计数作分母，none 保留计数")
    a = parser.parse_args(argv)
    try:
        header, rows = convert(a.input, a.layout, error=a.error, bins=a.bins, percent=a.percent)
        a.out.parent.mkdir(exist_ok=True, parents=True)
        with a.out.open("x", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows([header, *rows])
    except (OSError, csv.Error, ValueError, OverflowError) as exc:
        parser.error(str(exc))
    print(f"已生成 {a.out}，共 {len(rows)} 行。请保留原始数据及本次计算参数。")
    if a.error:
        print("误差口径为" + {"sd":"样本 SD","sem":"SEM","none":"不画误差"}[a.error] +
              "。未执行检验。01 中 P2、P3 的 0 仅隐藏标注。")
    elif a.bins:
        print(f"从最小值至最大值等宽分为 {a.bins} 箱，左闭右开，末箱包含最大值。")
    else:
        print("已选择" + {"row":"按行计算百分比","column":"按列计算百分比","all":"按总数计算百分比","none":"保留计数"}[a.percent] + "。")


if __name__ == "__main__":
    main()
