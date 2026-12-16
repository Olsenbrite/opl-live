// The trophy as a live 3D object (WebGL2, no library, no model file): the same formulas and studio lamps as art/trophy.py, at phone resolution.
// trophy3d(canvas, {still, onTurn}) -> stop(); throws where WebGL2 is missing (the caller keeps the picture).
const TAU = 2 * Math.PI, {sin, cos, abs, min, max, hypot, sqrt, round} = Math;
const ss = (a, b, x) => { const t = min(max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t) };
const sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const norm = a => { const l = sqrt(dot(a, a)) || 1; return a.map(x => x / l) };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
function spline(p, n = 16) {   // Catmull-Rom through the points
  const L = p.length - 1, P = [p[0].map((x, i) => 2 * x - p[1][i]), ...p, p[L].map((x, i) => 2 * x - p[L - 1][i])], o = [];
  for (let s = 0; s < L; s++) for (let k = 0; k < n; k++) { const t = k / n, [a, b, c, d] = P.slice(s, s + 4);
    o.push(b.map((_, i) => .5 * (2 * b[i] + (c[i] - a[i]) * t + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t * t + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * t ** 3))) }
  return [...o, p[L]];
}
function fillet(p, rad) {   // a polyline with rounded corners, so every edge catches light
  const o = [p[0]];
  for (let i = 1; i < p.length - 1; i++) { const b = p[i], u = sub(p[i - 1], b), v = sub(p[i + 1], b), lu = hypot(...u), lv = hypot(...v), r = min(rad, .48 * lu, .48 * lv);
    for (let k = 0; k <= 4; k++) { const t = k / 4; o.push(b.map((x, j) => (1 - t) ** 2 * (x + u[j] / lu * r) + 2 * t * (1 - t) * x + t * t * (x + v[j] / lv * r))) } }
  return [...o, p[p.length - 1]];
}
function resample(p, n) {   // n points evenly along the line
  const d = [0]; for (let i = 1; i < p.length; i++) d.push(d[i - 1] + hypot(...sub(p[i], p[i - 1])));
  let j = 0; return Array.from({length: n}, (_, k) => { const s = d[d.length - 1] * k / (n - 1); while (j < p.length - 2 && d[j + 1] < s) j++;
    const t = (s - d[j]) / (d[j + 1] - d[j] || 1); return p[j].map((x, i) => x + (p[j + 1][i] - x) * t) });
}
const GOLD = 0, BOWL = 1, ONYX = 2, INSIDE = 3;

