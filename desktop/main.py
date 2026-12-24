"""Tentacles • Windows viewer."""
import ctypes as ct
from functools import lru_cache
import math
import os
from pathlib import Path
from queue import Empty
import sys
import time

SMOKE = '--smoke' in sys.argv
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
if SMOKE:
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
import pygame as pg
from link import Receiver

HERE = Path(__file__).resolve().parent
DARK = (10, 18, 29)
CAPTION = (11, 25, 34)  # #0B1922
MINT = (86, 237, 209)
TEXT = (229, 241, 248)
ERRORS = {'W': 'Отпустите джойстик', 'E': 'Нет ответа PCA9685 · Проверьте 0x40 и питание',
          'C': 'Проверьте настройки Motion.h'}
render = ct.CDLL(str(HERE / 'arm.dll')).render
render.argtypes = [ct.c_void_p]*2 + [ct.c_int]*3 + [ct.c_float]*8
render.restype = None


def style_title_bar():
    """Keep Windows hit testing, Snap and the native caption controls."""
    if sys.platform != 'win32' or pg.display.get_driver() != 'windows':
        return
    hwnd = pg.display.get_wm_info().get('window')
    if not hwnd:
        return
    try:
        set_attr = ct.windll.dwmapi.DwmSetWindowAttribute
    except (OSError, AttributeError):
        return
    set_attr.argtypes = [ct.c_void_p, ct.c_uint32, ct.c_void_p, ct.c_uint32]
    set_attr.restype = ct.c_long

    def apply(attribute, value):
        data = ct.c_uint32(value)
        return set_attr(hwnd, attribute, ct.byref(data), ct.sizeof(data))

    # Immersive dark mode. Older Windows 10 builds used attribute 19.
    if apply(20, 1) < 0 and sys.getwindowsversion().build < 18985:
        apply(19, 1)
    if sys.getwindowsversion().build >= 22000:
        # COLORREF stores RGB bytes in little-endian order.
        frame = int.from_bytes(bytes(CAPTION), 'little')
        apply(34, frame)  # DWMWA_BORDER_COLOR
        apply(35, frame)  # DWMWA_CAPTION_COLOR
        apply(36, int.from_bytes(bytes(TEXT), 'little'))  # DWMWA_TEXT_COLOR


@lru_cache(None)
def font(size):
    path = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'seguisb.ttf'
    return pg.font.Font(str(path), size)


def label(surface, text, size, color, center):
    img = font(size).render(text, True, color)
    surface.blit(img, img.get_rect(center=center))


