"""Decorative pointer layer. It never sends input events or paints into chart pixels."""
import bisect
import math
import time


# Each lane has different departure, contact, release and return times.
# Rotate the leading colour between panels. No random jitter or timer drift.
_LANES = (
    ((.000,.142,.216,.359), (.395,.554,.670,.824)),
    ((.067,.231,.305,.451), (.495,.648,.758,.912)),
    ((.190,.328,.448,.594), (.615,.760,.836,.973)),
    ((.122,.290,.378,.516), (.552,.711,.801,.944)),
)


def _ease(t):
    t = min(1.,max(0.,t))
    return t*t*(3.-2.*t)


def _phase(time, start, arrive, leave, end):
    # Map the irregular flights onto the contact interval used for drawing
    # the fading click ring. Path and trail both sample this same clock.
    if time < start:return 0.
    if time < arrive:return .085+.305*(time-start)/(arrive-start)
    if time < leave:return .39+.25*(time-arrive)/(leave-arrive)
    if time < end:return .64+.305*(time-leave)/(end-leave)
    return 1.


def _contact_paths(track,cw,ch):
    """Plan only eight contacts. Prefer the pen that is moving at arrival.
    Label-only batches use a short sweep over a recently completed stroke.
    """
    paths={}
    recent=[]
    contacts=sorted((flight[1],flight[2],lane,n)
                    for lane,pair in enumerate(_LANES) for n,flight in enumerate(pair))
    length=track.ends[-1]
    try:
        for arrive,leave,lane,n in contacts:
            moment=arrive-.007
            batch=max(0,bisect.bisect_right(track.ends,moment*length)-1)
            image,tips=track.frame(moment)
            def painted(x,y):
                px,py=int(x*image.width()),int(y*image.height())
                return any(min(image.pixelColor(a,b).getRgb()[:3])<248
                           for a in range(max(0,px-3),min(image.width(),px+4))
                           for b in range(max(0,py-3),min(image.height(),py+4)))
            # Compare the actual portions visible together, including the
            # approach/return near each endpoint. A landing is fixed for the
            # whole flight; re-evaluating it each frame would cause jumps.
            def separation(path):
                gap=.5
                for last_arrive,last_leave,other in recent[-2:]:
                    for h in range(13):
                        at=arrive+(leave-arrive)*h/12
                        if at>last_leave+.018:break
                        ix=round(12*max(0.,min(1.,(at-last_arrive)/(last_leave-last_arrive))))
                        gap=min(gap,math.dist(path[h],other[ix]))
                return gap
            candidates=[]
            for j in range(batch,max(-1,batch-10),-1):
                for k,mark in enumerate(track.batches[j]):
                    if mark.kind=="label":continue
                    if mark.kind=="bar" and mark.data[2]*mark.data[3]>=.94*cw*ch:continue
                    live=j==batch
                    x,y=track.pen_at(j,k,moment,None if live else 0.)
                    if not (.01*cw<x<.99*cw and .01*ch<y<.99*ch):continue
                    if not painted(x/cw,y/ch):continue
                    path=[]
                    for h in range(13):
                        f=h/12.
                        x,y=track.pen_at(j,k,moment+f*(leave-arrive),None if live else f)
                        if not (0<x<cw and 0<y<ch):break
                        point=x/cw,y/ch
                        if path and math.dist(path[-1],point)>.085:break
                        path.append(point)
                    if len(path)!=13:continue
                    motion=sum(math.dist(a,b) for a,b in zip(path,path[1:]))
                    spacing=separation(path)
                    score=(3 if live else 0)+min(.32,spacing)*12+min(.2,motion)*8-.23*(batch-j)
                    if spacing<.21:score-=11
                    candidates.append((score,path))
            if not candidates or max(c[0] for c in candidates)<0:
                # Some plots begin with labels only. Select real ink already on
                # the page, never coordinates from future data or other panels.
                for x,y in tips:
                    if 0<x<cw and 0<y<ch and painted(x/cw,y/ch):
                        path=[(x/cw,y/ch)]*13
                        candidates.append((min(.3,separation(path))*12-3.,path))
                if not candidates or max(c[0] for c in candidates)<0:
                    thumb=image.scaled(32,32,0,1)
                    for row in range(1,31):
                        for col in range(1,31):
                            if min(thumb.pixelColor(col,row).getRgb()[:3])>248:continue
                            x,y=(col+.5)/32,(row+.5)/32
                            if painted(x,y):
                                path=[(x,y)]*13
                                candidates.append((min(.38,separation(path))*12-4.,path))
            path=max(candidates,key=lambda pair:pair[0])[1] if candidates else [(.5,.5)]*13
            recent.append((arrive,leave,path))
            paths[lane,n]=path
    finally:
        track.reset()
    return paths


