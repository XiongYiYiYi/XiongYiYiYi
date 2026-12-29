"""生成 GitHub 主页的模板：像素关卡在上，终端在下，中间留给贪吃蛇

用法（在仓库根目录执行，需要 Pillow）：
    python scripts/build_assets.py

输出到 assets/ 的模板会由 GitHub Actions 里的 compose.py 与贪吃蛇合成最终图片。
"""
import base64, colorsys, io, json, math, random
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "assets"


def hx(h):
    return tuple(bytes.fromhex(h.lstrip("#"))) + (255,)


def img_tag(img, x, y, s):
    b = io.BytesIO()
    img.save(b, "PNG", optimize=True)
    uri = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
    return f'<image href="{uri}" x="{x}" y="{y}" width="{img.width * s}" height="{img.height * s}"/>'


def mix(x, y, t):
    """按比例混合两种颜色"""
    p, q = hx(x), hx(y)
    return "#" + "".join(f"{round(p[i] * (1 - t) + q[i] * t):02x}" for i in range(3))


# 深色：One Dark；浅色：Catppuccin Latte
OD = dict(bg="#282c34", bar="#21252b", s1="#2c313a", s2="#3e4451", fg="#abb2bf", cmt="#7f848e",
          red="#e06c75", org="#d19a66", yel="#e5c07b", grn="#98c379", cyn="#56b6c2", blu="#61afef", pur="#c678dd")
LT = dict(bg="#eff1f5", bar="#e6e9ef", s1="#dce0e8", s2="#ccd0da", fg="#4c4f69", cmt="#7c7f93",
          red="#d20f39", org="#fe640b", yel="#df8e1d", grn="#40a02b", cyn="#179299", blu="#1e66f5", pur="#8839ef")
PAL = {"dark": OD, "light": LT}


def luminance(h):
    v = [c / 255 for c in hx(h)[:3]]
    v = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)))
    return (y + .05) / (x + .05)


def readable(col, bg, minimum):
    """保持色相和饱和度，只调整明度来满足对比度"""
    hue, light, sat = colorsys.rgb_to_hls(*(v / 255 for v in hx(col)[:3]))
    step = -.005 if luminance(bg) > .5 else .005
    out = col
    while contrast(out, bg) < minimum and 0 < light < 1:
        light = min(1, max(0, light + step))
        out = "#" + "".join(f"{round(v * 255):02x}" for v in colorsys.hls_to_rgb(hue, light, sat))
    return out


def code_theme(p):
    bg = p["bg"]
    roles = dict(fg="fg", kw="pur", st="grn", fn="blu", bi="yel", num="org", var="red", op="cyn")
    t = {k: readable(p[v], bg, 4.2) for k, v in roles.items()}
    t["cmt"] = readable(p["cmt"], bg, 3.8)
    return t


CODE = {m: code_theme(p) for m, p in PAL.items()}


def scene(m):
    p, d = PAL[m], m == "dark"
    tone = (lambda c, t: mix(p["bg"], c, t))
    return dict(
        sky=[tone(p["blu"], t) for t in ((.04, .08, .13, .18, .24) if d else (.34, .28, .22, .16, .10))],
        far=tone(p["cyn"], .25 if d else .30), near=tone(p["grn"], .38 if d else .48),
        grass=tone(p["grn"], .75 if d else .85), grass_d=mix(tone(p["grn"], .6 if d else 1), "#000000", .2),
        dirt=tone(p["org"], .38 if d else .45), dirt_d=mix(tone(p["org"], .3 if d else .6), "#000000", .12), dirt_l=tone(p["org"], .5 if d else .3),
        gem=p["cyn"], gem_l=mix(p["cyn"], "#ffffff", .5), gem_d=mix(p["cyn"], "#000000", .3),
        panel=p["bg"], slot=p["s2"], cloud=mix(p["s2"], p["cmt"], .35) if d else "#ffffff",
        out=p["bar"] if d else p["fg"],
    )


SCENE = {m: scene(m) for m in CODE}

FONT = "'JetBrains Mono', Consolas, 'SFMono-Regular', Menlo, monospace"


def svg(W, H, label, css, body):
    # 尊重系统的减少动画设置
    reduce = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{label}">'
            f'<style>image{{image-rendering:pixelated}} text{{font-family:{FONT}}} .ui{{font-family:-apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif}} {css} {reduce}</style>{body}</svg>')


