import math, random
INK,BLUE,RED,RUST,BG="#1c1b19","#2485f1","#e4572e","#b7410e","#f7f5f0"
def r(x,y,w,h,c,rx=0): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{c}"/>'
def dot(x,y,s,c): return f'<circle cx="{x}" cy="{y}" r="{s}" fill="{c}"/>'
def line(d,c,w): return f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
# A: ggrust's hexagon holding a prompt and cursor
hexa=(f'<polygon points="60,10 103.3,35 103.3,85 60,110 16.7,85 16.7,35" fill="none" stroke="{RUST}" stroke-width="7" stroke-linejoin="round"/>'
      +line("M36 44L54 60L36 76",INK,10)+r(60,71,26,10,RUST))
# B: the workspace itself: console pane left, plot pane right
panes=(r(8,18,104,84,INK,10)+r(16,28,40,64,BG,3)+r(64,28,40,64,BG,3)+line("M24 40L32 47L24 54",INK,5)+r(24,64,24,5,INK)+r(24,76,16,5,INK)
       +dot(73,80,5,BLUE)+dot(82,68,5,BLUE)+dot(88,56,5,RED)+dot(96,42,5,RED))
# C: a prompt whose output is a scatter rising off the cursor
prompt=line("M16 34L48 60L16 86",INK,14)+r(54,82,52,13,INK)+dot(69,60,7,BLUE)+dot(85,44,9,BLUE)+dot(101,22,11,RED)
# D: a plot drawn in terminal character cells
heights=(1,2,2,4,5)
cells="".join(r(12+i*20,88-k*18,16,14,RED if k==h-1 else (BLUE if i%2 else INK)) for i,h in enumerate(heights) for k in range(h))
V={"a-hex-prompt":hexa,"b-panes":panes,"c-prompt-scatter":prompt,"d-cells":cells}
s=f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="1200" font-family="Helvetica" fill="{INK}"><rect width="1200" height="1200" fill="{BG}"/>'
for i,(n,b) in enumerate(V.items()):
    open(n+".svg","w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">{b}</svg>')
    x,y=(i%2)*600+180,(i//2)*600
    s+=f'<svg x="{x}" y="{y+60}" width="240" height="240" viewBox="0 0 120 120">{b}</svg><text x="{x+120}" y="{y+350}" text-anchor="middle" font-size="22">{n[0].upper()}</text><text x="{x+120}" y="{y+410}" text-anchor="middle" font-size="42" font-weight="bold">ggtui</text>'
    for k,z in enumerate((48,32,16)): s+=f'<svg x="{x+50+k*68}" y="{y+450}" width="{z}" height="{z}" viewBox="0 0 120 120">{b}</svg>'
open("sheet.svg","w").write(s+"</svg>")
