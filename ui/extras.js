/* History, folders, the comparison of two versions, and the printed report. app.js uses these and shares its names with them. */

/* ---------- history: kept in this browser only ---------- */
const KEEP = 50, FORMAT = 1
const EMPTY = {likely:[], risky:[], events:[], total:0, errors:0, edges:[], suspects:[], notes:[], locations:[], retrieval:[], agents:{}, problems:[], unchecked:[], causes:[], fixes:[], cleared:[], plain:{}, original:'', fixed:'', diff:''}
let caseId = ''                                  // the saved case on screen
const archive = {
  db:null,
  open() {
    return this.db ||= new Promise((done, fail) => {
      const ask = indexedDB.open('autopsy', 1)
      ask.onupgradeneeded = () => { ask.result.createObjectStore('cases', {keyPath:'id'}); ask.result.createObjectStore('contents', {keyPath:'id'}) }
      ask.onsuccess = () => done(ask.result); ask.onerror = ask.onblocked = () => fail(ask.error)
    })
  },
  /* Runs work(cases, contents) and resolves with the result of the request it returns, once everything is written. */
  async use(mode, work) {
    const db = await this.open()
    return new Promise((done, fail) => {
      const t = db.transaction(['cases', 'contents'], mode), ask = work(t.objectStore('cases'), t.objectStore('contents'))
      t.oncomplete = () => done(ask?.result); t.onabort = t.onerror = () => fail(t.error)
    })
  },
  async list() { return (await this.use('readonly', c => c.getAll())).sort((a, b) => b.when - a.when) },
  async save(id, state) {
    const {files, r, verification, custom} = state, top = r.causes.find(c => c.name == r.cause)
    const ai = Object.values(r.agents).map(a => a.engine).find(e => e != 'Rules')
    const row = {id, format:FORMAT, when:Date.now(), names:Object.keys(files), cause:r.problems[0]?.[1] || r.cause, level:r.problems.length ? r.causes[0]?.level : top?.level, errors:r.errors, demo:r.demo, engine:ai || 'Rules'}
    await this.use('readwrite', (cases, contents) => { cases.put(row); contents.put({id, files, r, verification, custom}) })
    const extra = (await this.list()).slice(KEEP)
    if (extra.length) await this.remove(extra.map(c => c.id))
  },
  load(id) { return this.use('readonly', (_, contents) => contents.get(id)) },
  remove(ids) { return this.use('readwrite', (cases, contents) => { for (const id of ids) { cases.delete(id); contents.delete(id) } }) }
}
/* The sample keeps one place. Your own case gets a new one each time files are added. */
const newCase = () => caseId ||= custom ? Date.now().toString(36) + Math.random().toString(36).slice(2, 8) : 'sample'
async function remember(id, state) {
  try { await archive.save(id, state) }
  catch (e) { console.warn('History:', e); say([$('status').textContent, 'This investigation could not be saved to the history. The browser may be in a private window or out of space.'].filter(Boolean).join(' ')) }
}
async function reopen(id) {
  let c
  try { c = await archive.load(id) } catch { /* handled below */ }
  if (!c?.r) return say('That investigation could not be opened. It may have been deleted in another tab.')
  setFiles(c.files, c.custom); disk = {}; caseId = id
  r = {...EMPTY, ...c.r}; verification = c.verification || null
  open = splitRef(proof() || '')[0] || Object.keys(files)[0]; view = 'diagnosis'
  drawTabs(); drawFilm(); show('diagnosis'); buildSpine(true); $('paper').scrollTop = 0
  say('This is a saved investigation. Press Investigate to run it again.')
}
function past() {
  const box = el('div', {className:'block', hidden:true})
  const fill = async () => {
    let all = []
    try { all = await archive.list() } catch { return }
    box.hidden = !all.length
    if (!all.length) return
    const drop = async ids => { try { await archive.remove(ids); if (ids.includes(caseId)) caseId = '' } catch { say('That could not be deleted. Try again.') } fill() }
    box.replaceChildren(el('h2', {}, 'Earlier investigations'), el('p', {className:'note'}, `Saved in this browser only, with a copy of the files. The newest ${KEEP} are kept.`),
      el('ul', {className:'files past'}, all.map(c => el('li', {},
        el('div', {}, button(c.cause, () => reopen(c.id), 'link'), el('small', {}, [c.demo ? 'Sample' : c.names.slice(0, 2).join(', ') + (c.names.length > 2 ? ` and ${c.names.length - 2} more` : ''), new Date(c.when).toLocaleString([], {dateStyle:'medium', timeStyle:'short'}), c.level && `${c.level.toLowerCase()} evidence`].filter(Boolean).join(' · '))),
        button('Delete', () => drop([c.id]), 'link')))),
      el('div', {className:'row'}, button('Delete all', e => { const b = e.currentTarget; if (b.dataset.sure) return drop(all.map(c => c.id)); b.dataset.sure = 1; b.textContent = `Delete all ${all.length}? Press again` })))
  }
  fill()
  return box
}

