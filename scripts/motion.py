"""Decorative pointer layer. It never sends input events or paints into chart pixels."""
import bisect
import math
import time


def rounds_for(count):
    # Four simultaneous trips per round. Give each of the first eight plots
    # at least two visits, and always cover a larger sheet in full.
    return max(3, min(4, (count+1)//2), (count+3)//4)


def panel_for(count, pointer, cycle):
    # The user may change active tabs mid-flight. Destinations must not jump.
    if count<=4:
        return (pointer+cycle)%count
    start=cycle*4
    rotation=start//count if count%4==0 else 0
    return (start+pointer+rotation)%count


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
            self.landings=[]
            for ix,(box,track,cw,ch) in enumerate(canvas.tracks):
                if len(canvas.tracks)>1:
                    # Sample the animation timeline once. Curves and bars late in
                    # the drawing should not attract pointers on the first pass.
                    timeline=[]
                    for j,batch in enumerate(track.batches):
                        at=track.ends[j+1]/max(1e-9,track.ends[-1])
                        for mark in batch:
                            if mark.kind=="dot":
                                x,y=mark.data[:2]
                            elif mark.kind=="bar":
                                x,y,w,h=mark.data
                                if w*h>=.94*cw*ch:continue
                                x+=w*(.72 if w>h*1.45 else .5)
                                y+=h*(.5 if w>h*1.45 else .35)
                            elif mark.kind in ("stroke","band","area"):
                                pts=mark.data[0]
                                if not pts:continue
                                a,b=pts[len(pts)//2-1],pts[len(pts)//2]
                                x,y=(a[0]+b[0])*.5,(a[1]+b[1])*.5
                            else:
                                continue
                            if .02*cw<x<.98*cw and .02*ch<y<.98*ch:
                                timeline.append((at,(x/cw,y/ch)))
                    # The first batch can last longer than the outward trip.
                    # Sample its real in-flight tips before the first arrival,
                    # so even the first two arrows have visible destinations.
                    first=.39*(canvas.playback_time()-.10)/rounds_for(len(canvas.tracks))
                    early=max(0.,(first-canvas.lead_in-.04)/canvas.duration)
                    if len(timeline)<2 or timeline[1][0]>early:
                        seeds=[]
                        try:
                            for moment in (early*.45,early):
                                image,tips=track.frame(moment)
                                for x,y in tips:
                                    if not (0<x<cw and 0<y<ch):continue
                                    px,py=int(x*image.width()/cw),int(y*image.height()/ch)
                                    if any(min(image.pixelColor(a,b).getRgb()[:3])<248
                                           for a in range(max(0,px-3),min(image.width(),px+4))
                                           for b in range(max(0,py-3),min(image.height(),py+4))):
                                        seeds.append((moment,(x/cw,y/ch)))
                        finally:
                            track.reset()
                        if seeds:
                            timeline=sorted(timeline+seeds,key=lambda pair:pair[0])
                    if not timeline:timeline=[(0.,(.5,.5))]
                    times,marks=zip(*timeline)
                    self.landings.append(times)
                    self.targets.append(marks)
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

        def routes(self,elapsed):
            canvas=window.canvas
            paper,scale=canvas.frame_rect()
            origin=self.origin(canvas)+paper.topLeft()
            total=len(self.cells)
            count=len(canvas.tracks)
            if not total or not count or len(self.targets)!=count:return
            multi=count>1
            arrivals={}
            duration=canvas.playback_time()
            for i,colour in enumerate(self.colours):
                if multi:
                    # Stagger the arcs but leave time for all four tips to land
                    # together. Move to the next panel only on the table side.
                    trips=rounds_for(count)
                    offset=(0.,.09,.045,.135)[i]*duration/trips
                    span=duration-offset-.10
                    steps=max(0.,elapsed-offset)*trips/span
                    enter,leave=.39,.64
                else:
                    delay=i*.145
                    span=duration-delay-.10
                    trips=max(2,round(span/(1.45,1.93,1.64,2.02)[i]))
                    steps=max(0.,elapsed-delay)*trips/span
                    enter,leave=.47,.56
                steps=min(trips-1e-6,steps)
                index=int(steps)
                u=steps-index
                chart=panel_for(count,i,index)
                box=canvas.tracks[chart][0]
                anchors=self.targets[chart]
                def cell(n):
                    return self.cells[(n*(1+total//7)+(i*total)//4)%total]
                current,following=cell(index),cell(index+1)
                ref=following if u>leave else current
                block=ref[0]
                pick=block.center()+Pt(min(14,block.width()*.19),2)
                row,col=current[1:]
                if multi:
                    # Use the chart's own reveal time, independently of which
                    # data table the user is editing. Do not select another tab.
                    landing=offset+(index+enter)*span/trips
                    progress=max(0.,(landing-canvas.lead_in)/canvas.duration)
                    times=self.landings[chart]
                    target=max(0,bisect.bisect_right(times,progress)-1)
                    if chart!=window.page.active or i>=count:
                        block=Rect()
                    if (chart,index) in arrivals and len(times)>1:
                        # Two arrows sharing a chart should land on separate marks.
                        x,y=anchors[arrivals[chart,index]]
                        options=range(max(0,target-12),target+1)
                        target=max(options,key=lambda k:(anchors[k][0]-x)**2+(anchors[k][1]-y)**2)
                elif len(anchors)==len(window.page.charts[chart].rows):
                    target=row%len(anchors)
                else:
                    target=(row+index+i*max(1,len(anchors)//4)+col-1)%len(anchors)
                arrivals[chart,index]=target
                ax,ay=anchors[target]
                dest=origin+Pt((box.x()+ax*box.width())*scale,(box.y()+ay*box.height())*scale)
                bend=(-1 if i in (0,2) else 1)*min(128.,self.height()*(.13+.03*i))
                if multi:
                    bend*=.58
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
                tail=.088 if multi else .115
                points=[point(max(leave if u>leave else 0.,u-tail*j/18)) for j in range(19)]
                yield colour,points,block,u,index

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
                painter.rotate(8 if phase<leave else -8)
                painter.setPen(G.QPen(Qt.white,1.8,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
                painter.setBrush(G.QColor(colour))
                painter.drawPath(self.pointer)
                painter.restore()
            painter.end()

    return Overlay()