function build() {   // -> {v: position, normal, cavity, part; i: triangles}
  const v = [], idx = [];
  function grid(rows, cols, at, part, flip = 1) {   // at(row, column) -> [x, y, z, cavity]; the columns wrap round
    const P = []; for (let a = 0; a < rows; a++) for (let b = 0; b < cols; b++) P.push(at(a, b));
    const base = v.length / 8, p = (a, b) => P[min(max(a, 0), rows - 1) * cols + (b + cols) % cols];
    for (let a = 0; a < rows; a++) for (let b = 0; b < cols; b++) { const q = p(a, b), du = sub(p(a, b + 1), p(a, b - 1)), dv = sub(p(a + 1, b), p(a - 1, b)), n = norm(cross(du, dv));
      v.push(q[0], q[1], q[2], n[0] * flip, n[1] * flip, n[2] * flip, q[3] || 0, part(a));
      if (a < rows - 1) { const i = base + a * cols + b, j = base + a * cols + (b + 1) % cols; idx.push(i, j, j + cols, i, j + cols, i + cols) } }
  }
  function lathe(prof, part, cols, rows, relief) {   // revolve (r, z); relief(theta, r, z) -> [height along the normal, cavity]
    const p = rows ? resample(prof, rows) : prof, n = p.length;
    grid(n, cols, (a, b) => { const th = TAU * b / cols, [r, z] = p[a], t = norm(sub(p[min(a + 1, n - 1)], p[max(a - 1, 0)])), [h, c] = relief ? relief(th, r, z) : [0, 0], R = r + t[1] * h;
      return [R * cos(th), R * sin(th), z - t[0] * h, c] }, typeof part === 'function' ? part : () => part);
  }
  const ring = (r, z, a, b = a) => lathe(Array.from({length: 13}, (_, i) => { const k = TAU * (i / 12 - .5); return [r + a * cos(k), z + b * sin(k)] }), GOLD, 120);
  // bowl: the 18 swirling lobes are in the shape; their edges and the hexagon band are drawn by the shader
  const outer = resample(spline([[.10, 1.70], [.24, 1.745], [.47, 1.92], [.66, 2.20], [.755, 2.55], [.785, 2.9], [.805, 3.2], [.86, 3.5], [.985, 3.80]]), 90);
  const rest = [[1.005, 3.825], [1.012, 3.85], [1, 3.873], [.975, 3.878], [.952, 3.865], ...resample(spline([[.935, 3.81], [.815, 3.5], [.76, 3.2], [.74, 2.9], [.70, 2.5], [.55, 2.1], [.3, 1.88], [.001, 1.82]]), 40)];
  lathe([...outer, ...rest], a => a < 90 ? BOWL : a < 95 ? GOLD : INSIDE, 288, 0, (th, r, z) => { if (z > 3 || r < .1) return [0, 0];
    const l = abs(cos(9 * th + 2.1 * (z - 1.7))), g = ss(0, .10, 2.5 + .22 * l ** .7 - z) * ss(1.74, 1.95, z); return [.06 * g * (l - .25), 0] });
  ring(.795, 2.838, .024); ring(.822, 3.262, .024); ring(.785, 2.794, .011); ring(.832, 3.306, .011);
  // stem: fluted foot, collars, hexagon nut, neck
  lathe([...fillet([[.001, .86], [.60, .86], [.60, .90], [.565, .925]], .012), ...resample(spline([[.55, .93], [.40, .985], [.245, 1.10], [.155, 1.26], [.125, 1.40]]), 40)], GOLD, 288, 0, (th, r, z) => {
    const l = abs(cos(9 * th - 1.6 * z)), g = ss(.955, 1, z) * ss(0, .16, 1.36 - z); return [-.028 * g * (1 - l) * sqrt(r / .4), g * (1 - ss(0, .14, l)) * .7] });
  ring(.13, 1.40, .035, .022); ring(.13, 1.65, .035, .022);
  lathe(fillet([[.12, 1.425], [.20, 1.435], [.245, 1.475], [.245, 1.575], [.20, 1.615], [.12, 1.625]], .02), GOLD, 144, 0, (th, r) => { const a = th % (TAU / 6) - TAU / 12; return [r * (min(cos(TAU / 12) / cos(a), .975) - 1), 0] });
  lathe(spline([[.115, 1.64], [.105, 1.68], [.16, 1.725], [.10, 1.76]], 8), GOLD, 72);
  // plinth: two onyx drums between gold rings, the upper ring cut as a gear
  lathe(fillet([[.001, 0], [.86, 0], [.86, .055], [.80, .085], [.5, .085]], .014), GOLD, 144);
  lathe(fillet([[.70, .08], [.775, .08], [.735, .46], [.6, .46]], .012), ONYX, 144);
  lathe(fillet([[.6, .455], [.775, .455], [.775, .495], [.72, .52], [.5, .52]], .012), GOLD, 144);
  lathe(fillet([[.6, .515], [.665, .515], [.645, .765], [.5, .765]], .012), ONYX, 144);
  lathe(fillet([[.5, .765], [.62, .765], [.685, .765], [.695, .775], [.695, .855], [.685, .865], [.62, .865], [.3, .865]], .008), GOLD, 528, 0, (th, r) => { const w = r > .625 ? 1 - ss(-.35, .35, sin(44 * th)) : 0; return [-.038 * w, w * .55] });
  // handles: two ribbons a side spiral round one another from the nut up to the rim
  const n = 150, arc = resample(spline([[.17, 1.50], [.44, 1.55], [.82, 1.80], [1.12, 2.22], [1.27, 2.72], [1.27, 3.20], [1.14, 3.54], [.97, 3.63], [.86, 3.52]]), 49);
  const key = k => { const s = spline(k.map(x => [x]), 20); return u => { const f = u * (s.length - 1), i = min(f | 0, s.length - 2); return s[i][0] + (s[i + 1][0] - s[i][0]) * (f - i) } };
  const W = key([.045, .075, .105, .115, .11, .085, .05]), H = key([.035, .04, .045, .045, .045, .04, .035]), pw = x => Math.sign(x) * abs(x) ** 1.35;
  for (const sg of [1, -1]) {
    for (const k of [0, 1]) {
      const c = resample(spline(arc.map(([x, z], i) => { const u = i / 48, t = norm(sub(arc[min(i + 1, 48)], arc[max(i - 1, 0)])), ph = TAU * u + Math.PI * k + .6, rho = .105 * ss(0, .25, u) * ss(0, .22, 1 - u) + .012;
        return [sg * (x - t[1] * rho * cos(ph)), sg * rho * sin(ph), z + t[0] * rho * cos(ph)] }), 4), n);
      const F = c.map((q, i) => { const T = norm(sub(c[min(i + 1, n - 1)], c[max(i - 1, 0)])), B = norm(sub([0, 1, 0], T.map(x => x * T[1]))), N = cross(T, B), a = sg * 1.8 * i / (n - 1), E = (p, r) => N.map((x, j) => x * p + B[j] * r);
        return [q, E(cos(a), sin(a)), E(-sin(a), cos(a)), W(i / (n - 1)), H(i / (n - 1))] });
      grid(n, 28, (i, b) => { const [q, E1, E2, w, h] = F[i], t = TAU * b / 28, x = w * pw(cos(t)), y = h * pw(sin(t)); return q.map((s, j) => s + x * E1[j] + y * E2[j]) }, () => GOLD, -1);
    }
    grid(17, 32, (a, b) => { const s = sin(Math.PI * a / 16), t = TAU * b / 32; return [sg * .895 + .06 * s * cos(t), .085 * s * sin(t), 3.545 + .075 * cos(Math.PI * a / 16)] }, () => GOLD, -1);   // boss over the joint with the bowl
  }
  return {v: new Float32Array(v), i: new Uint32Array(idx)};
}

