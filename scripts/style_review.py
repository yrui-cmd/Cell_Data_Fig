"""Keep layout instructions separate from study results. No untrusted code is loaded here."""
import ast
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import guidance

NUMBER = re.compile(r"[+\-−±]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+\-−]?\d+)?[%％]?")
RESULT = re.compile(
    r"(?i)(?<![a-z])(?:p(?:[\s._-]*(?:adj|adjusted|val(?:ue)?|overall|trend|nonlinear|log.rank))?|"
    r"q|n|N|r[2²]?|ρ|β|FDR|OR|RR|HR|aHR|AUC|AUROC|AP|ICC|κ|χ²|t|z|F)\s*"
    r"(?:值|[<=>:≈≤≥﹤﹥]|[(]?\s*\d[.])|(?:^|\s)(?:n\s*\.?\s*s\.?|\*{1,6}|[†‡]+)(?:\s|$)|"
    r"^(?:[<=>≤≥]\s*0?[.,]\d+)|\b95\s*%\s*(?:CI|置信)|\d\s*±\s*\d"
)
PLAN = "模板核查.json"


def text_nodes(svg):
    return list(dict.fromkeys(" ".join("".join(n.itertext()).split())
                for n in ET.fromstring(svg).iter() if n.tag.split("}")[-1]=="text"
                and "".join(n.itertext()).strip()))


def cells(headers,rows):
    return {" ".join(str(x).split()) for row in [headers,*rows] for x in row if str(x).strip()}


def inventory(source):
    """Locate numeric captions too. Colour codes, canvas coordinates and font sizes are not data."""
    fixed=[]
    scale={}
    markers=[]
    kind=""
    tree=ast.parse(source)
    for node in tree.body:
        if not isinstance(node,ast.Assign) or not any(getattr(x,"id","")=="SPEC" for x in node.targets):
            continue
        if not isinstance(node.value,ast.Dict):
            continue
        for key,value in zip(node.value.keys,node.value.values):
            field=getattr(key,"value",None)
            if field in ("xlim","ylim","frame","kind"):
                try:
                    val=ast.literal_eval(value)
                except (ValueError,TypeError):
                    continue
                if field=="kind":
                    kind=val
                else:
                    scale[field]={"line":value.lineno,"values":val}
            if field=="labels":
                for i,row in enumerate(getattr(value,"elts",[])):
                    try:
                        vals=ast.literal_eval(row)
                    except (TypeError,ValueError):
                        continue
                    if not isinstance(vals,(tuple,list)) or len(vals)<5:
                        continue
                    label=" ".join(str(vals[4]).split())
                    if not label:
                        continue
                    fixed.append({"line":row.lineno,"index":i,"text":label,"xy":vals[:2],
                                  "is_number":bool(NUMBER.fullmatch(label))})
    for node in ast.walk(tree):
        if isinstance(node,ast.Call):
            name=getattr(node.func,"id","")
            if re.fullmatch(r"(bracket|sigline|significance|star[s]?|pval(?:ue)?|pmark|comparison)",name,re.I):
                markers.append({"line":node.lineno,"call":name})
    return {"fixed_labels":fixed,"axis_config":scale,"comparison_calls":markers,"kind":kind}


def inspect_template(lib, key):
    h,r=lib.table(key)
    sample=lib.add(key,values=(h,r))
    svg=sample.image()
    src=lib.source(key)
    visible=text_nodes(svg)
    report=inventory(src)
    literals={a["text"] for a in report["fixed_labels"]}
    # A bare number can be a tick or a reported value. Never infer a P value from its shape.
    candidates=[s for s in visible if RESULT.search(s)]
    known=cells(h,r)
    labels=[s for s in visible if s in known and not NUMBER.fullmatch(s)]
    text_constants={v for v,_,_ in guidance.extract(src)}
    retained=[s for s in visible if s in text_constants]
    report.update(id=key,style_size=[sample.w,sample.h],original_headers=h,
                  sample_labels=labels,code_captions=retained,original_text=visible,statistical_text=candidates,
                  numeric_captions=[s for s in visible if s in literals and NUMBER.fullmatch(s)],
                  style_sha256=hashlib.sha256(src.encode()).hexdigest())
    return report,src,svg