/* ---------- folders ---------- */
const SKIP = /^(node_modules|bower_components|venv|\.venv|env|\.git|\.hg|\.svn|dist|build|out|target|coverage|vendor|__pycache__|\.next|\.cache|\.idea|\.vscode|site-packages)$/i
const LOGS = /\.(log|out|err)$/i, LAST = /\.(json|txt|md|html|css|ya?ml|toml|ini|xml|sql)$/i, MOST = 30, BYTES = 480000
/* Every file of dropped folders as [path, file]. The entries must be taken before anything is awaited. */
async function walk(entries) {
  const found = [], queue = [...entries]
  while (queue.length && found.length < 5000) {
    const entry = queue.shift(), path = entry.fullPath.replace(/^\//, '')
    if (entry.isFile) { try { found.push([path, await new Promise((y, n) => entry.file(y, n))]) } catch { /* unreadable: left out */ } continue }
    if (SKIP.test(entry.name) && !entries.includes(entry)) continue
    const reader = entry.createReader()
    for (;;) {                                     // a browser returns about 100 entries at a time
      const part = await new Promise(y => reader.readEntries(y, () => y([])))
      if (!part.length) break
      queue.push(...part)
    }
  }
  return found
}
/* A project is bigger than one investigation. Logs come first, then the code they name, then the newest code. */
async function choose(pairs) {
  const logs = pairs.filter(([p]) => LOGS.test(p)), text = (await Promise.all(logs.filter(([, f]) => f.size < BYTES).map(([, f]) => f.text()))).join('\n')
  const rank = ([p]) => LOGS.test(p) ? 0 : text.includes(p.split('/').pop()) ? 1 : LAST.test(p) ? 3 : 2
  const kept = [], heavy = []; let size = 0                                 // heavy: logs that do not fit
  for (const pair of [...pairs].sort((a, b) => rank(a) - rank(b) || b[1].lastModified - a[1].lastModified)) {
    if (kept.length == MOST) break
    if (size + pair[1].size > BYTES) { if (LOGS.test(pair[0])) heavy.push(pair[0]); continue }
    kept.push(pair); size += pair[1].size
  }
  return [kept, heavy]
}

/* ---------- two versions side by side ---------- */
/* Rows of [old number, old text, new number, new text, changed]. */
function pairLines(before, after) {
  const a = before.split('\n'), b = after.split('\n'), rows = []
  let top = 0, end = 0
  while (top < a.length && top < b.length && a[top] == b[top]) top++
  while (end < a.length - top && end < b.length - top && a[a.length - 1 - end] == b[b.length - 1 - end]) end++
  const x = a.slice(top, a.length - end), y = b.slice(top, b.length - end), big = x.length * y.length > 400000
  const best = big ? null : Array.from({length:x.length + 1}, () => new Uint16Array(y.length + 1))
  if (best) for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--) best[i][j] = x[i] == y[j] ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1])
  let cut = [], add = []
  const flush = () => { for (let k = 0; k < Math.max(cut.length, add.length); k++) rows.push([...(cut[k] || [null, null]), ...(add[k] || [null, null]), true]); cut = []; add = [] }
  for (let i = 0; i < top; i++) rows.push([i + 1, a[i], i + 1, b[i], false])
  let i = 0, j = 0
  while (i < x.length || j < y.length) {
    if (best && i < x.length && j < y.length && x[i] == y[j]) { flush(); rows.push([top + i + 1, x[i++], top + j + 1, y[j++], false]) }
    else if (j >= y.length || (i < x.length && (!best || best[i + 1][j] >= best[i][j + 1]))) cut.push([top + i + 1, x[i++]])
    else add.push([top + j + 1, y[j++]])
  }
  flush()
  for (let k = end; k > 0; k--) rows.push([a.length - k + 1, a[a.length - k], b.length - k + 1, b[b.length - k], false])
  return rows
}
function compare(before, after, {from = 1, names = ['Original', 'Suggested']} = {}) {
  const rows = pairLines(before, after), near = rows.map((_, i) => rows.slice(Math.max(0, i - 3), i + 4).some(r => r[4])), out = []
  const cell = (n, text, side, changed) => el('div', {className:'cell' + (text == null ? ' none' : changed ? ' ' + side : side == 'add' ? ' twin' : '')}, el('span', {}, n == null ? '' : n + from - 1), el('code', {}, text ?? ''),
    changed && text != null && el('span', {className:'sr'}, side == 'cut' ? ' (removed)' : ' (added)'))
  rows.forEach(([n, a, m, b, changed], i) => {
    if (near[i]) out.push(cell(n, a, 'cut', changed), cell(m, b, 'add', changed))
    else if (!i || near[i - 1]) out.push(el('div', {className:'gap'}, 'Unchanged lines not shown'))
  })
  return el('div', {className:'compare'}, names.map((t, i) => el('div', {className:'side ' + (i ? 'add' : 'cut')}, t)), out)
}
const indentOf = line => line.length - line.trimStart().length
function dedent(text) {
  const lines = text.replace(/\t/g, '    ').split('\n'), full = lines.filter(l => l.trim()), by = full.length ? Math.min(...full.map(indentOf)) : 0
  return lines.map(l => l.slice(by)).join('\n').replace(/\s+$/, '')
}
const NAMED = /^\s*(?:(?:export|default|public|private|protected|static|async|pub|final|override)\s+)*(?:def|function\*?|func|fn|fun|class)\s+(?:\([^)]*\)\s*)?([\w$]+)/
/* The uploaded function that a suggested one replaces: {name, line, text}, or null when the names do not settle it. */
function replaced(patch) {
  const heads = patch.split('\n').map(l => NAMED.exec(l)?.[1]).filter(Boolean)
  if (new Set(heads).size != 1) return null
  const hits = []
  for (const [name, text] of Object.entries(files)) if (!isLog(name)) {
    const lines = text.split(/\r?\n/)
    lines.forEach((l, i) => {
      if (NAMED.exec(l)?.[1] != heads[0]) return
      let to = i + 1
      while (to < lines.length && (!lines[to].trim() || indentOf(lines[to]) > indentOf(l) || /^\s*[}\])]/.test(lines[to]) && indentOf(lines[to]) == indentOf(l))) to++
      hits.push({name, line:i + 1, text:lines.slice(i, to).join('\n').replace(/\s+$/, '')})
    })
  }
  return hits.length == 1 ? hits[0] : null
}
/* The files with the suggested lines put in: [name, before, after]. */
function corrected() {
  const by = {}
  for (const [ref, line] of r.fixes) { const [name, n] = splitRef(ref); if (name in files) (by[name] ||= files[name].split(/\r?\n/))[n - 1] = line }
  return Object.entries(by).map(([name, lines]) => [name, files[name].replace(/\r\n/g, '\n'), lines.join('\n'), lines.join(files[name].includes('\r\n') ? '\r\n' : '\n')])
}

