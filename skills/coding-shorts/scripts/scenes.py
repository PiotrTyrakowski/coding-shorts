from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 24
INK, CREAM, GOLD = "#0a1427", "#fff7e6", "#ffc589"
MARGIN = 76
WIDTH = W - 2 * MARGIN
FONTS = {
    "italic": ["Georgia Italic.ttf", "Times New Roman Italic.ttf", "DejaVuSerif-Italic.ttf","DejaVuSerif.ttf","DejaVuSans.ttf"],
    "bold": ["~/Library/Fonts/PPNeueMontreal-Bold.otf", "Arial Bold.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"],
    "body": ["~/Library/Fonts/PPNeueMontreal-Medium.otf", "Arial.ttf", "arial.ttf", "DejaVuSans.ttf"],
    "mono": ["Menlo.ttc", "consola.ttf", "DejaVuSansMono.ttf", "Courier New.ttf"],
}


@lru_cache(maxsize=None)
def font(style, size):
    for name in FONTS[style]:
        try:
            return ImageFont.truetype(str(Path(name).expanduser()), size)
        except OSError:
            pass
    raise ValueError(f"Missing {style} font. Install DejaVu Sans and DejaVu Sans Mono.")


def fit(text, style, largest, smallest, rows, width=WIDTH):
    for size in range(largest, smallest - 1, -2):
        face = font(style, size)
        lines = []
        for paragraph in text.splitlines():
            line = ""
            for word in paragraph.split():
                longer = f"{line} {word}".strip()
                if line and face.getlength(longer) > width:
                    lines.append(line)
                    line = word
                else:
                    line = longer
            lines.append(line)
        if len(lines) <= rows and all(face.getlength(line) <= width for line in lines):
            return face, lines
    raise ValueError(f"Shorten this text for the phone layout: {text!r}")


PALETTES = {
    "ember": ("#130e11", "#4b1309", "#ff5425", "#ffbe7a"),
    "tide": ("#060b1e", "#101960", "#435bfd", "#98e8fc"),
    "iris": ("#120d21", "#3b1160", "#9d57fe", "#f7baff"),
}


@lru_cache(maxsize=3)
def backdrop(palette):
    base, low, high, edge = PALETTES[palette]
    canvas = Image.new("RGB", (W, H), base)
    try:
        import numpy as np
        y, x = np.mgrid[0:960, 0:540].astype("f") / 540
        colors = np.array([ImageColor.getrgb(c) for c in (base, low, high, edge)], dtype="f")
        rgb = np.broadcast_to(colors[0], (*x.shape, 3)).copy()
        for center, steep, hue in ((.69, .36, 1), (.78, .22, 2), (.86, .103, 3)):
            distance = (y-center-.18*np.sin(x*3.1+1.6)+.14*x) / steep
            light = np.exp(-distance**2) * (.77+.23*np.cos(x*7))
            rgb += (colors[hue]-rgb)*light[..., None]
        for j in range(3):
            d = y - (1.24-.49*x**1.5+j*.084)
            shade = np.clip(d*42,0,1)*np.exp(-np.maximum(d,0)*5)
            rgb += (colors[0]-rgb)*shade[...,None]*.82
            rgb += np.exp(-(d/.008)**2)[...,None]*colors[2]*.08
        canvas = Image.fromarray(np.clip(rgb,0,255).astype("uint8")).resize((W,H),Image.Resampling.BICUBIC)
        texture = np.random.default_rng(19).normal(0,2.4,(H,W)).astype('int16')
        canvas = Image.fromarray(np.clip(np.asarray(canvas) + texture[...,None],0,255).astype("uint8"))
    except ImportError:
        pen = ImageDraw.Draw(canvas)
        for radius, color in [(560, low), (300, high), (120, edge)]:
            pen.ellipse((-380, 892-radius, 1480, 892+radius),fill=color)
        canvas = canvas.filter(ImageFilter.GaussianBlur(130))
    return canvas


@lru_cache(maxsize=8)
def veil(upper):
    ramp = Image.new('L',(1,640))
    ramp.putdata([round(204*(i/639)**1.35) for i in range(640)])
    layer = Image.new("RGBA",(W,640),(4,6,10,0))
    if upper:
        ramp = ramp.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    layer.putalpha(ramp.resize(layer.size))
    return layer


def clamp(t):
    return min(1.,max(0.,t))


def ease(t):
    return 1 - (1-clamp(t)) ** 4


def subtitles(text):
    words = text.split()
    if not words:
        raise ValueError("Provide a caption")
    target = max(1, round(len(text)/33))
    chunks = []
    for remaining in range(target,0,-1):
        split = round(len(words)/remaining)
        for i in range(max(2,split-1), min(len(words)-1,split+1)+1):
            if remaining>1 and words[i-1].endswith((",", "?", "!", ".")):
                split = i
                break
        chunks.append(" ".join(words[:split]))
        words = words[split:]
    return [balanced(chunk, "bold", 72, 39, 2, 778) for chunk in chunks if chunk]


