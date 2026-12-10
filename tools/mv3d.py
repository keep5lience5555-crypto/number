# 封面建築 3D 化：重用 mvgen 的場景，改錄成 3D 幾何資料，交給頁面內的 WebGL 繪製
import json, math, random, re, sys
import mvgen
from mvgen import Scene, shade, C

R2 = lambda v: round(v, 2)

class Scene3D(Scene):
    def __init__(self, ox, oy, k=1.0, uid='s'):
        super().__init__(ox, oy, k, uid + '3')
        self.prims = []; self.pal = []; self.palx = {}
        self.back = []; self.front = []; self.started = False
    # 2D 圖層：第一個 3D 物件之前的進背景層，之後的進前景層
    def add(self, s):
        (self.front if self.started else self.back).append(s)
    def ci(self, c):
        if c not in self.palx:
            self.palx[c] = len(self.pal); self.pal.append(c)
        return self.palx[c]
    def rec(self, *a):
        self.started = True
        self.prims.append([R2(v) if isinstance(v, float) else v for v in a])
    def poly(self, pts, col, ref, nrm, emit=0, off=0.0):
        nx, ny, nz = nrm
        P = []
        for x, y, z in pts:
            P += [R2(x + nx*off), R2(y + ny*off), R2(z + nz*off)]
        self.rec('p', self.ci(col), ref, emit, R2(nx), R2(ny), R2(nz), *P)
    def poly_out(self, pts, col, ref, center, emit=0):
        """依外側方向自動決定法線"""
        a, b, c = pts[0], pts[1], pts[2]
        u = [b[i]-a[i] for i in range(3)]; v = [c[i]-a[i] for i in range(3)]
        n = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
        L = math.sqrt(sum(x*x for x in n)) or 1; n = [x/L for x in n]
        g = [sum(p[i] for p in pts)/len(pts) for i in range(3)]
        if sum(n[i]*(g[i]-center[i]) for i in range(3)) < 0: n = [-x for x in n]
        self.poly(pts, col, ref, n, emit)
    def arcbeam(self, x0, x1, y, d, zf, h, m, n=24):
        t, l, r = m
        xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
        for i in range(n):
            xa, xb = xs[i], xs[i+1]; za, zb = zf(xa), zf(xb)
            sl = (zb - za) / (xb - xa); L = math.hypot(sl, 1)
            nt = (-sl / L, 0, 1 / L)
            self.poly([(xa, y, za), (xb, y, zb), (xb, y+d, zb), (xa, y+d, za)], t, 0, nt)
            self.poly([(xa, y, za-h), (xb, y, zb-h), (xb, y+d, zb-h), (xa, y+d, za-h)], r, 2, (-nt[0], 0, -nt[2]))
            self.poly([(xa, y+d, za-h), (xb, y+d, zb-h), (xb, y+d, zb), (xa, y+d, za)], l, 1, (0, 1, 0))
            self.poly([(xa, y, za-h), (xb, y, zb-h), (xb, y, zb), (xa, y, za)], l, 1, (0, -1, 0))
        for X, sx in ((x0, -1), (x1, 1)):
            z = zf(X)
            self.poly([(X, y, z-h), (X, y+d, z-h), (X, y+d, z), (X, y, z)], r, 2, (sx, 0, 0))
    def tdecal(self, pts, col):
        self.poly(pts, col, 0, (0, 0, 1), 0, .08)
    # 被 SVG 版用來補畫的平面：3D 不需要
    def poly3(self, Q, fill, extra=''): pass

    # ── 實體 ──
    def box(self, x, y, z, w, d, h, m, top=True, skip=''):
        t, l, r = m
        self.rec('b', x, y, z, w, d, h, self.ci(t), self.ci(l), self.ci(r), skip)
    def penrose_y(self, x, y, z, w, d, h, m):
        # 少畫最後一格、不封末端：從預設角度看，正好接上 Z 柱底部
        self.box(x, y, z, w, d - h, h, m, skip='L')
    def rock(self, x, y, z, w, d, h, m, seed=1, j=3):
        rnd = random.Random(seed)
        t, l, r = m
        dz = [rnd.uniform(-j, j) for _ in range(4)]
        A = (x, y, z+h+dz[0]); B = (x+w, y, z+h+dz[1]); Cc = (x+w, y+d, z+h+dz[2]); D = (x, y+d, z+h+dz[3])
        M = (x + w/2 + rnd.uniform(-w*.15, w*.15), y + d/2 + rnd.uniform(-d*.15, d*.15), z + h + rnd.uniform(0, j*1.3))
        b0, b1 = (x, y+d, z), (x+w, y+d, z)
        mid = (x + w*rnd.uniform(.35, .65), y+d, z + h*rnd.uniform(.3, .6))
        c0, c1 = (x+w, y, z), (x+w, y+d, z)
        mid2 = (x+w, y + d*rnd.uniform(.35, .65), z + h*rnd.uniform(.3, .6))
        cen = (x + w/2, y + d/2, z + h/2)
        po = lambda P, col, ref: self.poly_out(P, col, ref, cen)
        po([b0, b1, mid], shade(l, -.04), 1); po([b0, mid, D], shade(l, .05), 1); po([b1, Cc, D, mid], l, 1)
        po([c0, c1, mid2], shade(r, -.05), 2); po([c0, mid2, B], shade(r, .04), 2); po([c1, Cc, B, mid2], r, 2)
        po([A, B, M], shade(t, -.05), 0); po([B, Cc, M], shade(t, -.1), 0); po([Cc, D, M], t, 0); po([D, A, M], shade(t, .06), 0)
        # 背面與底面（旋轉後才看得到）
        a0 = (x, y, z)
        po([a0, c0, B, A], shade(l, -.02), 1); po([a0, b0, D, A], shade(r, .02), 2)
        po([a0, c0, c1, b0], shade(r, -.2), 2)
    def pyramid(self, x, y, z, w, d, hh, m):
        t, l, r = m
        ap = (x + w/2, y + d/2, z + hh); cen = (x + w/2, y + d/2, z + hh/3)
        self.poly_out([(x, y+d, z), (x+w, y+d, z), ap], l, 1, cen)
        self.poly_out([(x+w, y, z), (x+w, y+d, z), ap], r, 2, cen)
        self.poly_out([(x, y, z), (x+w, y, z), ap], l, 1, cen)
        self.poly_out([(x, y, z), (x, y+d, z), ap], r, 2, cen)
    # 面上的貼花：同時貼到對面，轉過去也有細節
    def _decal(self, bx, face, Q, fill, off):
        x, y, z, w, d = bx
        emit = 1 if fill.lower() in ('#ffe7a6', '#d9b86c', '#b8964f') else 0
        ref = 1 if face == 'L' else 2
        if face == 'L':
            self.poly([(x+u, y+d, z+v) for u, v in Q], fill, ref, (0, 1, 0), emit, off)
            self.poly([(x+w-u, y, z+v) for u, v in Q], fill, ref, (0, -1, 0), emit, off)
        else:
            self.poly([(x+w, y+u, z+v) for u, v in Q], fill, ref, (1, 0, 0), emit, off)
            self.poly([(x, y+d-u, z+v) for u, v in Q], fill, ref, (-1, 0, 0), emit, off)
    def arch(self, bx, face, u0, aw, v0, ah, fill, inner=None, seg=10):
        r = aw / 2; cu = u0 + r; cv = v0 + ah - r
        Q = [(u0, v0), (u0 + aw, v0), (u0 + aw, cv)]
        for i in range(1, seg):
            a = math.pi * i / seg
            Q.append((cu + r * math.cos(a), cv + r * math.sin(a)))
        Q.append((u0, cv))
        self._decal(bx, face, Q, fill, .08)
        if inner:
            Q2 = [(u0, v0), (u0 + aw*.28, v0), (u0 + aw*.28, cv + r*.85), (u0, cv)]
            self._decal(bx, face, Q2, inner, .14)
    def rectf(self, bx, face, u0, uw, v0, vh, fill):
        self._decal(bx, face, [(u0, v0), (u0+uw, v0), (u0+uw, v0+vh), (u0, v0+vh)], fill, .08)
    def ringf(self, bx, face, cu, cv, rr, fill, sw=1.6, spokes=6):
        x, y, z, w, d = bx
        hw = sw / self.k / 1.2247 / 2
        fp = lambda u, v: (x + u, y + d, z + v) if face == 'L' else (x + w, y + u, z + v)
        nrm = (0, 1, 0) if face == 'L' else (1, 0, 0); ref = 1 if face == 'L' else 2
        N = 28
        for i in range(N):
            a0, a1 = 2*math.pi*i/N, 2*math.pi*(i+1)/N
            Q = [fp(cu + (rr-hw)*math.cos(a0), cv + (rr-hw)*math.sin(a0)), fp(cu + (rr+hw)*math.cos(a0), cv + (rr+hw)*math.sin(a0)),
                 fp(cu + (rr+hw)*math.cos(a1), cv + (rr+hw)*math.sin(a1)), fp(cu + (rr-hw)*math.cos(a1), cv + (rr-hw)*math.sin(a1))]
            self.poly(Q, fill, ref, nrm, 0, .1)
        def disc(u, v, rad):
            self.poly([fp(u + rad*math.cos(2*math.pi*i/10), v + rad*math.sin(2*math.pi*i/10)) for i in range(10)], fill, ref, nrm, 0, .12)
        for i in range(spokes):
            a = 2*math.pi*i/spokes
            eu, ev = cu + rr*1.35*math.cos(a), cv + rr*1.35*math.sin(a)
            pu, pv = -math.sin(a)*hw, math.cos(a)*hw
            self.poly([fp(cu+pu, cv+pv), fp(eu+pu, ev+pv), fp(eu-pu, ev-pv), fp(cu-pu, cv-pv)], fill, ref, nrm, 0, .1)
            disc(eu, ev, hw*1.4)
        disc(cu, cv, hw*1.9)
    def battlement(self, x, y, z, w, d, m, s=4, gap=4, h=4):
        # 四邊都有城垛
        n = int(w // (s + gap))
        for i in range(n + 1):
            xx = x + i*(s+gap) - (0 if i < n else s)
            self.box(xx, y + d - s, z, s, s, h, m)
            self.box(xx, y, z, s, s, h, m)
        n2 = int(d // (s + gap))
        for i in range(1, n2):
            self.box(x + w - s, y + i*(s+gap), z, s, s, h, m)
            self.box(x, y + i*(s+gap), z, s, s, h, m)
    def cyl(self, X, Y, Z, r, h, base, topc=None):
        self.rec('c', X, Y, Z, r, h, self.ci(base), self.ci(topc or shade(base, .3)))
    def dome(self, X, Y, Z, r, base):
        self.rec('d', X, Y, Z, r, self.ci(base))
    def cone(self, X, Y, Z, r, hh, base):
        self.rec('k', X, Y, Z, r, hh, self.ci(base))
    def onion(self, X, Y, Z, r, base):
        self.rec('o', X, Y, Z, r, self.ci(base), self.ci(shade(base, -.3)), self.ci(shade(base, -.2)))
    def traveler(self, X, Y, Z, scarf='#e8745a', s=1.0):
        self.rec('t', X, Y, Z, s, self.ci(scarf))
    def flag(self, X, Y, Z, hh, col, pole='#5b5b5b'):
        self.rec('f', X, Y, Z, hh, self.ci(col), self.ci(pole))
    def finial(self, X, Y, Z, hh, col):
        self.rec('n', X, Y, Z, hh, self.ci(col))
    def tree(self, tx, ty, tz, r):
        self.cyl(tx, ty, tz, .8, 5, '#9b7a5a')
        self.rec('s', tx, ty, tz + 5 + r, r, self.ci('#5fbf8f'))
    def glow(self, X, Y, Z, r, col, op, dy=0):
        self.rec('g', X, Y, Z, r, col, op, dy)
    def waterfall(self, X, Y, Z0, Z1, wpx, rnd):
        for _ in range(16): rnd.uniform(0, 1); rnd.uniform(0, 1); rnd.uniform(0, 1)  # 保持亂數序列與 SVG 版一致
        self.rec('w', X, Y, Z0, Z1, wpx)

def build3d():
    orig = mvgen.Scene
    mvgen.Scene = Scene3D
    try:
        sc = {'sea': mvgen.scene_sea_hero(), 'dusk': mvgen.scene_dusk_hero(), 'night': mvgen.scene_night_hero(), 'monet': mvgen.scene_monet_hero(), 'noct': mvgen.scene_noct_hero(), 'snow': mvgen.scene_snow_hero()}
    finally:
        mvgen.Scene = orig
    pivots = {'sea': (0, 0), 'dusk': (-6, 0), 'night': (-6, 0), 'monet': (0, 0), 'noct': (-4, 0), 'snow': (-10, 0)}
    data, backs, fronts, defs = {}, [], [], ''
    for k, s in sc.items():
        data[k] = {'ox': s.ox, 'oy': s.oy, 'k': s.k, 'pv': pivots[k], 'pal': s.pal, 'pr': s.prims, 'paint': 1 if k == 'monet' else 0}
        defs += ''.join(s.defs)
        backs.append(f'<g class="sc sc-{k}">{"".join(s.back)}</g>')
        fronts.append(f'<g class="sc sc-{k}">{"".join(s.front)}</g>')
    mist = ('<linearGradient id="mist3" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--mist)" stop-opacity="0"/>'
            '<stop offset="1" stop-color="var(--mist)" stop-opacity=".55"/></linearGradient>')
    html = ('<svg class="mvhero mv3 mv3b" viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs>' + defs + mist + '</defs>' +
            ''.join(backs) + '</svg>'
            '<canvas class="mvhero mv3 mv3c" aria-label="可拖曳旋轉的 3D 建築"></canvas>'
            '<svg class="mvhero mv3 mv3f" viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true">' +
            ''.join(fronts) + '<rect x="0" y="228" width="400" height="72" fill="url(#mist3)"/></svg>'
            '<span class="mv3 mv3hint">⟲ 拖曳旋轉</span>')
    js = json.dumps(data, separators=(',', ':'), ensure_ascii=False)
    return html, js

if __name__ == '__main__':
    path, jspath = sys.argv[1], sys.argv[2]
    h = open(path, encoding='utf8').read()
    html, data = build3d()
    # 移除舊的 3D 區塊
    h = re.sub(r'<svg class="mvhero mv3 mv3b".*?<span class="mv3 mv3hint">.*?</span>', '', h, flags=re.S)
    h = re.sub(r'\n<script id="mv3d-data".*?</script>', '', h, flags=re.S)
    h = re.sub(r'\n<script id="mv3d-run">.*?</script>', '', h, flags=re.S)
    i = h.index('<svg class="bow"')
    h = h[:i] + html + h[i:]
    runtime = open(jspath, encoding='utf8').read()
    h = h.replace('</body>', f'<script id="mv3d-data" type="application/json">{data}</script>\n<script id="mv3d-run">{runtime}</script>\n</body>', 1)
    open(path, 'w', encoding='utf8').write(h)
    print('ok 3d', len(html), len(data))
