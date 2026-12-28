"""Display registered previews and run only explicitly selected, verified templates."""
import hashlib
from pathlib import Path
import sys

import desktop
import launch
import library_preview


def previews(book, db, query, page, pick):
    # Keep the original keys and official categories, but give the local eight precedence.
    class Edition:
        def __init__(self):
            self.meta = book.meta
            self.info = {key:book.info[key] for key in db if key in book.info}
            self.info.update(book.info)
        def preview(self,key):
            if key in db:
                return (Path(__file__).resolve().parents[1]/db[key]["preview"]).read_bytes()
            return book.preview(key)
    edition = Edition()
    result = library_preview.present(edition,query,page,pick)
    if not result['total']:
        raise ValueError("本机图库没有符合条件的模板，请检查图型或编号。")
    for item in result["choices"]:
        k = item["id"]
        if k in db:
            item.update(number=db[k]["number"],title=db[k]["title"],category=db[k]["group"],
                        table_guide=db[k]["help"],builtin=True)
        else:
            item.update(table_guide=book.info[k]["notes"],builtin=False)
    result["registered"]=True
    return result


class Selection(desktop._Library):
    """Use the same verified source prefix, original CSV and desktop renderer as the EXE."""
    def __init__(self,root,db,book,safe):
        self.root,self.db,self.ext,self.safe=root,db,book,safe
        self.info=dict(db)
        if book:
            for k,v in book.info.items():
                self.info.setdefault(k,v)
        self.loaded={}
        self.entries={}
        self.desktop=(root/'scripts'/'desktop.py').read_text("utf-8-sig")
        self.runtime=root/'Cell_Data_Fig.exe'
        self.book=self
    def verified_external(self,key):
        return self.ext is not None and key not in self.db and key in self.ext.info
    def source(self,key):
        if self.verified_external(key):
            return self.ext.source(key)
        path=self.safe(self.db[key],'code')
        return path.read_text("utf-8-sig").split(desktop._DESKTOP,1)[0]
    def table(self,key):
        if self.verified_external(key):
            return self.ext.table(key)
        return self.get(key)['read_table'](self.safe(self.db[key],'csv'))
    def get(self,key):
        if key not in self.info:raise ValueError("不存在该模板编号。")
        if key not in self.loaded:
            # Never resolve a downloaded module via sys.path or a user project directory.
            origin=self.root/'图件'/(key+'_selected')/'绘图.py'
            scope={"__file__":str(origin),"__name__":"cell_chart"}
            text=self.source(key)
            if key in self.db and hashlib.sha256(text.encode()).hexdigest()!=self.db[key]['sha256']:
                raise ValueError("画法校验失败。")
            exec(compile(text+self.desktop,str(origin),"exec"),scope)
            if scope.get('CHART_ID')!=key:raise ValueError("模板与编号不符。")
            self.loaded[key]=scope
        return self.loaded[key]


def draw(root, db, book, safe, args, queue, out, live):
    known=Selection(root,db,book,safe)
    gui=launch.binary(root) if live and sys.platform in ('win32','darwin') else None
    if gui is not None and sys.platform=='darwin':
        known.runtime=gui
    charts=[]
    for key,path in queue:
        if path is not None and not path.is_file():
            raise ValueError(f"没有找到数据表 {path}")
        chart=known.add(key,path=path)
        chart.image()
        charts.append(chart)
    page=desktop._Page(known,charts,args.columns or 0,args.landscape,0)
    import guidance
    for chart in charts:
        note=guidance.for_chart(page,chart)
        print(f"【换数必查 {chart.key}】 {guidance.brief(note)}",file=sys.stderr)
        print(f"【计算提示】 {note['calculation']}  详见 --guide {chart.key}",file=sys.stderr)
    out.mkdir(parents=True,exist_ok=True)
    if args.output:
        fmt=args.output.suffix.lower().lstrip('.')
        targets=[('code' if fmt=='zip' else fmt,args.output.resolve())]
    elif args.formats or not live:
        stems={"app":"可编辑画板.app","exe":"可编辑画板.exe","csv":"当前数据.csv","code":"绘图源码与数据.zip"}
        names=dict.fromkeys(k.strip().lower() for k in (args.formats or 'svg,png').split(','))
        targets=[(k,out/stems.get(k,"重绘."+k)) for k in names]
    else:targets=[]
    sheet=len(charts)>1 or args.a4 or args.landscape or args.portrait or args.columns is not None
    for fmt,path in targets:
        if fmt not in ('exe','app','code','csv','svg','png','tif','tiff','pdf'):
            raise ValueError('仅支持 SVG、PNG、TIF、PDF、CSV、APP、EXE 或源码 ZIP。')
        if path.resolve().is_relative_to(root) or any(p==path.resolve() for _,p in queue if p):
            raise ValueError("请勿覆盖原始输入文件或 Skill 文件。")
        if fmt=='app':
            if sys.platform!='darwin':
                raise ValueError('请在 Mac 上导出 APP。Windows 请使用 --formats exe。')
            known.runtime=gui or launch.binary(root)
        if fmt=='exe':
            if sys.platform=='darwin':
                raise ValueError('Mac 请使用 --formats app 保存可编辑画板。')
            if gui is None:launch.binary(root)
        if sheet or fmt in ('exe','app','code','csv'):
            desktop._save_item(page,fmt,path,args.dpi)
        else:
            charts[0].scope['export_svg'](charts[0].image(),path,args.dpi)
        print(path,flush=True)
    if not live:return
    if gui:
        # Only pass data and approved template keys to the application.
        key,path=queue[0]
        command=[gui,"--layout",key]
        if path is not None:command.append(path)
        for k,p in queue[1:]:
            command+=['--add',k+('='+str(p) if p else '')]
        if args.columns is not None:command+=['--columns',str(args.columns)]
        if args.landscape:command+=['--landscape']
        if args.portrait:command+=['--portrait']
        command+=['--out',out,'--dpi',str(args.dpi),'--live']
        pid=launch.start(command)
        # Retire only the preview created by Codex. Existing project windows keep their edits.
        import preview_sync
        preview_sync.dismiss()
        return dict(mode='live',app=str(gui),pid=pid,layout=queue[0][0],charts=len(queue),out=str(out))
    page.assemble()
    desktop._open_page(page,out,args.dpi)
