const $ = id => document.getElementById(id)
const calm = matchMedia('(prefers-reduced-motion:reduce)'), narrow = matchMedia('(max-width:920px)')
const ROLES = {'Detective':'What failed', 'Code inspector':'Where in the code', 'Timeline investigator':'In what order',
  'Root cause analyst':'Why it happened', 'Recovery engineer':'How to fix it'}
const VIEWS = {files:'Files', diagnosis:'Diagnosis', timeline:'Timeline', calls:'Calls', repair:'Repair', report:'Report'}

let files = {}, custom = false, types = []       // the case
let disk = {}                                    // the files on disk it came from
let online = false                               // true on the public website, which has no AI models
let r = null, verification = null                // its result
let view = 'files', open = ''                    // what is on screen
let turn = 0, stop = null, reading = null        // the investigation in progress
let sentTo = ''                                  // the service that already has these files
const engines = {}
let beginner = false                             // explain findings in simple words

/* Builds elements. Text always goes in as text, because names and lines come from uploaded files. */
function el(tag, props = {}, ...children) {
  const e = document.createElement(tag)
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v)
    else if (k in e && k != 'role') e[k] = v
    else e.setAttribute(k, v)
  }
  e.append(...children.flat(Infinity).filter(c => c != null && c !== false))
  return e
}
const button = (text, onclick, className = 'btn') => el('button', {type:'button', className, onclick}, text)
const count = (n, one, many = one + 's') => `${n.toLocaleString('en')} ${n == 1 ? one : many}`
const say = text => { $('status').textContent = text }
const splitRef = ref => { const i = ref.lastIndexOf(':'); return [ref.slice(0, i), +ref.slice(i + 1)] }
const isFileRef = ref => { const [name, line] = splitRef(ref); return name in files && line > 0 }
const silent = next => online ? `AUTOPSY is not answering. Check your internet connection, then ${next}.` : `AUTOPSY is not answering. Check that its window is still open, then ${next}.`
const place = ref => { const [name, line] = splitRef(ref); return `${name} line ${line}` }

/* ---------- tabs ---------- */
function arrows(event) {
  const step = {ArrowRight:1, ArrowLeft:-1, Home:-Infinity, End:Infinity}[event.key]
  if (!step) return
  event.preventDefault()
  const all = [...event.currentTarget.querySelectorAll('[role=tab]')], at = all.indexOf(document.activeElement)
  const next = all[Math.abs(step) == Infinity ? (step < 0 ? 0 : all.length - 1) : (at + step + all.length) % all.length]
  next.focus(); next.click()
}
$('tabs').onkeydown = $('filetabs').onkeydown = arrows

function drawTabs() {
  const names = r ? Object.keys(VIEWS) : ['files']
  const slide = $('slide') || el('span', {id:'slide'})
  $('tabs').replaceChildren(...names.map(v => el('button', {type:'button', role:'tab', id:'tab-' + v, 'aria-selected':String(v == view),
    'aria-controls':'view', tabIndex:v == view ? 0 : -1, onclick:e => show(v, e.detail > 0)}, VIEWS[v])), slide)
  placeSlide()
}
function placeSlide(animate) {
  const tab = $('tab-' + view)
  if (!tab) return
  $('slide').style.transition = animate === true ? '' : 'none'
  $('slide').style.transform = `translateX(${tab.offsetLeft}px) scaleX(${tab.offsetWidth / 100})`
}
new ResizeObserver(placeSlide).observe($('tabs'))
document.fonts.ready.then(placeSlide)

/* animate is true only for a pointer: keyboard users move often and should not wait. */
function show(next, animate) {
  const changed = next != view
  view = next
  for (const t of $('tabs').querySelectorAll('[role=tab]')) { const on = t.id == 'tab-' + view; t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1 }
  placeSlide(animate)
  $('tab-' + view)?.scrollIntoView({block:'nearest', inline:'nearest'})
  $('view').setAttribute('aria-labelledby', 'tab-' + view)
  $('view').replaceChildren(...draw[view]().flat(Infinity).filter(Boolean))
  if (changed) (narrow.matches ? window : $('paper')).scrollTo(0, 0)
  if (changed && ['diagnosis', 'calls', 'repair'].includes(view) && proof()) jump(proof(), {focus:false, sheet:false})
  ribbon()
  if (animate && changed) $('view').animate([{opacity:0, transform:calm.matches ? 'none' : 'translateY(6px)'}, {opacity:1, transform:'none'}], {duration:200, easing:'cubic-bezier(.23,1,.32,1)'})
}