// the studio: [place, width, height, power, colour, aim, soft edge], as in art/trophy.py
const BOX = [[[-7.5, -6.5, -.5], 8.5, 16, 3.4, [1, .95, .88], 0, .5], [[7.2, -4.6, -.5], 4.4, 16, 3.4, [1, .96, .91], 0, .5], [[-.9, -11, 0], .9, 13, 4, [1, .97, .93], 0, .5],
  [[-4.2, 4.6, 2.6], 1.2, 8, 12, [.80, .90, 1], 0, .35], [[4.6, 4.2, 2.8], 1.4, 8, 12, [.85, .93, 1], 0, .35], [[0, -1.5, 9], 7, 5, 5, [1, .97, .92], [0, 0, 3], .5], [[1.5, -5, -7], 11, 6, 1.5, [1, .88, .74], 0, .5]];
const g3 = a => `vec3(${a.map(x => x.toFixed(5)).join()})`;
const lamps = BOX.map(([p, w, h, e, c, aim, s]) => { const z = norm(sub(p, aim || [0, 0, 2.3])), x = norm(cross([0, 0, 1], z)), y = cross(z, x);   // back to the aim, long side up
  return `o+=lamp(p,d,${g3(p)},${g3(z)},${g3(x.map(v => v / w))},${g3(y.map(v => v / h))},${s.toFixed(2)})*${g3(c.map(v => v * e))};` }).join('\n');

// the engraving, unrolled: OPERATOR PREMIER LEAGUE once round the lower drum (top half), OPL three times round the upper one
function letters() {
  const c = document.createElement('canvas'), x = c.getContext('2d'), W = c.width = 2048; c.height = 512;
  x.fillStyle = '#000'; x.fillRect(0, 0, W, 512); x.fillStyle = '#fff'; x.textBaseline = 'alphabetic'; x.textAlign = 'center';
  const put = (t, mid, y, size, wide) => {   // spaced to fill `wide`, letter by letter (letterSpacing is missing in older Safari)
    x.font = `700 ${size}px Georgia,'Noto Serif','Times New Roman',serif`; const w = [...t].map(l => x.measureText(l).width), gap = (wide - w.reduce((a, b) => a + b)) / (t.length - 1), k = min(1, 1 + gap / size * 2); let at = mid - wide / 2;
    [...t].forEach((l, i) => { x.save(); x.translate(at + w[i] / 2, y); if (gap < 0) x.scale(max(k, .7), 1); x.fillText(l, 0, 0); x.restore(); at += w[i] + gap }) };
  const star = (cx, cy, R) => { x.beginPath(); for (let i = 0; i < 10; i++) { const a = Math.PI * i / 5, q = i % 2 ? R * .42 : R; x.lineTo(cx + q * sin(a), cy - q * cos(a)) } x.fill() };
  put('OPERATOR PREMIER LEAGUE', W / 2, 168, 116, 1800); star(0, 128, 34); star(W, 128, 34);
  for (const u of [1 / 6, 1 / 2, 5 / 6]) { put('OPL', W * u, 420, 104, 270); star(W * (u + 1 / 6) % W, 384, 24) } star(W, 384, 24);
  return c;
}
const LIGHT = [0, 1, 2, 3, 4, 5].map(i => norm(sub(BOX[i][0], [0, 0, 1.95])));

