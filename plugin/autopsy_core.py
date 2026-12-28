"""Rule-based failure analysis shared by the web app and the Claude plugin. Standard library only."""
import ast, re

SOURCES = tuple("""
.py .js .jsx .mjs .cjs .ts .tsx .java .kt .kts .scala .groovy .go .rs .c .h .cc .cpp .cxx .hpp .cs .vb .rb .php .swift .m .mm
.dart .pl .pm .r .jl .lua .ex .exs .erl .hs .ml .clj .sh .bash .ps1 .bat .sql .html .css .vue .svelte .xml .yaml .yml .toml
.ini .gradle .tf .md""".split())
LOGS = ('.log','.txt','.json','.out','.err')

guides = {
    'Pool exhaustion':'connection pool exhausted acquire timeout. Check release in finally, slow queries and pool capacity.',
    'Untrusted certificate':'TLS certificate expired or not trusted. Check its dates, host name, issuer chain and the system clock.',
    'Connection refused':'Nothing accepted the connection. Check that the service is running, its host and port, and firewall rules.',
    'Missing key':'KeyError dictionary lookup. Verify input schema, required fields and handling of missing keys.',
    'Endless recursion':'Stack limit reached. Check the base case, cycles in the data and very deep input.',
    'Null value':'AttributeError NoneType attribute. Trace optional return values and check for None, null or nil.',
    'Zero denominator':'ZeroDivisionError division by zero. Test empty input and define the expected zero-count result.',
    'Missing file':'FileNotFoundError file path. Verify working directory and mounted config.',
    'Import failure':'ModuleNotFoundError import module. Check that the package is installed, its version and the runtime in use.',
    'Index out of range':'A position past the end of a list or array. Check empty input, off-by-one limits and the last valid index.',
    'Out of memory':'The process ran out of memory. Check input size, data kept alive in loops or caches, and the memory limit.',
    'Memory access fault':'Invalid memory access. Check buffer sizes, freed pointers and unchecked results, then run a memory sanitizer.',
    'Type mismatch':'TypeError unsupported operand argument. Check input types at the call site.',
    'Invalid data':'Input could not be parsed or decoded. Look at the raw input, its declared format and its encoding.',
    'Database schema mismatch':'The query names a table or column the database lacks. Check migrations and which database is connected.',
    'Syntax or build error':'The code did not parse or compile. Fix the first reported error, then look just above that line.',
    'Concurrent access':'Shared data or locks used by several tasks at once. Check locking, lock order and shared collections.',
    'Disk full':'No space left on the device. Check free space, log rotation and leftover temporary files.',
    'Access denied':'The process lacks permission. Check the user it runs as and the owner and mode of the target.',
    'Timeout':'An operation took too long. Check the slow dependency, its load, and the timeout and retry settings.'
}

