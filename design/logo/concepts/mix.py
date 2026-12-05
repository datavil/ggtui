LIGHT,DARK="#f7f5f0","#161513"
def mark(name,ink,blue,red,bg):
    def r(x,y,w,h,c,rx=0): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{c}"/>'
    def frame(w=8): return f'<rect x="10" y="18" width="100" height="84" rx="14" fill="none" stroke="{ink}" stroke-width="{w}"/>'
    def chevron(x,y,s,w,c): return f'<path d="M{x} {y}L{x+s} {y+s}L{x} {y+2*s}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
    def roof(x,top,w,base,c): return f'<path d="M{x} {base}V{top+w/2}L{x+w/2} {top}L{x+w} {top+w/2}V{base}Z" fill="{c}"/>'
    if name=="r1-balanced":  # the current icon, heavier and on an even grid, three bars
        return frame()+chevron(28,43,13,9,blue)+r(56,70,10,14,red,2)+r(71,56,10,28,red,2)+r(86,40,10,44,red,2)
    if name=="r2-solid":     # filled window, reads well as an app icon
        return r(6,14,108,92,ink,18)+chevron(25,43,14,10,blue)+r(55,68,11,18,bg,2)+r(72,54,11,32,blue,2)+r(89,36,11,50,red,2)
    if name=="r3-village":   # bars become the datavil pillars
        return frame()+chevron(27,34,11,9,ink)+r(24,74,24,9,ink,2)+roof(55,64,12,86,ink)+roof(71,50,12,86,blue)+roof(87,34,12,86,red)
    if name=="r4-titlebar":  # a title bar makes it unmistakably a window
        return frame()+f'<path d="M10 40H110" stroke="{ink}" stroke-width="7"/>'+"".join(f'<circle cx="{x}" cy="29" r="3.5" fill="{c}"/>' for x,c in ((24,red),(36,blue),(48,ink)))+chevron(27,57,11,9,blue)+r(60,72,11,17,red,2)+r(80,54,11,35,red,2)
    def roofs(c0,c1,c2): return roof(56,62,12,86,c0)+roof(72,48,12,86,c1)+roof(88,32,12,86,c2)
    if name=="m1-outline-roofs":   # r1 frame and prompt, r3 pillars
        return frame()+chevron(27,45,13,9,blue)+roofs(ink,blue,red)
    if name=="m2-solid-roofs":     # r2 body, r3 pillars
        return r(6,14,108,92,ink,18)+chevron(26,45,13,10,blue)+roofs(bg,blue,red)
    if name=="m3-solid-cursor":    # all of r3 on the r2 body
        return r(6,14,108,92,ink,18)+chevron(26,34,12,10,bg)+r(23,74,24,10,bg,2)+roofs(bg,blue,red)
    if name=="m4-heavy-frame":     # between outline and solid
        return r(12,20,96,80,"none",14).replace('fill="none"',f'fill="none" stroke="{ink}" stroke-width="14"')+chevron(30,46,12,10,blue)+roof(55,62,11,84,ink)+roof(69,50,11,84,blue)+roof(83,36,11,84,red)
    # r5-open: no frame, prompt and bars only
    return chevron(12,34,24,14,ink)+r(52,70,16,24,blue,3)+r(74,50,16,44,blue,3)+r(96,26,16,68,red,3)
names=["m1-outline-roofs","m2-solid-roofs","m3-solid-cursor","m4-heavy-frame"]
s=f'<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1500" font-family="Helvetica"><rect width="1500" height="1500" fill="{LIGHT}"/>'
for i,n in enumerate(names):
    y=i*300
    for suffix,x,cols in (("",0,("#1c1b19","#2485f1","#e4572e",LIGHT)),("-dark",750,(LIGHT,"#3e95fe","#f26b43",DARK))):
        m=mark(n,*cols); open(f"{n}{suffix}.svg","w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">{m}</svg>')
        s+=f'<rect x="{x}" y="{y}" width="750" height="300" fill="{cols[3]}"/><svg x="{x+70}" y="{y+50}" width="200" height="200" viewBox="0 0 120 120">{m}</svg><text x="{x+330}" y="{y+155}" font-size="82" font-weight="bold" fill="{cols[0]}">ggtui</text>'
        for j,z in enumerate((48,32,16)): s+=f'<svg x="{x+335+j*75}" y="{y+200}" width="{z}" height="{z}" viewBox="0 0 120 120">{m}</svg>'
    s+=f'<text x="18" y="{y+34}" font-size="24" fill="#1c1b19">{n}</text>'
open("mix.svg","w").write(s+"</svg>")