def install(window, panes):
    from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
    Pt, Rect, Qt = C.QPointF, C.QRectF, C.Qt

    class Overlay(W.QWidget):
        colours = ("#145eff","#f03b85","#009d88","#804af1")

        def __init__(self):
            super().__init__(window)
            self.setObjectName("cursorLayer")
            self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            self.setAttribute(Qt.WA_NoSystemBackground, True)
            self.setFocusPolicy(Qt.NoFocus)
            self.enabled=True
            self.ticker=C.QTimer(self)
            self.ticker.setTimerType(Qt.PreciseTimer)
            self.ticker.timeout.connect(self.tick)
            self.targets=[]
            self.cells=[]
            self.current=[]
            self.last_geometry=None
            self.dirty=True
            self.hide()
            self.pointer=G.QPainterPath()
            self.pointer.moveTo(0,0)
            for x,y in [(3.1,20),(8.3,15.4),(12,23.4),(16.8,21.1),(12.7,13.2),(20.8,13.0)]:
                self.pointer.lineTo(x,y)
            self.pointer.closeSubpath()
            v=window.table
            for signal in (v.verticalScrollBar().valueChanged,v.horizontalScrollBar().valueChanged,
                           v.horizontalHeader().sectionResized,v.verticalHeader().sectionResized,
                           v.model().modelReset,panes.splitterMoved):
                signal.connect(self.invalidate)

        def invalidate(self,*_):
            self.dirty=True

        def stop(self):
            self.ticker.stop()
            self.current=[]
            self.hide()

        def toggle(self, value):
            self.enabled=bool(value)
            if self.enabled:self.restart()
            else:self.stop()

        def restart(self):
            canvas=window.canvas
            self.stop()
            if not self.enabled or not self.playing():return
            self.dirty=True
            self.targets=[]
            for ix,(box,track,cw,ch) in enumerate(canvas.tracks):
                if len(canvas.tracks)>1:
                    self.targets.append(_contact_paths(track,cw,ch))
                    continue
                # Prefer painted marks, and use actual path vertices for curves with no markers.
                dots=[];bars=[];lines=[]
                for batch in track.batches:
                    for mark in batch:
                        if mark.kind=="dot":
                            dots.append(mark.data[:2])
                        elif mark.kind=="bar":
                            x,y,w,h=mark.data
                            if w*h<.94*cw*ch:
                                bars.append((x+w*.72,y+h*.5) if w>h*1.45 else (x+w*.5,y+h*.35))
                        elif mark.kind in ("stroke","area","band"):
                            pts=mark.data[0]
                            if len(pts)>2 and len(lines)<1600:
                                lines.extend(pts[::max(1,len(pts)//48)])
                chart=window.page.charts[ix]
                n=len(chart.rows)
                # Omit legend swatches and put sorted time points back into table order.
                if n and chart.key=="C0059_K" and len(dots)>=n:
                    order={name:j for j,name in enumerate(dict.fromkeys(r[0] for r in chart.rows))}
                    try:
                        by_row=sorted(range(n),key=lambda j:(order[chart.rows[j][0]],float(chart.rows[j][1])))
                        dots=[dot for _,dot in sorted(zip(by_row,dots[-n:]))]
                    except (ValueError,IndexError):
                        dots=dots[-n:]
                elif n and chart.key=="C0009_F":
                    dots=dots[:n]
                elif n and chart.key=="C0086_T":
                    bars=bars[-n:]
                self.targets.append([(x/cw,y/ch) for x,y in (dots or bars or lines)
                                     if 0<=x<=cw and 0<=y<=ch] or [(.5,.5)])
            self.ticker.start(16)
            self.tick()

        def origin(self,widget):
            return Pt(widget.mapTo(window,C.QPoint(0,0))-self.pos())

        def visible_cells(self):
            table=window.table
            vp=table.viewport()
            origin=self.origin(vp)
            top=max(0,table.rowAt(0))
            first=max(0,table.columnAt(0))
            values=[];all_cells=[]
            data=window.page.current
            for i in range(top,min(len(data.rows),top+60)):
                if table.rowViewportPosition(i)>=vp.height():break
                group=[]
                for j in range(first,min(len(data.headers),first+24)):
                    if table.columnViewportPosition(j)>=vp.width():break
                    box=table.visualRect(table.model().index(i,j)).intersected(vp.rect())
                    if box.width()<18 or box.height()<12:continue
                    rect=Rect(box).translated(origin)
                    item=(rect,i,j)
                    all_cells.append(item)
                    try:number=float(data.rows[i][j])
                    except (TypeError,ValueError,IndexError):continue
                    if not math.isfinite(number):continue
                    if data.key=="V006" and j not in (1,2,3):continue
                    if data.key in ("C0059_K","C0009_F") and j==0:continue
                    if data.key=="C0074_D" and j!=1:continue
                    group.append(item)
                values.extend(group)
            return values or all_cells

        def playing(self):
            canvas=window.canvas
            return (canvas.svg is not None and canvas.timer.isActive() and
                    time.monotonic()-canvas.start < canvas.playback_time())

        def tick(self):
            canvas=window.canvas
            if not self.playing():
                self.stop()
                return
            if (not window.isVisible() or window.isMinimized() or
                    W.QApplication.activeModalWidget() is not None or
                    window.table.state()==W.QAbstractItemView.EditingState or
                    (not window.isActiveWindow() and W.QApplication.platformName()!="offscreen")):
                self.hide()
                self.ticker.setInterval(160)
                return
            if self.ticker.interval()!=16:self.ticker.setInterval(16)
            shape=(panes.geometry(),window.table.viewport().size(),window.canvas.geometry(),window.page.active)
            if shape!=self.last_geometry:
                self.last_geometry=shape
                self.setGeometry(panes.geometry())
                self.dirty=True
            if self.dirty:
                self.cells=self.visible_cells()
                self.dirty=False
            if not self.cells or not canvas.tracks:
                self.hide()
                return
            if not self.isVisible():
                self.show()
                self.raise_()
            self.update()

        def page_routes(self,elapsed,canvas,origin,scale,total):
            chart,progress=canvas.drawing_at(elapsed)
            box=canvas.tracks[chart][0]
            left=origin+box.topLeft()*scale
            width,height=box.width()*scale,box.height()*scale
            # The same table position connects the last return on this chart
            # to the first departure on the next one.
            for i,colour in enumerate(self.colours):
                lane=(i+chart*3)%4
                first,second=_LANES[lane]
                index=int(progress>=(first[3]+second[0])*.5)
                trip=2*chart+index
                start,arrive,leave,end=second if index else first
                phase=_phase(progress,start,arrive,leave,end)
                def cell(n):
                    return self.cells[(n*(1+total//7)+(i*total)//4)%total][0]
                def pick(rect):
                    return rect.center()+Pt(min(14,rect.width()*.19),2)
                source,following=cell(trip),cell(trip+1)
                block=following if phase>.64 else source
                if chart!=window.page.active:block=Rect()
                path=[left+Pt(width*x,height*y) for x,y in self.targets[chart][lane,index]]
                a,b=pick(source),pick(following)
                sign=-1 if (i+trip)%2 else 1
                swing=sign*min(105.,self.height()*(.07+.028*lane))
                def point(when):
                    if when<arrive:
                        t=_ease((when-start)/(arrive-start))
                        u,v=a,path[0]
                        bend=swing
                    elif when<=leave:
                        pos=(when-arrive)/(leave-arrive)*(len(path)-1)
                        key=min(int(pos),len(path)-2)
                        return path[key]+(path[key+1]-path[key])*(pos-key)
                    else:
                        t=_ease((when-leave)/(end-leave))
                        u,v=path[-1],b
                        bend=-swing*.76
                    arc=4*t*(1-t)
                    skew=(.25+.13*lane)*(1-2*t)
                    px=u.x()+(v.x()-u.x())*t+bend*arc*skew*.42
                    py=u.y()+(v.y()-u.y())*t+bend*arc*(1+skew)
                    return Pt(px,max(9.,min(self.height()-18.,py)))
                # Use real time for trail length so it carries smoothly from
                # table flight through contact, then tapers on the way back.
                tail=min(.044,.105*len(canvas.tracks)/canvas.duration)
                points=[point(progress-tail*j/18) for j in range(19)]
                yield colour,points,block,phase,trip

        def routes(self,elapsed):
            canvas=window.canvas
            paper,scale=canvas.frame_rect()
            origin=self.origin(canvas)+paper.topLeft()
            total=len(self.cells)
            count=len(canvas.tracks)
            if not total or not count or len(self.targets)!=count:return
            if count>1:
                yield from self.page_routes(elapsed,canvas,origin,scale,total)
                return
            chart=0
            duration=canvas.playback_time()
            for i,colour in enumerate(self.colours):
                delay=i*.145
                span=duration-delay-.10
                trips=max(2,round(span/(1.45,1.93,1.64,2.02)[i]))
                steps=max(0.,elapsed-delay)*trips/span
                enter,leave=.47,.56
                steps=min(trips-1e-6,steps)
                index=int(steps)
                u=steps-index
                box=canvas.tracks[chart][0]
                anchors=self.targets[chart]
                def cell(n):
                    return self.cells[(n*(1+total//7)+(i*total)//4)%total]
                trip=chart*trips+index
                current,following=cell(trip),cell(trip+1)
                ref=following if u>leave else current
                block=ref[0]
                pick=block.center()+Pt(min(14,block.width()*.19),2)
                row,col=current[1:]
                if len(anchors)==len(window.page.charts[chart].rows):
                    target=row%len(anchors)
                else:
                    target=(row+index+i*max(1,len(anchors)//4)+col-1)%len(anchors)
                ax,ay=anchors[target]
                dest=origin+Pt((box.x()+ax*box.width())*scale,(box.y()+ay*box.height())*scale)
                bend=(-1 if i in (0,2) else 1)*min(128.,self.height()*(.13+.03*i))
                if u>leave:bend=-bend
                def point(phase):
                    if phase<=leave:
                        t=min(1.,max(0.,(phase-.085)/(enter-.085)))
                    else:
                        t=1.-min(1.,max(0.,(phase-leave)/(.945-leave)))
                    t=t*t*(3.-2.*t)
                    arc=math.sin(math.pi*t)
                    y=pick.y()*(1.-t)+dest.y()*t+bend*arc
                    return Pt(pick.x()+(dest.x()-pick.x())*t,max(9.,min(self.height()-18.,y)))
                tail=.115
                points=[point(max(leave if u>leave else 0.,u-tail*j/18)) for j in range(19)]
                yield colour,points,block,u,trip

        def paintEvent(self,event):
            if not self.cells or not self.playing():return
            now=time.monotonic()-window.canvas.start
            painter=G.QPainter(self)
            painter.setOpacity(max(0.,min(1.,(window.canvas.playback_time()-now)/.18)))
            painter.setRenderHint(G.QPainter.Antialiasing, True)
            self.current=[]
            if len(self.targets)>1:
                enter,leave=.39,.64
            else:
                enter,leave=.47,.56
            for colour,pts,rect,phase,cycle in self.routes(now):
                p=pts[0]
                self.current.append((p.x(),p.y(),cycle,phase))
                c=G.QColor(colour)
                if not rect.isEmpty() and (phase<.115 or phase>.923):
                    c.setAlpha(24)
                    painter.setBrush(c)
                    c.setAlpha(165)
                    painter.setPen(G.QPen(c,1.4))
                    painter.drawRoundedRect(rect.adjusted(1,1,-1,-1),4,4)
                for k in range(len(pts)-1,0,-1):
                    if (pts[k]-pts[k-1]).manhattanLength()<.15:continue
                    f=1-(k-1)/len(pts)
                    for alpha,width in ((38,10.),(217,4.2)):
                        c.setAlpha(round(alpha*f**1.35))
                        painter.setPen(G.QPen(c,max(.5,width*f),Qt.SolidLine,Qt.RoundCap))
                        painter.drawLine(pts[k],pts[k-1])
                if enter<=phase<leave:
                    f=(phase-enter)/(leave-enter)
                    c.setAlpha(round(190*(1-f)))
                    painter.setPen(G.QPen(c,2))
                    painter.setBrush(Qt.NoBrush)
                    painter.drawEllipse(p,5+17*f,5+17*f)
                glow=G.QRadialGradient(p,23)
                c.setAlpha(88)
                glow.setColorAt(0,c)
                c.setAlpha(0)
                glow.setColorAt(1,c)
                painter.setPen(Qt.NoPen)
                painter.setBrush(glow)
                painter.drawEllipse(p,23,23)
                painter.save()
                painter.translate(p)
                if len(self.targets)>1:
                    drift=p-pts[5]
                    painter.rotate(12*math.tanh(drift.x()/35.)+5*math.tanh(drift.y()/25.))
                else:
                    painter.rotate(8 if phase<leave else -8)
                painter.setPen(G.QPen(Qt.white,1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
                painter.setBrush(G.QColor(colour))
                painter.drawPath(self.pointer)
                painter.restore()
            painter.end()

    return Overlay()
