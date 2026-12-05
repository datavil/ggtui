STYLE = ("<style>.ink{fill:#1c1b19}.line{stroke:#1c1b19}.paper{fill:#f7f5f0}.knock{stroke:#f7f5f0}.py{fill:#0161bd}.accent{fill:#ef6505}"
         "@media (prefers-color-scheme: dark){.ink{fill:#f7f5f0}.line{stroke:#f7f5f0}.paper{fill:#161513}.knock{stroke:#161513}"
         ".py{fill:#047df1}.accent{fill:#ff772f}}</style>")
THEMES = {"": None, "-light": ("#1c1b19", "#f7f5f0", "#0161bd", "#ef6505"), "-dark": ("#f7f5f0", "#161513", "#047df1", "#ff772f")}

def rect(x, y, width, height, name, radius):
    return f'<rect class="{name}" x="{x}" y="{y:.2f}" width="{width}" height="{height:.2f}" rx="{radius}"/>'

# one grid: the prompt's top matches the tallest bar, the cursor sits on the bar baseline
TOP, BASE = 32, 88
MARK = (rect(6, 14, 108, 92, "ink", 18)
        + f'<path class="knock" d="M25 {TOP + 6}L38 {TOP + 19}L25 {TOP + 32}" fill="none" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>'
        + rect(19.5, BASE - 11, 27, 11, "paper", 2.5)
        + "".join(rect(57 + i * 16, BASE - (BASE - TOP) * share, 12, (BASE - TOP) * share, name, 2.5)
                  for i, (share, name) in enumerate(((0.4, "paper"), (0.68, "py"), (1.0, "accent")))))

# monoline lowercase, same construction as the framex and cellestial wordmarks
def g(x):
    return f"M{x+34} 45H{x+20}Q{x} 45 {x} 63Q{x} 81 {x+20} 81H{x+34}M{x+34} 40V94Q{x+34} 108 {x+18} 108H{x+5}"
LETTERS = (g(8) + g(61)
           + "M125 24V72Q125 85 140 85M114 45H142"          # t
           + "M157 40V70Q157 85 174 85Q191 85 191 70M191 40V90"  # u
           + "M213 40V90M213 20V31")                          # i
WORD = f'<path class="line" d="{LETTERS}" fill="none" stroke-width="11" stroke-linejoin="round"/>'

def write(name, box, body):
    for suffix, colors in THEMES.items():
        text = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" role="img" aria-label="ggtui">{STYLE}{body}</svg>'
        if colors:
            ink, paper, py, accent = colors
            text = text.replace(STYLE, "")
            for old, new in (('class="ink"', f'fill="{ink}"'), ('class="paper"', f'fill="{paper}"'), ('class="py"', f'fill="{py}"'),
                             ('class="accent"', f'fill="{accent}"'), ('class="line"', f'stroke="{ink}"'), ('class="knock"', f'stroke="{paper}"')):
                text = text.replace(old, new)
        open(f"{name}{suffix}.svg", "w").write(text)

write("ggtui-mark", "6 14 108 92", MARK)
write("ggtui-favicon", "6 6 108 108", MARK)
write("ggtui-logo", "0 0 345 120", f'<g>{MARK}</g><g transform="translate(135 5) scale(0.86)">{WORD}</g>')

sheet = '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000"><rect width="1000" height="500" fill="#f7f5f0"/><rect y="500" width="1000" height="500" fill="#161513"/>'
for y, theme in ((0, "-light"), (500, "-dark")):
    for name, x, top, w, h in (("ggtui-logo", 70, 40, 840, 288), ("ggtui-mark", 70, 350, 130, 111),
                               ("ggtui-favicon", 280, 370, 64, 64), ("ggtui-favicon", 390, 386, 32, 32), ("ggtui-favicon", 480, 394, 16, 16)):
        sheet += open(f"{name}{theme}.svg").read().replace("<svg ", f'<svg x="{x}" y="{y + top}" width="{w}" height="{h}" ', 1)
open("preview.svg", "w").write(sheet + "</svg>")
