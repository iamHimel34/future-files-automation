from __future__ import annotations

import math
from PIL import Image, ImageDraw, ImageFilter


def render_scene_background(width: int, height: int, scene_index: int, frame_number: int,
                            description: str, fps: float = 2.0) -> Image.Image:
    """Create a layered 2D suspense illustration with ambient motion and a slow camera drift."""
    words = description.lower()
    t = frame_number / max(.1, fps)
    palettes = [((7,12,28),(39,53,74),(224,164,100)), ((8,16,32),(40,53,77),(109,187,218)),
                ((14,12,29),(58,44,65),(225,169,104)), ((8,17,32),(37,61,77),(174,191,202))]
    top, mid, warm = palettes[scene_index % len(palettes)]
    im = Image.new("RGB", (width,height), top)
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(height):
        p=y/max(1,height-1)
        c=tuple(int(top[k]*(1-p)+mid[k]*p) for k in range(3))
        d.line((0,y,width,y),fill=(*c,255))
    halo=Image.new("RGBA",(width,height),(0,0,0,0))
    hd=ImageDraw.Draw(halo)
    lx=int(width*(.72+.025*math.sin(t*.3+scene_index)))
    hd.ellipse((lx-width*.2,height*.08,lx+width*.2,height*.58),fill=(*warm,35))
    im=Image.alpha_composite(im.convert("RGBA"),halo.filter(ImageFilter.GaussianBlur(width*.07)))
    d=ImageDraw.Draw(im,"RGBA")
    h=int(height*.67)

    if any(k in words for k in ("hallway","corridor","apartment","elevator","stairs","landing")):
        vx,vy=int(width*.52),int(height*.34)
        d.polygon([(0,0),(width,0),(int(width*.72),vy),(int(width*.25),vy)],fill=(20,27,43,255))
        d.polygon([(0,height),(width,height),(int(width*.72),vy),(int(width*.25),vy)],fill=(24,29,43,255))
        d.polygon([(0,0),(int(width*.25),vy),(int(width*.25),height),(0,height)],fill=(31,36,52,255))
        d.polygon([(width,0),(int(width*.72),vy),(int(width*.72),height),(width,height)],fill=(19,26,42,255))
        for side in (0,1):
            for i in range(3):
                scale=1-i*.22; y0=int(height*(.15+i*.13)); dw=int(width*.16*scale); dh=int(height*.30*scale)
                x=int(width*(.04+i*.11)) if side==0 else int(width*(.80-i*.09)-dw)
                d.rounded_rectangle((x,y0,x+dw,y0+dh),radius=8,fill=(39,43,58,255),outline=(128,135,148,170),width=3)
                d.rectangle((x+int(dw*.84),y0+int(dh*.55),x+int(dw*.89),y0+int(dh*.62)),fill=(*warm,220))
        for i in range(9):
            y=int(height*(.47+i*.07)); d.line((0,y,width,y),fill=(142,151,166,28),width=1)
        if any(k in words for k in ("shadow","figure","person","guest","man","footsteps")):
            x=vx+int(width*.035*math.sin(t*.2)); y=int(height*.42)
            d.ellipse((x-8,y-22,x+8,y-6),fill=(5,8,15,220))
            d.polygon([(x-7,y-6),(x+7,y-6),(x+14,y+30),(x-14,y+30)],fill=(5,8,15,205))
    elif any(k in words for k in ("motel","bedroom","hotel","room","key")):
        x,y=int(width*.10),int(height*.13); ww,hh=int(width*.37),int(height*.39)
        d.rectangle((x-8,y-8,x+ww+8,y+hh+8),fill=(18,23,37,255))
        d.rectangle((x,y,x+ww,y+hh),fill=(13,31,53,255),outline=(153,164,176,190),width=4)
        d.line((x+ww//2,y,x+ww//2,y+hh),fill=(153,164,176,125),width=3)
        d.line((x,y+hh//2,x+ww,y+hh//2),fill=(153,164,176,125),width=3)
        d.rectangle((int(width*.65),int(height*.14),int(width*.90),int(height*.75)),fill=(34,38,52,255),outline=(110,116,132,190),width=4)
        d.polygon([(int(width*.18),int(height*.70)),(int(width*.80),int(height*.70)),(width,int(height)),(0,height)],fill=(43,45,59,255))
        d.rounded_rectangle((int(width*.20),int(height*.69),int(width*.76),int(height*.94)),radius=18,fill=(37,39,54,255))
        x,y=int(width*.84),int(height*.48)
        d.line((x,y,x,int(height*.72)),fill=(183,154,124,190),width=5)
        d.polygon([(x-width*.06,y),(x+width*.06,y),(x+width*.04,y-height*.07),(x-width*.04,y-height*.07)],fill=(*warm,230))
        d.ellipse((x-width*.19,y-height*.1,x+width*.19,y+height*.28),fill=(*warm,27))
    elif any(k in words for k in ("diner","restaurant","cafe","booth","counter")):
        d.rectangle((int(width*.08),int(height*.12),int(width*.92),int(height*.58)),fill=(12,26,47,255),outline=(131,143,157,210),width=5)
        d.line((int(width*.49),int(height*.12),int(width*.49),int(height*.58)),fill=(131,143,157,130),width=3)
        d.rectangle((0,int(height*.65),width,int(height*.77)),fill=(47,40,45,255))
        d.rectangle((0,int(height*.77),width,height),fill=(21,25,38,255))
        for i in range(3):
            x=int(width*(.12+i*.31))
            d.rounded_rectangle((x,int(height*.53),x+int(width*.23),int(height*.78)),radius=18,fill=(78,42,47,255),outline=(177,118,101,150),width=3)
            d.ellipse((x+int(width*.04),int(height*.40),x+int(width*.19),int(height*.50)),fill=(*warm,105))
        d.line((int(width*.08),int(height*.81),int(width*.92),int(height*.81)),fill=(211,178,132,90),width=3)
    elif any(k in words for k in ("road","street","parking","car","delivery","highway")):
        d.rectangle((0,h,width,height),fill=(14,24,37,255))
        d.polygon([(int(width*.42),h),(int(width*.58),h),(int(width*1.03),height),(int(-width*.03),height)],fill=(28,31,40,255))
        d.line((int(width*.48),h,int(width*.31),height),fill=(195,187,158,155),width=3)
        d.line((int(width*.52),h,int(width*.69),height),fill=(195,187,158,155),width=3)
        for i in range(4):
            x=int(width*(.10+i*.23)); y=int(height*(.47+(i%2)*.08))
            d.line((x,y,x,int(height*.82)),fill=(63,70,82,220),width=4)
            d.ellipse((x-11,y-12,x+11,y+10),fill=(*warm,205))
        d.rectangle((int(width*.77),int(height*.39),int(width*.91),int(height*.52)),fill=(27,42,48,255),outline=(151,168,158,180),width=3)
    elif any(k in words for k in ("woods","forest","trees","trail","garden")):
        d.rectangle((0,h,width,height),fill=(13,26,34,255))
        for i in range(12):
            x=int(width*i/11); tw=int(width*(.035+(i%3)*.012)); hh=int(height*(.36+(i%4)*.10))
            d.polygon([(x-tw*3,h),(x,h-hh),(x+tw*3,h)],fill=(13,30,34,255))
            d.rectangle((x-tw//2,h-hh//2,x+tw//2,height),fill=(20,25,31,255))
        d.polygon([(int(width*.45),h),(int(width*.55),h),(int(width*.78),height),(int(width*.22),height)],fill=(61,58,51,150))
    else:
        d.rectangle((int(width*.10),int(height*.13),int(width*.46),int(height*.55)),fill=(15,31,51,255),outline=(137,147,160,190),width=4)
        d.rectangle((int(width*.67),int(height*.15),int(width*.87),int(height*.78)),fill=(34,38,52,255),outline=(108,114,130,190),width=4)
        d.polygon([(0,int(height*.70)),(width,int(height*.70)),(width,height),(0,height)],fill=(29,31,42,230))

    for i in range(24):
        x=int((i*97+20*math.sin(t*.4+i))%width); y=int((i*61+t*(4+i%3)+scene_index*19)%height)
        d.ellipse((x,y,x+2,y+2),fill=(220,225,228,24+(i*7)%30))
    scale=1.02+.035*(.5+.5*math.sin(t*.1+scene_index))
    enlarged=im.resize((int(width*scale),int(height*scale)),Image.Resampling.LANCZOS)
    dx,dy=enlarged.width-width,enlarged.height-height
    left=int(dx*(.5+.35*math.sin(t*.12+scene_index*.8)))
    top=int(dy*(.5+.35*math.cos(t*.09+scene_index*.6)))
    return enlarged.crop((left,top,left+width,top+height)).convert("RGB")