# Text that identifies each guide entry in an error line, across languages. The first match in a line wins.
signatures = {k:re.compile(v,re.I) for k,v in {
    'Pool exhaustion':r'pool.*(exhaust|time(d )?out)|too many (clients|connections)',
    'Untrusted certificate':r'certificate.*(expired|verify failed|not trusted|unknown authority|self.signed)|CERT_HAS_EXPIRED|SSLHandshakeException',
    'Connection refused':r'ECONNREFUSED|Connection ?Refused|actively refused',
    'Missing key':r'\bKeyError\b|KeyNotFoundException|Undefined (array key|index)\b|NoSuchElementException|key not found',
    'Endless recursion':r'RecursionError|StackOverflow|Maximum call stack|stack overflow|SystemStackError|stack level too deep',
    'Null value':r'NoneType|NullPointerException|NullReferenceException|propert(y|ies) .*of (undefined|null)|nil pointer|for nil\b|on null\b|on a null value|on a `None` value|unexpectedly found nil|not been initialized|null pointer',
    'Zero denominator':r'(divi\w+|modulo|/) by (zero|0)\b|ZeroDivisionError|DivideByZero',
    'Missing file':r'FileNotFound|ENOENT|no such file or directory|NoSuchFileException|cannot find the (file|path)|os error 2\b',
    'Import failure':r'ModuleNotFoundError|\bImportError\b|cannot find (module|package)|no module named|ClassNotFoundException|NoClassDefFoundError|cannot load such file|unresolved import|package .* is not in',
    'Index out of range':r'IndexError|IndexOutOf|(index|subscript|offset|range).{0,20} out of (range|bounds)|out_of_range|\bRangeError\b.*(range|index)|Undefined offset',
    'Out of memory':r'OutOfMemory|out of memory|\bMemoryError\b|\bbad_alloc\b|OOMKilled|memory size of \d+ bytes exhausted',
    'Memory access fault':r'segmentation (fault|violation)|SIGSEGV|AddressSanitizer|access violation|double free|heap corruption|stack smashing|\bbus error',
    'Type mismatch':r'\bTypeError\b|mismatched types|incompatible types|not assignable to|ClassCastException|InvalidCastException|cannot be cast|cannot use .* as .*(type|value)|cannot convert',
    'Invalid data':r'JSONDecodeError|not valid JSON|in JSON at|Json\w*Exception|UnicodeDecodeError|invalid (utf-?8|byte sequence)|MalformedInput|NumberFormatException|invalid literal for',
    'Database schema mismatch':r'no such (table|column)|(relation|column|table) .*(does not|doesn.t) exist|unknown column',
    'Syntax or build error':r'SyntaxError|IndentationError|syntax error|parse error|unexpected token|yaml: line|mapping values are not allowed|cannot find symbol|undefined reference to|could not compile|error (CS|TS|C)\d{4}|error\[E\d+\]',
    'Concurrent access':r'deadlock|concurrent map|ConcurrentModification|data race|race condition|database is locked',
    'Disk full':r'no space left|ENOSPC|disk (is )?full',
    'Access denied':r'permission denied|PermissionError|EACCES|EPERM|access (is )?denied|AccessDenied|UnauthorizedAccess',
    'Timeout':r'Timeout(Error|Exception)|ETIMEDOUT|timed out|deadline exceeded'
}.items()}

def level_of(line):
    """A level written in the line wins. Otherwise look for error words and known signatures."""
    stated = re.search(r'\b(INFO|DEBUG|TRACE|WARN|WARNING)\b',line[:80])
    if stated:
        return 'warn' if stated[0].startswith('WARN') else 'info'
    if re.search(r'error|fatal|exception|critical|failed|\bpanic(ked)?\b',line,re.I) or any(s.search(line) for s in signatures.values()):
        return 'error'
    return 'warn' if re.search('warn',line,re.I) else 'info'

def locate(files, events):
    """Uploaded source lines that stack traces and compiler messages point to."""
    sources = {}
    for name in files:
        if name.lower().endswith(SOURCES):
            sources.setdefault(re.split(r'[\\/]',name)[-1],[]).append((name,files[name].splitlines()))
    found = {}
    for _,_,level,line in events:
        if re.search(r'\b(INFO|DEBUG|TRACE)\b',line[:80]):
            continue
        for m in re.finditer(r'(?<![\w.$+-])([\w.$+-]+\.\w{1,6})(?:"?, line |:line |: line | on line | line |:|\()(\d+)',line):
            for name,lines in sources.get(m[1],[]):
                number = int(m[2][:9])
                if 1<=number<=len(lines) and lines[number-1].strip():
                    found[f'{name}:{number}'] = lines[number-1].strip()[:200]
    return [[k,v] for k,v in found.items()][:12]

def diagnose(errors):
    """Guide entries whose signature appears in the error lines, earliest error first."""
    found = [next((k for k,s in signatures.items() if s.search(e[3])),None) for e in errors]
    return list(dict.fromkeys(k for k in found if k))