def prepare(lib,key,directory,data=None):
    """Write text reference and an audit, never put the sample into the new data file."""
    import reference
    folder=reference.external(directory)
    if folder.exists():
        raise ValueError("为保留已有项目，请指定新的项目目录。")
    if data:
        newdata=Path(data).read_text(encoding="utf-8-sig")
        reference.table(newdata,"新数据")
    report,src,svg=inspect_template(lib,key)
    h,r=lib.table(key)
    entry=lib.info[key]
    guide=guidance.describe(key,entry.get("group",""),h,r,src,entry.get("notes",""),svg)
    report.update(replace=guide["replace"],calculation=guide["calculation"],
                  other_literals=guide["check_code"],inference=guide["inference"])
    folder.mkdir(parents=True)
    (folder/"画法参考.txt").write_bytes(src.encode())
    (folder/"样图.svg").write_bytes(svg.encode())
    (folder/PLAN).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    if data:
        (folder/"数据.csv").write_text(newdata,encoding="utf-8-sig")
    (folder/"重绘记录.md").write_text(reference.NOTES,encoding="utf8")
    return dict(project=str(folder),id=key,check=PLAN,style="画法参考.txt",
                data="数据.csv" if data else None,statistical_text=report["statistical_text"],
                fixed_numbers=report["numeric_captions"],
                next="核对新数据并写项目绘图.py、换数验证.csv。按 references/按模板改写.md 复核后构建。")


def check_direct(lib,chart):
    """Only the Skill's CSV-to-result path uses this guard. Sample previews remain unchanged."""
    key=chart.key
    report,_,_=inspect_template(lib,key)
    current=set(text_nodes(chart.image()))
    old=set(report["original_text"])
    same=current & old
    hdr,rows=lib.table(key)
    actual=cells(chart.headers,chart.rows)
    risks=set(report["statistical_text"]) & same
    # Do not assume numeric captions are regenerated when changing CSV data.
    fixed={x["text"] for x in report["fixed_labels"]}
    risks.update(fixed & same)
    risks.update((set(report["sample_labels"])-actual) & same)
    if report["kind"]=="barpoints" and {"Mean","Error"}<=set(hdr):
        risks.add("按均值模拟的叠加散点")
    if key not in guidance.ORIGINAL:
        for value in same-actual:
            if not NUMBER.fullmatch(value) and guidance.label_ok(value):
                risks.add(value)
    for i,name in enumerate(hdr):
        if not guidance.pcol.search(name) or len(rows)!=len(chart.rows):
            continue
        values=[str(r[i]).strip() for r in rows]
        if values==[str(r[i]).strip() for r in chart.rows] and any(v not in ("","0","0.0") for v in values):
            risks.add("与样表相同的统计列 "+name)
    if risks:
        selected=sorted(risks,key=lambda x:(not bool(RESULT.search(x)),x))[:8]
        raise ValueError("AI 内部核查 "+key+" 仍有待确认的样例内容 "+ "、".join(selected)+
                         "。请用 --style "+key+" 提取画法，在项目中按新数据改写并核实，禁止直接交付。")


def validate_project(folder,first,second):
    import reference
    p=Path(folder)
    if not (p/PLAN).is_file():
        return
    info=json.loads(reference.read(p/PLAN))
    script=reference.read(p/"绘图.py")
    fields=reference.inspect_source(script)
    if [fields["WIDTH"],fields["HEIGHT"]]!=info["style_size"]:
        raise ValueError("画幅已偏离所选模板，请核对原始 WIDTH、HEIGHT。")
    if hashlib.sha256(script.encode()).hexdigest()==info["style_sha256"]:
        raise ValueError("本项目仍直接使用旧绘图代码。")
    old=set(info["statistical_text"]) | set(info["numeric_captions"])
    rendered=set(text_nodes(first))
    h,r=reference.table(reference.read(p/"数据.csv"),"数据.csv")
    old.update(set(info["sample_labels"])-cells(h,r))
    old.update(info.get("code_captions",[]))
    old.update(a["text"] for a in info["fixed_labels"])
    overlap=old & rendered
    # A result may legitimately round to the same displayed value. Require a per-label basis.
    if overlap:
        evidence={}
        path=p/"同值依据.json"
        if path.is_file():
            proof=json.loads(reference.read(path))
            if proof.get("data_sha256")==hashlib.sha256((p/"数据.csv").read_bytes()).hexdigest() and proof.get("source_sha256")==hashlib.sha256((p/"绘图.py").read_bytes()).hexdigest():
                evidence=proof.get("basis",{})
        missing=sorted(v for v in overlap if not isinstance(evidence.get(v),str) or not evidence[v].strip())
        if missing:
            raise ValueError("以下标注与旧图相同，需改写、移除或逐项核实同值依据："+ "、".join(missing))
    if set(text_nodes(second))==set(info["original_text"]) and rendered!=set(info["original_text"]) and any(RESULT.search(t) for t in text_nodes(second)):
        raise ValueError("换数后恢复了样图的统计标注，请排查样例回退。")