def window(W, H, mode, title, body, top=40):
    """简洁的 Mac 风格窗口"""
    p = PAL[mode]
    edge = mix(p["bg"], p["fg"], .16)
    dots = "".join(f'<circle cx="{20 + i * 20}" cy="{top / 2}" r="6" fill="{col}"/>' for i, col in enumerate((p["red"], p["yel"], p["grn"])))
    return (f'<defs><clipPath id="win"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>'
            f'<g clip-path="url(#win)"><rect width="{W}" height="{H}" fill="{p["bg"]}"/>'
            f'<rect width="{W}" height="{top}" fill="{p["bar"]}"/>'
            f'<rect y="{top - 1}" width="{W}" height="1" fill="{edge}"/>{dots}'
            f'<text class="ui" x="{W / 2}" y="{top / 2 + 4.5}" text-anchor="middle" font-size="13" font-weight="600" fill="{mix(p["fg"], p["cmt"], .4)}">{title}</text>'
            f'{body}</g>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="none" stroke="{edge}"/>')


def box(x, y, w, h, s, r=12):
    """半透明的圆角浮层"""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{s["panel"]}" style="shape-rendering:geometricPrecision" fill-opacity=".9" stroke="{s["slot"]}" stroke-opacity=".8"/>'


# 取自 Fusion Pixel 12px 的字形，许可见 licenses/
GLYPHS = json.loads((HERE / "pixel_glyphs.json").read_text(encoding="utf-8"))


def rich_text(parts):
    """按片段着色的像素文字"""
    chars = [(ch, col) for t, col in parts for ch in t]
    missing = [ch for ch, _ in chars if ch not in GLYPHS]
    if missing:
        raise SystemExit(f"pixel_glyphs.json 缺少字形: {''.join(missing)}")
    out = Image.new("RGBA", (sum(GLYPHS[ch]["w"] for ch, _ in chars) + 2, 12), (0, 0, 0, 0))
    x = 0
    for ch, col in chars:
        for y, row in enumerate(GLYPHS[ch]["rows"]):
            for dx, v in enumerate(row):
                if v == "#":
                    out.putpixel((x + dx, y), hx(col))
        x += GLYPHS[ch]["w"]
    bb = out.getbbox()
    return out.crop((bb[0], 0, bb[2], 12))


def badge(txt, fg, bg):
    """带描边的像素文字"""
    t = rich_text([(txt, fg)])
    bb = t.getbbox()
    t = t.crop(bb)
    out = Image.new("RGBA", (t.width + 2, t.height + 2), (0, 0, 0, 0))
    for y in range(t.height):
        for x in range(t.width):
            if t.getpixel((x, y))[3]:
                for dx in range(3):
                    for dy in range(3):
                        out.putpixel((x + dx, y + dy), hx(bg))
    out.alpha_composite(t, (1, 1))
    return out