def balanced(text, style, largest, smallest, rows, width):
    face, lines = fit(text, style, largest, smallest, rows, width)
    if len(lines)==2 and "\n" not in text:
        words = text.split()
        candidates = [(" ".join(words[:i])," ".join(words[i:])) for i in range(1,len(words))]
        if candidates:
            lines = min(candidates, key=lambda pair: max(face.getlength(x) for x in pair))
    return face, lines


def captions(frame, chunks, fraction, upper=False, shade=True):
    if shade:
        layer=veil(upper)
        frame.paste(layer,(0,0 if upper else H-layer.height),layer)
    progress = min(.9999, fraction*1.07)*len(chunks)
    face, lines = chunks[int(progress)]
    draw=ImageDraw.Draw(frame)
    y = (350 if upper else 1548) - (len(lines)-1)*face.size*.54
    y += round(13*(1-ease((progress%1)*8)))
    for line in lines:
        draw.text((W//2,y+4),line,anchor="mm",font=face,fill="#090911",stroke_width=2,stroke_fill="#090911")
        draw.text((W//2,y),line,anchor="mm",font=face,fill="#fffdf8")
        y += face.size*1.07


def headline(frame, title, palette, time, center=381):
    draw=ImageDraw.Draw(frame)
    face, lines=balanced(title,"bold",137,64,2,782)
    y=center-(len(lines)-1)*face.size*.49
    for i, line in enumerate(lines):
        italic = i == 1
        ink=PALETTES[palette][3] if italic else "#fffaf4"
        typeface=fit(line,"italic",face.size,49,1,782)[0] if italic else face
        rise=int(55*(1-ease((time-i*.065)/.4)))
        draw.text((W//2,y+rise),line,font=typeface,anchor="mm",fill=ink)
        y+=face.size*1.02


def panel(frame, clip, y, width, angle, maxheight=822):
    scale=min(width/clip.width, maxheight/clip.height)
    w,h=round(clip.width*scale),round(clip.height*scale)
    pic = clip.resize((w,h),Image.Resampling.BICUBIC)
    margin=60
    cut = Image.new("L", (w,h))
    ImageDraw.Draw(cut).rounded_rectangle((0,0,w-1,h-1),radius=min(45,w//6,h//6),fill=255)
    shadow = Image.new("L",(w+margin*2,h+margin*2))
    shadow.paste(cut,(margin,margin+24))
    layer = Image.new("RGBA",shadow.size,(3,4,10,0))
    layer.putalpha(shadow.filter(ImageFilter.GaussianBlur(26)).point(lambda c:c*.58))
    layer.paste(pic,(margin,margin),cut)
    edge=Image.new("RGBA",layer.size)
    ImageDraw.Draw(edge).rounded_rectangle((margin,margin,margin+w-1,margin+h-1),
        radius=min(45,w//6,h//6),outline=(255,255,255,101),width=3)
    layer=Image.alpha_composite(layer,edge)
    if angle:
        layer=layer.rotate(angle,resample=Image.Resampling.BICUBIC,expand=True)
    frame.paste(layer,((W-layer.width)//2,y-layer.height//2),layer)


def stage(clip, beat, time, fraction):
    palette=beat.get("palette","ember")
    frame=backdrop(palette).copy()
    headline(frame,beat["title"],palette,time)
    settle=1-ease(time/.65)
    amount=.93+.071*ease(fraction*.86)+.08*settle
    angle=(-3.3*settle+1.6*(.45-fraction))
    panel(frame,clip,977+round(95*settle),round(860*amount),angle,round(795*amount))
    return frame


def layout(beat):
    return (balanced(beat["say"],"body",58,42,4,760),
            fit(beat["quote"],"mono",57,32,6,720) if "quote" in beat else None)


def slide(beat, clip):
    palette=beat.get("palette","tide")
    (body, lines), quote = layout(beat)
    frame=backdrop(palette).copy()
    headline(frame,beat["title"],palette,.6,415 if quote or clip else 746)
    draw=ImageDraw.Draw(frame)
    if clip:
        panel(frame,clip,952,822,0,750)
    elif quote:
        face, code=quote
        half=max(132,round(len(code)*face.size*.73)+56)
        draw.rounded_rectangle((123,950-half,W-123,950+half),46,"#101116",outline="#504e58",width=3)
        for i,line in enumerate(code):
            offset=(i-(len(code)-1)/2)*face.size*1.35
            draw.text((W//2,950+offset),line,font=face,anchor="mm",fill=PALETTES[palette][3])
    pos=1520 if quote or clip else 1145
    for i,line in enumerate(lines):
        offset=(i-(len(lines)-1)/2)*body.size*1.24
        draw.text((W//2,pos+offset),line,font=body,anchor="mm",fill="#fffdf9")
    return frame