def backdrop(w, h):
    out = pg.Surface((w,h))
    out.fill(DARK)
    for i in range(100,0,-1):
        g = (1-i/100)**1.6
        pg.draw.circle(out, (10+int(8*g),18+int(28*g),29+int(30*g)),
                       (w//2,h//2), int(max(w,h)*i*.007))
    return out


def controls(w, h):
    return [pg.Rect(w//2-159, h//2-76+i*84, 318, 68) for i in range(2)]


def test_button(size):
    return pg.Rect(size[0]-224, size[1]-70, 200, 46)


def joystick(size):
    return (size[0]-124, size[1]-197), 68


def pointer_target(pos, size):
    (cx,cy), radius = joystick(size)
    x,y = pos[0]-cx, cy-pos[1]
    d = max(radius,math.hypot(x,y))
    return x/d, y/d


def draw_test(screen, packet, testing, aim):
    size = screen.get_size()
    button = test_button(size)
    if packet.protocol != 'T2':
        label(screen,'Для теста обновите прошивку',15,(255,189,116),(size[0]-150,size[1]-44))
        return
    if testing:
        (x,y), radius = joystick(size)
        panel = pg.Rect(button.left-10,y-122,220,button.bottom-y+132)
        pg.draw.rect(screen,(15,30,43),panel,border_radius=22)
        pg.draw.rect(screen,(46,72,87),panel,1,border_radius=22)
        label(screen,'Тяните точку мышью',16,TEXT,(x,y-98))
        pg.draw.circle(screen,(8,21,32),(x,y),radius)
        pg.draw.circle(screen,(54,91,103),(x,y),radius,2)
        for dx,dy in [(0,1),(1,0)]:
            pg.draw.line(screen,(41,67,81),(x-dx*radius,y-dy*radius),(x+dx*radius,y+dy*radius))
        tx,ty = aim or (0,0)
        target=(x+round(tx*radius),y-round(ty*radius))
        pg.draw.line(screen,MINT,(x,y),target,2)
        pg.draw.circle(screen,MINT,target,12)
        pg.draw.circle(screen,(9,50,51),target,5)
        # The four numbers are the board's commands, in channel order.
        label(screen,'   '.join(f'{a:.0f}°' for a in packet.angles),15,TEXT,(x,y+96))
    elif packet.status=='W':
        label(screen,'Ожидание джойстика',14,(163,191,200),(button.centerx,button.top-21))
    pg.draw.rect(screen,(36,60,73) if testing else MINT,button,border_radius=14)
    label(screen,'Завершить тест' if testing else 'Тест на плате',17,
          TEXT if testing else (6,38,43),button.center)


def landing(screen, background, message, focus):
    screen.blit(background, (0,0))
    w,h = screen.get_size()
    for i, box in enumerate(controls(w,h)):
        hover = focus==i
        color = TEXT if i else (6,38,43)
        fill = ((37,61,76) if hover else (23,41,57)) if i else ((136,255,227) if hover else MINT)
        pg.draw.rect(screen, (6,15,24), box.move(0,5), border_radius=17)
        pg.draw.rect(screen, fill, box, border_radius=17)
        if i:
            pg.draw.rect(screen, (65,92,107), box, 1, border_radius=17)
        if hover:
            pg.draw.rect(screen, (83,157,155), box.inflate(8,8), 1, border_radius=21)
        x,y = box.x+57,box.centery
        if i:
            pg.draw.polygon(screen, MINT, [(x-7,y-11),(x+10,y),(x-7,y+11)])
        else:
            pg.draw.rect(screen, color, (x-10,y-5,21,13), border_radius=4)
            for d in (-5,5):
                pg.draw.line(screen,color,(x+d,y-11),(x+d,y-3),3)
            pg.draw.line(screen,color,(x,y+7),(x,y+13),3)
        label(screen, ('Подключить','Демо-режим')[i], 24, color, (box.centerx+18,y-1))
    if message:
        label(screen,message,16,(255,189,116),(w//2,h//2+117))


class Scene:
    def __init__(self,w,h):
        self.ss = 2 if w*h <= 1300000 else 1
        self.w,self.h = w*self.ss,h*self.ss
        self.surface = pg.Surface((self.w,self.h),depth=32)
        self.depth = (ct.c_float*(self.w*self.h))()
        self.cache = None

    def draw(self,screen,bx,by,guide,az,el,zoom,testing=False):
        w,h = self.w,self.h
        usable = w - 250*self.ss if testing else w
        scale = min(h/820,usable/(540 if testing else 870))*zoom
        cx,cy = usable*.5,h*.836
        key = (el,zoom,az,testing)
        if self.cache != key:
            self.bg = backdrop(w,h)
            sy = cy+36*math.cos(el)*scale
            def ground(x,y):
                return (cx+scale*(x*math.cos(az)+y*math.sin(az)),
                        sy+scale*math.sin(el)*(x*math.sin(az)-y*math.cos(az)))
            for j in range(-10,11):
                for i in range(-10,11):
                    if i*i+j*j<100:
                        pg.draw.circle(self.bg,(37,61,75),ground(i*42,j*42),self.ss)
            for r,col in [(242,(31,54,68)), (145,(39,67,78)),(96,(42,86,92)),(81,(6,15,23))]:
                dx,dy=scale*r,scale*r*math.sin(el)
                pg.draw.ellipse(self.bg,col,(cx-dx,sy-dy,2*dx,2*dy),0 if r==81 else self.ss)
            for i in range(72):
                a=i*math.pi/36
                p,q=math.cos(a),math.sin(a)
                pg.draw.line(self.bg,(68,109,119),ground(p*145,q*145),
                             ground(p*(157 if i%6==0 else 150),q*(157 if i%6==0 else 150)),self.ss)
            self.cache=key
        self.surface.blit(self.bg,(0,0))
        render(self.surface._pixels_address, self.depth,w,h,self.surface.get_pitch()//4,
               az,el,scale,cx,cy,bx,by,guide)
        if self.ss==1:
            screen.blit(self.surface,(0,0))
        else:
            pg.transform.smoothscale(self.surface,screen.get_size(),screen)


def demo(t):
    return (1.17*math.sin(.92*t), .91*math.sin(1.38*t+.34), 20)


def main():
    pg.display.init()
    pg.font.init()
    pg.display.set_caption('Tentacles')
    pg.display.set_icon(pg.image.load(str(HERE/'icon.png')))
    native = pg.display.get_driver() == 'windows'
    screen = pg.display.set_mode((960,760) if SMOKE else
        tuple(min(a,int(b*.84)) for a,b in zip((1080,820),pg.display.get_desktop_sizes()[0])),
        pg.RESIZABLE | (pg.HIDDEN if native else 0))
    if native:
        # Style the hidden window before the first visible frame.
        style_title_bar()
        screen.fill(DARK)
        pg.display.flip()
        pg.Window.from_display_module().show()
    clock=pg.time.Clock()
    mode='home'
    connection=scene=None
    packet=None
    testing=False
    aim=None
    last_packet=0
    focus=None
    size=None
    message=''
    back=pg.Rect(22,22,46,46)
    start=time.monotonic()
    az,el,zoom=.48,.31,1
    shot=0
    running=True
    while running:
        if SMOKE:
            if shot==1:
                pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=controls(*screen.get_size())[1].center))
            if shot==35:
                pg.event.post(pg.event.Event(pg.KEYDOWN,key=pg.K_ESCAPE))
            if shot==36:
                assert mode=='home'
                break
        if size!=screen.get_size():
            if aim is not None:
                connection.control.release()
                aim=None
            size=screen.get_size()
            if min(size)<360:
                screen=pg.display.set_mode(tuple(max(360,x) for x in size),pg.RESIZABLE)
                style_title_bar()
                size=screen.get_size()
            bg=backdrop(*size)
            scene=None
        for event in pg.event.get():
            if event.type==pg.QUIT:
                running=False
            if event.type in (pg.WINDOWFOCUSLOST,pg.WINDOWMINIMIZED,pg.WINDOWLEAVE,pg.QUIT) or (
                    event.type==pg.MOUSEBUTTONUP and event.button==1):
                if aim is not None:
                    connection.control.release()
                    aim=None
            if event.type in (pg.WINDOWFOCUSGAINED, pg.WINDOWRESTORED):
                style_title_bar()
            home=mode=='home'
            click=event.type==pg.MOUSEBUTTONDOWN and event.button==1
            key=event.key if event.type==pg.KEYDOWN else None
            if not home and (key==pg.K_ESCAPE or (click and back.collidepoint(event.pos))):
                if connection:
                    connection.close()
                    connection=None
                testing,aim,packet=False,None,None
                mode,message='home',''
                continue
            if home:
                if key==pg.K_ESCAPE:
                    running=False
                if event.type==pg.MOUSEMOTION or click:
                    focus=next((i for i,r in enumerate(controls(*size)) if r.collidepoint(event.pos)),None)
                if key in (pg.K_TAB,pg.K_UP,pg.K_DOWN):
                    focus=0 if focus is None else 1-focus
                if (click or key in (pg.K_RETURN,pg.K_SPACE)) and focus is not None:
                    mode='search' if focus==0 else 'demo'
                    if mode=='search':
                        connection=Receiver()
                    focus=None
                    start=time.monotonic()
                    message=''
                    az,el,zoom=.48,.31,1
            else:
                if mode=='live' and packet.protocol=='T2':
                    if click and test_button(size).collidepoint(event.pos):
                        testing=not testing
                        aim=None
                        connection.control.release()
                        continue
                    if testing and click and math.dist(event.pos,joystick(size)[0])<=18:
                        aim=(0,0)
                        continue
                    if aim is not None and event.type==pg.MOUSEMOTION:
                        aim=pointer_target(event.pos,size)
                        continue
                if event.type==pg.MOUSEMOTION and event.buttons[0]:
                    az-=event.rel[0]*.008
                    el=min(1.5,max(.06,el+event.rel[1]*.007))
                if event.type==pg.MOUSEWHEEL:
                    zoom=min(1.6,max(.36,zoom*1.10**event.y))
                if key==pg.K_HOME or (event.type==pg.MOUSEBUTTONDOWN and event.button==3):
                    az,el,zoom=.48,.31,1
        if connection:
            while True:
                try:
                    name,packet=connection.events.get_nowait()
                except Empty:
                    break
                if packet is None:
                    connection.close()
                    connection=None
                    testing,aim=False,None
                    mode,message='home',name
                    break
                last_packet=time.monotonic()
                mode='wait' if packet.status in ('E','C') else 'live'
                if mode=='wait' or packet.protocol!='T2':
                    testing,aim=False,None
                    connection.control.release()
                message=ERRORS.get(packet.status,'')
                bx,by,guide=packet.bx,packet.by,packet.radius
                port=name
        if aim is not None:
            if (not pg.mouse.get_pressed()[0] or not pg.key.get_focused()
                    or time.monotonic()-last_packet > .2 or not running):
                aim=None
                connection.control.release()
            else:
                # The on-screen test uses half of the configured mechanical travel.
                connection.control.aim(.5*aim[0],.5*aim[1])
        if mode=='home':
            landing(screen,bg,message,focus)
        else:
            if mode in ('search','wait'):
                screen.blit(bg,(0,0))
                label(screen,message or 'Поиск ESP32…',18,TEXT,(size[0]//2,size[1]//2))
            else:
                if mode=='demo':
                    bx,by,guide=demo(1.45 if SMOKE else time.monotonic()-start)
                if scene is None:
                    scene=Scene(*size)
                scene.draw(screen,bx,by,guide,az,el,zoom,testing)
                if mode=='demo':
                    label(screen,'Демо',16,TEXT,(size[0]-64,44))
                    pg.draw.circle(screen,(255,179,94),(size[0]-105,45),5)
                else:
                    source={'R':'Джойстик','P':'ПК','W':'Готово','B':'Стенд'}[packet.status]
                    label(screen,f'{port}  ·  {source}',16,TEXT,(size[0]-118,44))
                    pg.draw.circle(screen,MINT,(size[0]-211,45),5)
                    draw_test(screen,packet,testing,aim)
            pg.draw.rect(screen,(27,47,61),back,border_radius=14)
            pg.draw.lines(screen,TEXT,False,[(49,37),(41,45),(49,53)],3)
        pg.display.flip()
        if SMOKE:
            if shot in (0,2):
                pg.image.save(screen,'home.png' if shot==0 else 'demo.png')
            shot+=1
        else:
            clock.tick(60 if mode in ('live','demo') else 30)
    if connection:
        connection.close()
    pg.quit()


if __name__=='__main__':
    main()
