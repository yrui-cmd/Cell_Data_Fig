"""Replace sample fields and recompute statistics without changing the chart's visual design."""
import ast
from functools import lru_cache
import re
import xml.etree.ElementTree as ET

NOTICE="换数必查｜替换样例文字和单位，重新核算统计标注"
RULE="先核对表头、图例、轴名、单位、分组、时间、样本量和统计口径。样表数字不是实验结果。无依据的统计结论要隐藏，不能把缺失值写成 ns。"
STAT="检验必须有比较对象、独立或配对设计、足够的原始数据或充分统计量及校正方法。按设计重新计算 P，涉及校正时重算调整后 P，按图例阈值映射星号。没有依据就去掉对应文字与括号。"
ORIGINAL={'V006': {'replace': '替换首列 Gene 的类别（如 ubq−1）和第 2–4 列图例 Wild−type、eat−2(ad1116)、daf−2(e1370)。核对 P eat、P daf 对应的比较。',
          'computed': '同一类别每行一次重复。按系列自动算均值、样本标准差除以 √n 得到的 SEM 和纵轴刻度，单次观测不画误差线。',
          'guidance': '未用的系列整列留空。第 5、6 列仅显示第 3、4 列对应的 P 值。先明确比较对象、配对设计、检验与校正方法，每类每项填一个经核实的 P 值。没有结果时留空或填 0 隐藏。'},
 'C0074_D': {'replace': '将 Item 列的 1–7 换为真实类别。核对 Mean、Error 的单位和 Group 配色编号。图中不显示数值列名。',
             'computed': '条长与刻度由第 2 列驱动，误差线端点为第 2 列 ± 第 3 列。第 4 列从 1 开始指定颜色。',
             'guidance': '每条一行。若有独立重复，先按类别计算均值和指定的 SD 或 SEM。Error 填同单位的非负半宽，明确不画误差时填 0。'},
 'C0059_K': {'replace': '替换第一列样例组名（如 Macrophages、cDCs）及轴标题 Timepoint、Percent。写明实际单位，非百分比指标要改掉 Percent。',
             'computed': '首列生成图例，第 2、3 列的表头生成轴标题。程序按横坐标连线，按第 3 列 ± Error 绘制误差线并调整刻度。',
             'guidance': '每组至少两个不同横坐标。相同组和时点的独立重复先算均值，按指定口径算 SD 或 SEM。Error 输入非负半宽，明确不画误差时填 0。'},
 'C0009_F': {'replace': '替换 deletion、inversion 和轴标题 Mean Read Count (rep1,rep2)、Rearrangement size (bp)，核对实际测量单位及 log10: 前缀。',
             'computed': '两个数值表头均含前缀 log10: 时按原始正值绘双对数轴，均无前缀时绘线性轴。程序按数据调整坐标范围。',
             'guidance': '每行一对 X、Y，至少 3 行，最多 6 组。避免对已取对数的输入再取对数。需要重复均值时先汇总，散点本身不计算相关系数或 P 值。'},
 'C0004_B': {'replace': '替换轴标题 region、number of proteins 和首列分组 Skull、Vertebrae、Pelvis，标明当前指标与单位。',
             'computed': '程序按组排序，在 (n−1)×p 位置线性插值得到 Q1、中位数和 Q3。箱须延伸到各组最小值与最大值。',
             'guidance': '每行一条原始观测，整表至少 3 行，最多 8 组。图注应写明极值须，不能套用 1.5×IQR 规则。汇总均值无法还原四分位数。'},
 'C0086_R': {'replace': '替换 Sniff、Groom、Aggr. 和纵轴标题 Selectivity (1-AUC)。只有数据确为该指标时才保留这个标题。',
             'computed': '程序按组做高斯核密度估计并叠加观测点，坐标范围随数据调整。表头中的 1-AUC 不会触发 AUC 计算。',
             'guidance': '每行一个观测，整表至少 3 行，最多 8 组。若指标确为 1−AUC，先确认 AUC 定义和方向，按观测单位计算 1−AUC 再填入第 2 列。'},
 'C0218_E': {'replace': '替换两个轴标题 Particle size (μm)、Number of particles，核对测量单位和纵轴是否为频数。',
             'computed': '程序按输入的等距中心推算箱宽和箱边缘，以第 2 列作柱高并调整刻度，不自动统计原始观测。',
             'guidance': '先确定统一的等宽边界并计数，通常左闭右开，末箱包含右端点。按升序填至少 3 个箱中心和非负频数，空箱保留 0，核对频数总和。'},
 'C0086_T': {'replace': '替换 S、G、AO、AS 和 Value (%)。首列保持“行名 / 列名”格式。核对行列含义、归一化方向和 % 符号。',
             'computed': '程序按行读取完整矩阵。第 2 列表头含 % 且值在 0–100 内时使用 0–100 色阶并显示百分号，不会自动归一化或乘 100。',
             'guidance': '各行列名及顺序一致。按行计算百分比时，用 100×单元格计数÷本行总数，分母为零时先核实。比例值 0–1 需先换算，非百分比则去掉表头的 %。'}}