const VS = `#version 300 es
in vec3 p,n;in vec2 k;uniform mat3 M;uniform vec4 C;out vec3 o,q,m;out vec2 f;
void main(){o=p;m=n;f=k;q=M*(p-vec3(0,0,1.95));                                        // q: turned, round its own middle
  float d=16.4-dot(q,vec3(0,-C.x,C.y));                                                  // camera: 16 in front, looking down 10 degrees
  gl_Position=vec4(q.x*C.z,(q.z*C.x+q.y*C.y)*C.w,(d-16.4)*.2*d/16.4,d/16.4);}`;
const FS = `#version 300 es
precision highp float;in vec3 o,q,m;in vec2 f;uniform mat3 M;uniform vec4 C;uniform sampler2D E;out vec4 c;
const vec3 LI[6]=vec3[6](${LIGHT.map(g3).join()});
float lamp(vec3 p,vec3 d,vec3 a,vec3 z,vec3 x,vec3 y,float s){float t=dot(a-p,z)/dot(d,z);if(t<0.)return 0.;vec3 h=p+d*t-a;
  vec2 u=clamp((.5-abs(vec2(dot(h,x),dot(h,y))))/s,0.,1.);u=u*u*u*(u*(u*6.-15.)+10.);return u.x*u.y;}
vec3 env(vec3 p,vec3 d){float a=.5+.5*dot(d,vec3(.25,-.55,-.8));vec3 o=mix(vec3(.012,.010,.008),vec3(.120,.074,.038),a*a);p.z+=1.95;
${lamps}
return o;}
float relief(float t,float z){                                                          // bowl: lobes and hexagon band (height)
  float l=abs(cos(9.*t+2.1*(z-1.7))),g=smoothstep(0.,.10,2.5+.22*pow(l,.7)-z)*smoothstep(1.74,1.95,z);return .06*g*(l-.25);}
float cell(float t,float z){vec2 u=vec2(t/6.2831853*26.,(z-3.05)*26./5.0265);const float h=1.7320508;
  vec2 a=vec2(u.x-round(u.x),u.y-h*round(u.y/h));u-=vec2(.5,h/2.);vec2 b=vec2(u.x-round(u.x),u.y-h*round(u.y/h));a=abs(a);b=abs(b);
  return .5-min(max(a.x,a.x*.5+a.y*h/2.),max(b.x,b.x*.5+b.y*h/2.));}
float band(float z){return smoothstep(2.86,2.872,z)*smoothstep(0.,.012,3.24-z);}
float height(float t,float z){float e=cell(t,z);return relief(t,z)+band(z)*(-.02*(1.-smoothstep(.035,.085,e))+.006*smoothstep(.085,.3,e));}
float hash(vec3 p){return fract(sin(dot(p,vec3(12.99,78.23,37.72)))*43758.5);}
float noise(vec3 p){vec3 i=floor(p),u=fract(p);u=u*u*(3.-2.*u);vec2 e=vec2(0,1);
  return mix(mix(mix(hash(i),hash(i+e.yxx),u.x),mix(hash(i+e.xyx),hash(i+e.yyx),u.x),u.y),mix(mix(hash(i+e.xxy),hash(i+e.yxy),u.x),mix(hash(i+e.xyy),hash(i+1.),u.x),u.y),u.z);}
vec3 tone(vec3 c){float x=min(c.r,min(c.g,c.b)),k=x<.08?x-6.25*x*x:.04;c-=k;float p=max(c.r,max(c.g,c.b));if(p<.76)return c;   // Khronos PBR Neutral, as the picture
  float n=1.-.0576/(p-.52);c*=n/p;return mix(vec3(n),c,1./(.15*(p-n)+1.));}
const vec3 AU=vec3(1.,.675,.255);
void main(){
  vec3 n=normalize(m);float cav=f.x;int part=int(f.y+.5);
  if(part==1&&o.z<3.3){                                                                   // engraving: tilt the plain surface by the slope of the relief
    float t=atan(o.y,o.x),r=length(o.xy),e=.0035;vec3 T=vec3(-sin(t),cos(t),0),U=normalize(vec3(cos(t)*(o.z<2.75?.35:.08),sin(t)*(o.z<2.75?.35:.08),1));
    float soft=o.z>2.75?1.:.35;                                                          // the lobes are already in the mesh: only sharpen them
    n=normalize(n-soft*(T*(height(t+e/r,o.z)-height(t-e/r,o.z))+U*(height(t,o.z+e)-height(t,o.z-e)))/(2.*e));
    float l=abs(cos(9.*t+2.1*(o.z-1.7))),g=smoothstep(0.,.10,2.5+.22*pow(l,.7)-o.z)*smoothstep(1.74,1.95,o.z);
    cav=max(g*(1.-smoothstep(0.,.16,l))*.8,band(o.z)*(1.-smoothstep(.035,.085,cell(t,o.z))));}
  float cut=0.;
  if(part==2&&abs(m.z)<.4){                                                                // letters cut into the marble and filled with gold
    float r2=dot(o.xy,o.xy),low=step(o.z,.49),sv=low>.5?.5/.593:.5/.514;vec2 uv=vec2(atan(o.y,o.x)/6.2831853+.75,low>.5?.25-(o.z-.27)*sv:.75-(o.z-.64)*sv),a=vec2(-o.y,o.x)/r2/6.2831853;
    vec2 gx=vec2(dot(a,dFdx(o.xy)),-dFdx(o.z)*sv),gy=vec2(dot(a,dFdy(o.xy)),-dFdy(o.z)*sv);   // own gradients: no seam where the angle wraps
    cut=smoothstep(.3,.7,textureGrad(E,uv,gx,gy).r);vec2 e=vec2(3./2048.,3./512.);
    float hx=textureLod(E,uv+vec2(e.x,0),1.6).r-textureLod(E,uv-vec2(e.x,0),1.6).r,hy=textureLod(E,uv-vec2(0,e.y),1.6).r-textureLod(E,uv+vec2(0,e.y),1.6).r;
    n=normalize(n+.55*(hx*vec3(-o.y,o.x,0)/sqrt(r2)+hy*vec3(0,0,1)));}
  n=normalize(n+.018*(vec3(noise(o*7.),noise(o*7.+9.),noise(o*7.+23.))-.5));             // hand polished, not a perfect mirror
  vec3 w=normalize(M*n),eye=16.4*vec3(0,-C.x,C.y),v=normalize(eye-q);float nv=dot(w,v);if(nv<0.){w=-w;nv=-nv;}
  vec3 r=reflect(-v,w),ro=r*M;                                                            // ro: the mirrored ray in the cup's own space
  vec3 L;bool inside=part==3;
  if(inside){float t=(3.86-o.z)/max(ro.z,1e-3);vec2 x=o.xy+ro.xy*t;float out_=ro.z>0.?1.-smoothstep(.86,.98,length(x)):0.;   // through the mouth, or one more bounce off the wall
    vec3 b=normalize(vec3(-ro.xy*.7,abs(ro.z)+.35));L=mix(AU*env(vec3(0),M*b)*.55,env(q,r),out_);}
  else{L=env(q,r);
    if(part!=1){vec3 s=vec3(.84,.84,1.02),a=(o-vec3(0,0,2.86))/s,d=ro/s;float A=dot(d,d),B=dot(a,d),Q=B*B-A*(dot(a,a)-1.);   // handles and base mirror the bowl
      if(Q>0.&&B<0.&&dot(a,a)>1.){vec3 h=normalize((a+d*(-B-sqrt(Q))/A)/s);L=mix(L,AU*env(M*(h*.8+vec3(0,0,.9)),M*reflect(ro,h)),smoothstep(0.,.25,Q/A));}}}
  float F=pow(1.-nv,5.);vec3 col;
  if(part==2&&cut<1.){float y=o.z*2.+2.4*noise(o*2.2)+noise(o*6.)+o.x*1.3+o.y,vein=smoothstep(.9985,1.,abs(sin(y*1.1)));col=L*(.05+.9*F)+vein*vec3(.06,.045,.02);}
  if(part!=2||cut>0.){vec3 au=L*mix(mix(AU,vec3(.34,.15,.035),clamp(cav,0.,1.)),vec3(1.,.93,.75),F)*(1.-.35*cav);col=part==2?mix(col,au*1.15+AU*.10,cut):au;}
  if(!inside)col*=.72+.28*smoothstep(-.2,1.,length(o.xy)+abs(o.z-1.3));                   // the waist sits in the shade of the bowl
  if(part==2&&cut>.5||part==1&&band(o.z)>.5&&cav<.2){                                                     // glitter: tiny facets, each with its own tilt, flash as the cup turns
    vec3 g=floor(o*70.);float h=hash(g);if(h>(part==2?.55:.9)){vec3 t=normalize(w+(vec3(hash(g+3.),hash(g+7.),hash(g+11.))-.5)*1.1),b=reflect(-v,t);float s=0.;
      for(int i=0;i<6;i++)s=max(s,smoothstep(.93,.995,dot(b,LI[i])));col+=s*(part==2?.8:.6)*vec3(1.,.86,.55);}}
  col=tone(col*1.464);c=vec4(mix(12.92*col,1.055*pow(max(col,0.),vec3(1./2.4))-.055,step(.0031308,col)),1.);}`;

