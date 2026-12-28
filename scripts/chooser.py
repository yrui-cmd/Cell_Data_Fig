"""Native gallery for both desktop builds. No project or table paths are accepted here."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

from catalog_match import PAGE_SIZE, _matches, filter_label


def choose_chart(lib, managed=False):
    from PyQt5 import QtGui as G, QtWidgets as W, QtCore as C
    import resvg_py
    import preview_sync as sync

    app=W.QApplication.instance()
    lock=home=None
    if managed:
        home=sync.directory()
        lock=C.QLockFile(str(home/"chooser.lock"))
        lock.setStaleLockTime(0)
        if not lock.tryLock(100):
            return None
    if not G.QFontDatabase().families():
        for name in ("msyh.ttc","msyhbd.ttc","arial.ttf","arialbd.ttf"):
            G.QFontDatabase.addApplicationFont(str(Path(os.getenv("WINDIR","C:/Windows"))/"Fonts"/name))
    face="PingFang SC" if sys.platform=="darwin" else "Microsoft YaHei UI"
    app.setFont(G.QFont(face,10))
    dlg=W.QDialog()
    dlg.setWindowTitle("Cell_Data_Fig  ·  选择画法")
    dlg.setMinimumSize(615,480)
    area=app.primaryScreen().availableGeometry()
    dlg.resize(min(1120, round(area.width()*.87)), min(940,round(area.height()*.88)))
    dlg.setStyleSheet("""
        QDialog {background:#eff3f5;color:#182f38;}
        QLineEdit,QComboBox,QPushButton{background:white;border:1px solid #cedae0;
          border-radius:7px;padding:6px 12px;font-size:14px;color:#223844;min-height:21px;}
        QLineEdit:focus,QComboBox:focus,QPushButton:hover{border:1px solid #11827a;}
        QPushButton:disabled{color:#91a1aa;} QLabel{font-size:13px;color:#435c68;}
        QComboBox QAbstractItemView{background:#ffffff;color:#173846;selection-background-color:#dcefe9;selection-color:#0e625b;}
    """)
    layout=W.QVBoxLayout(dlg)
    layout.setContentsMargins(16,14,16,13)
    layout.setSpacing(11)
    controls=W.QHBoxLayout()
    heading=W.QLabel("小描  /  选图")
    heading.setStyleSheet("color:#143846;font-weight:700;font-size:17px;padding-right:10px")
    group=W.QComboBox()
    group.setMinimumWidth(135)
    field=W.QLineEdit()
    field.setClearButtonEnabled(True)
    field.setPlaceholderText("搜索图型、名称或模板编号")
    controls.addWidget(heading)
    controls.addWidget(group)
    controls.addWidget(field,1)
    layout.addLayout(controls)
    hint=W.QLabel("【换数必查】样表仅供选图。请替换分组、轴名和单位，重新计算误差与统计标注。")
    hint.setStyleSheet("background:#fff3d9;color:#7f410d;font-weight:600;font-size:13px;padding:6px 10px;border-radius:6px;")
    hint.setWordWrap(True)
    layout.addWidget(hint)
    grid=W.QGridLayout()
    grid.setSpacing(10)
    layout.addLayout(grid,1)
    foot=W.QHBoxLayout()
    summary=W.QLabel()
    prev=W.QPushButton("上一页")
    following=W.QPushButton("下一页")
    for b in (prev,following):
        b.setAutoDefault(False)
    foot.addWidget(summary,1)
    foot.addWidget(prev)
    foot.addWidget(following)
    layout.addLayout(foot)
    selected=[]
    chosen=[]
    images={}
    catalog=SimpleNamespace(info={})
    groups=[]
    position=0
    seen=None
    embedded=lib.book.embedded

    class Tile(W.QAbstractButton):
        def __init__(self):
            super().__init__(dlg)
            self.setCursor(C.Qt.PointingHandCursor)
            self.setFocusPolicy(C.Qt.StrongFocus)
            self.setSizePolicy(W.QSizePolicy.Expanding,W.QSizePolicy.Expanding)
            self.setMinimumSize(136,104)
            self.description=self.badge=""
            self.pix=G.QPixmap()
            self.clicked.connect(self.choose)

        def choose(self):
            key=self.property("chart")
            if key in lib.info:
                selected.append(key)
                dlg.accept()

        def enterEvent(self,event):
            self.update()
            super().enterEvent(event)

        def leaveEvent(self,event):
            self.update()
            super().leaveEvent(event)

        def paintEvent(self,event):
            p=G.QPainter(self)
            p.setRenderHint(G.QPainter.Antialiasing)
            p.setRenderHint(G.QPainter.SmoothPixmapTransform)
            active=self.underMouse() or self.hasFocus()
            p.setBrush(G.QColor("#ffffff"))
            p.setPen(G.QPen(G.QColor("#128478" if active else "#d6e1e5"),1.6 if active else 1))
            p.drawRoundedRect(C.QRectF(1,1,self.width()-2,self.height()-2),9,9)
            w,h=self.width(),self.height()
            font=G.QFont(face)
            font.setPixelSize(13 if w>236 else 11)
            font.setBold(True)
            p.setFont(font)
            bw=min(w-18,p.fontMetrics().horizontalAdvance(self.badge)+18)
            p.setPen(C.Qt.NoPen)
            p.setBrush(G.QColor("#def2ed"))
            p.drawRoundedRect(C.QRectF(10,9,bw,24),5,5)
            p.setPen(G.QColor("#0c625a"))
            p.drawText(C.QRect(10,9,bw,24),C.Qt.AlignCenter,self.badge)
            font.setBold(False)
            p.setFont(font)
            p.setPen(G.QColor("#19384a"))
            text=p.fontMetrics().elidedText(self.description,C.Qt.ElideRight,max(0,w-bw-33))
            p.drawText(C.QRect(19+bw,8,max(0,w-28-bw),26),C.Qt.AlignVCenter|C.Qt.AlignLeft,text)
            p.setPen(G.QColor("#eaf0f2"))
            p.drawLine(10,40,w-10,40)
            if not self.pix.isNull():
                size=self.pix.size().scaled(w-22,h-54,C.Qt.KeepAspectRatio)
                dest=C.QRect((w-size.width())//2,46+(h-54-size.height())//2,size.width(),size.height())
                p.drawPixmap(dest,self.pix)
            p.end()

    tiles=[Tile() for _ in range(PAGE_SIZE)]
    def load_catalog():
        primary=lib.book.external
        catalog.info={k:primary.info.get(k,v) if primary else v for k,v in lib.info.items()}
        groups[:]=sorted({v["group"] for v in catalog.info.values()})
        if primary and "横向条形图" not in groups:
            groups.append("横向条形图")
        group.blockSignals(True)
        group.clear()
        group.addItems(["全部模板","内置精选"]+groups)
        group.blockSignals(False)
        images.clear()

    def thumbnail(key):
        if key not in images:
            if lib.book.verified_external(key):
                data=lib.book.external.preview(key)
            else:
                chart=lib.add(key)
                data=resvg_py.svg_to_bytes(svg_string=chart.image(),background="#ffffff",width=620)
            pix=G.QPixmap()
            if not pix.loadFromData(data):
                raise ValueError("模板预览图无法读取。")
            if len(images)>72:
                images.clear()
            images[key]=pix
        return images[key]

    def refresh(delta=0):
        nonlocal position
        total=len(chosen)
        pages=max(1,(total+PAGE_SIZE-1)//PAGE_SIZE)
        position=max(0,min(pages-1,position+delta))
        prev.setEnabled(position>0)
        following.setEnabled(position+1<pages)
        focus=field.text().strip() or group.currentText()
        dlg.setWindowTitle(f"Cell_Data_Fig  ·  {focus}  ·  第 {position+1}/{pages} 页")
        summary.setText((f"共 {total:,} 份   ·   第 {position+1} / {pages} 页   ·   样表预览" if total
                        else "没有匹配的模板，请更换关键词") + ("   ·   完整包不可用" if lib.book.issue else ""))
        offset=position*PAGE_SIZE
        visible=chosen[offset:offset+PAGE_SIZE]
        n=len(visible)
        cols=4 if n==8 and list(visible)==list(embedded) else (1 if n<=1 else 2 if n in (2,4) else 3)
        rows=max(1,(n+cols-1)//cols)
        for t in tiles:
            grid.removeWidget(t)
            t.hide()
            t.setProperty("chart",None)
        for i in range(4):
            grid.setColumnStretch(i,int(i<cols))
        for i in range(3):
            grid.setRowStretch(i,int(i<rows))
        for i,key in enumerate(visible):
            t=tiles[i]
            item=catalog.info[key]
            t.pix=thumbnail(key)
            t.badge=(f"{embedded.index(key)+1:02d}  ·  {key}" if key in embedded else key)
            t.description=item["title"]
            t.setToolTip(key+"  "+t.description)
            t.setAccessibleName(key+"  "+t.description)
            t.setProperty("chart",key)
            grid.addWidget(t,i//cols,i%cols)
            t.show()
            t.update()
        return visible

    def search(*_,page=1):
        nonlocal position
        position=page-1
        filter=field.text().strip()
        category=group.currentText()
        if group.currentIndex()==1:
            keys=list(embedded)
        elif group.currentIndex()>1:
            keys=[k for k,v in _matches(catalog,category,None,())]
        else:
            keys=list(catalog.info)
        if filter:
            allowed={k for k,v in _matches(catalog,filter,None,())}
            keys=[k for k in keys if k in allowed]
        chosen[:]=keys
        return refresh()

    delay=C.QTimer(dlg)
    delay.setSingleShot(True)
    delay.timeout.connect(search)
    field.textChanged.connect(lambda:delay.start(140))
    def group_changed(*_):
        if field.text().strip() in lib.info:
            field.clear()
        delay.stop()
        search()
    group.currentIndexChanged.connect(group_changed)
    prev.clicked.connect(lambda:refresh(-1))
    following.clicked.connect(lambda:refresh(1))
    W.QShortcut(G.QKeySequence("PgUp"),dlg,activated=lambda:refresh(-1))
    W.QShortcut(G.QKeySequence("PgDown"),dlg,activated=lambda:refresh(1))

    def watch_catalog():
        if lib.book.refresh():
            previous=group.currentText()
            load_catalog()
            group.setCurrentIndex(max(0,group.findText(previous)))
            search()

    def follow():
        nonlocal seen
        msg=sync.pending(home,seen)
        if not msg:
            return
        seen=msg["request"]
        if msg["mode"]=="dismiss":
            dlg.reject()
            return
        if not msg["builtin"]:
            watch_catalog()
        query=msg["query"]
        label="内置精选" if msg["builtin"] else filter_label(query,groups)
        index=group.findText(label)
        group.blockSignals(True)
        field.blockSignals(True)
        group.setCurrentIndex(max(0,index))
        field.setText((msg["ids"][0] if len(msg["ids"])==1 else "") if msg["builtin"]
                      else (query if index<0 else ""))
        field.blockSignals(False)
        group.blockSignals(False)
        delay.stop()
        visible=search(page=msg["page"])
        if dlg.isMinimized():
            dlg.showNormal()
        dlg.raise_()
        dlg.activateWindow()
        field.setFocus()
        try:
            sync.received(home,seen,position+1,len(chosen),visible)
        except OSError:
            pass

    load_catalog()
    monitor=C.QTimer(dlg)
    monitor.timeout.connect(watch_catalog)
    monitor.start(2500)
    if managed:
        listener=C.QTimer(dlg)
        listener.timeout.connect(follow)
        listener.start(125)
        C.QTimer.singleShot(0,follow)
    else:
        search()
        field.setFocus()
    try:
        accepted=dlg.exec_()
        return selected[0] if accepted and selected else None
    finally:
        monitor.stop()
        delay.stop()
        if managed:
            listener.stop()
            lock.unlock()
        dlg.deleteLater()