/* ---------- film: the files themselves ---------- */
const BROKEN = 'Syntax or build error'
const ONLYIF = 'only if nothing fails', clock = t => /\d\d:\d\d:\d\d/.exec(t)?.[0] || ''
const kindOf = () => r.problems[0]?.[1]
function marks() {
  const m = {}
  if (!r) return m
  const note = (ref, short, long, from) => (m[ref] ||= []).push({short, long, from}), cause = name => r.causes.find(c => c.name == name)
  const simple = name => beginner && cause(name)?.meaning || '', first = r.events.find(e => e[2] == 'error')
  for (const [ref, kind, why] of r.problems) note(ref, kind == BROKEN ? 'This line cannot be read' : 'This looks like a slip', [why, simple(kind)])
  for (const [ref] of r.locations) {
    const [name, n] = splitRef(ref), file = name.split(/[\\/]/).pop(), from = r.events.find(e => new RegExp(`(^|[^\\w.])${file.replace(/[^\w]/g, '\\$&')}\\D{1,9}${n}(?!\\d)`).test(e[3]))
    // Python names the lines before the error, most other languages after it.
    const i = r.events.indexOf(from), says = /(Error|Exception|panic|fatal)\b/i, said = i < 0 ? first : says.test(from[3]) ? from : (/^\s*File "/.test(from[3]) ? r.events.slice(i, i + 40) : r.events.slice(Math.max(0, i - 40), i).reverse()).find(e => says.test(e[3])) || first
    note(ref, 'The error points here', [said && `The log says: ${said[3].slice(0, 220)}`, r.cause != kindOf() && simple(r.cause)], from?.[0])
  }
  for (const [ref] of r.likely) note(ref, 'This line could cause the error', [first && `The log says: ${first[3].slice(0, 220)}`, 'The log gives no line number, so this comes from reading the code. It is not proven.', simple(r.cause)])
  for (const s of r.suspects) { const p = /^(.*:\d+) · (\S+) /.exec(s); if (p) s.includes(ONLYIF) ? note(p[1], 'Not given back if something fails', [`${p[2]} gives this back further down. If a line in between fails, that part is skipped and the connection is lost. A finally block always runs.`, simple('Possible connection leak')]) :
    note(p[1], 'No release found for this connection', [`${p[2]} takes something here that must be given back, and no line in this function does so. If another function gives it back, this is fine.`, simple('Possible connection leak')]) }
  if (first && !Object.keys(m).length) note(first[0], 'The first error', [cause(r.cause)?.why, simple(r.cause)])
  return m
}
/* The line that best shows the failure. */
const proof = () => r && (r.problems[0]?.[0] || r.locations[0]?.[0] || r.likely[0]?.[0] || Object.keys(marks())[0] || r.events.find(e => e[2] == 'error')?.[0])
/* Light colouring for source code: comments, text, common keywords. Times in a log are dimmed. */
const WORDS = 'abstract|and|as|async|await|begin|break|case|catch|class|const|continue|def|defer|do|elif|else|end|enum|except|export|extends|false|final|finally|fn|for|from|fun|func|function|go|guard|if|impl|import|in|interface|is|lateinit|let|match|module|mut|namespace|new|nil|none|not|null|or|override|package|private|protected|pub|public|raise|return|self|static|struct|super|switch|this|throw|throws|true|try|type|undefined|union|use|using|val|var|void|when|while|with|yield|select|update|insert|set|where|commit'
function paint(name, text) {
  if (isLog(name)) { const m = /^\s*\[?(?:\d{4}-\d\d-\d\d[T ])?\d\d:[\d:.,]+(?:Z|[+-]\d\d:?\d\d)?\]?/.exec(text); return m ? [el('s', {}, m[0]), text.slice(m[0].length)] : [text] }
  if (text.length > 400) return [text]
  const hash = /\.(py|rb|sh|bash|ps1|pl|pm|r|jl|ex|exs|ya?ml|toml|tf)$/i.test(name), note = hash ? '#.*' : /\.(sql|lua|hs)$/i.test(name) ? '--.*' : '\\/\\/.*|\\/\\*.*'
  const find = new RegExp(`(${note})|("(?:\\\\.|[^"\\\\])*"|'(?:\\\\.|[^'\\\\])*'|\`[^\`]*\`)|\\b(${WORDS})\\b`, 'gi'), out = []
  let from = 0
  for (const m of text.matchAll(find)) { out.push(text.slice(from, m.index), el(m[1] ? 'i' : m[2] ? 'q' : 'b', {}, m[0])); from = m.index + m[0].length }
  return [...out, text.slice(from)]
}
const isLog = name => /\.(log|txt|json|out|err)$/i.test(name) || !/\.\w+$/.test(name)

/* ---------- the spine: the log in the column on the left ---------- */
let bones = []                                   // for each vertebra, the log lines it stands for
function buildSpine(scan) {
  if (!Spine || document.getElementById('bench').hidden) return
  if (narrow.matches) return Spine.off()
  const logs = Object.keys(files).filter(isLog), bad = new Set(r?.problems.map(p => p[0])), rows = r?.events.length ? r.events.map(e => [e[0], e[2], e[3]]) :
    (logs.length ? logs : Object.keys(files)).flatMap(n => files[n].split(/\r?\n/).map((t, i) => [`${n}:${i + 1}`, bad.has(`${n}:${i + 1}`) ? 'error' : 'info', t]).filter(x => x[2].trim()))
  const n = Math.max(5, Math.min(26, rows.length))
  bones = Array.from({length:n}, (_, i) => rows.length < n ? rows.slice(i, i + 1) : rows.slice(Math.floor(i * rows.length / n), Math.floor((i + 1) * rows.length / n)))
  const worst = b => b.some(x => x[1] == 'error') ? 2 : b.some(x => x[1] == 'warn') ? 1 : 0, levels = bones.map(worst)
  Spine.bench($('column').getBoundingClientRect(), levels, levels.indexOf(2), scan)
}
const keyLine = b => b && (b.find(x => x[1] == 'error') || b.find(x => x[1] == 'warn') || b[0])
function lightBone(ref) { Spine?.light(ref ? bones.findIndex(b => b.some(x => x[0] == ref)) : -1) }
$('column').onpointermove = e => {
  if (!Spine) return
  const i = Spine.near(e.clientY), line = keyLine(bones[i]), box = $('column').getBoundingClientRect()
  Spine.light(i); Spine.turn((e.clientX - box.left) / box.width - .5)
  $('tip').classList.toggle('on', !!line)
  if (line) { $('tip').textContent = (bones[i].length > 1 ? `${count(bones[i].length, 'line')} from ${place(bones[i][0][0])}: ` : `${place(line[0])}: `) + line[2].replace(/^\s*\[?(?:\d{4}-\d\d-\d\d[T ])?\d\d:[\d:.,]+Z?\]?\s*/, '').slice(0, 130); $('tip').style.transform = `translateY(${Math.round(Spine.rowY(i) - box.top - 18)}px)` }
}
$('column').onpointerleave = () => { Spine?.light(-1); Spine?.turn(0); $('tip').classList.remove('on') }
$('column').onclick = e => { const line = Spine && keyLine(bones[Spine.near(e.clientY)]); if (line) jump(line[0]) }

/* ---------- the ribbon: joins the marked line to the finding ---------- */
let ribbonDue = 0
function ribbon() {
  if (ribbonDue) return
  ribbonDue = requestAnimationFrame(() => {
    ribbonDue = 0
    const path = $('ribbon').firstElementChild, slab = document.querySelector('.slab.hit'), line = $('lines').querySelector('.marked')
    if (!slab || !line || narrow.matches) return path.setAttribute('d', '')
    const box = $('ribbon').getBoundingClientRect(), pane = $('lines').getBoundingClientRect(), top = $('tabs').getBoundingClientRect().bottom, w = box.width
    const hold = (v, a, b) => Math.min(b, Math.max(a, v)), a = line.getBoundingClientRect(), b = slab.getBoundingClientRect()
    let a1 = hold(a.top, pane.top, pane.bottom - 4) - box.top, a2 = Math.max(a1 + 4, hold(a.bottom, pane.top + 4, pane.bottom) - box.top)
    const b1 = hold(b.top, top, box.bottom) - box.top, b2 = hold(b.bottom, top, box.bottom) - box.top
    path.setAttribute('d', b2 - b1 < 1 ? '' : `M-1 ${a1}C${w * .55} ${a1} ${w * .45} ${b1} ${w + 1} ${b1}V${b2}C${w * .45} ${b2} ${w * .55} ${a2} -1 ${a2}Z`)
  })
}
/* The divider: drag it, use the arrow keys, or double-click to reset. The width is remembered on this computer. */
const SPLIT = 43
function split(share, keep) {
  share = Math.min(70, Math.max(25, share || SPLIT))
  const main = document.querySelector('main').style
  main.setProperty('--left', share + 'fr'); main.setProperty('--right', 100 - share + 'fr'); $('gutter').setAttribute('aria-valuenow', Math.round(share))
  if (keep) try { localStorage.setItem('autopsy-split', share) } catch { /* private window: just not remembered */ }
  ribbon(); placeSlide()
}
$('gutter').onpointerdown = e => { e.preventDefault(); $('gutter').setPointerCapture(e.pointerId); $('gutter').focus({preventScroll:true}) }
$('gutter').onpointermove = e => {
  if (!$('gutter').hasPointerCapture(e.pointerId)) return
  const from = $('film').getBoundingClientRect().left, to = $('paper').getBoundingClientRect().right, wide = $('gutter').offsetWidth
  split((e.clientX - from - wide / 2) / (to - from - wide) * 100, true)
}
$('gutter').ondblclick = () => split(SPLIT, true)
$('gutter').onkeydown = e => { const step = {ArrowLeft:-3, ArrowRight:3}[e.key]; if (step) { e.preventDefault(); split(+$('gutter').getAttribute('aria-valuenow') + step, true) } }
$('lines').addEventListener('scroll', ribbon, {passive:true}); $('paper').addEventListener('scroll', ribbon, {passive:true})
function drawFilm(fresh) {
  const names = Object.keys(files)
  if (!(open in files)) open = names[0] || ''
  $('filetabs').replaceChildren(...names.map(n => el('button', {type:'button', role:'tab', title:n, 'aria-selected':String(n == open), 'aria-controls':'lines',
    tabIndex:n == open ? 0 : -1, onclick:() => { open = n; drawFilm(); $('lines').scrollTop = 0; [...$('filetabs').children].find(b => b.title == n)?.focus({preventScroll:true}) }}, n.split('/').pop())))
  if (!open) return $('lines').replaceChildren(el('p', {className:'empty'}, 'Your files appear here. Drop a log and some code anywhere on this page to start.'))
  const level = Object.fromEntries((r?.events || []).filter(e => e[2] != 'info').map(e => [e[0], e[2]])), marked = marks(), best = proof(), chunks = []
  files[open].replace(/\r?\n$/, '').split(/\r?\n/).forEach((text, i) => {
    const ref = `${open}:${i + 1}`, why = marked[ref]
    if (i % 200 == 0) chunks.push(el('div', {className:'chunk'}))
    const line = el('div', {className:['ln', level[ref], why && 'marked'].filter(Boolean).join(' '), 'data-ref':ref, tabIndex:-1},
      el('span', {}, i + 1), el('code', {}, text ? paint(open, text) : ' '), why && el('div', {className:'why'}, why.map(w => el('details', {open:ref == best, ontoggle:ribbon}, el('summary', {}, w.short),
        w.long.filter(Boolean).map(t => el('p', {}, t)), w.from && button('Show ' + place(w.from), () => jump(w.from), 'link')))))
    if (why && fresh && !calm.matches) requestAnimationFrame(() => {       // the marker is drawn once, when the finding arrives
      line.animate([{clipPath:'inset(0 100% 0 0)'}, {clipPath:'inset(0 0 0 0)'}], {duration:420, delay:140, fill:'backwards', easing:'cubic-bezier(.77,0,.175,1)'}) })
    chunks.at(-1).append(line)
  })
  $('lines').replaceChildren(...chunks); ribbon()
}
function lineAt(ref) { return $('lines').querySelector(`[data-ref="${CSS.escape(ref)}"]`) }

/* Shows a line of evidence. On a phone the film slides over the page. */
function jump(ref, {focus = true, sheet = true, follow = false} = {}) {
  const [name] = splitRef(ref)
  if (!(name in files)) return
  if (name != open) { open = name; drawFilm() }
  if (sheet && narrow.matches) openFilm()
  const line = lineAt(ref)
  if (!line) return
  lightBone(follow ? ref : null)
  const near = Math.abs(line.getBoundingClientRect().top - $('lines').getBoundingClientRect().top) < 1600
  $('lines').querySelector('.now')?.classList.remove('now')
  if (follow) { line.classList.add('now'); return line.scrollIntoView({block:'nearest'}) }
  line.scrollIntoView({block:'center', behavior:near && !calm.matches ? 'smooth' : 'instant'})
  if (focus) line.focus({preventScroll:true})
  if (!line.classList.contains('marked')) line.animate([{backgroundColor:'oklch(.91 .014 235 / .3)'}, {backgroundColor:'transparent'}], {duration:1100, easing:'ease'})
}
let before = null
function openFilm() { if (!document.body.classList.contains('filmopen')) before = document.activeElement; document.body.classList.add('filmopen'); $('paper').inert = true; document.querySelector('header').inert = true; $('closefilm').focus({preventScroll:true}) }
function closeFilm() { document.body.classList.remove('filmopen'); $('paper').inert = false; document.querySelector('header').inert = false; if (before?.isConnected) before.focus({preventScroll:true}) }
$('closefilm').onclick = closeFilm
narrow.onchange = () => { closeFilm(); buildSpine() }
addEventListener('resize', () => { Spine?.resized(); buildSpine(); ribbon() })
addEventListener('keydown', e => { if (e.key == 'Escape' && document.body.classList.contains('filmopen')) closeFilm() })

const refLink = ref => isFileRef(ref) ? button(place(ref), () => jump(ref), 'link') : el('span', {}, 'Guide: ' + ref)
const pointer = (ref, code) => el('button', {type:'button', className:'pointer', onclick:() => jump(ref)}, el('code', {}, code), el('span', {}, place(ref)))

/* ---------- files in and out ---------- */
function setFiles(next, isCustom) {
  stop?.abort(); turn++; busy(false); reading = null
  files = next; custom = isCustom; caseId = ''; if (!custom) disk = {}; r = verification = null; open = sentTo = ''; view = 'files'; pasting = false; engineChanged()
  const arrived = enter()
  say(''); drawFilm(); drawTabs(); show('files'); buildSpine()
  if (arrived) $('view').focus({preventScroll:true})
}
async function sample() {
  try { setFiles(await (await fetch('/sample')).json(), false); return true }
  catch { say(silent('reload this page')) }
}
/* pairs are [path, file]. A folder replaces the case and is cut down to what matters. */
async function take(pairs, folder) {
  const all = pairs.filter(([path]) => !path.split('/').slice(1, -1).some(part => SKIP.test(part)))
  const readable = all.filter(([path]) => path.length <= 180 && types.some(t => path.toLowerCase().endsWith(t))), next = custom && !folder ? {...files} : {}
  const [usable, heavy] = folder ? await choose(readable) : [readable, []]
  if (folder && readable.length && !usable.length) return say('Every log and code file in that folder is over 480 KB. Cut the log down to the part around the failure.')
  if (!usable.length) return say(all.length ? 'Those files are not logs or source code. Try a .log, .txt or code file.' : 'That folder has no logs or source code.')
  if (usable.length + Object.keys(next).length > 30) return say(`That is ${usable.length + Object.keys(next).length} files. The limit is 30, so choose the log and the code around the failure.`)
  if (usable.reduce((s, [, f]) => s + f.size, 0) > 500000) return say('Those files are over 500 KB together. Cut the log down to the part around the failure.')
  const from = custom && !folder ? {...disk} : {}
  for (const [name, f] of usable) { next[name] = await f.text(); from[name] = f }
  setFiles(next, true); disk = from
  if (heavy.length) say(`${heavy.join(', ')} did not fit in 480 KB and ${heavy.length == 1 ? 'was' : 'were'} left out. Cut out the part around the failure, save it as a smaller log and add it.`)
  else if (usable.length < readable.length) say(`This folder has ${readable.length} logs and code files. AUTOPSY took ${usable.length}: logs first, then the code they name, then the newest code. Use Add files to add another one.`)
  else if (usable.length < all.length) say(`Added ${count(usable.length, 'file')} and skipped ${all.length - usable.length}. AUTOPSY reads logs and source code only.`)
}
for (const [id, replace] of [['pickfiles', false], ['pickfolder', true]]) $(id).onchange = e => { const list = [...e.target.files]; e.target.value = ''; if (list.length) take(list.map(f => [f.webkitRelativePath || f.name, f]), replace) }

let depth = 0
const carriesFiles = e => e.dataTransfer?.types.includes('Files')
addEventListener('dragenter', e => { if (carriesFiles(e)) { depth++; document.body.classList.add('dropping') } })
addEventListener('dragleave', e => { if (carriesFiles(e) && --depth <= 0) { depth = 0; document.body.classList.remove('dropping') } })
addEventListener('dragover', e => { if (carriesFiles(e)) e.preventDefault() })
addEventListener('drop', e => { if (!carriesFiles(e)) return; e.preventDefault(); depth = 0; document.body.classList.remove('dropping')
  const entries = [...e.dataTransfer.items].map(i => i.webkitGetAsEntry?.()).filter(Boolean), list = [...e.dataTransfer.files].map(f => [f.name, f])
  if (!entries.some(x => x.isDirectory)) return take(list, false)
  say('Reading the folder.'); walk(entries).then(found => take(found, true)) })

/* ---------- investigating ---------- */
const engineName = id => id == 'Rules' ? 'rules' : engines[id]?.label.split(' · ')[0] || id
function chosen() { return $('engine').value == 'ollama' ? $('model').value.trim() : $('engine').value }
function engineChanged() {
  const m = engines[$('engine').value]
  $('model').hidden = $('engine').value != 'ollama'
  $('code').hidden = !(online && m)
  $('privacy').hidden = !m || sentTo == $('engine').value
  $('privacy').textContent = m ? `${m.label.split(' · ')[0]} will receive these files. Passwords and keys are removed first where recognised. ${m.privacy} Do not send confidential files.` : ''
}
$('engine').onchange = engineChanged
function busy(on, waiting) { $('run').textContent = waiting ? 'Stop waiting' : on ? 'Investigating' : 'Investigate'; $('run').disabled = on && !waiting }

async function ask(model, signal) {
  let res
  try { res = await fetch('/investigate', {method:'POST', signal, headers:{'Content-Type':'application/json'}, body:JSON.stringify({files, model, code:model ? $('code').value : '', simple:beginner})}) }
  catch (e) { if (e.name == 'AbortError') throw e; throw Error(silent('try again')) }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw Error(typeof data.detail == 'string' ? data.detail : 'AUTOPSY could not read those files.')
  return data
}
/* A browser keeps the text a file had when it was added. Say so when the file has changed since, or the answer looks wrong. */
async function outdated() {
  const old = []
  for (const name in disk) if (name in files) try { if (await disk[name].text() != files[name]) old.push(name) } catch { old.push(name) }
  return old.length ? [`${old.join(', ')} changed on your disk after you added ${old.length == 1 ? 'it' : 'them'}, and this answer is about the old text. Add ${old.length == 1 ? 'it' : 'them'} again to check the new one.`] : []
}
/* The rules answer at once, so show that first. A model replaces the reasoning when it is ready. */
async function investigate() {
  if (reading) { stop.abort(); return }
  if (!Object.keys(files).length) { show('files'); return say('Add a log or paste an error first.') }
  const model = chosen()
  if ($('engine').value == 'ollama' && !model) { say('Type the name of the Ollama model to use.'); return $('model').focus() }
  if (online && model && !$('code').value.trim()) { say('Type the access code to use AI, or choose Rules only.'); return $('code').focus() }
  const mine = ++turn, signal = (stop = new AbortController()).signal
  say(''); busy(true)
  try {
    const old = await outdated()
    const answer = await ask('', signal)
    if (mine != turn) return
    r = answer; const id = newCase()
    say(old.join())
    verification = null; reading = model ? {name:engineName(model), since:Date.now()} : null
    view = 'diagnosis'; drawTabs(); show('diagnosis')
    const first = proof()
    if (first) open = splitRef(first)[0]
    drawFilm(true); buildSpine(true)
    if (first) jump(first, {focus:false, sheet:false})
    remember(id, {files, r, verification, custom})
    if (!model) return say([...old, ...r.notes].join(' '))
    sentTo = model; engineChanged(); busy(true, true); tick()
    const full = await ask(model, signal)
    if (mine != turn) return
    r = {...r, agents:full.agents, notes:full.notes, seconds:full.seconds}; reading = null
    say([...old, ...r.notes].join(' ')); remember(id, {files, r, verification, custom})
    if (['diagnosis', 'repair', 'report'].includes(view)) { const y = $('paper').scrollTop; show(view); $('paper').scrollTop = y }
  } catch (e) {
    if (mine != turn) return
    const waited = reading; reading = null
    say(e.name == 'AbortError' ? `Stopped waiting for ${waited?.name || 'the model'}. This is the answer from the rules.` : e.message)
    if (waited && view == 'diagnosis') show(view)
  } finally { if (mine == turn) busy(false) }
}
function tick() {
  if (!reading) return
  const t = $('elapsed'); if (t) t.textContent = Math.round((Date.now() - reading.since) / 1000) + ' s'
  setTimeout(tick, 500)
}
function setBeginner(on) {
  beginner = on; $('beginner').setAttribute('aria-pressed', on)
  try { localStorage.setItem('autopsy-beginner', on ? 1 : '') } catch { /* private window: just not remembered */ }
}
$('beginner').onclick = () => { setBeginner(!beginner); if (!r) return; const y = $('paper').scrollTop; drawFilm(); show(view); $('paper').scrollTop = y }
$('runform').onsubmit = e => { e.preventDefault(); investigate() }

/* ---------- the pages ---------- */
let pasting = false
/* Code pasted without an error or a time in it is checked as code, not read as a log. */
const codeType = text => /^\s*(Uncaught |Unhandled )?(Traceback|Exception in|panic:|[\w.]*(Error|Exception)\s*(:|$))|\d\d:\d\d:\d\d|^\s*at .+:\d+/m.test(text) ? '.log' : /^\s*((async )?def \w+\W|class \w+.*:\s*$|from [\w.]+ import )/m.test(text) ? '.py' :
  /^\s*(export |async )*(function\b|(const|let|var) [\w${[]+)/m.test(text) ? '.js' : '.log'
const draw = {
  files() {
    const area = el('textarea', {id:'pasted', spellcheck:false, placeholder:'TypeError: Cannot read properties of undefined (reading \'name\')\n    at firstItem (basket.js:2:26)'})
    const usePaste = () => {
      if (!area.value.trim()) return area.focus()
      const next = custom ? {...files} : {}, type = codeType(area.value); let name = 'pasted' + type
      for (let n = 2; name in next; n++) name = `pasted-${n}${type}`
      setFiles({...next, [name]:area.value}, true)
    }
    return [
      el('div', {className:'target'}, el('h2', {}, custom && Object.keys(files).length ? 'Add more evidence' : 'Open a case'),
      el('p', {className:'lead'}, 'Add the log and the code around the failure.' + (narrow.matches ? '' : ' You can drop files anywhere on this page.')),
      el('div', {className:'row'}, button('Add files', () => $('pickfiles').click(), 'btn main'), button('Open folder', () => $('pickfolder').click()),
        button('Paste text', () => { pasting = !pasting; show('files'); if (pasting) $('pasted').focus() })),
      pasting && el('div', {className:'paste'}, el('label', {htmlFor:'pasted'}, 'Error message, stack trace, log or code'), area,
        el('div', {className:'row'}, button('Use this text', usePaste, 'btn main'), button('Cancel', () => { pasting = false; show('files') })))),
      Object.keys(files).length > 0 && el('ul', {className:'files'}, Object.entries(files).map(([name, text]) => el('li', {},
        button(name, () => jump(name + ':1'), 'link'), el('small', {}, count(text.replace(/\n$/, '').split('\n').length, 'line')),
        el('button', {type:'button', className:'icon', 'aria-label':`Remove ${name}`, title:'Remove', onclick:() => { const {[name]:_, ...rest} = files; setFiles(rest, true) },
          innerHTML:'<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" aria-hidden="true"><path d="M3.5 3.5l9 9M12.5 3.5l-9 9"/></svg>'})))),
      el('p', {className:'note'}, custom ? ['Want to see how it works first? ', button('Load the sample', sample, 'link'), '.'] : 'This is the sample: an online shop whose checkout starts timing out. Adding your own files replaces it.'),
      el('p', {className:'note'}, online ? 'Your files are sent to this website to be analysed, and it does not store them. Your browser keeps a copy in the history on this computer. Remove passwords and personal data first.' : 'Rules answer instantly and stay on this computer. An AI model also explains the cause and suggests code. Remove passwords from your files first.'), past()]
  },

  diagnosis() {
    const leak = r.cause == 'Possible connection leak' && /^(.*):(\d+) · (\S+) /.exec(r.suspects[0] || '')
    const firstError = r.events.find(e => e[2] == 'error')
    const codeAt = ref => { const [n, l] = splitRef(ref); return (files[n] || '').split(/\r?\n/)[l - 1]?.trim() || '' }
    const spots = r.locations.length ? r.locations.slice(0, 4) : leak ? [[`${leak[1]}:${leak[2]}`, codeAt(`${leak[1]}:${leak[2]}`)]] : r.likely
    const kind = r.problems[0]?.[1], same = r.cause == kind, listed = new Set(r.problems.map(p => p[0]))
    const clean = r.unchecked.length ? ` The syntax of ${r.unchecked.join(', ')} was not checked, because AUTOPSY does that for Python and JSON only.` : Object.keys(files).some(n => /\.(py|json)$/i.test(n)) ? ' The code has no syntax errors.' : ''
    const level = name => { const c = r.causes.find(x => x.name == name); return c && el('p', {className:'level'}, el('b', {}, `${c.level} evidence.`), ' ' + c.why) }
    const top = r.causes.find(c => c.name == r.cause), tied = !top || top.evidence.some(ref => r.locations.some(l => l[0] == ref))
    const others = r.causes.filter(c => c.name != kind && c.name != r.cause)
    const simple = name => { const c = r.causes.find(x => x.name == name); return beginner && c && el('p', {className:'lead'}, c.meaning) }
    return [
      kind && el('div', {className:'slab hit'}, el('h2', {}, kind),
        el('p', {className:'lead'}, kind == BROKEN ? `This is in the file itself. It cannot be used until ${r.problems.filter(p => p[1] == BROKEN).length == 1 ? 'this line is' : 'these lines are'} fixed.` : 'This is in the code itself. Check it before anything else.'), simple(kind), level(kind),
        r.problems.flatMap(([ref,, why, code]) => [pointer(ref, code), el('p', {className:'why'}, why)]), same && spots.filter(([ref]) => !listed.has(ref)).map(([ref, code]) => pointer(ref, code))),
      !same && el('div', {className:'slab' + (!kind && (spots.length || firstError) ? ' hit' : '')}, el('h2', {}, r.cause),
      kind && el('p', {className:'lead'}, 'This is what the log shows.'),
      el('p', {className:'lead'}, leak ? (r.suspects[0].includes(ONLYIF) ? `${leak[3]} gives its connection back only if nothing fails. An error came first, so the release was probably skipped.` : `${leak[3]} takes a connection, and no line gives it back.`) :
        r.likely.length ? `The log gives no line number. ${r.likely.length == 1 ? 'This line' : 'One of these lines'} could cause the error.` :
        spots.length ? (tied ? `The error points to ${spots.length == 1 ? 'this line' : 'these lines'}.` : `The log names ${spots.length == 1 ? 'this line' : 'these lines'}, but perhaps for a different error.`) :
        firstError ? ['The first error is at ', refLink(firstError[0]), '. No uploaded code matches it.'] :
        r.errors ? 'The errors are in the middle of a long log, and no uploaded code matches them. Cut the log down to the part around the failure.' : `No error lines were found in these files.${clean}${Object.keys(files).some(n => /^pasted.*\.log$/.test(n)) ? ' The pasted text was read as a log. If it is code, add it as a file with its own ending, such as .py or .java.' : ' If it still fails, run it and add the error message.'}`), simple(r.cause), level(r.cause),
      spots.map(([ref, code]) => pointer(ref, code))),
      el('div', {className:'block'}, el('h2', {}, 'How it got there'),
        beginner && Object.values(r.agents).some(a => a.engine != 'Rules') && el('p', {className:'note'}, 'An AI model uses simple words only when beginner mode is on before you press Investigate.'),
        reading && el('p', {className:'reading'}, el('span', {}, `${reading.name} is reading the evidence. Until then, this is the answer from the rules.`), el('b', {id:'elapsed', 'aria-hidden':'true'}, '0 s')),
        el('dl', {className:'steps'}, Object.entries(r.agents).map(([role, a]) => el('div', {},
          el('dt', {}, el('h3', {}, ROLES[role] || role), el('small', {}, `${role}, ${engineName(a.engine)}`)),
          el('dd', {}, finding(role, a).replace(/^(?:\d{4}-\d\d-\d\d[T ])?\d\d:[\d:.]+Z?\s+/, ''), a.evidence?.length && el('div', {className:'refs'}, a.evidence.map(refLink)),
            role == 'Recovery engineer' && (r.demo || a.patch || r.fixes.length > 0) && el('div', {className:'refs'}, button('See the repair', () => show('repair', true), 'link'))))))),
      el('p', {className:'note'}, `Read ${count(r.total, 'log line')} and found ${count(r.errors, 'error line')}. ` +
        (Object.keys(files).some(n => n.endsWith('.py')) ? `Mapped ${count(r.edges.length, 'Python call')}.` : '')),
      others.length > 0 && el('div', {className:'block'}, el('h2', {}, 'Other possible causes'),
        el('ul', {className:'causes'}, others.map(c => el('li', {}, el('h3', {}, c.name), el('b', {}, c.level), el('div', {}, beginner && el('p', {}, c.meaning), el('p', {}, c.why), el('div', {className:'refs'}, c.evidence.map(refLink))))))),
      r.retrieval.length && el('div', {className:'block'}, el('h2', {style:'margin-bottom:14px'}, 'What it looked at'),
        r.retrieval.map(([ref, text]) => el('details', {}, el('summary', {}, isFileRef(ref) ? `${splitRef(ref)[0]}, from line ${splitRef(ref)[1]}` : `Guide: ${ref}`), isFileRef(ref) ? el('pre', {}, text) : el('p', {}, text))))]
  },

  timeline() {
    const n = r.events.length
    if (!n) return [el('h2', {}, 'What happened, in order'), el('p', {className:'lead'}, 'There are no log lines to order. Add a .log or .txt file.')]
    const seconds = e => e[1] ? Date.parse((/^\d\d:/.test(e[1]) ? '1970-01-01T' : '') + e[1].replace(' ', 'T').replace(',', '.').replace(/Z?$/, 'Z')) / 1000 : null
    let last = null
    const rows = r.events.map(e => {
      const now = seconds(e), gap = now != null && last != null ? Math.round(now - last) : 0
      if (now != null) last = now
      return el('li', {}, el('button', {type:'button', className:e[2], onclick:() => jump(e[0])},
        el('time', {}, clock(e[1]), gap > 0 && el('small', {}, gap < 120 ? `+${gap} s` : `+${Math.round(gap / 60)} min`)),
        el('em', {}, {error:'Error', warn:'Warning', info:''}[e[2]]), el('span', {}, e[3].replace(e[1], '').replace(/^[\s[]*(INFO|DEBUG|TRACE|WARN(ING)?|ERROR|FATAL|CRITICAL)\b[\]:\s]*/, '').trim() || e[3])))
    })
    const bars = r.events.map(e => el('i', {className:e[2]})), caption = el('p', {className:'caption', 'aria-hidden':'true'}), list = el('ul', {className:'events'})
    const range = el('input', {id:'slider', type:'range', min:0, max:n, value:n, 'aria-label':'Show events up to'})
    const set = () => { const v = +range.value; bars.forEach((b, i) => b.classList.toggle('on', i < v)); list.replaceChildren(...rows.slice(0, v)); range.setAttribute('aria-valuetext', `${v} of ${n} events`); rest(); if (v && view == 'timeline') jump(r.events[v - 1][0], {focus:false, sheet:false, follow:true}) }
    const rest = () => { caption.textContent = `Showing ${range.value} of ${n} events` }
    const at = x => { const box = strip.getBoundingClientRect(); return Math.min(n - 1, Math.max(0, Math.floor((x - box.left - 9) / (box.width - 18) * n))) }
    const strip = el('div', {className:'bars', 'aria-hidden':'true', onpointermove:e => { caption.textContent = r.events[at(e.clientX)][3] }, onpointerleave:rest,
      onclick:e => { range.value = at(e.clientX) + 1; set() }}, bars)
    range.oninput = set; set()
    return [el('h2', {}, 'What happened, in order'), el('p', {className:'lead'}, 'Drag to replay the failure. ' + (narrow.matches ? 'Select an event to see it in the log.' : 'The log follows along.')),
      el('div', {className:'scrub'}, strip, range, caption), list,
      el('p', {className:'note'}, (r.total > n ? `Showing the first 200 and last 50 of ${count(r.total, 'line')}. ` : '') + 'Times are treated as one time zone.')]
  },

  calls() {
    if (!r.edges.length) return [el('h2', {}, 'Who calls what'), el('p', {className:'lead'}, 'The call map covers Python that can be read, and these files have no such functions that call others.')]
    const box = el('div', {id:'graph'}), info = el('div', {className:'picked', role:'status'}, 'Select a function to see who calls it and what it calls.'), by = new Map()
    for (const [f, c, at] of r.edges) { const key = `${f}, ${place(at)}`; by.set(key, [...(by.get(key) || []), c]) }
    drawCalls(box, info)
    return [el('h2', {}, 'Who calls what'), el('p', {className:'lead'}, 'Dashed boxes are outside your files. Names are read from the code, so they can differ when it runs.'), box, info,
      el('div', {className:'block'}, el('h2', {style:'margin-bottom:14px'}, 'Every call'), [...by].map(([key, list]) => el('details', {}, el('summary', {}, key), el('p', {}, list.join(', ')))))]
  },

  repair() {
    const a = r.agents['Recovery engineer'], name = engineName(a.engine), out = [], fixes = corrected()
    if (fixes.length) {
      const sure = fixes.every(([n]) => r.cleared.includes(n))
      out.push(el('h2', {}, 'Suggested change'), el('p', {className:'lead'}, kindOf() == BROKEN ? 'A dot becomes a comma in the marked lines. Compare both versions before you use one.' : 'If the marked line is a slip, a comma would replace the dot. Check that this is what you meant.'),
        el('p', {className:'note'}, sure ? 'AUTOPSY checked the changed text again and found no more problems of this kind. The program itself was not run.' : 'Other problems remain after this change.'),
        fixes.map(([n, before, after, whole]) => [el('div', {className:'codehead'}, el('h3', {}, n), el('div', {className:'refs'}, button('Copy file', copy(whole, 'Copy file')), button('Save file', () => save(n.split('/').pop(), whole)))), compare(before, after)]))
    }
    if (r.demo) {
      const checks = el('div', {})
      const results = () => {
        const cell = v => el('td', {className:v == 'saved' || v === 0 ? 'ok' : 'no'}, v === 'timeout' ? 'timed out' : String(v))
        const {Before, After} = verification, row = (name, get) => el('tr', {}, el('th', {scope:'row'}, name), cell(get(Before)), cell(get(After)))
        checks.replaceChildren(el('table', {}, el('thead', {}, el('tr', {}, ['Four orders, two connections', 'Before', 'After'].map(t => el('th', {scope:'col'}, t)))),
          el('tbody', {}, ['A', 'B', 'C', 'D'].map((o, i) => row(`Order ${o}`, v => v.orders[i])), row('Connections still held', v => v.busy), row('Held after a failed write', v => v.after_exception))))
      }
      if (verification) results()
      out.push(el('h2', {}, 'Always give the connection back'), el('p', {className:'lead'}, 'The finally block returns the connection even when the write fails. This is a prepared repair for the sample, not one written by AI.'),
        el('div', {className:'block', style:'margin-top:22px'}, compare(r.original, r.fixed, {names:['Original', 'Repaired']})),
        el('div', {className:'row'}, button('Check this repair', async e => {
          e.target.disabled = true
          try { verification = await (await fetch('/verify')).json(); results(); remember(newCase(), {files, r, verification, custom}) } catch { say(silent('try again')) }
          e.target.disabled = false
        }, 'btn main'), button('Save patch', () => save('checkout.patch', r.diff))), checks)
    } else if (!a.patch && !a.test && !fixes.length) {
      out.push(el('h2', {}, 'What to try'), el('p', {className:'lead', style:'white-space:pre-line;overflow-wrap:anywhere'}, finding('Recovery engineer', a)),
        a.engine == 'Rules' && el('p', {className:'note'}, online && !Object.keys(engines).length ? 'This website uses fixed rules, so it can point the way but not write the repair.' : 'Rules can only point the way. Choose an AI model at the top and investigate again to get suggested code.'))
    }
    if (a.patch || a.test) {
      const code = (title, text) => text && [el('div', {className:'codehead'}, el('h3', {}, title), button('Copy', copy(text))), el('pre', {}, text)]
      const twin = a.patch && replaced(a.patch), at = proof() && splitRef(proof()), around = !twin && at && !isLog(at[0]) && files[at[0]].split(/\r?\n/).slice(Math.max(0, at[1] - 5), at[1] + 4).join('\n')
      const sides = !a.patch ? null : twin ? [el('p', {className:'note'}, `Compared with ${twin.name}, from line ${twin.line}.`), compare(dedent(twin.text), dedent(a.patch), {from:twin.line, names:['Original', 'Suggested by ' + name]})] :
        [around && [el('p', {className:'note'}, 'The suggestion does not name one function in your files, so it cannot be compared line by line. This is your code around the failure.'), el('pre', {}, around)], el('pre', {style:'margin-top:12px'}, a.patch)]
      out.push(el('div', {className:r.demo || fixes.length ? 'block' : ''}, el('h2', {}, `Suggested by ${name}`), el('p', {className:'lead'}, a.finding),
        el('p', {className:'note'}, 'Nobody has run this code. Read it and test it before you use it.'), a.patch && el('div', {className:'codehead'}, el('h3', {}, 'Repair'), button('Copy', copy(a.patch))), sides, code('Test', a.test)))
    }
    return out
  },

  report() {
    const text = report()
    return [el('h2', {}, 'Report'), el('p', {className:'lead'}, 'Everything found, ready to share or hand in.'),
      el('div', {className:'row'}, button('Save as PDF', () => print(), 'btn main'), button('Download Markdown', () => save('incident.md', text)), button('Download JSON', () => save('incident.json', JSON.stringify({...r, verification}, null, 2))), button('Copy', copy(text))),
      el('p', {className:'note'}, 'Save as PDF opens the print window. Choose Save as PDF or Microsoft Print to PDF as the printer.'),
      el('pre', {style:'margin-top:22px'}, text)]
  }
}

/* In beginner mode the rules speak in simple words. An answer from a model is shown as it was written. */
const finding = (role, a) => beginner && a.engine == 'Rules' && r.plain[role] || a.finding
const copy = (text, label = 'Copy') => async e => {
  const b = e.currentTarget
  try { await navigator.clipboard.writeText(text); b.textContent = 'Copied' } catch { b.textContent = 'Copy did not work' }
  setTimeout(() => { b.textContent = label }, 1600)
}
function save(name, text) {
  const a = el('a', {href:URL.createObjectURL(new Blob([text], {type:'text/plain'})), download:name})
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000)
}
function report() {
  return ['# AUTOPSY X / ' + (r.demo ? 'Sample incident' : 'Local incident'), new Date().toISOString(), Object.keys(files).join(', '), '## Preliminary diagnosis', r.cause,
    ...r.causes.map(c => `${c.level} evidence: ${c.name}. ${c.why}`),
    ...r.problems.map(([ref, kind, why, code]) => `${ref}  ${code}\n${kind}: ${why}`), ...r.locations.map(([ref, code]) => `${ref}  ${code}`), ...r.likely.map(([ref, code]) => `${ref}  ${code}\nThis line could cause the error. It is not proven.`), ...r.suspects, ...r.risky, ...r.notes,
    ...Object.entries(r.agents).map(([k, v]) => [`## ${k} (${v.engine})`, finding(k, v), (v.evidence || []).join(', '), v.patch, v.test].filter(Boolean).join('\n')),
    '## Timeline (up to 250 entries)', ...r.events.map(e => e[0] + ' ' + e[3]), '## Retrieved evidence', ...r.retrieval.map(x => x.join('\n')), r.diff && '## Reference repair\n' + r.diff,
    r.demo && '## Reference replay\n' + (verification ? JSON.stringify(verification, null, 2) : 'Not run'), 'Review all generated suggestions manually.'].filter(Boolean).join('\n\n')
}

/* ---------- call graph ---------- */
// Turns [caller, target, 'file:line'] edges into positioned nodes and links.
function layoutCalls(edges, suspects) {
  const nodes = new Map(), links = new Map(), byName = new Map()
  for (const [f,, at] of edges) { const key = f + ' · ' + at; if (!nodes.has(key)) { const [file, line] = splitRef(at), n = {key, name:f, at, file, line, out:[], in:[]}; nodes.set(key, n); byName.set(f, [...(byName.get(f) || []), n]) } }
  for (const s of suspects) { const m = /^(.*):(\d+) · (\S+) /.exec(s); if (!m) continue
    const n = (byName.get(m[3]) || []).filter(x => x.file == m[1] && x.line <= +m[2]).pop(); if (n) n.suspect = `${m[1]}:${m[2]}` }
  for (const [f, c, at] of edges) {
    const from = nodes.get(f + ' · ' + at), same = byName.get(c.replace(/^(self|cls)\./, '')) || [], local = same.filter(x => x.file == from.file)
    let to = local.length == 1 ? local[0] : same.length == 1 ? same[0] : null
    if (!to) { const key = 'external ' + c; to = nodes.get(key) || {key, name:c, external:true, out:[], in:[]}; nodes.set(key, to) }
    const id = from.key + '\n' + to.key
    if (links.has(id)) links.get(id).count++; else { const l = {from, to, count:1}; links.set(id, l); from.out.push(l); to.in.push(l) }
  }
  const state = new Map(), order = []
  const visit = n => { state.set(n, 1); for (const l of n.out) { if (state.get(l.to) == 1) l.back = true; else if (!state.has(l.to)) visit(l.to) } state.set(n, 2); order.unshift(n) }
  for (const n of [...nodes.values()].sort((a, b) => a.in.length - b.in.length)) if (!state.has(n)) visit(n)
  const columns = []
  for (const n of order) { n.col = Math.max(0, ...n.in.filter(l => !l.back).map(l => l.from.col + 1)); (columns[n.col] = columns[n.col] || []).push(n) }
  columns.forEach((column, x) => {
    const mean = n => { const p = n.in.filter(l => !l.back); return p.length ? p.reduce((s, l) => s + l.from.y, 0) / p.length : 0 }
    if (x) column.sort((a, b) => mean(a) - mean(b))
    column.forEach((n, i) => { n.x = 18 + x * 176; n.y = 18 + i * 64 })
  })
  return {nodes:[...nodes.values()], links:[...links.values()], width:columns.length * 176 + 4, height:20 + 64 * Math.max(0, ...columns.map(c => c.length))}
}
function drawCalls(box, info) {
  const g = layoutCalls(r.edges, r.suspects), W = 146, H = 46
  const make = (tag, attrs, parent, text) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; parent.append(e); return e }
  const short = (s, n) => s.length > n ? s.slice(0, n - 1) + '…' : s
  const svg = make('svg', {width:g.width, height:g.height, viewBox:`0 0 ${g.width} ${g.height}`, role:'group', 'aria-label':'Call map'}, box)
  const marker = make('marker', {id:'arrow', viewBox:'0 0 8 8', refX:8, refY:4, markerWidth:9, markerHeight:9, markerUnits:'userSpaceOnUse', orient:'auto'}, make('defs', {}, svg)); make('path', {d:'M0 0L8 4L0 8z', fill:'context-stroke'}, marker)
  for (const l of g.links) {
    const x1 = l.from.x + W, y1 = l.from.y + H / 2, x2 = l.to.x, y2 = l.to.y + H / 2, low = n => n.y + H
    l.el = make('path', {class:'wire', d:l.back ? `M${l.from.x + 106} ${low(l.from)}C${l.from.x + 106} ${low(l.from) + 22} ${l.to.x + 50} ${low(l.to) + 22} ${l.to.x + 50} ${low(l.to)}` : `M${x1} ${y1}C${x1 + 24} ${y1} ${x2 - 24} ${y2} ${x2} ${y2}`, 'marker-end':'url(#arrow)'}, svg)
  }
  const names = (ls, end) => ls.map(l => l[end].name + (l.count > 1 ? ` (${l.count} times)` : '')).join(', ')
  let picked = null
  const light = n => {
    const near = n && new Set([n, ...n.out.map(l => l.to), ...n.in.map(l => l.from)])
    for (const m of g.nodes) m.el.classList.toggle('dim', !!n && !near.has(m))
    for (const l of g.links) { l.el.classList.toggle('dim', !!n && l.from != n && l.to != n); l.el.classList.toggle('on', l.from == n || l.to == n) }
  }
  const select = n => {
    picked = n; light(n)
    for (const m of g.nodes) m.el.setAttribute('aria-pressed', m == n)
    info.replaceChildren(el('h3', {}, n.name), [n.in.length ? 'Called by ' + names(n.in, 'from') : 'Nothing in these files calls it', n.external ? 'It is not defined in these files' : n.out.length && 'Calls ' + names(n.out, 'to')].filter(Boolean).join('\n') + '\n',
      ...(n.external ? [] : [button('Show ' + place(n.suspect || n.at), () => jump(n.suspect || n.at), 'link')]))
    if (!n.external) jump(n.suspect || n.at, {focus:false, sheet:false})
  }
  for (const n of g.nodes) {
    n.el = make('g', {class:'node' + (n.suspect ? ' suspect' : n.external ? ' external' : ''), transform:`translate(${n.x} ${n.y})`, tabindex:0, role:'button', 'aria-pressed':false}, svg)
    make('title', {}, n.el, n.name)
    make('rect', {width:W, height:H, rx:5}, n.el)
    make('text', {x:11, y:20}, n.el, short(n.name, 16))
    make('text', {x:11, y:36, class:'where'}, n.el, n.suspect ? 'Possible leak' : n.external ? 'Outside your files' : short(place(n.at), 21))
    n.el.onclick = () => select(n)
    n.el.onkeydown = e => { if (e.key == 'Enter' || e.key == ' ') { e.preventDefault(); select(n) } }
    n.el.onpointerenter = e => { if (e.pointerType == 'mouse') light(n) }
    n.el.onpointerleave = () => light(picked)
  }
}

/* ---------- start ---------- */
fetch('/options').then(x => x.json()).then(o => {
  types = o.types; $('pickfiles').accept = types.join()
  online = o.online; $('engine').hidden = online && !o.models.length
  if (online && view == 'files' && !$('bench').hidden) show('files')
  const remote = el('optgroup', {label:'Online, free'}), local = el('optgroup', {label:'On this computer'}, new Option('Ollama model', 'ollama'))
  for (const m of o.models) { engines[m.id] = m; const e = new Option(m.label.replace(' · ', ': ').replace(/openai\/|google\/|z-ai\/|openrouter\/|:free/g, '') + (m.ready ? '' : ' (needs a key)'), m.id); e.disabled = !m.ready; remote.append(e) }
  if (o.models.length) $('engine').append(remote)
  if (!online) $('engine').append(local)
  engineChanged()
}).catch(e => console.error('Could not set up the model list:', e))
/* ---------- the opening and the way in ---------- */
function enter() {
  if (!$('bench').hidden) return
  $('intro').hidden = true; $('bench').hidden = false; scrollTo(0, 0)
  if (location.hash != '#case') history.pushState(null, '', '#case')
  return true
}
function leave() { closeFilm(); $('bench').hidden = true; $('intro').hidden = false; scrollTo(0, 0); if (Spine) { Spine.scroll(0); Spine.hero() } document.querySelector('[data-enter]').focus({preventScroll:true}) }
$('home').onclick = () => { history.pushState(null, '', location.pathname); leave() }
addEventListener('popstate', () => location.hash == '#case' ? ($('bench').hidden && (enter(), Object.keys(files).length ? buildSpine() : sample())) : leave())
/* The label beside the broken bone. It follows the bone and leaves with the first screen. */
if (Spine) Spine.onbreak = (x, y, unit) => {
  const tag = $('tag'), gone = Math.min(1, scrollY / (innerHeight * .3)), tip = x - unit * (narrow.matches ? 1.62 : 1.75)
  tag.style.opacity = 1 - gone; tag.style.visibility = gone < 1 ? 'visible' : 'hidden'
  tag.style.transform = `translate(${Math.round(Math.max(16, tip - tag.offsetWidth - (narrow.matches ? 18 : 64)))}px,${Math.round(y - tag.offsetHeight / 2)}px)`
  tag.style.setProperty('--reach', Math.max(0, Math.round(tip - Math.max(16, tip - tag.offsetWidth - (narrow.matches ? 18 : 64)) - tag.offsetWidth)) + 'px')
}
addEventListener('scroll', () => { if (!$('intro').hidden) Spine?.scroll(scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight)) }, {passive:true})
for (const b of document.querySelectorAll('[data-enter]')) b.onclick = async () => { if (b.dataset.enter == 'own') return setFiles({}, true); if (await sample()) investigate() }
try { setBeginner(!!localStorage.getItem('autopsy-beginner')) } catch { /* starts off */ }
try { split(+localStorage.getItem('autopsy-split')) } catch { split() }
addEventListener('DOMContentLoaded', () => { drawTabs(); drawFilm(); if (location.hash == '#case') sample(); else { $('intro').hidden = false; Spine?.hero() } })