// star flares: a few hundred spots on the rims, teeth and ribbons; one lights up when it mirrors a lamp at the eye
const VF = `#version 300 es
in vec3 p,n;in vec2 k;uniform mat3 M;uniform vec4 C;uniform float S;out float a;const vec3 LI[6]=vec3[6](${LIGHT.map(g3).join()});
void main(){vec3 q=M*(p-vec3(0,0,1.95)),w=normalize(M*n),e=vec3(0,-C.x,C.y),v=normalize(16.4*e-q),r=reflect(-v,w);a=0.;
  for(int i=0;i<6;i++)a=max(a,smoothstep(.972,1.,dot(r,LI[i])));a*=smoothstep(.05,.3,dot(w,v));q+=.03*e;
  float d=16.4-dot(q,e);gl_Position=a>.02?vec4(q.x*C.z,(q.z*C.x+q.y*C.y)*C.w,(d-16.4)*.2*d/16.4,d/16.4):vec4(2,2,2,1);gl_PointSize=S*(.35+.65*a);}`;
const FF = `#version 300 es
precision highp float;in float a;out vec4 c;
void main(){vec2 u=abs(gl_PointCoord*2.-1.);float s=.012/(u.x*u.y*9.+.012)*(1.-smoothstep(0.,1.,max(u.x,u.y)))+.5*exp(-dot(u,u)*40.);s*=a*(1.-smoothstep(.8,1.,length(u)));c=vec4(vec3(1.,.93,.74)*s,s*.8);}`;

