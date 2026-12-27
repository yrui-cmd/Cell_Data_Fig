"""Build a private reference-chart app only from a reviewed, locally authored drawing module."""
import hashlib
import json
import re
import shutil
from pathlib import Path
import tempfile
import zipfile

def freeze(directory, source, sc, base, dest):
    from mac_project import seal
    key=sc["CHART_ID"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",key):
        raise ValueError("打包时 CHART_ID 请用字母、数字、下划线或短横线。")
    if dest.exists() or dest.is_symlink():
        raise ValueError("项目已有同名应用，请另存到新目录。")
    meta={key:dict(title=sc["TITLE"],group="参考图",sha256=hashlib.sha256(source.encode("utf8")).hexdigest())}
    with tempfile.TemporaryDirectory(dir=directory,prefix=".cdf-local-") as tmp:
        target=Path(tmp)/"Cell_Data_Fig.app"
        shutil.copytree(base,target,symlinks=True,copy_function=shutil.copy)
        board=target/"Contents/Resources/board"
        if (board/"project.json").exists():
            raise ValueError("请使用原始 Mac 画板构建独立项目。")
        with zipfile.ZipFile(board/"templates.zip","w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("index.json",json.dumps(meta,ensure_ascii=False))
            z.writestr(key+".py",source)
            z.writestr(key+".csv",(directory/"数据.csv").read_bytes())
        seal(target)
        if dest.exists() or dest.is_symlink():
            raise ValueError("项目目录已变化，请另存。")
        target.rename(dest)
    return dest