def unreleased(f):
    """Acquire calls in a function that neither a with block nor a matching release cleans up."""
    nodes = list(ast.walk(f))
    calls = [n for n in nodes if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
    managed = {id(n) for w in nodes if isinstance(w,(ast.With,ast.AsyncWith)) for item in w.items for n in ast.walk(item.context_expr)}
    names = {}
    for n in nodes:
        if isinstance(n,(ast.Assign,ast.AnnAssign,ast.NamedExpr)):
            value = n.value.value if isinstance(n.value,ast.Await) else n.value
            names[id(value)] = {ast.unparse(t) for t in (n.targets if isinstance(n,ast.Assign) else [n.target])}
    releases = [(ast.unparse(c.func.value),{ast.unparse(a) for a in [*c.args,*(k.value for k in c.keywords)]}) for c in calls if c.func.attr in ('release','putconn','close')]
    named = {x for owner,args in releases for x in (owner,*args)}
    bare = {owner for owner,args in releases if not args}
    def released(c):
        return bool(names.get(id(c),set()) & named) or ast.unparse(c.func.value) in bare
    return [c for c in calls if c.func.attr in ('acquire','getconn') and id(c) not in managed and not released(c)]

def inspect_code(files):
    edges, suspects, notes = [], [], []
    for name, src in files.items():
        if not name.endswith('.py'):
            continue
        try:
            tree = ast.parse(src)
        except (SyntaxError, ValueError, RecursionError) as e:
            notes.append(f'{name}: {e}')
            continue
        for f in ast.walk(tree):
            if not isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):
                continue
            calls = [n for n in ast.walk(f) if isinstance(n,ast.Call)]
            targets = [ast.unparse(c.func)[:90] for c in calls if isinstance(c.func,(ast.Attribute,ast.Name))]
            edges.extend([[f.name,t,f'{name}:{f.lineno}'] for t in targets])
            for c in unreleased(f):
                suspects.append(f'{name}:{c.lineno} · {f.name} acquires a resource without a visible release. Check ownership and context managers.')
    return edges[:150],suspects[:40],notes

def retrieve(query, corpus):
    def tokens(s):
        return set(re.findall('[a-z0-9]+',s.lower()))
    q = tokens(query)
    ranked = sorted(((len(q & tokens(v)),k,v) for k,v in corpus.items()),reverse=True)
    return [[k,v[:900]] for score,k,v in ranked if score][:4]

def analyse(files):
    edges, suspects, notes = inspect_code(files)
    events, chunks = [], {}
    for name,src in files.items():
        lines = src.splitlines()
        for i in range(0,len(lines),12):
            chunks[f'{name}:{i+1}'] = '\n'.join(lines[i:i+12])
        if name.lower().endswith(SOURCES):
            continue
        stamps = [re.search(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?Z?',line) for line in lines]
        place = next((m[0] for m in stamps if m),'~')  # undated lines, such as stack traces, stay with the line above
        for i,line in enumerate(lines,1):
            if not line.strip(): continue
            stamp = stamps[i-1]
            place = stamp[0] if stamp else place
            events.append((place.replace(' ','T'),[f'{name}:{i}',stamp[0] if stamp else '',level_of(line[:450]),line[:450]]))
    events = [e for _,e in sorted(events,key=lambda x:x[0])]
    errors = [e for e in events if e[2]=='error']
    query = ' '.join(e[3] for e in errors[-8:])
    refs = [[k,guides[k]] for k in diagnose(errors)[:4]]
    evidence = retrieve(query,{k:v for k,v in chunks.items() if k.endswith(':1') or k.rsplit(':',1)[0].lower().endswith(SOURCES)})
    pool = bool(refs) and refs[0][0]=='Pool exhaustion'
    cause = 'Possible connection leak' if pool and suspects else refs[0][0] if refs else 'Insufficient evidence'
    repair = refs[0][1] if refs else 'Collect a timestamped traceback and matching source revision.'
    return dict(cause=cause,repair=repair,pool=pool,events=events,errors=errors,edges=edges,suspects=suspects,notes=notes,refs=refs,evidence=evidence,locations=locate(files,events))