SAMPLES={
 "01":"01 原始.csv --error sem", "02":"02 原始.csv --error sem", "03":"03 原始.csv --error sem",
 "07":"07 原始.csv --bins 10", "08":"08 原始.csv --percent row"}
INPUTS={"01":"组名、类别、原始观测","02":"项目名、原始观测","03":"组名、横坐标、原始观测",
        "07":"一列原始观测","08":"行名、列名、计数"}
SPECIAL={
 "V004":"分段 iAUC 对每段减去起点基线，再按相邻时间做梯形积分。核对第 1–4 行与第 4–6 行、21 天分界和插图标题。星号需另行检验。",
 "V074":"14 条件按前后各 7 行分组。重新计算组分占比，核对 SLC25A38、B6 low / B6 high、固定括号及星号。改变分组时需同步调整标注位置。",
 "V002":"模板会根据坐标做置换检验。轴标题的百分比要用本次排序模型的特征值重算，仅有坐标无法还原解释率。",
 "V063":"原图 P 注记是固定文字。用新数据拟合回归后，按所用模型计算斜率检验 P 值，不能沿用旧标注。",
 "V024_A":"Body weight (g) 是代码内的纵轴文字。末列 P label 由外部提供，0 在此模板表示隐藏。均值与误差线本身不会生成检验结果。",
 "V068_A":"HR 和 95% 区间来自模型。上下误差分别用上界减估计值、估计值减下界。总体与非线性检验结果分开输入，不从曲线倒推。",
 "C0002_D":"模板按输入 FPR、TPR 的曲线积分计算 AUC，先检查点序和端点。误差带需另行提供。"
}
GUIDES={
 "柱状图 条形图 折线图 双轴组合图 误差点图 分组点图":
 "确认输入的是独立重复还是汇总值。每组按独立样本计算均值。样本 SD 使用 n−1 作分母，SEM=SD/√n，二者不可混用。双轴分别核对单位，区间要区分端点与误差半宽。",
 "散点图 回归散点图":"先确认原始尺度和变换。只有明确采用一元线性模型时才用 linear_summary(pairs) 算斜率、截距、Pearson r 和 R²。显著性和置信带须由对应模型计算。",
 "降维散点图":"从当前降维结果取得坐标、分组和轴含义。PCA 解释率为特征值除以总特征值。UMAP 或 t-SNE 不能直接套用 PCA 解释率。",
 "气泡图 气泡矩阵":"核对横纵坐标、面积和颜色各自的变量。按指定分母计算占比，显著性颜色按所用方法重算，不能沿用旧色标阈值。",
 "堆积柱状图 饼图 三元图":"先核对单位及是否需要归一化。占比为分量÷同组总量，转百分数再乘 100。分母为零时先核实。绝对量不自动转比例。",
 "配对图 哑铃图":"按主体 ID 对齐两次观测，按约定方向算逐对差值。只有真实配对才使用配对分析。",
 "箱线图 小提琴图 云雨图 蜂群图":"输入逐个观测。按模板核对分位数算法、须端点、核密度带宽和原始点。只有均值不能还原分布。",
 "直方图":"用统一的分箱边界计数。末箱包含右端点，空箱保留 0。密度为频数除以总数及箱宽。",
 "密度曲线 二维密度图 山脊图":"用本次原始观测和已说明的带宽估计密度。核对分组、归一化和纵轴是否表示概率密度。",
 "热图":"先核对行列顺序、归一化方向和色阶。百分比要明确分母，行标准化需用每行均值与标准差。不要把缺失补成 0。",
 "相关矩阵":"明确 Pearson 或 Spearman、缺失处理和配对样本数。每个变量对重新计算相关系数，涉及多重检验时要校正。",
 "雷达图":"按每个维度的实际单位与范围核对归一化方法，不同组使用相同的尺度和轴顺序。",
 "火山图 曼哈顿图":"确认比较方向、检验及校正方法。纵轴通常使用 −log10(P 或调整后 P)，仅对正值计算，核对阈值、基因名和染色体位置。",
 "森林图":"从本次分析取得效应量、区间和权重。比值尺度核对对数变换，参考线通常为 1，差值尺度通常为 0。",
 "生存曲线":"用个体时间和事件指示计算生存率与风险人数。按设计重新做组间比较及模型分析。不能从已画好的生存率推断 P 值或 HR。",
 "ROC 曲线":"基于真实标签、预测分数和阳性方向重算 TPR、FPR、AUC。若只给曲线点，核对横轴递增顺序、端点及积分约定，区间不能由面积猜测。",
 "精确率召回率曲线":"精确率=TP/(TP+FP)，召回率=TP/(TP+FN)。说明 AP 或梯形面积口径，分母为零时核对约定。",
 "集合交集图 韦恩图":"先按元素 ID 去重，再按集合归属计算各交集人数。核对是否为排他交集。",
 "桑基图 和弦图 关系网络图":"按起点、终点和方向汇总权重或流量，核对边是否重复计入及节点标签。",
 "系统树":"以本次树结构及支长为准，支持率来自对应的推断过程，不能沿用示例节点数字。",
 "地理分布图":"匹配区域编码和时间窗。比率按对应人口或暴露量计算，分清缺失与实际零值。",
 "泳道图":"每行一个对象，统一起点和单位。按记录计算持续时间并核对终止事件和删失标记。"
}
RULES={g:v for gs,v in GUIDES.items() for g in gs.split()}
RULES["ROC 曲线"]=GUIDES["ROC 曲线"]
statpat=re.compile(r"(?i)(?<![A-Za-z])(?:n\s*=|p(?:[ _-]?(?:adj|val(?:ue)?|overall|nonlinear))?\s*[<=>≤≥]|p\s*值|FDR|AUC|HR\b|OR\b|[rρ]²?\s*=|R2\s*=|95\s*%?\s*CI|n\.?s\.?$)|\*{1,4}|[†‡]+")
pcol=re.compile(r"(?i)^(?:p(?:[ _.-]?(?:adj|val(?:ue)?|label)|\d+|\b)|q[- _]?val|FDR|signif|显著|星号|统计标注)")
def clean(value):
    return " ".join(str(value).split())[:130]