export function trophy3d(cv, {still = false, onTurn} = {}) {
  const gl = cv.getContext('webgl2', {alpha: true, antialias: true, powerPreference: 'low-power'}); if (!gl) throw new Error('no WebGL2');
  const program = (...src) => { const pr = gl.createProgram();
    src.forEach((s, i) => { const h = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER); gl.shaderSource(h, s); gl.compileShader(h); gl.attachShader(pr, h) });
    ['p', 'n', 'k'].forEach((a, i) => gl.bindAttribLocation(pr, i, a)); gl.linkProgram(pr);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr) || gl.getAttachedShaders(pr).map(h => gl.getShaderInfoLog(h)).join());
    const u = n => gl.getUniformLocation(pr, n); return {pr, M: u('M'), C: u('C'), S: u('S')} };
  const cup = program(VS, FS), flare = program(VF, FF);
  const G = build();
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, G.v, gl.STATIC_DRAW);
  const ix = a => { const b = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, a, gl.STATIC_DRAW); return b };
  const spots = []; for (let i = 0; i < G.v.length / 8; i += 149) if (G.v[i * 8 + 7] < 2) spots.push(i);   // every 149th point of the gold
  const tri = ix(G.i), dots = ix(new Uint32Array(spots));
  [[3, 0], [3, 12], [2, 24]].forEach(([n, o], l) => { gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, n, gl.FLOAT, false, 32, o) });
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, letters()); gl.generateMipmap(gl.TEXTURE_2D);   // repeats round the drum, the default
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  gl.enable(gl.DEPTH_TEST); gl.blendFunc(gl.ONE, gl.ONE);
  let yaw = -.24, tilt = 0, vy = 0, vt = 0, grab = null, free = 0, id = 0, last = 0, spin = still ? 0 : .32;   // turns by itself until it is held; again 2.5 s after it is let go
  const draw = () => {
    const r = min(devicePixelRatio || 1, 2.5), w = round(cv.clientWidth * r), h = round(cv.clientHeight * r); if (!w || !h) return;
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h }
    gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const cy = cos(yaw), sy = sin(yaw), ct = cos(tilt), st = sin(tilt), s = 2 / 4.55;   // 4.55 units high in view
    for (const [P, b, kind, n] of [[cup, tri, gl.TRIANGLES, G.i.length], [flare, dots, gl.POINTS, spots.length]]) {
      gl.useProgram(P.pr); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b); gl.uniformMatrix3fv(P.M, false, [cy, sy * ct, sy * st, -sy, cy * ct, cy * st, 0, -st, ct]); gl.uniform4f(P.C, .985, .1736, s * h / w, s);
      if (P === flare) { gl.uniform1f(P.S, h * .1); gl.enable(gl.BLEND); gl.depthMask(false) }
      gl.drawElements(kind, n, gl.UNSIGNED_INT, 0) }
    gl.disable(gl.BLEND); gl.depthMask(true);
  };
  const lim = () => { tilt = min(max(tilt, -.6), 1.15) };   // from just under the base to looking into the cup
  const step = t => { id = 0; const dt = min((t - last) / 1000 || 0, .05); last = t;
    if (!grab) { const k = Math.exp(-2.6 * dt); yaw += vy * dt; tilt += vt * dt; vy *= k; vt *= k; if (t > free) { yaw += spin * dt; if (spin) tilt += -tilt * min(1, dt * 1.2) } }
    lim(); draw(); if (spin || grab || abs(vy) + abs(vt) > .01) run() };
  const run = () => { id ||= requestAnimationFrame(step) };
  const held = () => { free = Infinity; onTurn?.(); run() }, freed = () => { free = performance.now() + 2500; run() };
  cv.onpointerdown = e => { if (grab) return; cv.setPointerCapture(e.pointerId); grab = {id: e.pointerId, x: e.clientX, y: e.clientY, t: e.timeStamp}; vy = vt = 0 };
  cv.onpointermove = e => { if (grab?.id !== e.pointerId) return; const dx = e.clientX - grab.x, dy = e.clientY - grab.y, dt = max((e.timeStamp - grab.t) / 1000, .004); if (!dx && !dy) return;
    const f = 4.2 / cv.clientHeight; yaw += dx * f; tilt += dy * f; vy = .6 * vy + .4 * dx * f / dt; vt = .6 * vt + .4 * dy * f / dt; grab.x = e.clientX; grab.y = e.clientY; grab.t = e.timeStamp; held() };
  cv.onpointerup = cv.onpointercancel = e => { if (grab?.id !== e.pointerId) return; if (still || e.timeStamp - grab.t > 80) vy = vt = 0; vy = min(max(vy, -9), 9); vt = min(max(vt, -5), 5); grab = null; freed() };
  cv.onkeydown = e => { const k = {ArrowLeft: [-.2, 0], ArrowRight: [.2, 0], ArrowUp: [0, -.15], ArrowDown: [0, .15]}[e.key]; if (!k) return; e.preventDefault(); yaw += k[0]; tilt += k[1]; held(); freed() };
  const size = new ResizeObserver(run); size.observe(cv);
  draw(); run();
  return () => { cancelAnimationFrame(id); id = -1; size.disconnect(); gl.getExtension('WEBGL_lose_context')?.loseContext() };
}
