"""Attach the A4 editor to reviewed, locally authored Python drawing code."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import reference

HERE = Path(__file__).resolve().parent
GLUE = '''
# Cell_Data_Fig local table adapter
from pathlib import Path
import csv
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_CSV = SCRIPT_DIR / "数据.csv"
def read_table(path=DEFAULT_CSV):
    with Path(path).open("r",encoding="utf-8-sig",newline="") as f:
        sep = "\\t" if "\\t" in f.readline() else ","
        f.seek(0)
        data = [row for row in csv.reader(f,delimiter=sep) if row]
    if len(data)<2 or any(len(r)!=len(COLUMNS) for r in data):
        raise ValueError(f"表中须有 {len(COLUMNS)} 列及至少一行数据。")
    return data[0],data[1:]

'''
def freeze(directory,source,sc,dest):
    """Optional local build containing this reviewed module alone. Never load project code from an EXE overlay."""
    from desktop import _write_project
    key=sc['CHART_ID']
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,80}',key):
        raise ValueError("打包时 CHART_ID 请用字母、数字、下划线或短横线。")
    digest=hashlib.sha256(source.encode('utf8')).hexdigest()
    with tempfile.TemporaryDirectory(prefix='cdf_pack_')as tmp:
        work=Path(tmp)
        for f in ['desktop.py','portable.py','catalog_read.py','motion.py','guidance.py','calculations.py']:shutil.copyfile(HERE/f,work/f)
        shutil.copyfile(work/'desktop.py',work/'board_source.txt')
        with zipfile.ZipFile(work/'templates.zip','w',zipfile.ZIP_DEFLATED)as z:
            z.writestr('index.json',json.dumps({key:dict(title=sc['TITLE'],group='参考图',sha256=digest)},ensure_ascii=False))
            z.writestr(key+'.py',source)
            z.writestr(key+'.csv',(directory/'数据.csv').read_bytes())
        args=[sys.executable,'-B','-m','PyInstaller','--onefile','--windowed','--noupx','--name','LocalDrawing',
              '--add-data','templates.zip;.','--add-data','board_source.txt;.','--log-level','WARN']
        for meta in ("motion","guidance","calculations"):
            args+=["--add-data",meta+".py;.","--hidden-import",meta]
        for dep in ('decimal','catalog_read' ,'PIL.PngImagePlugin','PIL.TiffImagePlugin','statistics','html',
                    'colorsys','decimal','itertools','random','bisect','fractions','dataclasses','collections','operator'):
            args+=['--hidden-import',dep]
        subprocess.run([*args,'portable.py'],cwd=work,check=True)
        exe=work/'dist/LocalDrawing.exe'
        _write_project(exe,exe.stat().st_size,dest,dict(version=1,sources={key:digest}))

def build(directory,exe=False,app=False):
    p=reference.external(directory)
    info=reference.check(p)
    src=reference.read(p/'绘图.py').rstrip()+'\n\n'
    if '# ---- Standalone Python export and interactive board ----' in src:
        raise ValueError('绘图.py 只放数据绘图代码，画板由此工具附加。')
    code=src+GLUE
    desktop=(HERE/'desktop.py').read_text("utf-8-sig")
    module=code+desktop
    # build is explicit execution. Use only a freshly authored and manually reviewed project.
    if hashlib.sha256((p/'绘图.py').read_bytes()).hexdigest()!=info['source_sha256']:
        raise ValueError('文件在检查之后发生了变化。')
    filename=p/'画板.py'
    sc={'__file__':str(filename),'__name__':'cell_reviewed_project'}
    exec(compile(module,str(filename),'exec',dont_inherit=True),sc)
    result=reference.render_pair(p,sc['render'])
    for base in ('重绘','换数重绘'):
        png=p/(base+'.png')
        reference.require(not png.is_symlink() and (not png.exists() or png.stat().st_nlink==1),'不得写入链接文件')
        png.write_bytes(sc['preview_png']((p/(base+'.svg')).read_text(encoding='utf8')))
    reference.require(not filename.is_symlink() and (not filename.exists() or filename.stat().st_nlink==1),'不得覆盖链接文件')
    if filename.exists() and GLUE not in filename.read_text('utf-8-sig'):
        raise ValueError('已有其他画板.py，请将本项目放在独立目录中。')
    for name in ("guidance.py","calculations.py","motion.py"):
        dest=p/name
        source=(HERE/name).read_bytes()
        if dest.is_symlink() or (dest.exists() and (not dest.is_file() or dest.read_bytes()!=source)):
            raise ValueError("项目有同名文件，请使用独立目录。"+name)
        if not dest.exists():dest.write_bytes(source)
    filename.write_bytes(module.encode('utf8'))
    if exe:
        if sys.platform!='win32':raise ValueError('制作 Windows EXE 需要在 Windows 上运行。')
        dest=p/'Cell_Data_Fig.exe'
        if dest.exists(): raise ValueError('已存在同名 EXE，请另存旧版本再构建。')
        freeze(p,code,sc,dest)
    result={'board':str(filename),'verified':result,'exe':exe}
    if app:
        if sys.platform!='darwin':raise ValueError('制作 APP 需要在 macOS 上运行。')
        import mac_reference,launch
        result['app']=str(mac_reference.freeze(p,code,sc,launch.binary(HERE.parent),p/'Cell_Data_Fig.app'))
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description='只对已审阅的本次手写绘图代码执行构建。')
    ap.add_argument('action',choices=['build'])
    ap.add_argument('directory',type=Path)
    ap.add_argument('--exe',action='store_true',help='用当前 Windows 解释器安装的 PyInstaller 构建独立项目')
    ap.add_argument('--app',action='store_true',help='为已审核的代码构建独立 Mac 画板')
    ap.add_argument('--no-live',action='store_true',help='只构建项目，不打开画板')
    a=ap.parse_args()
    if a.app and a.exe:ap.error('--app 和 --exe 请按系统选择一种。')
    result=build(a.directory,a.exe,a.app)
    if a.app and not a.no_live:
        from launch import start
        p=Path(result["board"]).parent
        start([result["app"],p/"数据.csv","--out",p,"--live"])
    if a.exe and not a.no_live:
        from launch import start
        p=Path(result["board"]).parent
        result["pid"]=start([p/"Cell_Data_Fig.exe",p/"数据.csv","--out",p,"--live"])
    print(json.dumps(result,ensure_ascii=False,indent=2))