def cloud(s):
    c = Image.new("RGBA", (30, 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    k = hx(s["cloud"])
    d.ellipse((2, 4, 12, 9), fill=k); d.ellipse((8, 1, 19, 9), fill=k); d.ellipse((15, 3, 27, 9), fill=k)
    d.rectangle((6, 6, 24, 9), fill=k)
    return c


# 统一时间线，所有动画都按这里的时刻推进
T = 12.0
COMMIT_AT = 0.05
START_AT = 1.0       # 提交完成，关卡开始
STOP_AT = 2.3        # 小熊跑到方块下
HIT_AT = 2.65        # 顶到方块
CATCH_AT = 3.5       # 接住掉下来的蜂蜜
GROW_AT = 3.5
GROWN_AT = 4.1       # 变大完成并继续前进
ARRIVE_AT = 9.6
FINISH_AT = 9.8
RESET_AT = 11.5

GROUND = 86 * 3
SMALL, BIG = 2, 3
BEAR_W, BEAR_H = 30, 32
BLOCK_X, BLOCK_Y, BLOCK_S = 222, 111, 36
# 记录小熊中心点的水平位置
LAND_X = 330  # 蜂蜜落下的位置，小熊走过去接住
PATH = [(0.0, -20), (STOP_AT, BLOCK_X + BLOCK_S / 2), (CATCH_AT - .5, BLOCK_X + BLOCK_S / 2), (CATCH_AT, LAND_X), (GROWN_AT, LAND_X), (ARRIVE_AT, 752)]
GEMS = [420, 530, 640]
JUMP_T, JUMP_H = 0.34, 42


def pct(t):
    return f"{t / T * 100:.3f}%"


def gem_at(gx):
    """小熊中心经过宝石的时刻"""
    (t0, x0), (t1, x1) = PATH[-2], PATH[-1]
    return t0 + (gx + 12 - x0) / (x1 - x0) * (t1 - t0)


def show(name, on, off=RESET_AT, fade=0.25, default=1):
    """让元素在 on 到 off 之间可见"""
    frames = [(0, 0)] if on > 0 else [(0, 1)]
    if on > 0:
        frames += [(on, 0), (on + fade, 1)]
    frames += [(off, 1), (off + fade, 0)]
    keys = "".join(f"{pct(t)}{{opacity:{o}}}" for t, o in frames)
    return f".{name}{{opacity:{default};animation:{name} {T}s linear infinite}}@keyframes {name}{{{keys}100%{{opacity:{frames[0][1]}}}}}"


def switch(name, spans, default=0):
    """在若干时间段内瞬间显示，其余时间隐藏"""
    keys = ["0%{opacity:0}"]
    for a, b in spans:
        keys += [f"{pct(a)}{{opacity:1}}", f"{pct(b)}{{opacity:0}}"]
    return f".{name}{{opacity:{default};animation:{name} {T}s steps(1) infinite}}@keyframes {name}{{{''.join(keys)}}}"


def sprite(rows, colors):
    """按字符画生成像素图"""
    im = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in colors:
                im.putpixel((x, y), hx(colors[ch]))
    return im


BEAR_PAL = dict(o="#4a2a1d", f="#c98a58", l="#e2aa76", d="#a86b43", c="#f8dcb8", p="#f29c9c", e="#3a2118", w="#ffffff",
                k="#f4f6f8", g="#c5ccd6", t="#8fc7c9", r="#e06c75", s="#5c4a42", q="#9fe0e6", v="#5fb3c0")


def b_col(k):
    h = BEAR_PAL.get(k, k).lstrip("#")
    return tuple(bytes.fromhex(h)) + (255,)


def b_mask(fn):
    m = Image.new("L", (BEAR_W, BEAR_H), 0)
    fn(ImageDraw.Draw(m))
    return m


def b_grow(m):
    r = m
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        s = Image.new("L", m.size, 0)
        s.paste(m, (dx, dy))
        r = ImageChops.lighter(r, s)
    return r


def b_shift(m, dx, dy):
    s = Image.new("L", m.size, 0)
    s.paste(m, (dx, dy))
    return s


def bear(pose):
    """穿白大褂、戴护目镜的 Q 版科学家小熊"""
    out = Image.new("RGBA", (BEAR_W, BEAR_H), (0, 0, 0, 0))

    def fill(m, k):
        out.paste(b_col(k), (0, 0), m)

    def part(fn, k="f", outline="o", shade=True):
        m = b_mask(fn)
        fill(b_grow(m), outline)
        fill(m, k)
        if shade:
            fill(ImageChops.subtract(m, b_shift(m, -1, -1)), "d")
            fill(ImageChops.subtract(m, b_shift(m, 1, 1)), "l")
        return m

    def px(pts, k):
        for x, y in pts:
            out.putpixel((x, y), b_col(k))

    if pose == "j":
        feet = ((7, 26, 12, 29), (17, 26, 22, 29))
        arms = ((3, 18, 8, 22), (21, 18, 26, 22))
    elif pose == "a":
        feet = ((8, 26, 13, 30), (16, 25, 21, 29))
        arms = ((6, 20, 10, 24), (19, 21, 23, 25))
    else:
        feet = ((8, 25, 13, 29), (16, 26, 21, 30))
        arms = ((6, 21, 10, 25), (19, 20, 23, 24))

    for f in feet:
        part(lambda d, f=f: d.ellipse(f, fill=255))
    coat = part(lambda d: d.rounded_rectangle((8, 17, 21, 28), 3, fill=255), "k", shade=False)
    fill(ImageChops.subtract(coat, b_shift(coat, -1, -1)), "g")
    # 衬衫、领口和口袋里的笔
    fill(b_mask(lambda d: d.polygon([(12, 21), (17, 21), (15, 25), (14, 25)], fill=255)), "t")
    px([(14, 26), (14, 27), (14, 28)], "g")
    px([(18, 24), (18, 25)], "r")
    px([(17, 26), (18, 26), (19, 26)], "g")
    px([(11, 26)], "s")
    for a in arms:
        sleeve = part(lambda d, a=a: d.ellipse(a, fill=255), "k", shade=False)
        fill(ImageChops.subtract(sleeve, b_shift(sleeve, -1, -1)), "g")
    part(lambda d: (d.ellipse((4, 1, 11, 8), fill=255), d.ellipse((18, 1, 25, 8), fill=255)))
    fill(b_mask(lambda d: (d.ellipse((6, 3, 9, 6), fill=255), d.ellipse((20, 3, 23, 6), fill=255))), "d")
    part(lambda d: d.ellipse((3, 4, 26, 21), fill=255))
    # 头顶一撮乱毛
    part(lambda d: (d.rectangle((10, 3, 19, 5), fill=255), d.rectangle((10, 2, 12, 3), fill=255), d.rectangle((14, 1, 15, 3), fill=255), d.rectangle((17, 2, 19, 3), fill=255)), "l", shade=False)
    # 推到额头上的护目镜
    fill(b_mask(lambda d: d.rectangle((5, 7, 24, 8), fill=255)), "s")
    for gx in (8, 16):
        part(lambda d, gx=gx: d.rounded_rectangle((gx, 5, gx + 5, 9), 1, fill=255), "q", shade=False)
        px([(gx + 1, 6), (gx + 2, 6), (gx + 1, 7)], "w")
        px([(gx + 3, 8), (gx + 4, 8), (gx + 4, 7)], "v")
    fill(b_mask(lambda d: d.rounded_rectangle((11, 14, 18, 19), 2, fill=255)), "c")
    for ex in (8, 20):
        px([(ex + 1, 12), (ex, 13), (ex + 1, 13), (ex, 14), (ex + 1, 14)], "e")
        px([(ex, 12)], "w")
    px([(x, 14) for x in (13, 14, 15, 16)] + [(14, 15), (15, 15)], "e")
    px([(14, 16), (15, 16), (13, 17), (16, 17)], "d")
    px([(6, 16), (7, 16), (8, 16), (21, 16), (22, 16), (23, 16)], "p")
    return out


def honey(s):
    return sprite([
        "..oooooo..",
        ".owwwwwwo.",
        ".oooooooo.",
        ".oyyyyyyo.",
        "oyylyyyyyo",
        "oylyyyyyyo",
        "oyyyyyyydo",
        ".oyyyyddo.",
        "..oooooo..",
    ], dict(o=s["out"], w="#fff4dc", y="#f2b134", l="#ffe08a", d="#d08a1c"))


def backdrop(s, mode):
    dark = mode == "dark"
    W, H = 294, 100
    im = Image.new("RGBA", (W, H), hx(s["sky"][-1]))
    d = ImageDraw.Draw(im)
    rnd = random.Random(5)
    for i, c in enumerate(s["sky"]):
        d.rectangle((0, i * 13, W, i * 13 + 13), fill=hx(c))
        if i:
            for x in range(0, W, 2):
                im.putpixel((x, i * 13 - 1), hx(c))
    if dark:
        for _ in range(45):
            im.putpixel((rnd.randrange(W), rnd.randrange(0, 55)), hx(rnd.choice([OD["cmt"], OD["fg"], OD["yel"]])))
    for base, amp, f, ph, c in ((62, 12, .035, .5, s["far"]), (72, 8, .06, 2.0, s["near"])):
        for x in range(W):
            y = int(base - amp * abs(math.sin(x * f + ph)))
            d.line((x, y, x, 90), fill=hx(c))
    top = 86
    d.rectangle((0, top, W, H), fill=hx(s["dirt"]))
    for row, y in enumerate(range(top + 4, H, 5)):
        d.line((0, y, W, y), fill=hx(s["dirt_d"]))
        for x in range((row % 2) * 6, W, 12):
            d.line((x, y, x, min(H - 1, y + 4)), fill=hx(s["dirt_d"]))
            d.point((x + 1, y + 1), fill=hx(s["dirt_l"]))
    d.rectangle((0, top, W, top + 2), fill=hx(s["grass"]))
    d.line((0, top + 3, W, top + 3), fill=hx(s["grass_d"]))
    for x in range(0, W, 4):
        d.point((x + rnd.randrange(3), top + 3), fill=hx(s["grass"]))
    return im


def block(fill, out, mark=None):
    """12x12 的方块"""
    im = Image.new("RGBA", (12, 12), hx(out))
    d = ImageDraw.Draw(im)
    d.rectangle((1, 1, 10, 10), fill=hx(fill))
    d.line((1, 1, 10, 1), fill=hx(mix(fill, "#ffffff", .35)))
    d.line((1, 1, 1, 10), fill=hx(mix(fill, "#ffffff", .35)))
    d.line((10, 2, 10, 10), fill=hx(mix(fill, "#000000", .25)))
    d.line((2, 10, 10, 10), fill=hx(mix(fill, "#000000", .25)))
    if mark:
        for x, y in ((5, 3), (6, 3), (5, 4), (6, 4), (5, 5), (6, 5), (5, 6), (6, 6), (5, 8), (6, 8)):
            im.putpixel((x, y), hx(mark))
    return im


def gem(s):
    return sprite([
        "...oo...",
        "..ollo..",
        ".ollmmo.",
        "ollmmmdo",
        "olmmmmdo",
        ".ommmdo.",
        ".ommmdo.",
        "..omdo..",
        "...oo...",
    ], dict(o=s["out"], l=s["gem_l"], m=s["gem"], d=s["gem_d"]))


def bush(s):
    im = Image.new("RGBA", (24, 9), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = hx(s["grass"])
    d.ellipse((1, 3, 10, 12), fill=k); d.ellipse((6, 0, 17, 11), fill=k); d.ellipse((13, 2, 22, 11), fill=k)
    d.rectangle((3, 7, 20, 8), fill=hx(s["grass_d"]))
    return im


def goal(pal):
    im = Image.new("RGBA", (6, 42), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((2, 3, 3, 39), fill=hx(pal["cmt"]))
    d.rectangle((1, 0, 4, 2), fill=hx(pal["yel"]))
    d.rectangle((0, 38, 5, 41), fill=hx(pal["cmt"]))
    return im


def flag(pal):
    im = Image.new("RGBA", (12, 9), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(0, 0), (11, 4), (0, 8)], fill=hx(pal["red"]))
    d.line((0, 0, 11, 4), fill=hx(mix(pal["red"], "#ffffff", .3)))
    return im


def world(mode, css):
    s, c, pal = SCENE[mode], CODE[mode], PAL[mode]
    p = [img_tag(backdrop(s, mode), 0, 0, 3).replace('width="882"', 'width="880" preserveAspectRatio="none"')]
    cl = cloud(s)
    p.append(f'<g class="cloud">{img_tag(cl, 48, 105, 3)}{img_tag(cl.resize((18, 6), Image.NEAREST), 560, 36, 3)}</g>')
    b = bush(s)
    for x in (90, 450, 675):
        p.append(img_tag(b, x, GROUND - 27, 3))

    g = rich_text([("Hello", c["fn"]), ("，", c["op"]), ("我是", c["kw"]), (" ", c["fg"]), ("XiongYiYiYi", c["st"])])
    p.append(box(21, 18, g.width * 3 + 42, 60, s))
    p.append(img_tag(g, 42, 30, 3))

    # 终点旗帜在抵达后升起
    gx = 819
    p.append(img_tag(goal(pal), gx, GROUND - 126, 3))
    css.append(f".flag{{animation:flag {T}s ease-out infinite}}@keyframes flag{{0%,{pct(FINISH_AT)}{{transform:translateY(78px);opacity:1}}{pct(FINISH_AT + .8)},{pct(RESET_AT)}{{transform:translateY(0);opacity:1}}"
               f"{pct(RESET_AT + .3)}{{transform:translateY(0);opacity:0}}{pct(RESET_AT + .31)}{{transform:translateY(78px);opacity:0}}100%{{transform:translateY(78px);opacity:1}}}}")
    p.append(f'<g transform="translate({gx + 12} {GROUND - 117})"><g class="flag">{img_tag(flag(pal), 0, 0, 3)}</g></g>')

    # 蜂蜜从方块顶部冒出，弹到右侧落地，小熊走过去接住
    hn = honey(s)
    dx = LAND_X - (BLOCK_X + BLOCK_S / 2)
    ground_dy = GROUND - 9 * 3 - BLOCK_Y
    css.append(f".honey{{opacity:0;animation:honey {T}s linear infinite}}@keyframes honey{{0%,{pct(HIT_AT)}{{opacity:0;transform:translate(0,4px)}}"
               f"{pct(HIT_AT + .02)}{{opacity:1;transform:translate(0,4px);animation-timing-function:ease-out}}"
               f"{pct(HIT_AT + .25)}{{opacity:1;transform:translate({dx / 2}px,-24px);animation-timing-function:ease-in}}"
               f"{pct(CATCH_AT - .1)}{{opacity:1;transform:translate({dx}px,{ground_dy}px)}}"
               f"{pct(CATCH_AT)}{{opacity:1;transform:translate({dx}px,{ground_dy}px)}}{pct(CATCH_AT + .01)},100%{{opacity:0;transform:translate({dx}px,{ground_dy}px)}}}}")
    p.append(f'<g transform="translate({BLOCK_X + 3} {BLOCK_Y})"><g class="honey">{img_tag(hn, 0, 0, 3)}</g></g>')

    active = block(pal["yel"], s["out"], "#ffffff")
    used = block(pal["cmt"], s["out"])
    css.append(show("used", HIT_AT, RESET_AT + .2, 0.02, 0))
    css.append(f".bump{{animation:bump {T}s ease-out infinite}}@keyframes bump{{0%,{pct(HIT_AT)}{{transform:translateY(0)}}{pct(HIT_AT + .1)}{{transform:translateY(-9px)}}{pct(HIT_AT + .25)},100%{{transform:translateY(0)}}}}")
    p.append(f'<g transform="translate({BLOCK_X} {BLOCK_Y})"><g class="bump">{img_tag(active, 0, 0, 3)}<g class="used">{img_tag(used, 0, 0, 3)}</g></g></g>')

    gm = gem(s)
    plus = badge("+1", c["op"], s["panel"])
    hx0, hy0 = 730, 18
    p.append(box(hx0, hy0, 129, 60, s))
    pops = []
    gem_y = GROUND - BEAR_H * BIG - JUMP_H + 12
    for i, x in enumerate(GEMS):
        at = gem_at(x)
        css.append(show(f"gem{i}", START_AT + i * 0.1, at, 0.15))
        p.append(f'<g transform="translate({x} {gem_y})"><g class="gem{i}"><g class="bob" style="animation-delay:-{i * .3}s">{img_tag(gm, 0, 0, 3)}</g></g></g>')
        css.append(f'.pp{i}{{opacity:0;animation:pp{i} {T}s ease-out infinite}}@keyframes pp{i}{{0%,{pct(at)}{{opacity:0;transform:translateY(0)}}'
                   f'{pct(at + .1)}{{opacity:1;transform:translateY(0)}}{pct(at + .8)},100%{{opacity:0;transform:translateY(-18px)}}}}')
        pops.append(f'<g transform="translate({x + 12 - plus.width * 3 // 2} {gem_y - 30})"><g class="pp{i}">{img_tag(plus, 0, 0, 3)}</g></g>')
        sx = hx0 + 10 + i * 37
        p.append(f'<rect x="{sx}" y="{hy0 + 9}" width="35" height="42" rx="8" fill="{s["slot"]}" fill-opacity=".55" style="shape-rendering:geometricPrecision"/>')
        css.append(show(f"bag{i}", at, RESET_AT, 0.12, 0))
        p.append(f'<g class="bag{i}">{img_tag(gm, sx + 6, hy0 + 16, 3)}</g>')

    # 跳跃：每次跳跃的起点、顶点和高度
    hit_h = GROUND - BEAR_H * SMALL - (BLOCK_Y + BLOCK_S)
    jumps = [(STOP_AT, HIT_AT, hit_h, HIT_AT + 0.32)]
    jumps += [(gem_at(x) - JUMP_T, gem_at(x), JUMP_H, gem_at(x) + JUMP_T) for x in GEMS]
    jumps += [(FINISH_AT + k * .6, FINISH_AT + k * .6 + .25, 22, FINISH_AT + k * .6 + .5) for k in range(3)]
    keys = ["0%{transform:translateY(0)}"]
    for t0, t1, h, t2 in jumps:
        keys += [f"{pct(t0)}{{transform:translateY(0);animation-timing-function:cubic-bezier(.3,.7,.5,1)}}",
                 f"{pct(t1)}{{transform:translateY(-{h}px);animation-timing-function:cubic-bezier(.5,0,.7,.3)}}",
                 f"{pct(t2)}{{transform:translateY(0)}}"]
    keys.append("100%{transform:translateY(0)}")

    # 变大时在小、大两个尺寸之间闪几下
    fps = 12

    def size_at(k):
        start, stop = round(GROW_AT * fps), round(GROWN_AT * fps)
        if k < start:
            return SMALL
        if k >= stop:
            return BIG
        return BIG if ((k - start) // 2) % 2 == 0 else SMALL

    frames = {}
    for k in range(round(T * fps)):
        t = k / fps
        if any(t0 <= t < t2 for t0, _, _, t2 in jumps):
            pose = "j"
        elif any(t0 <= t < t1 and x0 != x1 for (t0, x0), (t1, x1) in zip(PATH, PATH[1:])):
            pose = "ab"[(k // 2) % 2]
        else:
            pose = "b"
        key = (size_at(k), pose)
        spans = frames.setdefault(key, [])
        if spans and abs(spans[-1][1] - t) < 1e-6:
            spans[-1][1] = t + 1 / fps
        else:
            spans.append([t, t + 1 / fps])
    poses = []
    for (size, pose), spans in frames.items():
        name = f"bear{size}{pose}"
        css.append(switch(name, spans, 1 if (size, pose) == (SMALL, "b") else 0))
        lift = -size if pose == "a" else 0  # 跑步时身体有轻微起伏
        poses.append(f'<g class="{name}">{img_tag(bear(pose), -BEAR_W * size // 2, -BEAR_H * size + lift, size)}</g>')
    p.append(f'<g transform="translate(0 {GROUND})"><g class="run"><g class="jump">{"".join(poses)}</g></g></g>')

    path = "".join(f"{pct(t)}{{transform:translateX({x}px)}}" for t, x in PATH)
    css.append(f"""
    .run{{transform:translateX(60px);animation:run {T}s linear infinite}}
    @keyframes run{{{path}100%{{transform:translateX({PATH[-1][1]}px)}}}}
    .bearfade{{animation:bearfade {T}s linear infinite}}
    @keyframes bearfade{{0%,{pct(RESET_AT)}{{opacity:1}}100%{{opacity:0}}}}
    .jump{{animation:jump {T}s linear infinite}} @keyframes jump{{{''.join(keys)}}}
    .bob{{animation:bob 1.2s ease-in-out infinite alternate}} @keyframes bob{{from{{transform:translateY(0)}}to{{transform:translateY(-5px)}}}}
    .cloud{{animation:drift 16s ease-in-out infinite alternate}} @keyframes drift{{from{{transform:translateX(-24px)}}to{{transform:translateX(24px)}}}}""")
    p[-1] = f'<g class="bearfade">{p[-1]}</g>'
    return "".join(p + pops)


def terminal(mode, css, defs):
    s, c, pal = SCENE[mode], CODE[mode], PAL[mode]
    p = []
    fs, cw, x0 = 17, 10, 28
    cmd = [("kw", "$ "), ("fn", "git"), ("fg", " commit "), ("num", "-m "), ("st", '"start level"')]
    n = sum(len(t) for _, t in cmd)
    y = 62

    def line(parts, yy, cls="", extra=""):
        k = sum(len(t) for _, t in parts)
        body = "".join(f'<tspan fill="{c[r]}">{t}</tspan>' for r, t in parts)
        attr = f' class="{cls}"' if cls else ""
        return f'<text{attr} xml:space="preserve" x="{x0}" y="{yy}" font-size="{fs}" textLength="{k * cw}" lengthAdjust="spacingAndGlyphs"{extra}>{body}</text>'

    p.append(line(cmd[:1], y))
    step = (START_AT - 0.15 - COMMIT_AT) / (n - 2)
    widths = "".join(f"{pct(COMMIT_AT + (k - 2) * step)}{{width:{k * cw}px}}" for k in range(3, n))
    defs.append(f'<clipPath id="typing"><rect class="typing" x="{x0}" y="{y - 22}" width="{n * cw + 4}" height="30"/></clipPath>')
    css.append(f".typing{{animation:typing {T}s steps(1) infinite}}@keyframes typing{{0%{{width:{2 * cw}px}}{widths}"
               f"{pct(COMMIT_AT + (n - 2) * step)}{{width:{n * cw + 4}px}}{pct(RESET_AT)}{{width:{2 * cw}px}}}}")
    p.append(line(cmd, y, extra=' clip-path="url(#typing)"'))

    # 每一条输出都对应关卡里正在发生的事
    events = [
        (START_AT, [("cmt", "[main] "), ("st", "level loaded")]),
        (CATCH_AT, [("cmt", "[game] "), ("num", "honey caught: size up")]),
        (FINISH_AT, [("cmt", "[game] "), ("bi", f"level clear with {len(GEMS)}/{len(GEMS)} gems")]),
    ]
    for i, (t, parts) in enumerate(events):
        css.append(show(f"out{i}", t))
        p.append(line(parts, y + 30 * (i + 1), f"out{i}"))
    end_y = y + 30 * (len(events) + 1)
    idle = FINISH_AT + 0.3
    css.append(show("idle", idle, RESET_AT, 0.05))
    p.append(line([("kw", "$ ")], end_y, "idle"))
    gap = 2
    pos = [(0, x0 + 2 * cw, y - 15)] + [(COMMIT_AT + (k - 2) * step, x0 + k * cw + gap, y - 15) for k in range(3, n + 1)]
    pos += [(idle, x0 + 2 * cw, end_y - 15), (RESET_AT, x0 + 2 * cw, y - 15)]
    css.append(f".curpos{{transform:translate({x0 + 2 * cw}px,{end_y - 15}px);animation:curpos {T}s steps(1) infinite}}@keyframes curpos{{"
               + "".join(f"{pct(t)}{{transform:translate({x}px,{yy}px)}}" for t, x, yy in pos) + "}")
    p.append(f'<g class="curpos"><rect class="cursor" width="8" height="19" rx="1.5" fill="{c["fg"]}"/></g>')
    css.append(".cursor{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}")

    # 右侧进度与关卡同步
    cx, cy, cwid = 556, 42, 296
    edge = mix(pal["bg"], pal["fg"], .1)
    p.append(f'<rect x="{cx}" y="{cy}" width="{cwid}" height="146" rx="12" fill="{pal["bar"]}" stroke="{edge}"/>')
    ex, bw = cx + 22, cwid - 44
    p.append(img_tag(gem(s), ex, cy + 17, 3))
    p.append(f'<text class="ui" x="{ex + 34}" y="{cy + 38}" font-size="18" font-weight="600" fill="{c["fg"]}">Gems</text>')
    times = [gem_at(x) for x in GEMS]
    total = len(GEMS)
    bounds = [0] + times + [RESET_AT]
    for i in range(total + 1):
        css.append(switch(f"cnt{i}", [(bounds[i], bounds[i + 1])] + ([(RESET_AT, T)] if i == 0 else []), 1 if i == 0 else 0))
        p.append(f'<text class="ui cnt{i}" x="{ex + bw}" y="{cy + 38}" text-anchor="end" font-size="17" font-weight="600" fill="{c["num"] if i < total else c["st"]}">{i} / {total}</text>')
    seg = bw / total
    p.append(f'<rect x="{ex}" y="{cy + 66}" width="{bw}" height="10" rx="5" fill="{s["slot"]}"/>')
    keys = f"0%,{pct(times[0])}{{width:0px;opacity:0}}"
    for i, t in enumerate(times):
        keys += f"{pct(t)}{{width:{seg * i:.1f}px;opacity:1}}{pct(t + .3)}{{width:{seg * (i + 1):.1f}px;opacity:1}}"
    keys += f"{pct(RESET_AT)}{{width:{bw}px;opacity:1}}{pct(RESET_AT + .01)},100%{{width:0px;opacity:0}}"
    css.append(f".prog{{width:0px;animation:prog {T}s linear infinite}}@keyframes prog{{{keys}}}")
    p.append(f'<rect class="prog" x="{ex}" y="{cy + 66}" width="0" height="10" rx="5" fill="{pal["grn"]}"/>')
    status = [
        (0, START_AT, "Loading level", "cmt"),
        (START_AT, GROW_AT, "Looking for power-up", "cmt"),
        (GROW_AT, GROWN_AT, "Powering up", "cmt"),
        (GROWN_AT, gem_at(GEMS[-1]), "Collecting gems", "cmt"),
        (gem_at(GEMS[-1]), FINISH_AT, "Heading to the flag", "cmt"),
        (FINISH_AT, RESET_AT, "Level cleared", "st"),
    ]
    for i, (a, b, txt, r) in enumerate(status):
        spans = [(a, b)] + ([(RESET_AT, T)] if i == 0 else [])
        css.append(switch(f"stt{i}", spans, 1 if i == 0 else 0))
        p.append(f'<text class="ui stt{i}" x="{ex}" y="{cy + 114}" font-size="15" fill="{c[r]}">{txt}</text>')
    return "".join(p)


def section(mode, y, title, right=""):
    """分区标题"""
    p, c = PAL[mode], CODE[mode]
    out = (f'<rect y="{y}" width="880" height="1" fill="{mix(p["bg"], p["fg"], .12)}"/>'
           f'<text class="ui" x="28" y="{y + 28}" font-size="14" font-weight="600" fill="{c["cmt"]}">{title}</text>')
    if right:
        out += f'<text class="ui" x="852" y="{y + 28}" text-anchor="end" font-size="13" fill="{c["cmt"]}">{right}</text>'
    return out


def build(mode):
    css, defs = [], []
    scene_h, top = 300, 40
    body = f'<g transform="translate(0 {top})" style="shape-rendering:crispEdges">{world(mode, css)}</g>'
    mid = top + scene_h
    body += section(mode, mid, "Contributions", "Last 12 months")
    body += "<!--SNAKE-->"
    # 终端放在贪吃蛇下方，由 compose.py 替换偏移
    body += f'<g transform="translate(0 __TERM_Y__)">{section(mode, 0, "Terminal")}{terminal(mode, css, defs)}</g>'
    c = CODE[mode]
    motto = (f'<text xml:space="preserve" x="440" y="__MOTTO_Y__" text-anchor="middle" font-size="16" font-weight="700">'
             f'<tspan fill="{c["bi"]}">Level up</tspan><tspan fill="{c["op"]}">, </tspan><tspan fill="{c["num"]}">one</tspan>'
             f'<tspan fill="{c["fg"]}"> </tspan><tspan fill="{c["fn"]}">commit</tspan><tspan fill="{c["fg"]}"> at a time.</tspan></text>')
    body += f'<rect y="__BAR_Y__" width="880" height="44" fill="{PAL[mode]["bar"]}"/>' + motto
    win = window(880, 9999, mode, "XiongYiYiYi", f'<defs>{"".join(defs)}</defs>{body}', top=top)
    win = win.replace('height="9999"', 'height="__H__"').replace('height="9998"', 'height="__H1__"')
    out = svg(880, 9999, "Hello，我是 XiongYiYiYi. Level up, one commit at a time.", "".join(css), win)
    out = out.replace('height="9999" viewBox="0 0 880 9999"', 'height="__H__" viewBox="0 0 880 __H__"', 1)
    return out.replace("<svg ", f'<svg data-mid="{mid}" ', 1)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for mode in ("light", "dark"):
        (OUT / f"template-{mode}.svg").write_text(build(mode), encoding="utf-8")
