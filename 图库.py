"""Offline entry point. A preview never invokes a user's data or plotting module."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys
ROOT = Path(__file__).resolve().parent
if __name__=="__main__" and sys.platform=="darwin" and not globals().get("_CDF_EMBEDDED"):
    os.execv("/bin/sh",["/bin/sh",str(ROOT/"macos.sh"),*sys.argv[1:]])
KEYS = ('V006','C0074_D','C0059_K','C0009_F','C0004_B','C0086_R','C0218_E','C0086_T')
ALIASES = {
 '柱状图':('柱图','柱状','竖向柱状图','分组柱状图','分组柱图','柱形图','bar','grouped bar','column'),
 '条形图':('水平柱状图','横向柱状图','条形','横条','条图','横向条形图','横条图','水平条形图','hbar','horizontal bar'),
 '折线图':('线图','折线','曲线图','line','line chart'),
 '散点图':('散点','分组散点图','scatter','scatter plot'),
 '箱线图':('箱型图','箱形图','箱线','box','boxplot','box plot'),
 '小提琴图':('小提琴','violin','violin plot'),
 '直方图':('频数直方图','hist','histogram'),
 '热图':('热力图','矩阵热图','heatmap','heat map')}
def records():
    meta=json.loads((ROOT/'Cell_Data_Fig.json').read_text('utf-8-sig'))
    if meta['name']!='Cell_Data_Fig' or tuple(meta['templates'])!=KEYS:
        raise ValueError('本地独立目录与当前版本不匹配。')
    return meta['templates']
def safe(r,field):
    f=(ROOT/r[field]).resolve()
    if not f.is_relative_to(ROOT/'图件') or not f.is_file():
        raise ValueError('该模板文件缺失或路径无效。')
    if field=='code' and hashlib.sha256(f.read_bytes()).hexdigest()!=r['file_sha256']:
        raise ValueError('本地绘图代码校验失败。请检查模板。')
    return f
def get_key(text,db):
    item=text.strip().casefold()
    for k,r in db.items():
        if item in [k.casefold(),str(r["number"]),str(r["number"]).zfill(2),r["title"],r["group"],*ALIASES[r["group"]]]:return k
    raise ValueError('本地精选包没有此模板。可提供参考图，单独编写 Python 绘图代码。')
def present(pairs):
    items=[]
    for k,r in pairs:
        items.append(dict(number=r['number'],id=k,category=r['group'],title=r['title'],table_guide=r['help'],
                         preview=str(safe(r,'preview')),table=str(safe(r,'csv')),code=str(safe(r,'code'))))
    return items
def main(argv=None):
    p=argparse.ArgumentParser(description="Cell_Data_Fig · 先预览，选定后再换数绘图",allow_abbrev=False)
    p.add_argument('--templates',nargs='?',const='全部',metavar='图类')
    p.add_argument('--choices',action='store_true')
    p.add_argument('--list',action='store_true')
    p.add_argument('--pick',metavar='序号')
    guide=p.add_mutually_exclusive_group()
    guide.add_argument('--welcome',action='store_true',help='显示安装欢迎语和使用说明')
    guide.add_argument('--welcome-once',action='store_true',help='只在本机首次使用时提示')
    guide.add_argument('--categories',action='store_true',help='按需查看完整目录分类明细')
    guide.add_argument('--promo',dest='welcome',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--layout',metavar='已选序号或编号')
    p.add_argument('--add',action='append',default=[])
    p.add_argument('--out',type=Path)
    ui=p.add_mutually_exclusive_group()
    ui.add_argument('--no-live',action='store_true',help='仅返回预览或导出文件，不打开选样窗口和画板')
    ui.add_argument('--live',action='store_true',help='展示时打开选样窗口，选定后打开画板，Windows 和 macOS 默认开启')
    ui.add_argument('--board',action='store_true',help='打开本机画板的选样窗口')
    p.add_argument('--formats')
    p.add_argument('--columns',type=int)
    p.add_argument('--dpi',type=int,default=600)
    p.add_argument('--a4',action='store_true')
    orientation=p.add_mutually_exclusive_group()
    orientation.add_argument('--landscape',action='store_true')
    orientation.add_argument('--portrait',action='store_true')
    p.add_argument('input',nargs='?',type=Path)
    p.add_argument('output',nargs='?',type=Path)
    p.add_argument('--builtin',action='store_true',help='只显示 8 个内置模板')
    p.add_argument('--page',type=int,default=1,help='已入库模板预览页码')
    p.add_argument('--guide',metavar='编号',help='静默列出当前画法的固定文字、换数要求及计算提示')
    p.add_argument('--style',metavar='编号',help='为选定样式创建独立项目，只提取参考画法，不把样例数据当成结果')
    p.add_argument('--library-status' ,action='store_true',help='查看本机入库数量，不联网')
    a=p.parse_intermixed_args(argv)
    if a.welcome or a.welcome_once:
        import runpy
        show=runpy.run_path(str(ROOT/'scripts'/'welcome.py'))['welcome']
        message=show(ROOT,once=a.welcome_once)
        if message:print(message)
        return
    if a.categories:
        print((ROOT/'references/用图提示.md').read_text('utf8').strip()); return
    db=records()
    sys.path.insert(0,str(ROOT/'scripts'))
    import library_store
    if a.library_status:
        status=library_store.status()
        status.update(builtin=len(db),visible=status.get("template_count",len(db)))
        print(json.dumps(status,ensure_ascii=False,indent=2))
        return
    if a.page<1:raise ValueError("页码从 1 开始。")
    book=None
    if not a.builtin and not a.board:
        try:book=library_store.active()
        except (OSError,ValueError) as e:
            print("完整包未通过校验，仍可使用内置画法。"+str(e),file=sys.stderr)
    try:
        return dispatch(a,db,book)
    finally:
        if book is not None:book.close()

def dispatch(a,db,book):
    def resolve(arg):
        if book:
            key=next((k for k in book.info if k.casefold()==arg.strip().casefold()),None)
            if key is not None:return key
        return get_key(arg,db)

    import guidance
    def review(key):
        if key in db:
            import csv
            with safe(db[key],"csv").open(encoding="utf-8-sig",newline="") as handle:
                rows=list(csv.reader(handle))
            return guidance.describe(key,db[key]["group"],rows[0],rows[1:])
        hdr,rows=book.table(key)
        return guidance.describe(key,book.info[key]["group"],hdr,rows,book.source(key),book.info[key].get("notes",""))
    if a.style:
        if (a.layout or a.add or a.output or a.formats or a.board or a.guide or a.list or
                a.templates is not None or a.choices or a.pick or not a.out):
            raise ValueError("--style 编号 单独使用，指定 --out 新项目目录，可附加用户 CSV。")
        import style_review, gallery_runtime
        library=gallery_runtime.Selection(ROOT,db,book,safe)
        print(json.dumps(style_review.prepare(library,resolve(a.style),a.out,a.input),ensure_ascii=False,indent=2))
        return
    if a.guide:
        key=resolve(a.guide)
        import style_review
        data=review(key)
        if key not in db:
            data.update(style_review.inventory(book.source(key)))
        data["workflow"]="样图仅供选样。先核实源数据和分析方法，固定标注或算法不适用时，以 --style "+key+" 创建独立项目。"
        print(json.dumps(data,ensure_ascii=False,indent=2))
        return
    def show(result,query,pick=None):
        result={"attention":guidance.NOTICE,**result}
        for item in result['choices']:
            d=review(item['id'])
            item.update(replace=d['replace'],fixed_text=[v['text'] for v in d['check_code'][:10]],
                        statistical_columns=d['statistical_columns'],calculation=d['calculation'],
                        calculation_example=d['example'],details="--guide "+item['id'])

        # A preview is a visible action. Pure metadata requests and unattended jobs are silent.
        visible = not a.no_live and (not a.list or a.live or a.templates is not None or a.choices or a.pick)
        if visible and sys.platform in ('win32','darwin'):
            import launch,preview_sync
            try:
                result['window']=preview_sync.display(launch.binary(ROOT),result,query,pick,book is None)
            except (ValueError,OSError,subprocess.SubprocessError) as error:
                # Keep the genuine preview usable if the OS blocks the app.
                result['window']={'mode':'chooser','shown':False,'error':str(error)}
                print("未确认软件预览窗口打开："+str(error),file=sys.stderr)
        print(json.dumps(result,ensure_ascii=False,indent=2))

    if a.templates is not None or a.choices or a.list or a.pick is not None or not (a.layout or a.board):
        query=a.templates or '全部'
        if book is not None:
            import gallery_runtime
            if query.isdigit():query=get_key(query,db)
            key=resolve(a.pick) if a.pick else None
            result=gallery_runtime.previews(book,db,query,a.page,key)
            return show(result,query,key)
        if a.page!=1:raise ValueError("内置精选只有一页。")
        subset=db
        if query.lower() not in ('全部','all','所有','*'):
            key=get_key(query,db);subset={key:db[key]}
        if a.pick:
            key=get_key(a.pick,db)
            if key not in subset:raise ValueError('编号与所选图类不匹配。')
            subset={key:db[key]}
        result=present(subset.items())
        preview=str(ROOT/'模板一览.png')if len(result)>1 else result[0]['preview']
        return show(dict(mode='preview',data='模板样表，仅供选样',preview=preview,choices=result,
                         total=len(result),page=1,pages=1),query,a.pick)
    import launch
    if a.board:
        if a.layout or a.input or a.add or a.formats or a.out:
            raise ValueError('--board 单独打开选样窗口。已选择模板时请用 --layout。')
        if sys.platform not in ('win32','darwin'):raise ValueError('独立选样窗口需要 Windows 或 macOS。')
        exe=launch.binary(ROOT)
        pid=launch.start([exe])
        print(json.dumps(dict(mode='chooser',app=str(exe),pid=pid),ensure_ascii=False))
        return
    if a.columns is not None and a.columns<0:raise ValueError('列数不能为负数。')
    if not 1<=a.dpi<=1200:raise ValueError('DPI 应在 1 到 1200 之间。')
    if a.output and a.formats:raise ValueError('请指定单个输出文件或使用 --formats。')
    if a.output and a.output.resolve().is_relative_to(ROOT):
        raise ValueError('请把项目输出保存在技能包外。')
    if a.out is None:
        base=Path.cwd()
        if base.is_relative_to(ROOT):base=Path.home()/'Cell_Data_Fig_projects'
        a.out=base/'绘图结果'
    out=a.out.expanduser().resolve()
    if out.is_relative_to(ROOT):raise ValueError('请把项目输出保存在技能包外。')
    selected=resolve(a.layout)
    queue=[(selected,a.input)]
    for arg in a.add:
        name,sep,path=arg.partition('=')
        if sep and not path:raise ValueError('--add 的等号后需要指定数据表。')
        queue.append((resolve(name),Path(path) if sep else None))
    queue=[(k,f.expanduser().resolve() if f is not None else None) for k,f in queue]
    live=not a.no_live and (sys.platform in ('win32','darwin') or a.live or not (a.output or a.formats))
    import gallery_runtime
    result=gallery_runtime.draw(ROOT,db,book,safe,a,queue,out,live)
    if result:print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':
    try:main()
    except (ValueError,OSError)as err:raise SystemExit(str(err))
    except subprocess.CalledProcessError as err:raise SystemExit(err.returncode)
