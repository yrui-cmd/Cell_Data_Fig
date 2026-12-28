# 可选统计功能，调用前确认研究设计、检验方法和多重性方案。不会自动修改绘图表。
from collections.abc import Mapping
from fractions import Fraction
from itertools import combinations, product
import math


def _test_number(value):
    """以十进制输入值比较并列统计量，避免浮点舍入漏算并列。"""
    if not isinstance(value, bool):
        try:
            if math.isfinite(float(value)):
                result = Fraction(str(value))
                if result.denominator.bit_length() <= 4096:
                    return result
        except (ValueError, TypeError, ZeroDivisionError, OverflowError):
            pass
    raise ValueError("请输入有限数值，缺失值不可自动补零或删除。")


def exact_permutation_p(a, b, *, design, method, max_permutations=100_000):
    """双侧精确置换检验，统计量为 |均值 A − 均值 B|，返回原始 P。
    只适用于已确认 exact_mean_difference 方法且零假设下可交换的独立实验单位。
    independent 两组独立观测可交换组标签。paired 两份 ID 字典，每对可独立交换条件。
    每组至少两条观测。包含原排列和所有并列，不适用于未处理的聚类或技术重复。
    """
    if method != "exact_mean_difference":
        raise ValueError("须事先确认双侧精确置换均值差检验，method='exact_mean_difference'。")
    if type(max_permutations) is not int or not 1 <= max_permutations <= 1_000_000:
        raise ValueError("枚举上限必须为 1 至 1,000,000 的整数。")
    limit = "超过精确枚举上限，请重新确认检验方案。没有改用近似方法。"
    if design == "paired":
        if not all(isinstance(x, Mapping) for x in (a,b)) or a.keys() != b.keys():
            raise ValueError("按 ID 配对需两组键完全一致的字典。")
        if any(k is None or not str(k).strip() or
               (isinstance(k, float) and not math.isfinite(k)) for k in a):
            raise ValueError("配对 ID 不可缺失。")
        if len(a) < 2:
            raise ValueError("至少需要两对独立实验单位。")
        if len(a) >= max_permutations.bit_length():
            raise ValueError(limit)
        count = 2 ** len(a)
        differences = [_test_number(a[k]) - _test_number(b[k]) for k in a]
        scale = math.lcm(*(d.denominator for d in differences))
        values = [int(d * scale) for d in differences]
        observed = abs(sum(values))
        extreme = sum(abs(sum(v)) >= observed for v in product(*[(d, -d) for d in values]))
        return extreme / count
    if design != "independent" or any(isinstance(x, (str, bytes, Mapping)) for x in (a,b)):
        raise ValueError("请指定 independent 并给两组观测，或指定 paired 并给两份 ID 字典。")
    a, b = list(a), list(b)
    n, k = len(a) + len(b), min(len(a), len(b))
    if k < 2:
        raise ValueError("每组至少需要两份独立观测。")
    count = 1
    for i in range(1, k + 1):
        count = count * (n - i + 1) // i
        if count > max_permutations:
            raise ValueError(limit)
    pooled = [_test_number(x) for x in (a+b if len(a) <= len(b) else b+a)]
    scale = math.lcm(*(v.denominator for v in pooled))
    values = [int(v * scale) for v in pooled]
    # 固定各组样本数后，均值差乘以共同分母 k(n−k)，保留并列和原排列。
    total = sum(values)
    observed = abs(n * sum(values[:k]) - k * total)
    extreme = sum(abs(n * sum(v) - k * total) >= observed for v in combinations(values,k))
    return extreme / count


def _valid_probability(x):
    if isinstance(x, bool) or not isinstance(x, (int,float,Fraction)) or not 0 <= x <= 1:
        raise ValueError("P 必须为 0 到 1 的数值，不接受开关或缺失。")
    return float(x)


def holm_adjust(p_values):
    """仅对预先定义的完整检验族使用。按输入顺序返回 Holm 校正 P，禁止丢弃未计算的比较。"""
    ps = [_valid_probability(p) for p in p_values]
    if not ps:
        raise ValueError("需提供完整检验族的原始 P。")
    out = [None] * len(ps)
    previous = 0.0
    for rank, i in enumerate(sorted(range(len(ps)), key=ps.__getitem__)):
        previous = min(1.0, max(previous, (len(ps)-rank) * ps[i]))
        out[i] = previous
    return out


def p_label(p, *, thresholds, nonsignificant):
    """显式给出 [(阈值, 标签), ...] 或字典，按 P 严格小于阈值匹配。
    P=None 隐藏。未达任何阈值时仅使用调用者指定的标签，nonsignificant=None 隐藏。
    只传入真实计算得到的 P。模板中的 0 开关必须先转成 None。
    """
    if p is None:
        return ""
    p = _valid_probability(p)
    if nonsignificant is not None and not isinstance(nonsignificant, str):
        raise ValueError("未显著标签需为字符串或 None。")
    pairs = thresholds.items() if isinstance(thresholds, Mapping) else thresholds
    levels = {}
    for cutoff, text in pairs:
        cutoff = _valid_probability(cutoff)
        if cutoff <= 0 or cutoff in levels or not isinstance(text, str) or not text.strip():
            raise ValueError("阈值须大于 0、互异且标签非空。")
        levels[cutoff] = text
    if not levels:
        raise ValueError("必须指定显著性阈值和标签。")
    for cutoff in sorted(levels):
        if p < cutoff:
            return levels[cutoff]
    return nonsignificant or ""