def label_ok(s):
    return (s and not re.fullmatch(r"[-+−–\d., ×⁰¹²³⁴⁵⁶⁷⁸⁹%]+(?:[eE][+-]?\d+)?",s)
            and not re.fullmatch(r"#[0-9a-fA-F]{3,8}|middle|start|end|left|right|normal|bold|none|black|white|center|Arial|text|inherit|italic",s))

@lru_cache(maxsize=24)
def extract(source):
    """Static inspection only, including literal SVG labels and the SPEC text array."""
    found={}
    def record(value,line,source_kind):
        s=clean(value)
        if label_ok(s) and len(found)<350:
            found.setdefault(s,(line,source_kind))
    try:
        tree=ast.parse(source)
    except (ValueError,SyntaxError,RecursionError):
        return ()
    for node in ast.walk(tree):
        if isinstance(node,ast.Call):
            fn=getattr(node.func,'id',getattr(node.func,'attr',''))
            if fn in ('text','T','txt','label','lbl','draw_text','add_text','drawText','text_at'):
                for v in node.args[:5]:
                    if isinstance(v,ast.IfExp):
                        options=[v.body,v.orelse]
                    else:
                        options=[v]
                    for a in options:
                        if isinstance(a,ast.Constant) and isinstance(a.value,str):
                            record(a.value,a.lineno,"文字")
        elif isinstance(node,ast.Dict):
            for k,v in zip(node.keys,node.values):
                if getattr(k,"value",None)=="labels" and isinstance(v,(ast.List,ast.Tuple)):
                    for row in v.elts:
                        if isinstance(row,(ast.List,ast.Tuple)) and len(row.elts)>4:
                            a=row.elts[4]
                            if isinstance(a,ast.Constant) and isinstance(a.value,str):
                                record(a.value,a.lineno,"labels")
        elif isinstance(node,(ast.List,ast.Tuple)):
            for a in node.elts:
                if isinstance(a,ast.Constant) and isinstance(a.value,str) and re.fullmatch(r"(?i)\*{1,4}|n\.?s\.?",a.value):
                    record(a.value,a.lineno,"显著性数组")
        elif isinstance(node,ast.Constant) and isinstance(node.value,str):
            for s in re.findall(r"<text\b[^>]*>([^<{}]+)</text>",node.value):
                record(s,node.lineno,"内嵌文字")
    return tuple((s,line,kind) for s,(line,kind) in found.items())

