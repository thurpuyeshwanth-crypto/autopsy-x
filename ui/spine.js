/* The log as an X-ray. Each vertebra stands for a stretch of the log, first line at the top.
   It is drawn the way a real radiograph forms: for every pixel, add up how much bone the ray passes through,
   then expose the film. No library. Returns null where the browser cannot do it, and the page works without it. */
const Spine = (() => {
  const plain = why => { if (why) console.warn('The X-ray is switched off:', why); document.documentElement.classList.add('noxray'); return null }
  try { return build() } catch (e) { return plain(e.message) }

  function build() {
  const canvas = document.getElementById('xray'), gl = canvas.getContext('webgl2', {alpha:false, antialias:false})
  if (!gl || !(gl.getExtension('EXT_color_buffer_float') || gl.getExtension('EXT_color_buffer_half_float'))) return plain()
  const calm = matchMedia('(prefers-reduced-motion:reduce)'), HERO = 24, BREAK = 15

  /* ---------- bone shape: a distance field, turned into a mesh once at start ---------- */
  const clamp = (v, a, b) => v < a ? a : v > b ? b : v, mix = (a, b, t) => a + (b - a) * t
  const blend = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * .25 }
  function rod(x, y, z, a, b, ra, rb) {
    const px = x - a[0], py = y - a[1], pz = z - a[2], bx = b[0] - a[0], by = b[1] - a[1], bz = b[2] - a[2]
    const h = clamp((px * bx + py * by + pz * bz) / (bx * bx + by * by + bz * bz), 0, 1), dx = px - bx * h, dy = py - by * h, dz = pz - bz * h
    return Math.sqrt(dx * dx + dy * dy + dz * dz) - mix(ra, rb, h)
  }
  function vertebra(x, y, z) {
    x = Math.abs(x)
    const waist = 1 - .13 * (1 - Math.min(1, (y / .4) ** 2)), ex = x / (.6 * waist), ez = (z - .15) / (.45 * waist)
    const side = (Math.sqrt(ex * ex + ez * ez) - 1) * .45, top = Math.abs(y) - .34
    const body = Math.min(Math.max(side, top), 0) + Math.sqrt(Math.max(side, 0) ** 2 + Math.max(top, 0) ** 2) - .045
    let d = blend(body, rod(x, y, z, [.33, .12, -.2], [.4, .1, -.68], .13, .13), .1)                                  // pedicle
    d = blend(d, rod(x, y, z, [.4, .08, -.68], [0, -.04, -.98], .13, .12), .1)                                         // lamina
    d = blend(d, rod(x * 1.6, y, z, [0, -.04, -.98], [0, -.34, -1.6], .13, .17), .12)                                  // spinous process
    d = blend(d, rod(x, y, z, [.42, .1, -.7], [1.12, .17, -.86], .12, .1), .12)                                        // transverse process
    return blend(d, rod(x, y, z, [.38, -.36, -.76], [.38, .36, -.68], .1, .12), .1)                                    // joints
  }
  const crack = (x, y, z) => y + .3 * x + .07 * Math.sin(7 * x + 2) + .05 * Math.sin(13 * x + 5 * z) + .04 * Math.sin(11 * z)
  const O = [-1.38, -.72, -1.92], CELL = innerWidth < 700 ? .068 : .054, N = [2.76, 1.44, 2.72].map(s => Math.ceil(s / CELL) + 1)
  function fields() {
    const size = N[0] * N[1] * N[2], whole = new Float32Array(size), up = new Float32Array(size), low = new Float32Array(size)
    for (let k = 0, i = 0; k < N[2]; k++) for (let j = 0; j < N[1]; j++) for (let h = 0; h < N[0]; h++, i++) {
      const x = O[0] + h * CELL, y = O[1] + j * CELL, z = O[2] + k * CELL, d = vertebra(x, y, z), c = crack(x, y, z)
      whole[i] = d; up[i] = Math.max(d, .025 - c); low[i] = Math.max(d, c + .025)
    }
    return {whole, up, low}
  }
  /* Surface nets: one point per crossed cell, one quad per crossed edge. */
  function mesh(f, level) {
    const step = [1, N[0], N[0] * N[1]], id = new Int32Array(f.length).fill(-1), pos = [], tri = []
    for (let k = 0; k < N[2] - 1; k++) for (let j = 0; j < N[1] - 1; j++) for (let h = 0; h < N[0] - 1; h++) {
      const at = h + j * step[1] + k * step[2]; let sx = 0, sy = 0, sz = 0, n = 0
      for (let axis = 0; axis < 3; axis++) for (let c = 0; c < 4; c++) {
        const u = (axis + 1) % 3, v = (axis + 2) % 3, o = [0, 0, 0]; o[u] = c & 1; o[v] = c >> 1
        const p = at + o[0] + o[1] * step[1] + o[2] * step[2], a = f[p] - level, b = f[p + step[axis]] - level
        if (a < 0 == b < 0) continue
        o[axis] = a / (a - b); sx += o[0]; sy += o[1]; sz += o[2]; n++
      }
      if (n) { id[at] = pos.length / 3; pos.push(O[0] + (h + sx / n) * CELL, O[1] + (j + sy / n) * CELL, O[2] + (k + sz / n) * CELL) }
    }
    for (let k = 1; k < N[2] - 1; k++) for (let j = 1; j < N[1] - 1; j++) for (let h = 1; h < N[0] - 1; h++) {
      const at = h + j * step[1] + k * step[2]
      for (let axis = 0; axis < 3; axis++) {
        const inside = f[at] < level; if (inside == f[at + step[axis]] < level) continue
        const u = step[(axis + 1) % 3], v = step[(axis + 2) % 3], a = id[at - u - v], b = id[at - v], c = id[at], d = id[at - u]
        inside ? tri.push(a, b, c, a, c, d) : tri.push(a, c, b, a, d, c)
      }
    }
    return upload(pos, tri)
  }
  function rib(side) {
    const pos = [], tri = [], L = 64, R = 9
    for (let i = 0; i <= L; i++) {
      const t = i / L, a = mix(.42, 2.5, t), r = .1 * Math.sqrt(Math.sin(Math.PI * clamp(t, .004, .996))) + .012, x = 2.75 * Math.sin(a), z = .95 - 2 * Math.cos(a), y = .12 - 1.7 * t * t - .25 * t
      const nx = Math.sin(a), nz = -Math.cos(a)
      for (let j = 0; j < R; j++) { const q = j / R * 2 * Math.PI, c = Math.cos(q) * r * .75, s = Math.sin(q) * r * 1.5; pos.push(side * (x + nx * c), y + s, z + nz * c) }
    }
    for (let i = 0; i < L; i++) for (let j = 0; j < R; j++) { const a = i * R + j, b = i * R + (j + 1) % R, c = a + R, d = b + R; side > 0 ? tri.push(a, b, c, b, d, c) : tri.push(a, c, b, b, c, d) }
    for (const [ring, flip] of [[0, side > 0], [L * R, side < 0]]) for (let j = 1; j < R - 1; j++) flip ? tri.push(ring, ring + j + 1, ring + j) : tri.push(ring, ring + j, ring + j + 1)
    return upload(pos, tri)
  }
  function upload(pos, tri) {
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao)
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(pos), gl.STATIC_DRAW)
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0)
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(tri), gl.STATIC_DRAW)
    return {vao, n:tri.length}
  }

  /* ---------- shaders ---------- */
  function program(vs, fs) {
    const p = gl.createProgram()
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, '#version 300 es\nprecision highp float;' + src); gl.compileShader(s)
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s)); gl.attachShader(p, s)
    }
    gl.linkProgram(p)
    const at = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS)
    for (let i = 0; i < n; i++) { const {name} = gl.getActiveUniform(p, i); at[name] = gl.getUniformLocation(p, name) }
    return {p, at}
  }
  const bone = program('layout(location=0) in vec3 p; uniform mat4 mvp; uniform vec3 away; out float d; void main(){ gl_Position=mvp*vec4(p,1.); d=dot(away,p); }',
    'in float d; uniform vec3 ink; out vec4 o; void main(){ o=vec4(ink*(gl_FrontFacing?-d:d),1.); }')
  const film = program('void main(){ vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2); gl_Position=vec4(p*2.-1.,0.,1.); }', `
    uniform sampler2D dens, word; uniform vec2 size, mouse, lamp; uniform float text, shift, glow, expo, scan, line, seed; out vec4 o;
    float grain(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
    void main(){
      vec2 uv=gl_FragCoord.xy/size, wide=vec2(size.x/size.y,1.);
      vec2 e=.6/size; vec3 d=max((texture(dens,uv+vec2(e.x,e.y*.4)).rgb+texture(dens,uv+vec2(-e.x*.4,e.y)).rgb+texture(dens,uv-vec2(e.x,e.y*.4)).rgb+texture(dens,uv-vec2(-e.x*.4,e.y)).rgb)*.25,0.)*expo, soft=max(textureLod(dens,uv,4.8).rgb,0.)*expo;
      float all=d.r+d.g+d.b, down=1.-uv.y, passed=1.-smoothstep(scan-.015,scan+.03,down);
      vec2 a=(uv-lamp)*wide, m=(uv-mouse)*wide;
      vec3 base=mix(vec3(.026,.062,.125),vec3(.075,.235,.44),(exp(-dot(a,a)*1.15)+.16*exp(-dot(m,m)*7.))*glow);
      base+=vec3(.12,.24,.38)*(1.-exp(-(soft.r+soft.g+soft.b)*1.6))*.55;
      float b=1.-exp(-all*1.75);
      vec2 bend=clamp(vec2(dFdx(all),dFdy(all))*.03,-.004,.004);
      float t=texture(word,uv+vec2(0.,shift)-bend).a*text;
      vec3 c=mix(base,vec3(.87,.945,1.),b*.93);
      c=mix(c,mix(vec3(.885,.935,.97),vec3(.17,.35,.56),min(b*1.1,.7)),t);
      c=mix(c,vec3(1.,.69,.36),(1.-exp(-d.g*1.5))*.62*passed);
      float hurt=1.-exp(-d.b*1.35); c=mix(c,mix(vec3(.62,.46,.07),vec3(1.,.93,.4),pow(hurt,.8)),(1.-exp(-d.b*4.))*passed);
      c+=vec3(.95,.8,.2)*(1.-exp(-soft.b*2.2))*.22*passed;
      c+=vec3(.45,.72,1.)*line*(exp(-abs(down-scan)*260.)+.16*exp(-abs(down-scan)*22.));
      c+=(grain(gl_FragCoord.xy+seed)-.5)*.05;
      o=vec4(c,1.);
    }`)

  const {whole, up, low} = fields(), parts = [], shell = f => [[mesh(f, 0), 1], [mesh(f, -.075), -.66]]      // solid minus its core leaves a bright edge, as in bone
  const B = {whole:shell(whole), up:shell(up), low:shell(low), ribs:[[rib(1), 1], [rib(-1), 1]]}

  /* ---------- small matrix kit, column major ---------- */
  const mul = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[r + 4] * b[c * 4 + 1] + a[r + 8] * b[c * 4 + 2] + a[r + 12] * b[c * 4 + 3]; return o }
  const move = (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1], size = s => [s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, 0, 0, 0, 1]
  const turnX = a => { const c = Math.cos(a), s = Math.sin(a); return [1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1] }
  const turnY = a => { const c = Math.cos(a), s = Math.sin(a); return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1] }
  const turnZ = a => { const c = Math.cos(a), s = Math.sin(a); return [c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] }
  const TAN = Math.tan(15 * Math.PI / 180)

  /* ---------- what is shown ---------- */
  let mode = 'off', levels = [], broken = -1, places = [], lit = -1, W = 0, H = 0, dpr = 1, fine = .62, frameId = 0, last = 0, clock = 0, sweep = -1, progress = 0
  const now = {f:8, yaw:.6, pitch:.05, dist:16, ox:.1, oy:0, text:1, shift:0, glow:0, expo:0, crack:0, ribs:1, lx:.55, ly:.55, x:0, y:0, w:1, h:1, mx:.6, my:.6}, goal = {...now}
  const rate = {glow:3.2, expo:4, x:4.2, y:4.2, w:4.2, h:4.2}
  function arrange(n, hero) {
    places = []; let y = 0
    for (let i = 0; i < n; i++) { const s = hero ? .74 + .5 * i / (n - 1) : 1; if (i) y -= (places[i - 1].s + s) * .52; places.push({y, s, z:hero ? 1.15 * Math.sin(i / (n - 1) * 5.4 + .5) : .3 * Math.min(1, n / 14) * Math.sin(i / Math.max(1, n - 1) * 5.4 + .5)}) }
    const mid = hero ? 0 : (y / 2)
    places.forEach((p, i) => { const a = places[Math.max(0, i - 1)], b = places[Math.min(n - 1, i + 1)]; p.tilt = a == b ? 0 : Math.atan2(b.z - a.z, a.y - b.y); p.y -= mid })
  }
  const focus = f => { const i = clamp(Math.floor(f), 0, places.length - 2), t = f - i, a = places[i], b = places[i + 1] || a; return {y:mix(a.y, b.y, t), z:mix(a.z, b.z, t)} }

  const word = gl.createTexture(), dens = {tex:null, fbo:gl.createFramebuffer()}
  function paintWord() {
    const c = document.createElement('canvas'); c.width = canvas.width; c.height = canvas.height
    const x = c.getContext('2d'), lines = W < H * .8 ? ['AUTO', 'PSY X'] : ['AUTOPSY X']; let px = 400
    const font = s => `800 ultra-condensed ${s}px Archivo, Impact, sans-serif`
    x.font = font(px); px *= c.width * (lines.length > 1 ? .9 : .955) / Math.max(...lines.map(l => x.measureText(l).width)); x.font = font(px)
    x.textAlign = 'center'; x.fillStyle = '#fff'
    lines.forEach((l, i) => { const m = x.measureText(l), tall = m.actualBoundingBoxAscent; x.fillText(l, c.width / 2, lines.length > 1 ? c.height * .12 + tall * (i + 1) + i * px * .07 : c.height * .47 + tall / 2) })
    gl.bindTexture(gl.TEXTURE_2D, word); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false)
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v)
  }
  function resize() {
    W = innerWidth; H = innerHeight; dpr = Math.min(devicePixelRatio || 1, 1.5); dpr *= Math.min(1, Math.sqrt(2.6e6 / (W * H * dpr * dpr)))
    const w = Math.round(W * dpr), h = Math.round(H * dpr)
    if (canvas.width == w && canvas.height == h && dens.tex) return
    canvas.width = w; canvas.height = h; grid(); paintWord()
  }
  function grid() {
    const w = dens.w = Math.round(canvas.width * fine), h = dens.h = Math.round(canvas.height * fine)
    if (dens.tex) gl.deleteTexture(dens.tex)
    dens.tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, dens.tex); gl.texStorage2D(gl.TEXTURE_2D, Math.floor(Math.log2(Math.max(w, h))) + 1, gl.RGBA16F, w, h)
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v)
    gl.bindFramebuffer(gl.FRAMEBUFFER, dens.fbo); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, dens.tex, 0)
  }
  /* Times the real drawing once. On slower graphics the bones are drawn coarser, so that the opening moves smoothly. */
  let timed = false
  function calibrate() {
    if (timed) return
    timed = true
    const pixel = new Uint8Array(4), shot = () => { draw(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel) }
    shot(); const from = performance.now(); shot(); shot(); const ms = (performance.now() - from) / 2
    if (ms > 9) { fine = Math.max(.3, fine * Math.sqrt(8 / ms)); grid() }
  }

  let camera = null
  function draw() {
    const s = now, look = focus(s.f), aspect = s.w / s.h, f = 1 / TAN
    const lens = [f / aspect, 0, 0, 0, 0, f, 0, 0, -s.ox * 2, -s.oy * 2, -1.0025, -1, 0, 0, -1.0013, 0]
    const sway = mode == 'hero' && !calm.matches ? Math.sin(clock * .32) * .13 : 0
    const view = mul(move(0, 0, -s.dist), mul(turnX(s.pitch + (mode == 'hero' ? (s.my - .5) * -.12 : 0)), mul(turnY(s.yaw + sway + (mode == 'hero' ? (s.mx - .5) * .5 : 0)), move(0, -look.y, -look.z * .6))))
    camera = {lens, view}
    gl.bindFramebuffer(gl.FRAMEBUFFER, dens.fbo); gl.viewport(0, 0, dens.w, dens.h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT)
    const q = dpr * fine; gl.viewport(Math.round(s.x * q), Math.round((H - s.y - s.h) * q), Math.round(s.w * q), Math.round(s.h * q))
    gl.useProgram(bone.p); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE)
    const paint = (list, model, r, g, b) => {
      const mv = mul(view, model); gl.uniformMatrix4fv(bone.at.mvp, false, mul(lens, mv)); gl.uniform3f(bone.at.away, -mv[2], -mv[6], -mv[10])
      for (const [m, w] of list) { gl.uniform3f(bone.at.ink, r * w, g * w, b * w); gl.bindVertexArray(m.vao); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0) }
    }
    places.forEach((p, i) => {
      if (mode == 'hero' && Math.abs(p.y - look.y) > s.dist * TAN * 1.25 + 2) return
      const at = mul(move(0, p.y, p.z), mul(turnX(p.tilt), size(p.s))), k = lit < 0 ? 1 : lit == i ? 1.7 : .7
      const ink = [[k, 0, 0], [.5 * k, .6 * k, 0], [.12 * k, 0, 1.05 * k]][levels[i] || 0]
      if (i == broken) {
        const c = s.crack; paint(B.up, mul(at, mul(move(-.05 * c, .1 * c, .02 * c), turnZ(.09 * c))), ...ink); paint(B.low, mul(at, mul(move(.09 * c, -.09 * c, -.03 * c), turnZ(-.13 * c))), ...ink)
      } else paint(B.whole, at, ...ink)
      if (s.ribs > .01 && mode == 'hero' && i > 1 && i < 14) { const q = Math.sin((i - .5) / 14 * Math.PI) * .55 + .5; paint(B.ribs, mul(at, size(q)), .5 * s.ribs, 0, 0) }
    })
    gl.bindTexture(gl.TEXTURE_2D, dens.tex); gl.generateMipmap(gl.TEXTURE_2D)
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, canvas.width, canvas.height); gl.disable(gl.BLEND); gl.useProgram(film.p)
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, word); gl.activeTexture(gl.TEXTURE0)
    const u = film.at; gl.uniform1i(u.dens, 0); gl.uniform1i(u.word, 1); gl.uniform2f(u.size, canvas.width, canvas.height); gl.uniform2f(u.mouse, s.mx, 1 - s.my); gl.uniform2f(u.lamp, s.lx, s.ly)
    gl.uniform1f(u.text, s.text); gl.uniform1f(u.shift, s.shift); gl.uniform1f(u.glow, s.glow); gl.uniform1f(u.expo, s.expo)
    gl.uniform1f(u.scan, sweep < 0 ? 2 : sweep); gl.uniform1f(u.line, sweep < 0 || sweep > 1.05 ? 0 : 1); gl.uniform1f(u.seed, mode == 'hero' && !calm.matches ? Math.floor(clock * 14) % 60 : 7)
    gl.drawArrays(gl.TRIANGLES, 0, 3)
  }
  function frame(t) {
    frameId = 0; const dt = Math.min(.05, (t - last) / 1000 || .016); last = t; clock += dt
    let moving = false
    for (const k in now) { const gap = goal[k] - now[k]; if (Math.abs(gap) > .0006) { now[k] += calm.matches ? gap : gap * (1 - Math.exp(-dt * (rate[k] || 5.5))); moving = true } else now[k] = goal[k] }
    if (sweep >= 0) { sweep += dt / .95; if (sweep > 1.15) sweep = -1; moving = true }
    draw()
    if (moving || mode == 'hero' && !calm.matches) wake()
  }
  function wake() { if (!frameId && mode != 'off' && !document.hidden) { if (performance.now() - last > 200) last = performance.now(); frameId = requestAnimationFrame(frame) } }
  document.addEventListener('visibilitychange', wake)

  /* ---------- the opening: scrolling moves the camera down the spine ---------- */
  const SHOTS = [
    {f:8.4, yaw:.62, pitch:.06, dist:16.5, ox:.09, oy:.0, text:1, ribs:1, crack:0, lx:.56, ly:.56},
    {f:4.6, yaw:1.5, pitch:.02, dist:10.5, ox:.24, oy:0, text:0, ribs:.55, crack:0, lx:.72, ly:.6},
    {f:11.6, yaw:.95, pitch:-.05, dist:7.6, ox:.24, oy:0, text:0, ribs:.12, crack:.0, lx:.72, ly:.5},
    {f:15, yaw:.36, pitch:.12, dist:5.1, ox:.23, oy:.02, text:0, ribs:0, crack:1, lx:.7, ly:.5}]
  function scroll(p) {
    progress = p; if (mode != 'hero') return
    const at = clamp(p, 0, 1) * (SHOTS.length - 1), i = Math.min(SHOTS.length - 2, Math.floor(at)), t = at - i, e = t * t * (3 - 2 * t), tall = W < H * .8
    for (const k in SHOTS[0]) goal[k] = mix(SHOTS[i][k], SHOTS[i + 1][k], k == 'text' ? Math.min(1, t * 2.4) : e)
    goal.shift = -at * .5
    if (tall) { goal.ox *= .1; goal.oy = .13 * Math.min(1, at); goal.dist *= 1.3; goal.lx = .5 }
    levels = Array.from({length:HERO}, (_, n) => n == BREAK && at > 2.35 ? 2 : n == BREAK - 3 && at > 1.4 ? 1 : 0)
    wake()
  }
  function hero() {
    resize(); mode = 'hero'; canvas.hidden = false; broken = BREAK; lit = -1; arrange(HERO, true)
    Object.assign(goal, {x:0, y:0, w:W, h:H, glow:1, expo:1}); Object.assign(now, {x:0, y:0, w:W, h:H}); scroll(progress); sweep = -1; calibrate(); wake()
  }
  /* In the tool: the same spine, now made of the user's own log, standing in its own column. */
  function bench(box, list, where, scan) {
    resize(); const from = mode; mode = 'bench'; canvas.hidden = false; levels = list; broken = where; lit = -1; arrange(Math.max(2, list.length), false)
    const tall = -places.at(-1).y * 2 + 1.7, dist = Math.max(tall / 2 / TAN, 1.6 / (TAN * box.width / box.height)) * 1.04
    Object.assign(goal, {f:(places.length - 1) / 2, yaw:.5, pitch:.06, dist, ox:.05, oy:0, text:0, ribs:0, crack:where < 0 ? 0 : 1, glow:.62, expo:1, lx:.06, ly:.6, x:box.left, y:box.top, w:box.width, h:box.height})
    if (from == 'hero') { Object.assign(now, {f:goal.f, dist:goal.dist * .55, expo:0}) } else if (from == 'off') Object.assign(now, goal, {expo:0})
    if (scan && !calm.matches) { sweep = 0; now.crack = 0 }
    wake()
  }
  canvas.addEventListener('webglcontextlost', () => { mode = 'off'; plain('the graphics card stopped responding') })
  const rowY = i => { if (!camera || !places[i]) return 0; const m = mul(camera.lens, mul(camera.view, move(0, places[i].y, places[i].z))); return goal.y + goal.h * (.5 - m[13] / m[15] * .5) }
  addEventListener('pointermove', e => { if (e.pointerType != 'mouse' || mode == 'off') return; goal.mx = e.clientX / W; goal.my = e.clientY / H; wake() }, {passive:true})
  document.fonts.load('800 ultra-condensed 100px Archivo').then(() => { if (W) { paintWord(); wake() } })

  return {hero, bench, get detail() { return fine }, scroll, rowY,
    resized() { if (mode == 'off') return; const m = mode; resize(); if (m == 'hero') hero() },
    turn(t) { goal.yaw = .5 + t * 1.3; wake() },
    light(i) { if (i != lit) { lit = i; wake() } },
    near(y) { let best = -1, gap = 1e9; places.forEach((_, i) => { const d = Math.abs(rowY(i) - y); if (d < gap) { gap = d; best = i } }); return best },
    off() { mode = 'off'; canvas.hidden = true }}
  }
})()
