"""Read selected files from an already verified package without importing downloaded code."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

from delivery import _directory, DeliveryError

TOP = "cell_datafigure_Python/"

def read_member(z, name, limit):
    item = z.getinfo(TOP + name)
    if item.file_size < 1 or item.file_size > limit:
        raise DeliveryError("包内文件大小异常。")
    return z.read(item)

def present(archive, digest, folder, *, category=None, pick=None, page=1):
    if not re.fullmatch(r"[0-9a-f]{64}",digest) or page < 1 or not (category or pick):
        raise DeliveryError("请提供官网公布的摘要、图类或编号和正确的页码。")
    folder=_directory(folder)
    with Path(archive).open("rb") as stream:
        h=hashlib.sha256()
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            h.update(chunk)
        if h.hexdigest()!=digest:
            raise DeliveryError("模板包摘要不符，无法预览。")
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            m=json.loads(read_member(z,"manifest.json",1024*1024))
            rows=list(csv.DictReader(io.StringIO(read_member(z,"索引.csv",32*1024*1024).decode("utf-8-sig"))))
            if (m.get("product")!="cell-data-fig" or m["template_count"]!=len(rows)
                    or len({r["编号"] for r in rows})!=len(rows)):
                raise DeliveryError("官网包的索引与清单不匹配。")
            if pick:
                matches=[r for r in rows if r["编号"].casefold()==pick.casefold()]
            elif category in ("横向条形图","条形图","横条图"):
                matches=[r for r in rows if r["大类"]=="柱状图" and re.search("横向|水平",r["图型"])]
            else:
                matches=[r for r in rows if category in ("全部",r["大类"])]
            current=matches[(page-1)*9:page*9]
            if not current:
                raise DeliveryError("没有对应的模板编号、分类或页码。")
            result=[]
            for row in current:
                key=row["编号"]
                if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",key):
                    raise DeliveryError("包内模板编号异常。")
                prefix=row["代码"].rsplit("/",1)[0]
                if (not prefix.startswith("图件/"+key+"_") or prefix.count("/")!=1
                        or any(c in prefix for c in ("\\",":","\0"))
                        or any(row[k]!=prefix+"/"+f for k,f in (
                            ("代码","绘图.py"),("数据表","数据.csv"),("预览","重绘.jpg")))):
                    raise DeliveryError("包内模板路径异常。")
                item={"id":key,"category":row["大类"],"title":row["图型"]}
                # Never extract archive paths. The local directory and leaf names are fixed.
                dest=folder/(("选定_" if pick else "预览_")+key)
                if dest.is_symlink() or dest.resolve().parent!=folder:
                    raise DeliveryError("项目输出目录无效。")
                dest.mkdir(exist_ok=not pick)
                fields=[("preview","预览","重绘.jpg")]
                if pick:
                    fields.extend([("table","数据表","数据.csv"),("source","代码","绘图.py")])
                for name,field,leaf in fields:
                    data=read_member(z,row[field],64*1024*1024)
                    path=dest/leaf
                    if path.is_symlink():
                        raise DeliveryError("拒绝写入链接文件。")
                    if path.exists():
                        if pick or path.read_bytes()!=data:
                            raise DeliveryError("已有同名文件，请指定新的项目目录。")
                    else:
                        with path.open("xb") as fp:
                            fp.write(data)
                    item[name]=str(path)
                result.append(item)
    return dict(mode="selected" if pick else "preview",total=len(matches),
                page=page,pages=(len(matches)+8)//9,choices=result)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="只读检索已领取、已核验的官网模板包。")
    parser.add_argument("--archive",required=True,type=Path)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--out",required=True,type=Path)
    actions=parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--templates")
    actions.add_argument("--pick")
    parser.add_argument("--page",type=int,default=1)
    args=parser.parse_args()
    try:
        data=present(args.archive,args.sha256,args.out,category=args.templates,pick=args.pick,page=args.page)
        print(json.dumps(data,ensure_ascii=False,indent=2))
    except DeliveryError as e:
        raise SystemExit(str(e)) from None
    except (KeyError,ValueError,OSError,zipfile.BadZipFile,csv.Error):
        raise SystemExit("无法读取模板包或目标目录已占用。请核对版本和输出路径。") from None
