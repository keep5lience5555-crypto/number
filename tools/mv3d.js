// ── 封面 3D 建築：原生 WebGL，等角正交投影，可拖曳旋轉（放開後停在 90° 的倍數）──
(function(){
  var h1 = document.querySelector('h1');
  var cv = document.querySelector('canvas.mv3c');
  var dataEl = document.getElementById('mv3d-data');
  if (!h1 || !cv || !dataEl) return;
  var gl = null;
  try { gl = cv.getContext('webgl', { antialias: true, alpha: true, premultipliedAlpha: true }); } catch (e) {}
  if (!gl) return;
  var DATA = JSON.parse(dataEl.textContent);
  var C30 = Math.cos(Math.PI / 6);
  var LV = (function(){ var x = .1, y = .45, z = 1, l = Math.hypot(x, y, z); return [x/l, y/l, z/l]; })();
  function Lf(n){ return .45 + .6 * Math.max(0, n[0]*LV[0] + n[1]*LV[1] + n[2]*LV[2]); }
  var REF = [[0,0,1],[0,1,0],[1,0,0]].map(function(n){ return 1 / Lf(n); });
  function rgb(h){ h = h.replace('#',''); return [parseInt(h.substr(0,2),16)/255, parseInt(h.substr(2,2),16)/255, parseInt(h.substr(4,2),16)/255]; }

  // ── 著色器 ──
  var VS = 'precision highp float;attribute vec3 p;attribute vec3 n;attribute vec3 c;attribute vec2 ke;' +
    'uniform vec4 vb;uniform vec3 pj;uniform vec3 rt;uniform vec3 lv;varying vec3 vc;varying float vl;' +
    'void main(){vec2 d=p.xy-rt.xy;float cs=cos(rt.z),sn=sin(rt.z);vec3 P=vec3(vec2(d.x*cs-d.y*sn,d.x*sn+d.y*cs)+rt.xy,p.z);' +
    'vec3 N=vec3(n.x*cs-n.y*sn,n.x*sn+n.y*cs,n.z);float L=.45+.6*max(dot(N,lv),0.);vl=L;vc=min(mix(c*L*ke.x,c,ke.y),vec3(1.));' +
    'float sx=pj.x+(P.x-P.y)*' + C30.toFixed(6) + '*pj.z;float sy=pj.y+((P.x+P.y)*.5-P.z)*pj.z;' +
    'gl_Position=vec4(sx*vb.x+vb.z,sy*vb.y+vb.w,-(P.x+P.y+P.z)/1500.,1.);}';
  var FS = 'precision mediump float;varying vec3 vc;varying float vl;uniform float pt;uniform float ps;' +
    'float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}' +
    'float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}' +
    'void main(){vec3 c=vc;if(pt>0.){vec2 q=gl_FragCoord.xy/ps;' +
    'float a=n(vec2(q.x*.07+q.y*.02,q.y*.32)),b=n(vec2(q.x*.3,q.y*.08-q.x*.015)+7.3),e=n(q*.6+3.1);' +
    'float k=(a*.5+b*.35+e*.15)-.5;c*=1.+k*.16*pt;' +
    'c=mix(c,c*vec3(.9,.9,1.12)+vec3(.02,0.,.04),pt*(1.-vl)*.55);' +
    'c=mix(c,c+vec3(.06,.05,0.),pt*max(k,0.)*.8);}' +
    'gl_FragColor=vec4(min(c,vec3(1.)),1.);}';
  var VS2 = 'precision highp float;attribute vec3 p;attribute vec4 c;attribute vec2 u;uniform vec4 vb;varying vec4 vc;varying vec2 vu;' +
    'void main(){vc=c;vu=u;gl_Position=vec4(p.x*vb.x+vb.z,p.y*vb.y+vb.w,clamp(-p.z/1500.,-.999,.999),1.);}';
  var FS2 = 'precision mediump float;varying vec4 vc;varying vec2 vu;void main(){float a=vc.a*(1.-smoothstep(.75,1.,length(vu)));gl_FragColor=vec4(vc.rgb*a,a);}';
  function prog(vs, fs){
    function sh(t, s){ var o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw gl.getShaderInfoLog(o); return o; }
    var p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw gl.getProgramInfoLog(p);
    return p;
  }
  var P1, P2;
  try { P1 = prog(VS, FS); P2 = prog(VS2, FS2); } catch (e) { return; }
  var A1 = { p: gl.getAttribLocation(P1,'p'), n: gl.getAttribLocation(P1,'n'), c: gl.getAttribLocation(P1,'c'), ke: gl.getAttribLocation(P1,'ke') };
  var U1 = { vb: gl.getUniformLocation(P1,'vb'), pj: gl.getUniformLocation(P1,'pj'), rt: gl.getUniformLocation(P1,'rt'), lv: gl.getUniformLocation(P1,'lv'), pt: gl.getUniformLocation(P1,'pt'), ps: gl.getUniformLocation(P1,'ps') };
  var A2 = { p: gl.getAttribLocation(P2,'p'), c: gl.getAttribLocation(P2,'c'), u: gl.getAttribLocation(P2,'u') };
  var U2 = { vb: gl.getUniformLocation(P2,'vb') };

  // ── 幾何建構（座標系與 SVG 產生器相同：Z 朝上）──
  function Builder(){ this.v = []; }
  Builder.prototype.vert = function(p, n, col, kinv, emit){ this.v.push(p[0],p[1],p[2], n[0],n[1],n[2], col[0],col[1],col[2], kinv, emit); };
  Builder.prototype.tri = function(a, b, c, na, nb, nc, col, kinv, emit){ this.vert(a,na,col,kinv,emit); this.vert(b,nb,col,kinv,emit); this.vert(c,nc,col,kinv,emit); };
  Builder.prototype.fan = function(P, n, col, kinv, emit){ for (var i = 1; i < P.length - 1; i++) this.tri(P[0], P[i], P[i+1], n, n, n, col, kinv, emit); };
  Builder.prototype.quad = function(a, b, c, d, n, col, kinv){ this.fan([a,b,c,d], n, col, kinv, 0); };

  function buildScene(S){
    var B = new Builder(), pal = S.pal.map(rgb), K = S.k, KS = REF[1];
    function box(x,y,z,w,d,h,t,l,r,skip){
      var X1 = x+w, Y1 = y+d, Z1 = z+h;
      B.quad([x,y,Z1],[X1,y,Z1],[X1,Y1,Z1],[x,Y1,Z1],[0,0,1],t,REF[0]);
      if (skip.indexOf('L') < 0) B.quad([x,Y1,z],[X1,Y1,z],[X1,Y1,Z1],[x,Y1,Z1],[0,1,0],l,REF[1]);
      B.quad([X1,y,z],[X1,Y1,z],[X1,Y1,Z1],[X1,y,Z1],[1,0,0],r,REF[2]);
      B.quad([x,y,z],[X1,y,z],[X1,y,Z1],[x,y,Z1],[0,-1,0],l,REF[1]);
      B.quad([x,y,z],[x,Y1,z],[x,Y1,Z1],[x,y,Z1],[-1,0,0],r,REF[2]);
      B.quad([x,y,z],[X1,y,z],[X1,Y1,z],[x,Y1,z],[0,0,-1],r,REF[2]);
    }
    function lathe(X,Y,Z,prof,col,top){ // prof: [[rho,z,nrho,nz],...]
      var N = 28;
      for (var j = 0; j < prof.length - 1; j++){
        var a = prof[j], b = prof[j+1];
        for (var i = 0; i < N; i++){
          var t0 = 2*Math.PI*i/N, t1 = 2*Math.PI*(i+1)/N, c0 = Math.cos(t0), s0 = Math.sin(t0), c1 = Math.cos(t1), s1 = Math.sin(t1);
          var p00 = [X+a[0]*c0, Y+a[0]*s0, Z+a[1]], p01 = [X+a[0]*c1, Y+a[0]*s1, Z+a[1]], p10 = [X+b[0]*c0, Y+b[0]*s0, Z+b[1]], p11 = [X+b[0]*c1, Y+b[0]*s1, Z+b[1]];
          var n00 = [a[2]*c0, a[2]*s0, a[3]], n01 = [a[2]*c1, a[2]*s1, a[3]], n10 = [b[2]*c0, b[2]*s0, b[3]], n11 = [b[2]*c1, b[2]*s1, b[3]];
          B.tri(p00,p01,p11,n00,n01,n11,col,KS,0); B.tri(p00,p11,p10,n00,n11,n10,col,KS,0);
        }
      }
      if (top){ var e = prof[prof.length-1], P = []; for (var i2 = 0; i2 < N; i2++){ var t = 2*Math.PI*i2/N; P.push([X+e[0]*Math.cos(t), Y+e[0]*Math.sin(t), Z+e[1]]); } B.fan(P,[0,0,1],top,REF[0],0); }
    }
    function cyl(X,Y,Z,r,h,col,topc){ lathe(X,Y,Z,[[r,0,1,0],[r,h,1,0]],col,topc); }
    function sphere(X,Y,Z,r,col,from){
      var prof = [], M = 10;
      for (var j = from || 0; j <= M; j++){ var ph = -Math.PI/2 + Math.PI*j/M; prof.push([r*Math.cos(ph), r*Math.sin(ph), Math.cos(ph), Math.sin(ph)]); }
      lathe(X,Y,Z,prof,col,null);
    }
    function cone(X,Y,Z,r,hh,col){
      var l = Math.hypot(r, hh); lathe(X,Y,Z,[[r,0,hh/l,r/l],[0.001,hh,hh/l,r/l]],col,null);
    }
    function onion(X,Y,Z,r,col,c2,c3){
      var H = 2.817*r, P0 = [.8*r,0], P1 = [1.55*r,.35*H], P2 = [.9*r,.75*H], P3 = [0.001,H], prof = [];
      for (var i = 0; i <= 14; i++){
        var t = i/14, mt = 1-t;
        var x = mt*mt*mt*P0[0] + 3*mt*mt*t*P1[0] + 3*mt*t*t*P2[0] + t*t*t*P3[0];
        var z = mt*mt*mt*P0[1] + 3*mt*mt*t*P1[1] + 3*mt*t*t*P2[1] + t*t*t*P3[1];
        var dx = 3*mt*mt*(P1[0]-P0[0]) + 6*mt*t*(P2[0]-P1[0]) + 3*t*t*(P3[0]-P2[0]);
        var dz = 3*mt*mt*(P1[1]-P0[1]) + 6*mt*t*(P2[1]-P1[1]) + 3*t*t*(P3[1]-P2[1]);
        var l = Math.hypot(dx, dz) || 1; prof.push([x, z, dz/l, -dx/l]);
      }
      prof[prof.length-1][2] = 0; prof[prof.length-1][3] = 1;
      lathe(X,Y,Z,prof,col,null);
      cyl(X,Y,Z+H,.28,9,c2,c2);
      sphere(X,Y,Z+H+9,1.6/(K*1.2247),c3);
    }
    // 螢幕平面上的薄片（旗、圍巾）：dx 向右、dy 向下，單位為「世界單位」
    function sheet(base, pts, col, emit, eps){
      var P = pts.map(function(q){ var a = q[0]/(2*C30); return [base[0]+a+eps, base[1]-a+eps, base[2]-q[1]+eps]; });
      var n = [Math.SQRT1_2, Math.SQRT1_2, 0];
      for (var i = 1; i < P.length - 1; i++) B.tri(P[0],P[i],P[i+1],n,n,n,col,KS,emit);
    }
    var fx = [];
    S.pr.forEach(function(q){
      var t = q[0];
      if (t === 'b') box(q[1],q[2],q[3],q[4],q[5],q[6],pal[q[7]],pal[q[8]],pal[q[9]],q[10]);
      else if (t === 'p'){
        var P = []; for (var i = 7; i < q.length; i += 3) P.push([q[i],q[i+1],q[i+2]]);
        B.fan(P,[q[4],q[5],q[6]],pal[q[1]],REF[q[2]],q[3]);
      }
      else if (t === 'c') cyl(q[1],q[2],q[3],q[4],q[5],pal[q[6]],pal[q[7]]);
      else if (t === 'd') sphere(q[1],q[2],q[3],q[4],pal[q[5]],5);
      else if (t === 'k') cone(q[1],q[2],q[3],q[4],q[5],pal[q[6]]);
      else if (t === 'o') onion(q[1],q[2],q[3],q[4],pal[q[5]],pal[q[6]],pal[q[7]]);
      else if (t === 's') sphere(q[1],q[2],q[3],q[4]*1.25/(1.2247*K),pal[q[5]]);
      else if (t === 'n'){ cyl(q[1],q[2],q[3],.7/(K*1.2247),q[4],pal[q[5]],pal[q[5]]); sphere(q[1],q[2],q[3]+q[4],1.8/(K*1.2247),pal[q[5]]); }
      else if (t === 't'){
        var X = q[1], Y = q[2], Z = q[3], s = q[4];
        cone(X,Y,Z,3.2*s/1.2247,10*s,rgb('#fbfbf7'));
        sphere(X,Y,Z+11.6*s,2.4*s/1.2247,rgb('#fbfbf7'));
        sheet([X,Y,Z],[[-2*s,-9*s],[2.2*s,-9.6*s],[5*s,-6*s],[1.5*s,-8*s]],pal[q[5]],.35,1.6*s);
      }
      else if (t === 'f'){
        var hh = q[4], k = K;
        cyl(q[1],q[2],q[3],.65/(k*1.2247),hh,pal[q[6]],pal[q[6]]);
        var pts = [[4,4],[0,0],[6,-1.5],[12,1],[22,2],[16,6],[21,10],[12,9],[6,7],[0,8]].map(function(v){ return [v[0]/k, v[1]/k]; });
        sheet([q[1],q[2],q[3]+hh],pts,pal[q[5]],.25,.3);
      }
      else fx.push(q);
    });
    var buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(B.v), gl.STATIC_DRAW);
    var rnd = (function(s){ return function(){ s = (s * 16807) % 2147483647; return s / 2147483647; }; })(7);
    var parts = [];
    for (var i = 0; i < 18; i++) parts.push({ ph: rnd(), sp: .25 + rnd()*.2, dx: rnd()*2-1, r: .6 + rnd()*.9 });
    return { buf: buf, n: B.v.length / 11, fx: fx, parts: parts, S: S };
  }

  // ── 狀態 ──
  var cache = {}, cur = null, key = null;
  var spin = 0.2, dir = -1, lastF = 0, resumeAt = 0, t0 = 0; // 自動旋轉：約 31 秒一圈；開場先轉快再放慢
  var th = -0.5, target = 0, dragging = false, dragX = 0, dragTh = 0, lastX = 0, lastT = 0, vel = 0;
  var W = 1, H = 1, dpr = 1, vb = [0,0,0,0], scl = 1;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var qbuf = gl.createBuffer();
  function themeKey(){ var t = document.documentElement.dataset.theme || ''; return t.indexOf('mv-') === 0 ? t.slice(3) : null; }
  function setTheme(){
    var prev = key;
    key = themeKey();
    if (!key || !DATA[key]) { cur = null; return; }
    if (prev && prev !== key) { th = target = 0; dragging = false; }
    if (!cache[key]) cache[key] = buildScene(DATA[key]);
    cur = cache[key]; kick();
  }
  function resize(){
    var r = cv.getBoundingClientRect();
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = Math.max(1, r.width); H = Math.max(1, r.height);
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    scl = Math.max(W / 400, H / 300);
    var ox = (W - 400 * scl) / 2, oy = (H - 300 * scl) / 2;
    vb = [2 * scl / W, -2 * scl / H, 2 * ox / W - 1, 1 - 2 * oy / H];
    kick();
  }
  function proj(S, X, Y, Z){
    var cs = Math.cos(th), sn = Math.sin(th), dx = X - S.pv[0], dy = Y - S.pv[1];
    var x = dx*cs - dy*sn + S.pv[0], y = dx*sn + dy*cs + S.pv[1];
    return [S.ox + (x - y) * C30 * S.k, S.oy + ((x + y) * .5 - Z) * S.k, x + y + Z];
  }

  // ── 透明效果（光暈、瀑布、光點）──
  function fxQuads(now){
    var S = cur.S, v = [];
    function q(cx, cy, d, rx, ry, col, a){ // 圓形光斑
      var c = rgb(col);
      [[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]].forEach(function(o){ v.push(cx + o[0]*rx, cy + o[1]*ry, d, c[0], c[1], c[2], a, o[0], o[1]); });
    }
    cur.fx.forEach(function(f){
      if (f[0] === 'g'){ var p = proj(S, f[1], f[2], f[3]); q(p[0], p[1] + f[7], 9999, f[4], f[4], f[5], f[6] * 1.25); }
      else if (f[0] === 'w'){
        var a = proj(S, f[1], f[2], f[3]), b = proj(S, f[1], f[2], f[4]), w = f[5] * S.k;
        var m = [a[0] + (b[0]-a[0])*.6, a[1] + (b[1]-a[1])*.6, a[2] + (b[2]-a[2])*.6];
        var c1 = rgb('#d7fbff'), c2 = rgb('#5fd8f0');
        function seg(A, B, ca, aa, cb, ab){
          var L = [[A[0]-w*.6, A[1], A[2], ca, aa], [A[0]+w*.6, A[1]-w*.35, A[2], ca, aa], [B[0]+w*.6, B[1]-w*.35, B[2], cb, ab], [B[0]-w*.6, B[1], B[2], cb, ab]];
          [0,1,2,0,2,3].forEach(function(i){ var e = L[i]; v.push(e[0], e[1], e[2], e[3][0], e[3][1], e[3][2], e[4], 0, 0); });
        }
        seg(a, m, c1, .95, c2, .5); seg(m, b, c2, .5, c2, 0);
        q(a[0], a[1], a[2] + 1, w, w * .4, '#d7fbff', .7);
        var t = reduce ? 0 : now / 1000;
        cur.parts.forEach(function(pt){
          var u = (pt.ph + t * pt.sp) % 1, al = Math.min(1, u * 4) * (1 - u);
          q(a[0] + pt.dx * w, a[1] + (b[1] - a[1]) * .8 * u, a[2] + 1, pt.r, pt.r, '#d7fbff', .95 * al);
        });
      }
    });
    return v;
  }

  // ── 繪製 ──
  var raf = 0, visible = true;
  function kick(){ if (!raf) raf = requestAnimationFrame(frame); }
  document.addEventListener('visibilitychange', function(){ lastF = 0; });
  function frame(now){
    raf = 0;
    if (!cur || !visible) return;
    // 遊戲中（對戰畫面）完全停止繪製，省電；回大廳時由 class 監聽重新啟動
    if (document.documentElement.classList.contains('in-game')) { lastF = 0; return; }
    var moving = false;
    now = now || performance.now();
    // 大廳自動旋轉限約每秒 30 格（拖曳時維持全速）
    if (!dragging && lastF && now - lastF < 30) { kick(); return; }
    var dt = lastF ? Math.min(.05, (now - lastF) / 1000) : 0; lastF = now;
    if (!dragging){
      var d = target - th;
      if (!t0) t0 = now;
      var boost = 2.4 * Math.exp(-(now - t0) / 1100);   // 開場：一打開就轉一段，再慢下來
      if (now >= resumeAt){ th += (spin + boost) * dt * dir; target = th; moving = true; }
      else if (Math.abs(d) > .0005){ th += d * (reduce ? 1 : .11); moving = true; } else th = target;
    }
    gl.viewport(0, 0, cv.width, cv.height);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    var S = cur.S;
    // 實體
    gl.useProgram(P1); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(true); gl.disable(gl.BLEND);
    gl.uniform4fv(U1.vb, vb); gl.uniform3f(U1.pj, S.ox, S.oy, S.k); gl.uniform3f(U1.rt, S.pv[0], S.pv[1], th); gl.uniform3fv(U1.lv, LV); gl.uniform1f(U1.pt, S.paint || 0); gl.uniform1f(U1.ps, dpr * scl * .9);
    gl.bindBuffer(gl.ARRAY_BUFFER, cur.buf);
    var st = 44;
    gl.enableVertexAttribArray(A1.p); gl.vertexAttribPointer(A1.p, 3, gl.FLOAT, false, st, 0);
    gl.enableVertexAttribArray(A1.n); gl.vertexAttribPointer(A1.n, 3, gl.FLOAT, false, st, 12);
    gl.enableVertexAttribArray(A1.c); gl.vertexAttribPointer(A1.c, 3, gl.FLOAT, false, st, 24);
    gl.enableVertexAttribArray(A1.ke); gl.vertexAttribPointer(A1.ke, 2, gl.FLOAT, false, st, 36);
    gl.drawArrays(gl.TRIANGLES, 0, cur.n);
    [A1.p, A1.n, A1.c, A1.ke].forEach(function(a){ gl.disableVertexAttribArray(a); });
    // 透明效果
    var hasFx = cur.fx.length > 0;
    if (hasFx){
      var v = fxQuads(now || 0);
      gl.useProgram(P2); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      gl.uniform4fv(U2.vb, vb);
      gl.bindBuffer(gl.ARRAY_BUFFER, qbuf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(v), gl.DYNAMIC_DRAW);
      gl.enableVertexAttribArray(A2.p); gl.vertexAttribPointer(A2.p, 3, gl.FLOAT, false, 36, 0);
      gl.enableVertexAttribArray(A2.c); gl.vertexAttribPointer(A2.c, 4, gl.FLOAT, false, 36, 12);
      gl.enableVertexAttribArray(A2.u); gl.vertexAttribPointer(A2.u, 2, gl.FLOAT, false, 36, 28);
      gl.drawArrays(gl.TRIANGLES, 0, v.length / 9);
      [A2.p, A2.c, A2.u].forEach(function(a){ gl.disableVertexAttribArray(a); });
      gl.depthMask(true);
    }
    var animFx = hasFx && !reduce && cur.fx.some(function(f){ return f[0] === 'w'; });
    if (moving || dragging || animFx) kick();
  }
  // 光暈不受深度遮擋（同 SVG 版疊在最上層）：深度值 9999 → 夾到最近
  // ── 拖曳 ──
  var Q = Math.PI / 2;
  cv.addEventListener('pointerdown', function(e){
    dragging = true; dragX = lastX = e.clientX; dragTh = th; lastT = performance.now(); vel = 0;
    try { cv.setPointerCapture(e.pointerId); } catch (er) {}
    h1.classList.add('mv3used'); kick();
  });
  cv.addEventListener('pointermove', function(e){
    if (!dragging) return;
    var now = performance.now(), dx = e.clientX - lastX;
    if (now > lastT) vel = vel * .6 + (dx / (now - lastT)) * .4;
    lastX = e.clientX; lastT = now;
    th = dragTh - (e.clientX - dragX) / W * Math.PI * 1.1;
    kick();
  });
  function end(){
    if (!dragging) return;
    dragging = false;
    target = th - vel * 0.35 * Math.PI / 2;   // 甩動的慣性
    if (Math.abs(vel) > .05) dir = vel > 0 ? -1 : 1;  // 往哪甩就往哪轉
    resumeAt = performance.now() + 2200;           // 放手後稍停，再繼續慢慢轉
    kick();
  }
  cv.addEventListener('pointerup', end); cv.addEventListener('pointercancel', end); cv.addEventListener('lostpointercapture', end);

  if ('ResizeObserver' in window) new ResizeObserver(resize).observe(cv); else window.addEventListener('resize', resize);
  if ('IntersectionObserver' in window) new IntersectionObserver(function(es){ visible = es[0].isIntersecting; if (visible) kick(); }).observe(cv);
  document.addEventListener('visibilitychange', function(){ if (!document.hidden) kick(); });
  new MutationObserver(setTheme).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  new MutationObserver(function(){ if (!document.documentElement.classList.contains('in-game')) { lastF = 0; kick(); } }).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  h1.classList.add('has3d');
  resize(); setTheme();
  // 閒置時預先建好其他主題的 3D 模型，切換主題時就不用現場計算
  var pre = Object.keys(DATA);
  (function prebuild(){
    var k = pre.shift(); if (!k) return;
    if (!cache[k]) cache[k] = buildScene(DATA[k]);
    var ric = window.requestIdleCallback || function(f){ return setTimeout(f, 200); };
    ric(prebuild);
  })();
})();