/* ---------- the printed report ---------- */
function printable() {
  const at = proof(), [name, n] = splitRef(at || ''), lines = (files[name] || '').split(/\r?\n/), from = Math.max(1, n - 4), title = r.problems[0]?.[1] || r.cause
  const shown = r.events.filter(e => e[2] != 'info'), a = r.agents['Recovery engineer'], twin = a?.patch && replaced(a.patch)
  const top = r.causes.find(c => c.name == title), section = (head, ...body) => el('section', {}, el('h2', {}, head), ...body)
  return [
    el('h1', {}, title), el('p', {className:'by'}, `AUTOPSY X investigation report. ${new Date().toLocaleDateString([], {dateStyle:'long'})}. ${r.demo ? 'Sample incident' : 'Files'}: ${Object.keys(files).join(', ')}`),
    beginner && el('p', {className:'big'}, `${top?.meaning || ''} ${top?.step || ''}`),
    at && section('The line that shows it', el('p', {}, place(at)), el('pre', {}, lines.slice(from - 1, n + 4).map((l, i) => el('div', {className:from + i == n ? 'here' : ''}, el('span', {}, from + i), l || ' '))), r.problems.map(p => el('p', {}, `${place(p[0])}: ${p[2]}`))),
    r.causes.length > 0 && section('Possible causes', el('table', {}, el('thead', {}, el('tr', {}, ['Cause', 'Evidence', 'Why'].map(t => el('th', {className:'when'}, t)))), el('tbody', {}, r.causes.map(c => el('tr', {}, el('th', {}, c.name), el('td', {className:'when'}, c.level), el('td', {}, c.why))))),
      el('p', {className:'small'}, 'Evidence levels come from fixed rules: how directly the files support a cause, not how likely it is in percent.')),
    section('Findings', Object.entries(r.agents).map(([role, x]) => el('div', {className:'finding'}, el('h3', {}, ROLES[role] || role), el('p', {}, finding(role, x)), el('p', {className:'small'}, `${role}, ${engineName(x.engine)}`)))),
    corrected().map(([file, before, after]) => section(`Suggested change in ${file}`, compare(before, after))),
    r.demo && section('Prepared repair', compare(r.original, r.fixed)),
    a?.patch && section(`Repair suggested by ${engineName(a.engine)}`, twin ? compare(dedent(twin.text), dedent(a.patch), {from:twin.line}) : el('pre', {}, a.patch), el('p', {className:'small'}, 'Nobody has run this code.')),
    shown.length > 0 && section('Warnings and errors in order', el('table', {}, el('tbody', {}, shown.slice(0, 20).map(e => el('tr', {}, el('td', {className:'when'}, clock(e[1]) || place(e[0])), el('td', {}, e[1] ? e[3].replace(e[1], '').trim() : e[3]))))), shown.length > 20 && el('p', {className:'small'}, `The first 20 of ${shown.length} are shown.`)),
    r.notes.length > 0 && section('Notes', r.notes.map(t => el('p', {}, t))),
    el('p', {className:'small end'}, 'Check every finding by hand before acting on it.')]
}
const pageTitle = document.title
addEventListener('beforeprint', () => { if (!r) return; $('print').replaceChildren(...printable().flat(Infinity).filter(Boolean)); document.body.classList.add('printing'); document.title = 'AUTOPSY X ' + (r.problems[0]?.[1] || r.cause) })
addEventListener('afterprint', () => { $('print').replaceChildren(); document.body.classList.remove('printing'); document.title = pageTitle })