def describe(key,group,headers,rows,source="",notes="",svg=None,starter=True):
    native=ORIGINAL.get(key) if starter else None
    headers=[clean(v) for v in headers]
    columns=[f"第{i+1}列 {h}" for i,h in enumerate(headers) if pcol.search(h)]
    examples=list(dict.fromkeys(clean(r[0]) for r in rows[:24] if r and r[0]))[:4]
    shown=[]
    if svg:
        try:
            shown=list(dict.fromkeys(clean(''.join(e.itertext())) for e in ET.fromstring(svg).iter()
                                     if e.tag.rsplit("}",1)[-1]=='text'))
        except (ValueError,ET.ParseError):pass
    fixed=[]
    if not native and source:
        displayed=set(shown)
        for v,line,kind in extract(source):
            if shown and v not in displayed:continue
            fixed.append(dict(text=v,line=line,kind=kind))
    fixed.sort(key=lambda i: not bool(statpat.search(i['text'])))
    # Labels that actually appear in a rendered image are a cross-check, not a claim they are constant.
    printed=[s for s in shown if statpat.search(s) and len(s)>0][:16]
    review=[s for s in shown if label_ok(s) and s not in headers and s not in examples][:20]
    example="、".join(examples)
    if native:
        task=native['replace']
        auto=native['computed']
        calc=native['guidance']
        number=f"{list(ORIGINAL).index(key)+1:02d}"
        helper=("python calculations.py "+SAMPLES[number]+" --out 绘图表.csv") if number in SAMPLES else ""
        inp=INPUTS.get(number,"")
    else:
        task="逐项替换研究对象、条件、轴名、单位、图例和样例数值。保留列的顺序及必要的格式前缀。"
        if example:task+=" 首列示例："+example+"。"
        auto=notes or "请查绘图函数确认自动计算的部分。列名和图中显示的结果不能证明它们已经重算。"
        calc=RULES.get(group,"核对绘图函数中各数值来源、公式、单位及输入尺度，按研究设计用新数据重新计算。")
        if key in SPECIAL:calc=SPECIAL[key]+" "+calc
        helper=inp=""
    return dict(id=key,notice=NOTICE,replace=task,sample_headers=headers,sample_fields=examples,
                check_code=fixed[:32],statistical_columns=columns,statistics_on_plot=printed,
                other_visible_labels=review,template_notes=auto,calculation=calc,
                inference=STAT if columns or printed or any(statpat.search(v['text']) for v in fixed) else "",
                example=helper,example_input=inp)

def for_chart(page,chart):
    lib=page.lib
    meta=lib.info.get(chart.key,{})
    src=lib.source(chart.key)
    return describe(chart.key,meta.get("group",""),chart.headers,chart.rows,src,
                    meta.get("notes",""),chart.svg,starter=chart.key in ORIGINAL and meta.get("group")!="参考图")

def brief(d):
    notes=[]
    if d["check_code"]:
        notes.append("核对代码中的文字 "+'、'.join(x['text'] for x in d["check_code"][:3]))
    if d["statistical_columns"] or d["statistics_on_plot"]:
        notes.append("重新核算 "+'、'.join((d["statistical_columns"] or d["statistics_on_plot"])[:2]))
    if not notes:
        return d["replace"]
    if d["id"] in ORIGINAL:
        notes.append(d["replace"])
    return "  ·  ".join(notes)

def body(d):
    lines=[NOTICE+'   '+d['id'],"",d["replace"],"当前表头    "+" / ".join(d["sample_headers"])]
    if d['check_code']:
        lines.extend(["","【代码中的固定文字候选】换 CSV 后仍需逐项核实，行号指对应绘图.py。"])
        lines.extend("第 "+str(x['line'])+" 行    "+x['text'] for x in d['check_code'])
    if d['statistical_columns']:lines.append("统计输入列    "+"、".join(d['statistical_columns']))
    if d['statistics_on_plot']:lines.append("当前图上的统计文字    "+"、".join(d['statistics_on_plot']))
    if d['other_visible_labels']:lines.append("核对图中文字    "+"、".join(d['other_visible_labels']))
    lines.extend(["","【模板处理与数据来源】",d['template_notes'],"","【新数据如何计算】",d["calculation"]])
    if d['inference']:lines.extend(["",d['inference']])
    if d['example']:
        lines.extend(["","【源码包内的计算示例】先核实口径，参数仅作示例。","输入列    "+d["example_input"],d["example"]])
    lines.extend(["",RULE,"请在项目副本中替换固定文字。保持原配色、字体、画幅、布局、线宽和符号样式。"])
    return "\n".join(lines)

def file_note(d):
    return "# "+body(d).replace("【","## ").replace("】","\n")+"\n"

def export_header(d):
    lines=["⚠ 换数必读（见同目录 00_换数必读.md）",brief(d),d["replace"],d["calculation"],d["inference"],d["example"]]
    return "\n".join("# "+line for line in dict.fromkeys(lines) if line)+"\n"

def module_source(name,here):
    from pathlib import Path
    import sys
    folder=Path(getattr(sys,"_MEIPASS",Path(here).resolve().parent))
    return (folder/(name+".py")).read_text("utf-8-sig")
