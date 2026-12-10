# 紀念碑谷風格（原創）場景產生器：等角投影 3D → SVG
import math, random, re, sys

C = math.cos(math.pi / 6)
S = 0.5

def hx(c):
    c = c.lstrip('#'); return [int(c[i:i+2], 16) for i in (0, 2, 4)]
def tohex(r):
    return '#' + ''.join(f'{max(0,min(255,int(round(v)))):02x}' for v in r)
def shade(c, f):
    """f>0 變亮（往白），f<0 變暗（往黑）"""
    r = hx(c)
    if f >= 0: return tohex([v + (255 - v) * f for v in r])
    return tohex([v * (1 + f) for v in r])
def mat(base, top=0.22, left=0.0, right=-0.22):
    return (shade(base, top), shade(base, left), shade(base, right))

def f1(v): return f'{v:.1f}'

class Scene:
    def __init__(self, ox, oy, k=1.0, uid='s'):
        self.ox, self.oy, self.k, self.uid = ox, oy, k, uid
        self.out = []; self.defs = []; self.gid = 0
    # 投影
    def p(self, X, Y, Z):
        return (self.ox + (X - Y) * C * self.k, self.oy + ((X + Y) * S - Z) * self.k)
    def add(self, s): self.out.append(s)
    def pts(self, P): return ' '.join(f'{f1(x)},{f1(y)}' for x, y in P)
    def poly3(self, Q, fill, extra=''):
        self.add(f'<polygon points="{self.pts([self.p(*q) for q in Q])}" fill="{fill}" {extra}/>')
    def poly2(self, P, fill, extra=''):
        self.add(f'<polygon points="{self.pts(P)}" fill="{fill}" {extra}/>')
    # 漸層
    def lin(self, stops, x2=1, y2=0):
        self.gid += 1; i = f'{self.uid}g{self.gid}'
        st = ''.join(f'<stop offset="{o}" stop-color="{c}"' + (f' stop-opacity="{a}"' if a is not None else '') + '/>' for o, c, a in [(s + (None,))[:3] for s in stops])
        self.defs.append(f'<linearGradient id="{i}" x1="0" y1="0" x2="{x2}" y2="{y2}">{st}</linearGradient>')
        return f'url(#{i})'
    def rad(self, stops, cx=.35, cy=.3, r=.8):
        self.gid += 1; i = f'{self.uid}g{self.gid}'
        st = ''.join(f'<stop offset="{o}" stop-color="{c}"' + (f' stop-opacity="{a}"' if a is not None else '') + '/>' for o, c, a in [(s + (None,))[:3] for s in stops])
        self.defs.append(f'<radialGradient id="{i}" cx="{cx}" cy="{cy}" r="{r}">{st}</radialGradient>')
        return f'url(#{i})'

    # ── 基本形體 ──
    def box(self, x, y, z, w, d, h, m, top=True):
        t, l, r = m
        self.poly3([(x, y+d, z), (x+w, y+d, z), (x+w, y+d, z+h), (x, y+d, z+h)], l)
        self.poly3([(x+w, y, z), (x+w, y+d, z), (x+w, y+d, z+h), (x+w, y, z+h)], r)
        if top: self.poly3([(x, y, z+h), (x+w, y, z+h), (x+w, y+d, z+h), (x, y+d, z+h)], t)
    def rock(self, x, y, z, w, d, h, m, seed=1, j=3):
        """低多邊形岩塊：頂面四片、側面各兩片，略有起伏"""
        rnd = random.Random(seed)
        t, l, r = m
        dz = [rnd.uniform(-j, j) for _ in range(4)]
        A = (x, y, z+h+dz[0]); B = (x+w, y, z+h+dz[1]); Cc = (x+w, y+d, z+h+dz[2]); D = (x, y+d, z+h+dz[3])
        M = (x + w/2 + rnd.uniform(-w*.15, w*.15), y + d/2 + rnd.uniform(-d*.15, d*.15), z + h + rnd.uniform(0, j*1.3))
        # 左面（y+d）
        b0, b1 = (x, y+d, z), (x+w, y+d, z)
        mid = (x + w*rnd.uniform(.35, .65), y+d, z + h*rnd.uniform(.3, .6))
        self.poly3([b0, b1, mid], shade(l, -.04)); self.poly3([b0, mid, D], shade(l, .05)); self.poly3([b1, Cc, D, mid], l)
        # 右面（x+w）
        c0, c1 = (x+w, y, z), (x+w, y+d, z)
        mid2 = (x+w, y + d*rnd.uniform(.35, .65), z + h*rnd.uniform(.3, .6))
        self.poly3([c0, c1, mid2], shade(r, -.05)); self.poly3([c0, mid2, B], shade(r, .04)); self.poly3([c1, Cc, B, mid2], r)
        # 頂面
        self.poly3([A, B, M], shade(t, -.05)); self.poly3([B, Cc, M], shade(t, -.1))
        self.poly3([Cc, D, M], t); self.poly3([D, A, M], shade(t, .06))
    def pyramid(self, x, y, z, w, d, hh, m):
        t, l, r = m
        ap = (x + w/2, y + d/2, z + hh)
        self.poly3([(x, y+d, z), (x+w, y+d, z), ap], l)
        self.poly3([(x+w, y, z), (x+w, y+d, z), ap], r)
    # 面上的開口：face='L'（y+d 面，u 沿 x）或 'R'（x+w 面，u 沿 y）
    def _fp(self, face, bx, u, v):
        x, y, z, w, d = bx
        return (x + u, y + d, z + v) if face == 'L' else (x + w, y + u, z + v)
    def arch(self, bx, face, u0, aw, v0, ah, fill, inner=None, seg=10):
        r = aw / 2; cu = u0 + r; cv = v0 + ah - r
        Q = [(u0, v0), (u0 + aw, v0), (u0 + aw, cv)]
        for i in range(1, seg):
            a = math.pi * i / seg
            Q.append((cu + r * math.cos(a), cv + r * math.sin(a)))
        Q.append((u0, cv))
        self.poly3([self._fp(face, bx, u, v) for u, v in Q], fill)
        if inner:  # 內側陰影，製造深度
            Q2 = [(u0, v0), (u0 + aw*.28, v0), (u0 + aw*.28, cv + r*.85), (u0, cv)]
            self.poly3([self._fp(face, bx, u, v) for u, v in Q2], inner)
    def rectf(self, bx, face, u0, uw, v0, vh, fill):
        Q = [(u0, v0), (u0+uw, v0), (u0+uw, v0+vh), (u0, v0+vh)]
        self.poly3([self._fp(face, bx, u, v) for u, v in Q], fill)
    def ringf(self, bx, face, cu, cv, rr, fill, sw=1.6, spokes=6):
        P = [self.p(*self._fp(face, bx, cu + rr*math.cos(2*math.pi*i/36), cv + rr*math.sin(2*math.pi*i/36))) for i in range(36)]
        self.add(f'<polygon points="{self.pts(P)}" fill="none" stroke="{fill}" stroke-width="{sw}"/>')
        c = self.p(*self._fp(face, bx, cu, cv))
        for i in range(spokes):
            a = 2*math.pi*i/spokes
            e = self.p(*self._fp(face, bx, cu + rr*1.35*math.cos(a), cv + rr*1.35*math.sin(a)))
            self.add(f'<line x1="{f1(c[0])}" y1="{f1(c[1])}" x2="{f1(e[0])}" y2="{f1(e[1])}" stroke="{fill}" stroke-width="{sw}" stroke-linecap="round"/>')
            self.add(f'<circle cx="{f1(e[0])}" cy="{f1(e[1])}" r="{sw*1.1:.1f}" fill="{fill}"/>')
        self.add(f'<circle cx="{f1(c[0])}" cy="{f1(c[1])}" r="{sw*1.4:.1f}" fill="{fill}"/>')
    def battlement(self, x, y, z, w, d, m, s=4, gap=4, h=4):
        # 沿著前兩條邊（左前、右前）的城垛
        n = int(w // (s + gap))
        for i in range(n + 1):
            self.box(x + i*(s+gap) - (0 if i < n else s), y + d - s, z, s, s, h, m)
        n2 = int(d // (s + gap))
        for i in range(n2):
            self.box(x + w - s, y + i*(s+gap), z, s, s, h, m)
    # 圓柱、圓頂、尖頂
    def ell(self, X, Y, Z, r):
        cx, cy = self.p(X, Y, Z)
        return cx, cy, r * 1.2247 * self.k, r * .7071 * self.k
    def cyl(self, X, Y, Z, r, h, base, topc=None):
        cx, cy, R, ry = self.ell(X, Y, Z, r)
        tx, ty, _, _ = self.ell(X, Y, Z + h, r)
        g = self.lin([(0, shade(base, .25)), (.45, base), (1, shade(base, -.3))])
        self.add(f'<path d="M{f1(tx-R)} {f1(ty)} L{f1(cx-R)} {f1(cy)} A{f1(R)} {f1(ry)} 0 0 0 {f1(cx+R)} {f1(cy)} L{f1(tx+R)} {f1(ty)} Z" fill="{g}"/>')
        self.add(f'<ellipse cx="{f1(tx)}" cy="{f1(ty)}" rx="{f1(R)}" ry="{f1(ry)}" fill="{topc or shade(base, .3)}"/>')
    def dome(self, X, Y, Z, r, base):
        cx, cy, R, ry = self.ell(X, Y, Z, r)
        g = self.rad([(0, shade(base, .5)), (.55, base), (1, shade(base, -.35))], cx=.35, cy=.3, r=.85)
        self.add(f'<path d="M{f1(cx-R)} {f1(cy)} A{f1(R)} {f1(R)} 0 0 1 {f1(cx+R)} {f1(cy)} A{f1(R)} {f1(ry)} 0 0 1 {f1(cx-R)} {f1(cy)} Z" fill="{g}"/>')
    def cone(self, X, Y, Z, r, hh, base):
        cx, cy, R, ry = self.ell(X, Y, Z, r)
        g = self.lin([(0, shade(base, .25)), (.5, base), (1, shade(base, -.3))])
        self.add(f'<path d="M{f1(cx-R)} {f1(cy)} L{f1(cx)} {f1(cy-hh*self.k)} L{f1(cx+R)} {f1(cy)} A{f1(R)} {f1(ry)} 0 0 1 {f1(cx-R)} {f1(cy)} Z" fill="{g}"/>')
    def onion(self, X, Y, Z, r, base):
        cx, cy, R, ry = self.ell(X, Y, Z, r)
        H = R * 2.3
        g = self.rad([(0, shade(base, .45)), (.5, base), (1, shade(base, -.4))], cx=.32, cy=.4, r=.8)
        d = (f'M{f1(cx-R*.8)} {f1(cy)} C{f1(cx-R*1.55)} {f1(cy-H*.35)} {f1(cx-R*.9)} {f1(cy-H*.75)} {f1(cx)} {f1(cy-H)} '
             f'C{f1(cx+R*.9)} {f1(cy-H*.75)} {f1(cx+R*1.55)} {f1(cy-H*.35)} {f1(cx+R*.8)} {f1(cy)} '
             f'A{f1(R*.8)} {f1(ry*.8)} 0 0 1 {f1(cx-R*.8)} {f1(cy)} Z')
        self.add(f'<path d="{d}" fill="{g}"/>')
        self.add(f'<line x1="{f1(cx)}" y1="{f1(cy-H)}" x2="{f1(cx)}" y2="{f1(cy-H-9*self.k)}" stroke="{shade(base,-.3)}" stroke-width="1.4"/>')
        self.add(f'<circle cx="{f1(cx)}" cy="{f1(cy-H-9*self.k)}" r="1.6" fill="{shade(base,-.2)}"/>')
    # 點綴
    def traveler(self, X, Y, Z, scarf='#e8745a', s=1.0):
        x, y = self.p(X, Y, Z); k = s * self.k
        self.add(f'<ellipse cx="{f1(x)}" cy="{f1(y)}" rx="{f1(3.2*k)}" ry="{f1(1.2*k)}" fill="#000" opacity=".18"/>')
        self.add(f'<path d="M{f1(x-3.2*k)} {f1(y)} L{f1(x)} {f1(y-10*k)} L{f1(x+3.2*k)} {f1(y)} Z" fill="#fbfbf7"/>')
        self.add(f'<path d="M{f1(x)} {f1(y-10*k)} L{f1(x+3.2*k)} {f1(y)} L{f1(x+1*k)} {f1(y)} Z" fill="#dcdcd2"/>')
        self.add(f'<circle cx="{f1(x)}" cy="{f1(y-11.6*k)}" r="{f1(2.4*k)}" fill="#fbfbf7"/>')
        self.add(f'<path d="M{f1(x-2*k)} {f1(y-9*k)} L{f1(x+2.2*k)} {f1(y-9.6*k)} L{f1(x+5*k)} {f1(y-6*k)} L{f1(x+1.5*k)} {f1(y-8*k)} Z" fill="{scarf}"/>')
    def flag(self, X, Y, Z, hh, col, pole='#5b5b5b'):
        x, y = self.p(X, Y, Z); top = y - hh*self.k
        self.add(f'<line x1="{f1(x)}" y1="{f1(y)}" x2="{f1(x)}" y2="{f1(top)}" stroke="{pole}" stroke-width="1.3"/>')
        self.add(f'<path d="M{f1(x)} {f1(top)} C{f1(x+8)} {f1(top-3)} {f1(x+12)} {f1(top+4)} {f1(x+22)} {f1(top+2)} L{f1(x+16)} {f1(top+6)} L{f1(x+21)} {f1(top+10)} C{f1(x+12)} {f1(top+11)} {f1(x+7)} {f1(top+5)} {f1(x)} {f1(top+8)} Z" fill="{col}"/>')
    def bird(self, x, y, s, col):
        self.add(f'<path d="M{f1(x-s)} {f1(y-s*.35)} Q{f1(x-s*.45)} {f1(y-s*.6)} {f1(x)} {f1(y)} Q{f1(x+s*.45)} {f1(y-s*.6)} {f1(x+s)} {f1(y-s*.35)}" fill="none" stroke="{col}" stroke-width="1.3" stroke-linecap="round"/>')
    def finial(self, X, Y, Z, hh, col):
        x, y = self.p(X, Y, Z)
        self.add(f'<line x1="{f1(x)}" y1="{f1(y)}" x2="{f1(x)}" y2="{f1(y-hh*self.k)}" stroke="{col}" stroke-width="1.4"/><circle cx="{f1(x)}" cy="{f1(y-hh*self.k)}" r="1.8" fill="{col}"/>')
    def tree(self, tx, ty, tz, r):
        self.cyl(tx, ty, tz, .8, 5, '#9b7a5a')
        px, py = self.p(tx, ty, tz + 5 + r)
        g = self.rad([(0, '#a8e6c0'), (.6, '#5fbf8f'), (1, '#3c9970')])
        self.add(f'<circle cx="{f1(px)}" cy="{f1(py)}" r="{f1(r*1.25)}" fill="{g}"/>')
    def glow(self, X, Y, Z, r, col, op, dy=0):
        px, py = self.p(X, Y, Z)
        self.add(f'<circle cx="{f1(px)}" cy="{f1(py+dy)}" r="{r}" fill="{col}" opacity="{op}"/>')
    def waterfall(self, X, Y, Z0, Z1, wpx, rnd):
        x0, y0 = self.p(X, Y, Z0); x1, y1 = self.p(X, Y, Z1)
        g = self.lin([(0, '#d7fbff', .95), (.6, '#5fd8f0', .5), (1, '#5fd8f0', 0)], x2=0, y2=1)
        w = wpx * self.k
        self.add(f'<path d="M{f1(x0-w*.6)} {f1(y0)} L{f1(x0+w*.6)} {f1(y0-w*.35)} L{f1(x1+w*.6)} {f1(y1-w*.35)} L{f1(x1-w*.6)} {f1(y1)} Z" fill="{g}"/>')
        self.add(f'<ellipse cx="{f1(x0)}" cy="{f1(y0)}" rx="{f1(w)}" ry="{f1(w*.4)}" fill="#d7fbff" opacity=".7"/>')
        self.add('<g class="fall">')
        for _ in range(16):
            yy = rnd.uniform(y0, y0 + (y1 - y0) * .8); xx = x0 + rnd.uniform(-w, w)
            self.add(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="{rnd.uniform(.6,1.5):.1f}" fill="#d7fbff" opacity=".85"/>')
        self.add('</g>')
    def penrose_y(self, x, y, z, w, d, h, m):
        """不可能三角的 Y 段：SVG 版畫完整方塊（3D 版省略末端面）"""
        self.box(x, y, z, w, d, h, m)
    def arcbeam(self, x0, x1, y, d, zf, h, m, n=24):
        """沿 X 方向的弧形樑：頂面高度 zf(x)，厚度 h"""
        t, l, r = m
        xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
        for i in range(n):
            xa, xb = xs[i], xs[i+1]; za, zb = zf(xa), zf(xb)
            slope = (zb - za) / (xb - xa)
            self.poly3([(xa, y+d, za-h), (xb, y+d, zb-h), (xb, y+d, zb), (xa, y+d, za)], l)
            self.poly3([(xa, y, za), (xb, y, zb), (xb, y+d, zb), (xa, y+d, za)], shade(t, max(-.25, min(.12, -slope * .25))))
        z1 = zf(x1)
        self.poly3([(x1, y, z1-h), (x1, y+d, z1-h), (x1, y+d, z1), (x1, y, z1)], r)
    def tdecal(self, pts, col):
        """水平面上的貼花（地毯花紋等）"""
        self.poly3(pts, col)
    def svg(self):
        return ''.join(self.out)

def lowpoly_water(sc, x0, y0, x1, y1, cols, seed=3, nx=9, ny=7, op=1.0):
    rnd = random.Random(seed)
    W, H = (x1-x0)/nx, (y1-y0)/ny
    P = [[(x0 + i*W + (rnd.uniform(-W*.3, W*.3) if 0 < i < nx else 0), y0 + j*H + (rnd.uniform(-H*.3, H*.3) if 0 < j < ny else 0)) for i in range(nx+1)] for j in range(ny+1)]
    for j in range(ny):
        for i in range(nx):
            a, b, c, d = P[j][i], P[j][i+1], P[j+1][i+1], P[j+1][i]
            sc.poly2([a, b, c], rnd.choice(cols), f'opacity="{op}"'); sc.poly2([a, c, d], rnd.choice(cols), f'opacity="{op}"')

# ════════════════════════ 海洋：珊瑚島神殿 ════════════════════════
def scene_sea_hero():
    s = Scene(205, 196, 1.45, 'hs')
    # 低多邊形海面（半透明，維持封面透明感）
    s.add('<g class="shimmer">')
    lowpoly_water(s, -10, 60, 410, 310, ['#ffffff', '#bff5ec', '#8fe6da', '#5fd3c4', '#ffffff'], seed=7, nx=10, ny=5, op=.22)
    s.add('</g>')
    s.add('<ellipse cx="200" cy="222" rx="176" ry="62" fill="#ffffff" opacity=".3"/>')
    s.add('<ellipse cx="198" cy="220" rx="150" ry="50" fill="#ffffff" opacity=".42"/>')
    coral = mat('#ef9a78', .28, 0, -.2); coral2 = mat('#e98a6c', .3, 0, -.22)
    stone = mat('#b7c9c3', .32, 0, -.22); sand = mat('#efe1b8', .25, 0, -.18)
    dark = '#5d6e73'
    # 岩塊（由後往前）
    s.rock(-40, -36, 0, 46, 40, 30, coral2, seed=4, j=4)
    s.rock(-38, -34, 30, 26, 26, 16, coral, seed=9, j=3)
    s.rock(-48, -40, 0, 92, 78, 16, coral, seed=2, j=2)
    s.rock(6, -36, 16, 34, 28, 12, coral2, seed=5, j=2)
    # 塔（在後方高岩上）
    TB = (-32, -30, 46, 16, 16)
    s.box(-32, -30, 46, 16, 16, 34, stone)
    s.box(-34, -32, 60, 20, 20, 2.2, sand)
    s.box(-34, -32, 78, 20, 20, 3, sand)
    s.arch(TB, 'L', 5, 6, 3, 10, dark, shade(dark, -.3))
    s.arch(TB, 'R', 5, 6, 3, 10, shade(dark, -.15), shade(dark, -.4))
    s.arch(TB, 'L', 5, 6, 18, 9, dark, shade(dark, -.3))
    s.arch(TB, 'R', 5, 6, 18, 9, shade(dark, -.15), shade(dark, -.4))
    s.battlement(-34, -32, 81, 20, 20, sand, s=3.5, gap=3.3, h=3.5)
    s.flag(-24, -22, 81, 17, '#e8745a')
    # 支柱與橋
    s.box(10, -28, 28, 6, 6, 32, stone)
    s.box(-16, -27, 60, 32, 6, 3, sand)
    for i in range(6):
        s.box(-15 + i*6, -22.5, 63, 1.2, 1.2, 4, sand)
    s.box(-16, -22.5, 67, 32, 1.4, 1.2, sand)
    s.traveler(2, -24, 63, '#e8745a', .75)
    # 前方平台、旋轉台座
    P = (-2, 2, 16, 42, 34)
    s.box(-2, 2, 16, 42, 34, 5, stone)
    s.box(-3, 1, 21, 44, 36, 1.5, sand)
    s.ringf((-48, -40, 0, 92, 78), 'L', 22, 8, 4.5, '#c46a52', sw=1.4)
    # 階梯（往前下到海）
    for i in range(5):
        s.box(4, 36 + i*4.2, 0, 13, 4.2, 17 - i*3.3, sand)
    # 圓頂亭（柱廊）
    cx, cy, z0 = 20, 18, 22.5
    s.cyl(cx, cy, z0, 13, 3, '#d8e2dd')
    cols = []
    for i in range(8):
        a = 2*math.pi*i/8 + .2
        cols.append((math.cos(a) + math.sin(a), cx + 10*math.cos(a), cy + 10*math.sin(a)))
    cols.sort()
    for _, X, Y in cols[:4]: s.cyl(X, Y, z0+3, 1.4, 16, '#eef3f0')
    for _, X, Y in cols[4:]: s.cyl(X, Y, z0+3, 1.4, 16, '#eef3f0')
    s.cyl(cx, cy, z0+19, 13, 3.5, '#efe1b8')
    s.dome(cx, cy, z0+22.5, 12, '#f2a385')
    s.finial(cx, cy, z0 + 22.5 + 12, 8 / s.k, '#c46a52')
    # 小樹
    for tx, ty, tz, r in [(34, 4, 22.5, 4.5), (38, 12, 22.5, 3.4)]:
        s.tree(tx, ty, tz, r)
    # 海鳥
    s.add('<g class="drift">')
    for bx, by, bs in [(318, 58, 5), (336, 72, 3.6), (78, 64, 4.2)]:
        s.bird(bx, by, bs, '#ffffff')
    s.add('</g>')
    return s

# ════════════════════════ 黃昏：琥珀城堡 ════════════════════════
def scene_dusk_hero():
    s = Scene(200, 222, 1.28, 'hd')
    s.add('<circle cx="318" cy="70" r="30" fill="#fff1b8" opacity=".9"/><circle class="pulse" cx="318" cy="70" r="46" fill="#fff1b8" opacity=".3"/>')
    for cx, cy, rx in [(62, 74, 34), (92, 64, 22), (340, 140, 30), (366, 130, 18)]:
        s.add(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{rx*.32:.1f}" fill="#ffffff" opacity=".45"/>')
    sandm = mat('#f2b46a', .3, 0, -.2); sand2 = mat('#eaa35a', .32, 0, -.22)
    pink = mat('#f3a092', .25, 0, -.2); ink = '#7a3d33'; ink2 = '#5c2a24'
    # 左側小塔（後）
    s.box(-66, -12, 0, 16, 16, 74, sand2)
    s.arch((-66, -12, 0, 16, 16), 'L', 5, 6, 40, 12, ink, ink2)
    s.arch((-66, -12, 0, 16, 16), 'R', 5, 6, 40, 12, ink2, '#3f1d19')
    s.box(-68, -14, 74, 20, 20, 3, pink)
    s.pyramid(-68, -14, 77, 20, 20, 22, mat('#c45a6e', .3, 0, -.25))
    # 主體一層
    B1 = (-40, -34, 0, 80, 68)
    s.box(-40, -34, 0, 80, 68, 32, sandm)
    for u in (8, 30, 52):
        s.arch(B1, 'L', u, 10, 4, 20, ink, ink2)
    for u in (8, 29, 50):
        s.arch(B1, 'R', u, 10, 4, 20, ink2, '#3f1d19')
    s.box(-42, -36, 32, 84, 72, 3, pink)
    s.battlement(-42, -36, 35, 84, 72, sandm, s=4, gap=5, h=4)
    # 連接左塔的橋
    s.box(-50, -6, 52, 14, 6, 3, pink)
    # 二層
    B2 = (-26, -24, 35, 52, 46)
    s.box(-26, -24, 35, 52, 46, 34, sand2)
    for u in (8, 26):
        s.arch(B2, 'L', u, 9, 6, 18, ink, ink2)
    for u in (8, 24):
        s.arch(B2, 'R', u, 9, 6, 18, ink2, '#3f1d19')
    s.box(-28, -26, 69, 56, 50, 3, pink)
    # 陽台與旅人
    s.box(26, -2, 48, 9, 16, 2.5, pink)
    for i in range(4):
        s.box(34, 0 + i*4.5, 50.5, 1, 1, 3.5, pink)
    s.traveler(30, 6, 50.5, '#7b4a8e', .95)
    # 三層
    B3 = (-16, -14, 72, 32, 28)
    s.box(-16, -14, 72, 32, 28, 30, sandm)
    s.arch(B3, 'L', 11, 10, 6, 20, ink, ink2)
    s.arch(B3, 'R', 9, 10, 6, 20, ink2, '#3f1d19')
    s.box(-18, -16, 102, 36, 32, 3, pink)
    s.battlement(-18, -16, 105, 36, 32, sand2, s=3.5, gap=4, h=3.5)
    # 鼓座與洋蔥頂
    s.cyl(0, 0, 105, 11, 12, '#f0b468')
    s.onion(0, 0, 117, 12, '#8d8a4c')
    # 前方階梯
    for i in range(6):
        s.box(-38 + i*6, 34, 0, 6, 9, 5.3*(i+1), sand2)
    # 飛鳥
    s.add('<g class="drift">')
    for bx, by, bs in [(96, 104, 5.5), (112, 92, 4), (300, 150, 5), (316, 162, 3.6), (58, 128, 3.4)]:
        s.bird(bx, by, bs, '#6b3328')
    s.add('</g>')
    return s

# ════════════════════════ 夜晚：不可能三角與流光 ════════════════════════
def scene_night_hero():
    s = Scene(176, 190, 1.55, 'hn')
    rnd = random.Random(11)
    s.add('<g class="twinkle">')
    for _ in range(46):
        x, y, r = rnd.uniform(0, 400), rnd.uniform(0, 190), rnd.choice([.6, .8, 1, 1.3])
        s.add(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="#ffffff" opacity="{rnd.uniform(.35,.9):.2f}"/>')
    s.add('</g>')
    s.add('<circle class="pulse" cx="338" cy="52" r="40" fill="#cfe9ff" opacity=".1"/>')
    s.add('<circle cx="338" cy="52" r="17" fill="#e9f4ff"/><circle cx="345" cy="47" r="15" fill="#18202c" opacity=".93"/>')
    stone = mat('#cfd6de', .3, 0, -.32); stone2 = mat('#9aa4b0', .3, 0, -.32); deep = '#141a23'
    L, t = 64, 11
    # ── 左側細塔（最遠，先畫）
    TX, TY = -74, -6
    s.box(TX, TY, -80, 13, 13, 94, stone2)
    for z in (-62, -36, -10):
        s.arch((TX, TY, -80, 13, 13), 'L', 3.5, 6, z + 80, 11, '#ffe7a6', '#d9b86c')
        s.arch((TX, TY, -80, 13, 13), 'R', 3.5, 6, z + 80, 11, '#d9b86c', '#b8964f')
    s.box(TX - 2, TY - 2, 14, 17, 17, 2.5, stone)
    s.cyl(TX + 6.5, TY + 6.5, 16.5, 6, 5, '#c9d0d8')
    s.dome(TX + 6.5, TY + 6.5, 21.5, 6, '#dde3e9')
    # 連到三角的細橋
    s.box(TX + 13, 1, 4, -(TX + 13) + 1, 9, 3, stone)
    for i in range(7):
        s.box(TX + 15 + i * 8, 9, 7, 1, 1, 3, stone)
    # ── 底座石柱（三角的立足點）
    s.box(-6, -6, -84, t + 12, t + 12, 66, stone2)
    s.arch((-6, -6, -84, t + 12, t + 12), 'L', 6, 11, 12, 34, deep)
    s.arch((-6, -6, -84, t + 12, t + 12), 'R', 6, 11, 12, 34, '#0e131a')
    s.box(-8, -8, -18, t + 16, t + 16, 3, stone)
    s.box(-4, -4, -15, t + 8, t + 8, 15, stone2)
    # ── 不可能三角：Y 段 → Z 柱 → X 段 → 再補 Y 段起點
    s.penrose_y(L - t, 0, L - t, t, L, t, stone)    # Y 段（沿 +Y，末端在畫面上與 Z 柱底部重合）
    s.box(0, 0, 0, t, t, L - t, stone)              # Z 柱
    s.box(0, 0, L - t, L - t, t, t, stone)          # X 段
    tp, lf, rt = stone
    s.poly3([(L - t, 0, L), (L, 0, L), (L, 2 * t, L), (L - t, 2 * t, L)], tp)
    s.poly3([(L, 0, L - t), (L, 2 * t, L - t), (L, 2 * t, L), (L, 0, L)], rt)
    # ── 流光瀑布（從轉角落下）
    s.waterfall(L, t * 1.5, L - t, -84, 7, rnd)
    # ── 旅人（在頂端 X 段上）與燈光
    s.glow(L * .42, t / 2, L, 18, '#7ff0ff', .16, dy=-12)
    s.traveler(L * .42, t / 2, L, '#5fd8f0', .8)
    s.add('<g class="twinkle">')
    for _ in range(12):
        s.add(f'<circle cx="{rnd.uniform(30,380):.0f}" cy="{rnd.uniform(60,240):.0f}" r="1.2" fill="#9ff6ff" opacity=".7"/>')
    s.add('</g>')
    return s

# ════════════════════════ 莫內：睡蓮池與日本橋 ════════════════════════
MONET_WATER = ['#5d7fae', '#6f93bf', '#8aa6d0', '#9b8fc4', '#b4a7d8', '#6aa3a6', '#7fb5b0', '#c9d6e8', '#e9e6f2', '#4f6f9a']
MONET_LEAF = ['#5f8f55', '#79a65e', '#8fb86a', '#a9c77a', '#4d7a52', '#6a9a7a', '#c4d38a', '#8fae9a', '#7c9bc0']
MONET_PAD = ['#6c9a58', '#7fae66', '#5a8a55', '#8db870', '#4f7d55']

def paint_filter(s, scale=5, freq=.04):
    fid = f'{s.uid}pf'
    s.defs.append(f'<filter id="{fid}" x="-5%" y="-5%" width="110%" height="110%"><feTurbulence type="fractalNoise" baseFrequency="{freq}" numOctaves="2" seed="4"/>'
                  f'<feDisplacementMap in="SourceGraphic" scale="{scale}" xChannelSelector="R" yChannelSelector="G"/></filter>')
    return f'url(#{fid})'

def dabs(s, x0, y0, x1, y1, n, cols, ang, angj, lmin, lmax, wmin, wmax, op, seed):
    """印象派筆觸：圓頭短線。同色、同粗細的筆觸合併成一條 path，檔案小、繪製快"""
    rnd = random.Random(seed)
    buckets = {}
    for _ in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        a = math.radians(ang + rnd.uniform(-angj, angj)); L = rnd.uniform(lmin, lmax)
        dx, dy = math.cos(a) * L, math.sin(a) * L
        w = rnd.randrange(3); o = rnd.randrange(2); c = rnd.choice(cols)
        buckets.setdefault((c, w, o), []).append(f'M{x-dx/2:.0f} {y-dy/2:.0f}l{dx:.0f} {dy:.0f}')
    for (c, w, o), segs in sorted(buckets.items()):
        sw = wmin + (wmax - wmin) * (w + .5) / 3
        op_ = op[0] + (op[1] - op[0]) * (.3 + .5 * o)
        s.add(f'<path d="{"".join(segs)}" stroke="{c}" stroke-width="{sw:.1f}" stroke-linecap="round" fill="none" opacity="{op_:.2f}"/>')

def lily_pad(s, cx, cy, rx, rnd, flower=False):
    ry = rx * .36; col = rnd.choice(MONET_PAD)
    a0 = rnd.uniform(0, 2 * math.pi); notch = .32
    pts = [(cx, cy)]
    for i in range(25):
        a = a0 + notch + (2 * math.pi - 2 * notch) * i / 24
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    s.add(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{col}" opacity=".92"/>')
    # 葉面上的筆觸與高光
    for _ in range(max(2, int(rx / 4))):
        x = cx + rnd.uniform(-rx * .6, rx * .6); y = cy + rnd.uniform(-ry * .5, ry * .5)
        c2 = rnd.choice(['#a9cf86', '#c8dc94', '#4a7a4c', '#8fbfa0'])
        s.add(f'<line x1="{x-rx*.18:.1f}" y1="{y:.1f}" x2="{x+rx*.18:.1f}" y2="{y+rnd.uniform(-.6,.6):.1f}" stroke="{c2}" stroke-width="{max(1, ry*.35):.1f}" stroke-linecap="round" opacity=".7"/>')
    if flower:
        fr = max(2.2, rx * .28); fx, fy = cx + rnd.uniform(-rx * .3, rx * .3), cy - ry * .3
        pc = rnd.choice([('#f6b9cb', '#fde7ee'), ('#fdf6f2', '#ffffff'), ('#f2a2bb', '#fbd3df')])
        for k in range(7):
            a = math.pi + math.pi * k / 6 + rnd.uniform(-.15, .15)
            s.add(f'<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{fx + math.cos(a)*fr:.1f}" y2="{fy + math.sin(a)*fr*.8:.1f}" stroke="{pc[k % 2]}" stroke-width="{fr*.55:.1f}" stroke-linecap="round"/>')
        s.add(f'<circle cx="{fx:.1f}" cy="{fy-fr*.15:.1f}" r="{fr*.28:.1f}" fill="#f6d36b"/>')

def willow(s, x0, x1, n, lmin, lmax, seed):
    rnd = random.Random(seed)
    s.add('<g class="sway">')
    for _ in range(n):
        x = rnd.uniform(x0, x1); L = rnd.uniform(lmin, lmax); bend = rnd.uniform(-10, 10)
        col = rnd.choice(['#6f9a52', '#8bb466', '#a6c77a', '#5a8450', '#c2d48a', '#7fa38c'])
        s.add(f'<path d="M{x:.1f} -4 Q{x+bend:.1f} {L*.5:.1f} {x+bend*.4:.1f} {L:.1f}" stroke="{col}" stroke-width="{rnd.uniform(1.6,3.4):.1f}" fill="none" stroke-linecap="round" opacity="{rnd.uniform(.6,.95):.2f}"/>')
    s.add('</g>')

def scene_monet_hero():
    s = Scene(200, 150, 1.55, 'hm')
    rnd = random.Random(23)
    f = paint_filter(s, 5, .045)
    s.add(f'<g filter="{f}">')
    g = s.lin([(0, '#7aa184'), (.42, '#8fae9c'), (.5, '#8aa6c8'), (1, '#6c8cba')], x2=0, y2=1)
    s.add(f'<rect x="-10" y="-10" width="420" height="320" fill="{g}"/>')
    # 遠處樹叢（直向筆觸）
    dabs(s, -10, -10, 410, 128, 330, MONET_LEAF, -90, 35, 6, 16, 2.6, 5, (.55, .95), 31)
    dabs(s, -10, 40, 410, 120, 80, ['#e8e0a6', '#f4ecc2', '#c9d8a0'], -80, 30, 4, 9, 2, 3.5, (.45, .8), 32)
    # 水面（橫向筆觸）＋樹影倒映
    s.add('<g>')
    dabs(s, -10, 118, 410, 310, 360, MONET_WATER, 0, 7, 10, 26, 2.4, 4.2, (.5, .9), 33)
    dabs(s, -10, 120, 410, 220, 110, ['#6a9468', '#7fa877', '#5d8a6a'], 90, 12, 8, 20, 2, 3.4, (.25, .5), 34)
    dabs(s, -10, 150, 410, 300, 60, ['#f6f2ff', '#fff6e0', '#e6ecff'], 0, 5, 6, 16, 1.6, 2.6, (.5, .85), 35)
    s.add('</g>')
    # 遠方睡蓮（越遠越扁越小）
    for _ in range(26):
        y = rnd.uniform(126, 205); depth = (y - 120) / 90
        lily_pad(s, rnd.uniform(-10, 410), y, 5 + depth * 9, rnd, rnd.random() < .35)
    s.add('</g>')
    # ── 3D：日本拱橋 ──
    green = mat('#5f9c62', .3, 0, -.26); green2 = mat('#4f8a58', .28, 0, -.28); bank = mat('#7d9a63', .3, 0, -.25)
    earth = mat('#9a8f6a', .28, 0, -.25)
    X0, X1 = -56, 56
    zf = lambda x: 3 + 20 * (1 - (x / 58) ** 2)
    # 岸邊
    s.rock(-80, -22, -2, 28, 44, 6, earth, seed=81, j=1.5)
    s.rock(-78, -20, 3, 22, 40, 2.5, bank, seed=82, j=1)
    for X, Y, r, hh in [(-70, -16, 4, 9), (-64, 14, 3.2, 7), (-74, 8, 3, 6)]:
        s.cone(X, Y, 5, r, hh, '#6f9a52')
    # 橋墩
    for X in (-40, -14, 14, 40):
        for Y in (-9, 7.5):
            s.box(X - 1, Y, 0, 2, 1.6, zf(X) - 2.5, green2)
    # 側樑、橋面
    s.arcbeam(X0, X1, -10, 1.4, lambda x: zf(x) + .4, 4, green2)
    s.arcbeam(X0, X1, -9, 18, zf, 2.5, green)
    s.arcbeam(X0, X1, 8.6, 1.4, lambda x: zf(x) + .4, 4, green2)
    # 欄杆：柱、中欄、扶手
    posts = [-54, -42, -30, -18, -6, 6, 18, 30, 42, 54]
    for Y in (-9.6, 7.8):
        for X in posts:
            s.box(X - .8, Y, zf(X), 1.6, 1.6, 9, green)
        s.arcbeam(X0 + 1, X1 - 1, Y + .3, 1.0, lambda x: zf(x) + 5, .9, green)
        s.arcbeam(X0 - 2, X1 + 2, Y + .1, 1.4, lambda x: zf(x) + 9.6, 1.3, green)
    s.rock(52, -22, -2, 28, 44, 6, earth, seed=83, j=1.5)
    s.rock(56, -20, 3, 22, 40, 2.5, bank, seed=84, j=1)
    for X, Y, r, hh in [(70, -14, 3.6, 8), (66, 12, 3, 6)]:
        s.cone(X, Y, 5, r, hh, '#6f9a52')
    # 漂浮的 3D 睡蓮
    for X, Y, r, fl in [(-30, 30, 7, '#f6b9cb'), (-6, 36, 5, None), (22, 32, 8, '#fdf6f2'), (44, 26, 5.5, '#f2a2bb'),
                        (-46, -32, 6, None), (28, -34, 7, '#f6b9cb'), (2, -38, 5, None), (-62, 32, 5, '#fdf6f2')]:
        s.cyl(X, Y, 0, r, .5, rnd.choice(MONET_PAD), shade(rnd.choice(MONET_PAD), .15))
        if fl:
            s.cone(X + 1, Y - 1, .5, 2.6, 2.4, fl)
            s.cone(X + 1, Y - 1, .5, 1.4, 3.2, '#fff4f6')
    s.traveler(0, -1, zf(0), '#9b7fc8', .85)
    # 前景：垂柳與近處睡蓮
    willow(s, -10, 90, 34, 40, 120, 41)
    willow(s, 320, 410, 30, 30, 100, 42)
    s.add(f'<g filter="{f}">')
    for _ in range(5):
        lily_pad(s, rnd.uniform(0, 400), rnd.uniform(262, 300), rnd.uniform(16, 24), rnd, rnd.random() < .6)
    s.add('</g>')
    return s

def bg_monet():
    s = Scene(0, 0, 1.0, 'bm')
    rnd = random.Random(51)
    s.add('<g>')  # 全螢幕背景不套扭曲濾鏡：手機切換主題時才不會卡頓
    g = s.lin([(0, '#7c9fbd'), (.5, '#7e95c4'), (1, '#5f79a8')], x2=0, y2=1)
    s.add(f'<rect x="-10" y="-10" width="420" height="820" fill="{g}"/>')
    s.add('<g>')
    dabs(s, -10, -10, 410, 810, 520, MONET_WATER, 0, 9, 12, 30, 3, 5.5, (.45, .85), 61)
    dabs(s, -10, -10, 410, 810, 120, ['#f6f2ff', '#fff4dc', '#e2ebff', '#f3dcea'], 0, 6, 8, 20, 2, 3.4, (.45, .85), 62)
    dabs(s, -10, -10, 410, 400, 120, ['#6a9468', '#7fa877', '#5d8a6a', '#8fb58a'], 90, 10, 10, 28, 2.4, 4, (.25, .5), 63)
    s.add('</g>')
    for _ in range(46):
        lily_pad(s, rnd.uniform(-20, 420), rnd.uniform(0, 800), rnd.uniform(10, 30), rnd, rnd.random() < .4)
    s.add('</g>')
    willow(s, -10, 400, 40, 50, 170, 64)
    return s

# ════════════════════════ 夜曲迷城：紫夜、彎月、洋蔥頂亭台 ════════════════════════
def sparkle(s, x, y, r, col, op=1):
    k = r * .28
    s.add(f'<path d="M{x:.1f} {y-r:.1f} Q{x+k:.1f} {y-k:.1f} {x+r:.1f} {y:.1f} Q{x+k:.1f} {y+k:.1f} {x:.1f} {y+r:.1f} Q{x-k:.1f} {y+k:.1f} {x-r:.1f} {y:.1f} Q{x-k:.1f} {y-k:.1f} {x:.1f} {y-r:.1f}Z" fill="{col}" opacity="{op}"/>')

def crescent(s, cx, cy, r, dx, dy):
    mid = f'{s.uid}cm'
    s.defs.append(f'<mask id="{mid}"><rect x="0" y="0" width="400" height="800" fill="#fff"/><circle cx="{cx+dx}" cy="{cy+dy}" r="{r*.96:.1f}" fill="#000"/></mask>')
    g = s.rad([(0, '#ffb38a', .0), (.62, '#ff9ec4', .0), (.7, '#ffb08f', .55), (.8, '#ff86c0', .25), (1, '#ff86c0', 0)], cx=.5, cy=.5, r=.5)
    s.add(f'<circle class="pulse" cx="{cx}" cy="{cy}" r="{r*1.45:.1f}" fill="{g}" mask="url(#{mid})"/>')
    s.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fffaf2" mask="url(#{mid})"/>')

NOCT_WALL = mat('#8f9ff0', .34, 0, -.24)
NOCT_WALL2 = mat('#a58be0', .32, 0, -.26)
NOCT_TOP = mat('#b8f0d2', .12, -.18, -.34)
NOCT_PINK = '#e45bb8'

def pavilion(s, X, Y, Z, w, h, dome_r):
    cm = mat('#c6d6ff', .3, 0, -.25)
    s.box(X, Y, Z, w, w, 2.5, NOCT_TOP)
    # 亭台地面的花紋
    c = (X + w/2, Y + w/2, Z + 2.5); q = w * .3
    s.tdecal([(c[0]-q, c[1], c[2]), (c[0], c[1]-q, c[2]), (c[0]+q, c[1], c[2]), (c[0], c[1]+q, c[2])], '#ff5f9e')
    s.tdecal([(c[0]-q*.55, c[1], c[2]), (c[0], c[1]-q*.55, c[2]), (c[0]+q*.55, c[1], c[2]), (c[0], c[1]+q*.55, c[2])], '#ffd36b')
    for dx, dy in [(0, 0), (w-2, 0), (0, w-2), (w-2, w-2)]:
        s.box(X + dx, Y + dy, Z + 2.5, 2, 2, h, cm)
    s.box(X - 1, Y - 1, Z + 2.5 + h, w + 2, w + 2, 2.5, NOCT_WALL2)
    s.cyl(X + w/2, Y + w/2, Z + 5 + h, dome_r * .8, 2, '#ff86c8')
    s.onion(X + w/2, Y + w/2, Z + 7 + h, dome_r, NOCT_PINK)

def scene_noct_hero():
    s = Scene(200, 226, 1.12, 'hc')
    rnd = random.Random(91)
    crescent(s, 118, 92, 64, 22, -14)
    s.add('<g class="twinkle">')
    for _ in range(26):
        sparkle(s, rnd.uniform(10, 390), rnd.uniform(10, 210), rnd.uniform(1.6, 3.6), rnd.choice(['#ff8fc8', '#ffb3d9', '#ffffff']), rnd.uniform(.6, 1))
    for _ in range(30):
        s.add(f'<circle cx="{rnd.uniform(0,400):.0f}" cy="{rnd.uniform(0,230):.0f}" r="{rnd.choice([.6,.9,1.2])}" fill="#fff" opacity="{rnd.uniform(.3,.85):.2f}"/>')
    s.add('</g>')
    ink = '#3a2f7a'
    # 一層：大平台＋拱廊
    B1 = (-44, -36, 0, 88, 72)
    s.box(-44, -36, 0, 88, 72, 30, NOCT_WALL)
    for u in (10, 32, 54, 72):
        s.arch(B1, 'L', u, 8, 5, 16, ink, '#271f5c')
    for u in (10, 30, 50):
        s.arch(B1, 'R', u, 8, 5, 16, '#2f2668', '#1f1850')
    s.box(-46, -38, 30, 92, 76, 2.5, NOCT_TOP)
    s.battlement(-46, -38, 32.5, 92, 76, NOCT_WALL, s=3.5, gap=4.5, h=3.5)
    # 前方大階梯
    for i in range(7):
        s.box(-34, 60 - i*4, 0, 20, 4, 4.3*(i+1), NOCT_TOP if i % 2 else NOCT_WALL2)
    # 左下亭台
    pavilion(s, -42, 18, 32.5, 13, 12, 7)
    # 二層：拱門大廳
    B2 = (-28, -26, 32.5, 46, 40)
    s.box(-28, -26, 32.5, 46, 40, 24, NOCT_WALL2)
    s.arch(B2, 'L', 8, 12, 2, 18, ink, '#271f5c')
    s.arch(B2, 'L', 28, 8, 4, 14, ink, '#271f5c')
    s.arch(B2, 'R', 10, 12, 2, 18, '#2f2668', '#1f1850')
    s.box(-30, -28, 56.5, 50, 44, 2.5, NOCT_TOP)
    # 雙柱拱門（原創的門廊）
    for X in (-22, -8):
        s.box(X, -4, 59, 4, 4, 22, mat('#9fd8ff', .3, 0, -.25))
    s.box(-23, -5, 81, 20, 6, 4, NOCT_WALL)
    s.arcbeam(-18, -8, -4.5, 5, lambda x: 81 - 4 * (1 - ((x + 13) / 5) ** 2), 2, NOCT_WALL)
    s.traveler(-15, 10, 59, '#ff5f9e', .95)
    # 右側高塔＋頂端亭台
    T = (12, -24, 59, 14, 14)
    s.box(12, -24, 59, 14, 14, 44, mat('#9fb6ff', .32, 0, -.25))
    for v in (6, 24):
        s.arch(T, 'L', 4, 6, v, 11, ink, '#271f5c')
        s.arch(T, 'R', 4, 6, v, 11, '#2f2668', '#1f1850')
    s.box(10, -26, 103, 18, 18, 2.5, NOCT_TOP)
    pavilion(s, 11.5, -24.5, 105.5, 15, 16, 8.5)
    s.finial(19, -17, 105.5 + 7 + 16 + 8.5 * 2.817, 6, '#ff86c8')
    return s

def bg_noct():
    s = Scene(0, 0, 1.0, 'bc')
    rnd = random.Random(92)
    s.add('<g class="twinkle">')
    for _ in range(90):
        s.add(f'<circle cx="{rnd.uniform(0,400):.0f}" cy="{rnd.uniform(0,640):.0f}" r="{rnd.choice([.6,.9,1.2,1.5])}" fill="#fff" opacity="{rnd.uniform(.25,.8):.2f}"/>')
    for _ in range(36):
        sparkle(s, rnd.uniform(0, 400), rnd.uniform(0, 700), rnd.uniform(1.6, 3.4), rnd.choice(['#ff8fc8', '#ffb3d9', '#c9b8ff']), rnd.uniform(.5, .95))
    s.add('</g>')
    # 遠景：紫色剪影的塔群
    far(s, .35)
    for ox, oy, hh, w in [(60, 700, 150, 18), (130, 690, 210, 14), (200, 705, 120, 24), (275, 688, 190, 14), (345, 700, 140, 18)]:
        s.ox, s.oy = ox, oy
        s.box(-w/2, -w/2, 0, w, w, hh, NOCT_WALL2)
        s.box(-w/2-1, -w/2-1, hh, w+2, w+2, 2, NOCT_TOP)
        s.onion(0, 0, hh + 2, w * .38, NOCT_PINK)
    far_end(s)
    # 漂浮的亭台小島
    for (ox, oy, k, seed, dl) in [(44, 210, 1.0, 93, 0), (356, 300, .95, 94, 2), (58, 520, .9, 95, 3.5), (340, 600, 1.0, 96, 1.2)]:
        isle(s, ox, oy, k, NOCT_WALL, 30, 28, 10, seed, dl)
        pavilion(s, -6, -6, 0, 11, 10, 6)
        isle_end(s)
    for x, y in [(150, 150), (270, 420), (110, 400), (300, 160), (200, 600)]:
        lantern(s, x, y, 1.8, '#ff9ed2')
    return s

# ════════════════════════ 白雪冰廊：純白、弧形、冰晶 ════════════════════════
SNOW_WALL = mat('#f3f7fb', .1, -.06, -.2)
SNOW_WALL2 = mat('#e3eef8', .12, -.07, -.22)
SNOW_ICE = '#7cc4ec'
SNOW_ICE2 = '#a6daf5'

def snowflake(s, x, y, r, col, op=1, sw=.9):
    d = []
    for k in range(6):
        a = math.pi / 3 * k
        ex, ey = x + r * math.cos(a), y + r * math.sin(a)
        d.append(f'M{x:.1f} {y:.1f}L{ex:.1f} {ey:.1f}')
        for t in (.55,):
            bx, by = x + r * t * math.cos(a), y + r * t * math.sin(a)
            for da in (.7, -.7):
                d.append(f'M{bx:.1f} {by:.1f}L{bx + r*.32*math.cos(a+da):.1f} {by + r*.32*math.sin(a+da):.1f}')
    s.add(f'<path d="{"".join(d)}" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" fill="none" opacity="{op}"/>')

def snowfall(s, n, w, h, seed, cls):
    rnd = random.Random(seed)
    s.add(f'<g class="{cls}">')
    for _ in range(n):
        r = rnd.choice([.8, 1.1, 1.4, 1.8, 2.2])
        s.add(f'<circle cx="{rnd.uniform(0, w):.0f}" cy="{rnd.uniform(-30, 0):.0f}" r="{r}" fill="#fff" opacity="{rnd.uniform(.6, .95):.2f}" style="animation-duration:{rnd.uniform(9, 18):.1f}s;animation-delay:{-rnd.uniform(0, 18):.1f}s"/>')
    s.add('</g>')

def ice_cluster(s, X, Y, Z, k=1.0, seed=1):
    rnd = random.Random(seed)
    for dx, dy, r, hh in [(0, 0, 3.2, 14), (3, 2, 2.2, 9), (-2.5, 2.5, 2, 7), (2, -2.5, 1.8, 6)]:
        s.cone(X + dx*k, Y + dy*k, Z, r*k, hh*k*rnd.uniform(.85, 1.15), rnd.choice([SNOW_ICE, SNOW_ICE2]))

def snow_drift_2d(s, y, amp, col, op, seed, w=400):
    rnd = random.Random(seed)
    d = f'M-10 {y}'
    x = -10
    while x < w + 10:
        nx = x + rnd.uniform(70, 130)
        d += f' Q{(x+nx)/2:.0f} {y - amp*rnd.uniform(.6, 1.2):.0f} {nx:.0f} {y + rnd.uniform(-6, 6):.0f}'
        x = nx
    d += f' L{w+10} 820 L-10 820 Z'
    s.add(f'<path d="{d}" fill="{col}" opacity="{op}"/>')

def scene_snow_hero():
    s = Scene(214, 196, 1.36, 'hw')
    rnd = random.Random(101)
    # 淡淡的冬陽與光暈
    g = s.rad([(0, '#ffffff', .95), (.45, '#eaf6ff', .55), (1, '#dceefa', 0)], cx=.5, cy=.5, r=.5)
    s.add(f'<circle class="pulse" cx="92" cy="64" r="70" fill="{g}"/>')
    s.add('<circle cx="92" cy="64" r="24" fill="#ffffff" opacity=".9"/>')
    # 遠方雪丘（彎彎的弧線）
    snow_drift_2d(s, 236, 26, '#e3eef8', 1, 102)
    snow_drift_2d(s, 262, 20, '#f2f7fc', 1, 103)
    s.add('<g class="twinkle">')
    for _ in range(10):
        snowflake(s, rnd.uniform(14, 390), rnd.uniform(14, 200), rnd.uniform(3, 6.5), '#9fcdea', rnd.uniform(.5, .85))
    s.add('</g>')
    # 主平台（白雪）
    s.box(-46, -30, 0, 74, 60, 20, SNOW_WALL)
    B = (-46, -30, 0, 74, 60)
    for u in (8, 26, 44):
        s.arch(B, 'L', u, 10, 3, 12, '#cfe3f3', '#b9d6ec')
    for u in (10, 34):
        s.arch(B, 'R', u, 10, 3, 12, '#c3dbee', '#a9cbe6')
    # 雪堆（圓滾滾）
    for X, Y, r in [(-42, 24, 5), (-36, 26, 3.5), (20, 24, 4.5), (-44, -24, 4)]:
        s.dome(X, Y, 20, r, '#ffffff')
    # 圓弧拱門
    for X in (-38, -20):
        s.box(X, 12, 20, 4, 4, 16, SNOW_WALL2)
    s.arcbeam(-38, -16, 12, 4, lambda x: 36 + 9 * math.sqrt(max(0, 1 - ((x + 27) / 11) ** 2)), 4, SNOW_WALL2)
    # 冰塔（圓柱＋圓頂）
    s.cyl(14, -8, 20, 13, 46, '#e8f1fa', '#ffffff')
    for Z in (34, 50):
        s.cyl(14, -8, Z, 13.4, 1.6, SNOW_ICE2)
    s.cyl(14, -8, 66, 15.5, 3, '#ffffff')
    s.dome(14, -8, 69, 12, SNOW_ICE)
    s.finial(14, -8, 81, 7, '#7fc0e6')
    s.glow(14, -8, 76, 30, '#ffffff', .55)
    # 彎彎的雪坡：從左側低台繞上塔頂
    s.box(-70, -12, 0, 14, 12, 30, SNOW_WALL2)
    s.box(-71, -13, 30, 16, 14, 2, mat('#ffffff', .05, -.03, -.1))
    s.arcbeam(-56, 1.5, -12, 8, lambda x: 32 + 37 * (1 - math.cos(math.pi * (x + 56) / 57.5)) / 2, 3.5, mat('#ffffff', .06, -.05, -.14))
    s.traveler(-28, -8, 32 + 37 * (1 - math.cos(math.pi * 28 / 57.5)) / 2, '#5fb4e6', .95)
    # 冰晶簇
    ice_cluster(s, -8, 22, 20, 1.0, 104)
    ice_cluster(s, 24, 20, 20, .8, 105)
    ice_cluster(s, -64, 2, 32, .7, 106)
    snowfall(s, 40, 400, 300, 107, 'snowh')
    return s

def bg_snow():
    s = Scene(0, 0, 1.0, 'bw')
    rnd = random.Random(111)
    s.add('<g class="twinkle">')
    for _ in range(18):
        snowflake(s, rnd.uniform(0, 400), rnd.uniform(0, 700), rnd.uniform(3, 7), '#a8d2ec', rnd.uniform(.35, .7))
    s.add('</g>')
    # 遠方冰峰
    far(s, .55)
    for ox, oy, r, hh in [(40, 640, 22, 120), (110, 655, 16, 80), (300, 645, 24, 140), (365, 660, 15, 70), (200, 665, 14, 60)]:
        s.ox, s.oy = ox, oy
        s.cone(0, 0, 0, r, hh, '#d6e8f6')
    far_end(s)
    snow_drift_2d(s, 660, 34, '#e4eff9', 1, 112)
    snow_drift_2d(s, 720, 30, '#f1f6fb', 1, 113)
    snow_drift_2d(s, 770, 22, '#ffffff', 1, 114)
    # 漂浮的小冰島
    for (ox, oy, k, seed, dl) in [(46, 220, 1.0, 115, 0), (352, 320, .95, 116, 2), (60, 520, .85, 117, 3.5), (340, 590, .9, 118, 1.2)]:
        isle(s, ox, oy, k, mat('#dcebf7', .12, -.05, -.16), 28, 26, 9, seed, dl)
        s.cyl(0, 0, 0, 6, 9, '#f4f8fc', '#ffffff')
        s.dome(0, 0, 9, 5, SNOW_ICE)
        isle_end(s)
    snowfall(s, 70, 400, 800, 119, 'snowb')
    return s

# ════════════════════════ 背景（直式 400x800，靠底）════════════════════════
# ── 背景點綴共用 ──
def isle(s, ox, oy, k, rockm, w, d, h, seed, delay=0):
    """漂浮小島：上方低多邊形岩塊 + 下方倒錐，回傳後可在 z=0 上蓋東西"""
    s.add(f'<g class="bob" style="animation-delay:{-delay}s">')
    s.ox, s.oy, s.k = ox, oy, k
    t, l, r = rockm
    x, y = -w/2, -d/2
    ap = (0, 0, -h*2.2)
    s.poly3([(x, y+d, -h), (x+w, y+d, -h), ap], shade(l, -.08))
    s.poly3([(x+w, y, -h), (x+w, y+d, -h), ap], shade(r, -.08))
    s.rock(x, y, -h, w, d, h, rockm, seed=seed, j=2)
def isle_end(s):
    s.k = 1.0
    s.add('</g>')
def far(s, op):
    s.add(f'<g opacity="{op}">')
def far_end(s):
    s.ox, s.oy, s.k = 0, 0, 1.0
    s.add('</g>')
def sail(s, x, y, k, hull, sailc):
    s.add(f'<g class="drift" style="animation-duration:17s">')
    s.add(f'<path d="M{x-12*k:.1f} {y:.1f} L{x+12*k:.1f} {y:.1f} L{x+8*k:.1f} {y+5*k:.1f} L{x-9*k:.1f} {y+5*k:.1f} Z" fill="{hull}"/>')
    s.add(f'<path d="M{x:.1f} {y-1:.1f} L{x:.1f} {y-24*k:.1f} L{x+11*k:.1f} {y-3*k:.1f} Z" fill="{sailc}"/>')
    s.add(f'<path d="M{x-1:.1f} {y-4*k:.1f} L{x-1:.1f} {y-17*k:.1f} L{x-8*k:.1f} {y-4*k:.1f} Z" fill="{shade(sailc,-.12)}"/>')
    s.add('</g>')
def lantern(s, x, y, r, col):
    s.add(f'<g class="pulse"><circle cx="{x}" cy="{y}" r="{r*3.2}" fill="{col}" opacity=".18"/><circle cx="{x}" cy="{y}" r="{r}" fill="{col}"/></g>')

def bg_sea():
    s = Scene(0, 0, 1.0, 'bs')
    s.add('<g class="shimmer">')
    lowpoly_water(s, -10, 560, 410, 810, ['#ffffff', '#bff5ec', '#8fe6da', '#5fd3c4'], seed=21, nx=8, ny=6, op=.18)
    s.add('</g>')
    coral = mat('#ef9a78', .28, 0, -.2); stone = mat('#b7c9c3', .32, 0, -.22); sand = mat('#efe1b8', .25, 0, -.18)
    green = '#6fbf8e'; roofc = mat('#e8745a', .28, 0, -.25)
    # 遠景：淡淡的燈塔與拱橋剪影
    far(s, .32)
    s.ox, s.oy = 175, 610
    s.box(-6, -6, 0, 12, 12, 90, stone); s.box(-8, -8, 90, 16, 16, 3, sand); s.cone(0, 0, 93, 7, 16, '#f2a385')
    s.ox, s.oy = 250, 625
    for i in range(3):
        s.box(i*22, -4, 0, 5, 5, 34, stone)
    s.box(-2, -5, 34, 52, 7, 5, sand)
    s.ox, s.oy = 110, 640
    s.box(-10, -10, 0, 20, 20, 40, coral); s.dome(0, 0, 40, 9, '#f2a385')
    far_end(s)
    # 左下小島：岩柱 + 小亭
    s.ox, s.oy = 70, 690
    s.add('<ellipse cx="70" cy="700" rx="80" ry="24" fill="#fff" opacity=".3"/>')
    s.rock(-22, -18, 0, 40, 36, 60, coral, seed=31, j=4)
    s.rock(-14, -12, 60, 24, 22, 30, coral, seed=32, j=3)
    s.box(-8, -6, 90, 14, 14, 3, sand)
    for X, Y in [(-6, -4), (4, -4), (-6, 6), (4, 6)]:
        s.box(X, Y, 93, 2, 2, 12, stone)
    s.box(-9, -7, 105, 16, 16, 2.5, sand)
    s.pyramid(-9, -7, 107.5, 16, 16, 12, mat('#e8745a', .28, 0, -.25))
    # 右下高塔島
    s.ox, s.oy = 330, 720
    s.add('<ellipse cx="330" cy="730" rx="90" ry="26" fill="#fff" opacity=".3"/>')
    s.rock(-30, -26, 0, 56, 50, 34, coral, seed=41, j=4)
    s.box(-12, -10, 34, 22, 22, 120, stone)
    for z in (50, 85, 120):
        s.arch((-12, -10, 34, 22, 22), 'L', 7, 8, z - 34, 14, '#5d6e73')
        s.arch((-12, -10, 34, 22, 22), 'R', 7, 8, z - 34, 14, '#465459')
    s.box(-15, -13, 154, 28, 28, 3, sand)
    s.cyl(0, 2, 157, 9, 6, '#d8e2dd')
    s.dome(0, 2, 163, 9, '#f2a385')
    # 漂浮小島群
    isle(s, 36, 330, 1.0, coral, 34, 30, 12, 51, 0)
    s.box(-8, -6, 0, 12, 12, 26, stone); s.arch((-8, -6, 0, 12, 12), 'L', 3, 6, 6, 12, '#5d6e73')
    s.box(-10, -8, 26, 16, 16, 2.5, sand); s.pyramid(-10, -8, 28.5, 16, 16, 11, roofc)
    s.cone(10, 8, 0, 5, 14, green)
    isle_end(s)
    isle(s, 362, 250, 1.0, coral, 30, 28, 10, 52, 2)
    for X, Y in [(-9, -8), (3, -8), (-9, 4), (3, 4)]:
        s.box(X, Y, 0, 2.5, 2.5, 13, stone)
    s.box(-11, -10, 13, 17, 17, 2.5, sand); s.dome(-2.5, -1.5, 15.5, 7, '#f2a385')
    isle_end(s)
    isle(s, 70, 150, .9, stone, 22, 20, 8, 53, 4)
    s.box(-6, -6, 0, 10, 10, 10, sand); s.box(-3, -3, 10, 6, 6, 6, sand); s.flag(-0.5, -0.5, 16, 14, '#e8745a')
    isle_end(s)
    isle(s, 330, 500, 1.0, coral, 36, 30, 11, 54, 1)
    s.box(-12, -4, 0, 5, 5, 22, stone); s.box(6, -4, 0, 5, 5, 22, stone); s.box(-13, -5, 22, 25, 7, 5, sand)
    s.cone(-4, 9, 0, 4.5, 12, green); s.cone(6, 10, 0, 3.5, 9, shade(green, .1))
    isle_end(s)
    isle(s, 48, 520, .8, coral, 22, 20, 8, 55, 3)
    s.cyl(0, 0, 0, 6, 16, '#d8e2dd'); s.dome(0, 0, 16, 6, '#f2a385')
    isle_end(s)
    # 漂浮的小方塊
    s.ox, s.oy = 200, 470
    s.box(-6, -6, 0, 12, 12, 12, sand)
    s.ox, s.oy = 300, 380
    s.box(-4, -4, 0, 8, 8, 8, stone)
    s.ox, s.oy = 120, 250
    s.box(-3, -3, 0, 6, 6, 6, coral)
    s.ox, s.oy = 270, 120
    s.box(-4, -4, 0, 8, 8, 8, sand)
    sail(s, 150, 770, 1.0, '#c76e55', '#fffaf0')
    sail(s, 260, 745, .7, '#c76e55', '#fffaf0')
    s.add('<g class="drift">')
    for bx, by, bs in [(150, 110, 5), (168, 100, 3.6), (250, 300, 4.5), (300, 590, 4)]:
        s.bird(bx, by, bs, '#ffffff')
    s.add('</g>')
    return s

def bg_dusk():
    s = Scene(0, 0, 1.0, 'bd')
    for cx, cy, rx in [(60, 300, 50), (330, 220, 60), (300, 520, 40), (90, 560, 46)]:
        s.add(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{rx*.3:.1f}" fill="#fff" opacity=".35"/>')
    sandm = mat('#f2b46a', .3, 0, -.2); sand2 = mat('#eaa35a', .32, 0, -.22); pink = mat('#f3a092', .25, 0, -.2)
    ink, ink2 = '#7a3d33', '#5c2a24'
    olive = '#8d8a4c'
    # 遠景：沙丘上的尖塔群剪影
    far(s, .3)
    s.add('<path d="M-10 700 Q60 640 130 668 T260 650 T410 672 L410 800 L-10 800 Z" fill="#e79a5a"/>')
    for ox, oy, hh, kind in [(120, 660, 80, 'o'), (180, 650, 120, 'c'), (250, 645, 60, 'o'), (300, 660, 95, 'c')]:
        s.ox, s.oy = ox, oy
        s.box(-6, -6, 0, 12, 12, hh, sandm)
        if kind == 'o': s.onion(0, 0, hh, 7, olive)
        else: s.cone(0, 0, hh, 7, 20, '#d9776a')
    far_end(s)
    # 左側高牆塔（裁切在畫面邊）
    s.ox, s.oy = 30, 800
    s.box(-40, -30, 0, 60, 40, 330, sand2)
    for z in (60, 130, 200, 270):
        s.arch((-40, -30, 0, 60, 40), 'R', 14, 12, z, 26, ink2, '#3f1d19')
    s.box(-42, -32, 330, 64, 44, 4, pink)
    s.battlement(-42, -32, 334, 64, 44, sand2, s=5, gap=6, h=6)
    # 右側階梯塔
    s.ox, s.oy = 360, 790
    s.box(-30, -40, 0, 50, 60, 240, sandm)
    for z in (40, 110, 180):
        s.arch((-30, -40, 0, 50, 60), 'L', 10, 12, z, 26, ink, ink2)
    s.box(-32, -42, 240, 54, 64, 4, pink)
    s.cyl(-5, -10, 244, 12, 14, '#f0b468')
    s.onion(-5, -10, 258, 13, '#8d8a4c')
    for i in range(6):
        s.box(-60 - i*7, 20, 0, 7, 12, 150 - i*22, sand2)
    # 漂浮平台
    s.ox, s.oy = 210, 640
    s.box(-14, -14, 0, 28, 28, 5, sandm)
    s.box(-15, -15, 5, 30, 30, 1.5, pink)
    # 漂浮小島群
    isle(s, 40, 160, 1.0, sand2, 32, 28, 11, 61, 0)
    s.box(-8, -8, 0, 14, 14, 20, sandm); s.box(-9, -9, 20, 16, 16, 2.5, pink)
    s.cyl(-1, -1, 22.5, 5, 5, '#f0b468'); s.onion(-1, -1, 27.5, 6, olive)
    isle_end(s)
    isle(s, 360, 140, .9, sand2, 30, 26, 10, 62, 2.5)
    s.box(-12, -3, 0, 5, 5, 20, sandm); s.box(5, -3, 0, 5, 5, 20, sandm)
    s.box(-13, -4, 20, 24, 7, 4, pink); s.pyramid(-4, -4, 24, 7, 7, 8, mat('#d9776a', .28, 0, -.25))
    isle_end(s)
    isle(s, 46, 470, .95, sand2, 34, 30, 12, 63, 1.2)
    for i in range(5):
        s.box(-14 + i*6, -8, 0, 6, 16, 3 + i*4, sandm)
    s.box(10, -8, 0, 8, 16, 26, sand2); s.arch((10, -8, 0, 8, 16), 'R', 4, 8, 3, 13, ink2)
    isle_end(s)
    isle(s, 350, 420, .85, sand2, 26, 24, 9, 64, 3.5)
    s.box(-6, -6, 0, 12, 12, 14, pink); s.box(-7, -7, 14, 14, 14, 2, sandm); s.cone(0, 0, 16, 7, 16, '#d9776a')
    isle_end(s)
    s.ox, s.oy = 300, 330
    s.box(-4, -4, 0, 8, 8, 8, pink)
    s.ox, s.oy = 110, 330
    s.box(-3, -3, 0, 6, 6, 6, sandm)
    for x, y in [(80, 230), (320, 260), (200, 560), (60, 620), (340, 560)]:
        lantern(s, x, y, 2.2, '#fff1b8')
    s.add('<g class="drift">')
    for bx, by, bs in [(170, 250, 6), (190, 236, 4.5), (250, 300, 5), (120, 420, 4), (280, 90, 5), (296, 80, 3.6)]:
        s.bird(bx, by, bs, '#6b3328')
    s.add('</g>')
    return s

def bg_night():
    s = Scene(0, 0, 1.0, 'bn')
    rnd = random.Random(5)
    s.add('<g class="twinkle">')
    for _ in range(90):
        s.add(f'<circle cx="{rnd.uniform(0,400):.0f}" cy="{rnd.uniform(0,560):.0f}" r="{rnd.choice([.6,.9,1.2,1.5])}" fill="#fff" opacity="{rnd.uniform(.25,.85):.2f}"/>')
    s.add('</g>')
    stone2 = mat('#7d8794', .3, 0, -.35); stone = mat('#a9b2bd', .3, 0, -.32)
    glow, glow2 = '#ffe7a6', '#d9b86c'
    # 遠景：漂浮的高塔剪影
    far(s, .28)
    for ox, oy, hh in [(130, 650, 110), (200, 630, 150), (270, 655, 90)]:
        s.ox, s.oy = ox, oy
        s.box(-7, -7, 0, 14, 14, hh, stone); s.dome(0, 0, hh, 7, '#c9d0d8')
    s.ox, s.oy = 200, 630
    s.box(-60, -4, 100, 120, 6, 4, stone)
    far_end(s)
    # 左：高柱與拱橋
    s.ox, s.oy = 40, 800
    s.box(-20, -20, 0, 34, 34, 300, stone2)
    for z in (80, 160, 240):
        s.arch((-20, -20, 0, 34, 34), 'R', 10, 12, z, 30, '#ffe7a6', '#d9b86c')
    s.box(-22, -22, 300, 38, 38, 4, stone)
    s.box(14, -10, 250, 80, 12, 8, stone)
    s.box(80, -10, 120, 12, 12, 130, stone2)
    s.arch((80, -10, 120, 12, 12), 'L', 3, 6, 30, 40, '#0b1119')
    # 右：細塔與圓頂
    s.ox, s.oy = 350, 780
    s.box(-14, -14, 0, 28, 28, 220, stone2)
    s.box(-16, -16, 220, 32, 32, 4, stone)
    s.cyl(0, 0, 224, 10, 8, '#a9b2bd')
    s.dome(0, 0, 232, 10, '#c9d0d8')
    for z in (60, 140):
        s.arch((-14, -14, 0, 28, 28), 'L', 9, 10, z, 24, '#ffe7a6', '#d9b86c')
    # 漂浮方塊
    s.ox, s.oy = 220, 470
    s.box(-7, -7, 0, 14, 14, 14, stone)
    s.ox, s.oy = 160, 360
    s.box(-4, -4, 0, 8, 8, 8, stone2)
    s.add('<circle cx="200" cy="640" r="60" fill="#5fd8f0" opacity=".06"/>')
    # 漂浮小島群（窗內有燈）
    isle(s, 40, 190, 1.0, stone2, 30, 28, 11, 71, 0)
    s.box(-7, -7, 0, 12, 12, 30, stone)
    s.arch((-7, -7, 0, 12, 12), 'L', 3.5, 5, 6, 9, glow, glow2); s.arch((-7, -7, 0, 12, 12), 'L', 3.5, 5, 18, 9, glow, glow2)
    s.box(-8, -8, 30, 14, 14, 2.5, stone2); s.cone(-1, -1, 32.5, 6, 14, '#c9d0d8')
    isle_end(s)
    isle(s, 356, 230, .95, stone2, 32, 28, 11, 72, 2)
    # 小小的不可能階梯片段
    for i in range(5):
        s.box(-14 + i*5, -6, 0, 5, 12, 3 + i*4, stone)
    s.box(11, -6, 0, 5, 12, 24, stone2)
    s.traveler(-11, 0, 3, '#5fd8f0', .8)
    isle_end(s)
    isle(s, 60, 470, .9, stone2, 26, 24, 9, 73, 3.3)
    for X, Y in [(-8, -7), (3, -7), (-8, 4), (3, 4)]:
        s.box(X, Y, 0, 2.5, 2.5, 13, stone)
    s.box(-10, -9, 13, 16, 16, 2.5, stone2); s.dome(-2, -1, 15.5, 6.5, '#c9d0d8')
    lantern(s, *[round(v, 1) for v in s.p(-2, -1, 6)], 1.8, '#9ff6ff')
    isle_end(s)
    isle(s, 340, 520, .9, stone2, 30, 26, 10, 74, 1.4)
    s.box(-10, -4, 0, 5, 5, 20, stone); s.box(5, -4, 0, 5, 5, 20, stone); s.box(-11, -5, 20, 22, 7, 4, stone2)
    s.arch((-10, -4, 0, 20, 5), 'L', 5, 10, 0, 16, '#0b1119')
    isle_end(s)
    s.ox, s.oy = 290, 140
    s.box(-4, -4, 0, 8, 8, 8, stone)
    s.ox, s.oy = 110, 320
    s.box(-3, -3, 0, 6, 6, 6, stone2)
    for x, y in [(150, 200), (260, 380), (90, 600), (310, 640), (230, 260)]:
        lantern(s, x, y, 1.6, '#9ff6ff')
    return s

def build():
    heroes = {'sea': scene_sea_hero(), 'dusk': scene_dusk_hero(), 'night': scene_night_hero(), 'monet': scene_monet_hero(), 'noct': scene_noct_hero(), 'snow': scene_snow_hero()}
    bgs = {'sea': bg_sea(), 'dusk': bg_dusk(), 'night': bg_night(), 'monet': bg_monet(), 'noct': bg_noct(), 'snow': bg_snow()}
    hdefs = ''.join(''.join(s.defs) for s in heroes.values())
    bdefs = ''.join(''.join(s.defs) for s in bgs.values())
    hero = ('<svg class="mvhero" viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs>' + hdefs +
            '<linearGradient id="mist1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--mist)" stop-opacity="0"/><stop offset="1" stop-color="var(--mist)" stop-opacity=".55"/></linearGradient></defs>' +
            ''.join(f'<g class="sc sc-{k}">{v.svg()}</g>' for k, v in heroes.items()) +
            '<rect x="0" y="228" width="400" height="72" fill="url(#mist1)"/></svg>')
    bg = ('<svg id="mvbg" viewBox="0 0 400 800" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><defs>' + bdefs +
          '<linearGradient id="mist2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--mist)" stop-opacity="0"/><stop offset="1" stop-color="var(--mist)" stop-opacity=".55"/></linearGradient></defs>' +
          ''.join(f'<g class="sc sc-{k}">{v.svg()}</g>' for k, v in bgs.items()) +
          '<rect x="0" y="640" width="400" height="160" fill="url(#mist2)"/></svg>')
    return hero, bg

if __name__ == '__main__':
    path = sys.argv[1]
    h = open(path, encoding='utf8').read()
    hero, bg = build()
    h, n1 = re.subn(r'<svg class="mvhero".*?</svg>(?=<svg class="bow"|<svg class="mvhero mv3)', lambda m: hero, h, count=1, flags=re.S)
    h, n2 = re.subn(r'<svg id="mvbg".*?</svg>(?=\n<div id="(?:mvglow|app)")', lambda m: bg, h, count=1, flags=re.S)
    assert n1 == 1 and n2 == 1, (n1, n2)
    css = ('.sc{display:none}html[data-theme="mv-sea"] .sc-sea,html[data-theme="mv-dusk"] .sc-dusk,html[data-theme="mv-night"] .sc-night{display:inline}\n'
           'html[data-theme^="mv"] #mvbg{opacity:1}\n')
    if '.sc{display:none}' not in h:
        h = h.replace('/* 主題切換鈕 */', css + '/* 主題切換鈕 */', 1)
    open(path, 'w', encoding='utf8').write(h)
    print('ok', len(hero), len(bg))
