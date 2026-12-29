"""Rule-based failure analysis shared by the web app and the Claude plugin. Standard library only."""
import ast, json, re, sys
from collections import Counter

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

# The same causes for someone new to programming: what it means, and what to do first.
plain = {
    'Possible connection leak':('The program borrows a connection to the database and never gives it back. Like library books that never return, soon there are none left to lend.','Give the connection back when the work is done, even if the work fails.'),
    'Pool exhaustion':('The program keeps a small set of database connections to share. All of them were in use, so the next request waited and gave up.','Look for work that holds a connection too long or never returns it.'),
    'Slow work or a small pool':('Every connection may have been given back correctly, but too slowly, or there were too few for the number of users.','Measure how long each connection is held before making the pool bigger.'),
    'Untrusted certificate':('A secure website shows a certificate, like an identity card. This one was out of date or not trusted, so the program refused to connect.','Check the certificate dates, and that the clock on this computer is right.'),
    'Connection refused':('The program tried to reach another program, and nobody answered at that address.','Check that the other program is running, and that the address and port are right.'),
    'Missing key':('The program looked up a name in a collection, like a word in a dictionary, and it was not there.','Print the data just before this line and see which name is missing.'),
    'Endless recursion':('A function kept calling itself and never stopped, until the computer ran out of room to keep track.','Find the condition that should stop it, and check that it is ever reached.'),
    'Null value':('The program expected a value and got nothing, then tried to use that nothing.','Find where the value comes from, and decide what should happen when there is none.'),
    'Zero denominator':('The program divided by zero, which has no answer. Often a list was empty, so its count was zero.','Check for zero before dividing.'),
    'Missing file':('The program tried to open a file that is not where it looked.','Check the file name and the folder the program is started from.'),
    'Import failure':('The code uses a package that this computer does not have, or that has another name.','Install the package for the same Python, Node or other runtime that runs the program.'),
    'Index out of range':('The program asked for an item past the end of a list, such as the fourth of three. Counting starts at 0.','Print the length of the list, and check the first and last position used.'),
    'Out of memory':('The program needed more memory than the computer would give it.','Look for something that keeps growing, or handle the data in smaller parts.'),
    'Memory access fault':('The program touched a part of memory that does not belong to it, so the system stopped it.','Check array sizes and pointers near this line.'),
    'Type mismatch':('Two kinds of values were mixed that do not fit, such as adding a number to text.','Print the type of each value on this line and convert one of them.'),
    'Invalid data':('The program tried to read some data, but it was not in the expected format.','Look at the raw data itself. It is often empty or an error page.'),
    'Database schema mismatch':('The program asked the database for a table or column that does not exist there.','Check the spelling, and that the latest database changes were applied.'),
    'Syntax or build error':('The code breaks the grammar rules of its language, like a sentence with the wrong punctuation. The computer cannot start reading it.','Fix the marked line. One wrong comma, dot or bracket is enough.'),
    'Likely coding mistake':('The marked line looks like a typing slip. It may be allowed, but it probably does not do what was meant.','Read the marked line slowly and compare each comma, dot and bracket.'),
    'Concurrent access':('Two parts of the program used the same thing at the same moment and got in each other\'s way.','Let only one of them use it at a time.'),
    'Disk full':('There is no space left to save anything.','Free some space, then check for logs or temporary files that keep growing.'),
    'Access denied':('The program is not allowed to open or change this item.','Check which user runs the program and who owns the file.'),
    'Timeout':('The program waited for an answer, and it took too long, so it gave up.','Find out which service was slow at that moment.'),
    'Insufficient evidence':('These files do not show what went wrong. That does not mean that nothing is wrong.','Run the program again, copy the full error message and add it here.'),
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
    """Acquire calls in a function that nothing cleans up, and those whose release is skipped when a call in between fails."""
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
    safe = {id(n) for t in nodes if isinstance(t,ast.Try) for part in [*t.finalbody,*t.handlers] for n in ast.walk(part)}
    closing = [c for c in calls if c.func.attr in ('release','putconn','close')]
    def skippable(c):
        mine = names.get(id(c),set())|{ast.unparse(c.func.value)}
        ends = [r for r in closing if mine & {ast.unparse(r.func.value),*(ast.unparse(a) for a in [*r.args,*(k.value for k in r.keywords)])}]
        if not ends or any(id(r) in safe for r in ends):
            return False
        last = max(r.lineno for r in ends)
        return any(isinstance(n,(ast.Call,ast.Raise)) and c.lineno<n.lineno<last for n in nodes)
    taken = [c for c in calls if c.func.attr in ('acquire','getconn') and id(c) not in managed]
    return [c for c in taken if not released(c)],[c for c in taken if released(c) and skippable(c)]

def could_raise(cause, line, trees):
    """Python lines able to raise this error, for logs that give no line number. None if there are more than three, which would be guessing."""
    quoted = re.findall(r"'([^']+)'",line)
    def fits(n):
        name = ast.unparse(n.func).split('.')[-1] if isinstance(n,ast.Call) else ''
        if cause=='Zero denominator':
            return isinstance(n,ast.BinOp) and isinstance(n.op,(ast.Div,ast.FloorDiv,ast.Mod)) and not isinstance(n.right,ast.Constant) and not isinstance(n.left,(ast.Constant,ast.JoinedStr))
        if cause=='Missing file':
            texts = [x.value for x in ast.walk(n) if isinstance(x,ast.Constant) and isinstance(x.value,str)] if name in ('open','read_text','read_bytes') else []
            return bool(name in ('open','read_text','read_bytes') and (not quoted or any(t and quoted[0].endswith(t) for t in texts) or not any(re.search(r'[./]',t) for t in texts)))
        if cause=='Invalid data':
            return isinstance(n,ast.Call) and (name in ('int','float') if 'invalid literal' in line else name in ('loads','load','json') if 'JSON' in line else name in ('decode','read','read_text') if 'Unicode' in line else False)
        if not isinstance(n,ast.Subscript) or not isinstance(n.ctx,ast.Load) or isinstance(n.slice,ast.Slice):
            return False
        text = isinstance(n.slice,ast.Constant) and isinstance(n.slice.value,str)
        return cause=='Index out of range' and not text or cause=='Missing key' and (text and n.slice.value in quoted or not isinstance(n.slice,ast.Constant))
    found = []
    for name,tree in trees.items():
        hints = {id(x) for n in ast.walk(tree) for h in (getattr(n,'annotation',None),getattr(n,'returns',None)) if isinstance(h,ast.AST) for x in ast.walk(h)}  # list[int] is a type, not a lookup
        found += sorted({(name,n.lineno) for n in ast.walk(tree) if id(n) not in hints and fits(n)})
    return found if len(found)<=3 else []

def stop(src, parse):
    """Line, column and reason where the parser gives up, or None if it reads everything."""
    try:
        parse(src)
    except (SyntaxError, json.JSONDecodeError) as e:
        return e.lineno or 1, getattr(e,'colno',None) or getattr(e,'offset',None) or 1, e.msg

def unreadable(src, parse):
    """Up to three places the parser rejects: line, reason, and the line with a dot turned into a comma if that repairs it."""
    found = []
    for _ in range(6):
        at = stop(src,parse)
        if not at:
            break
        number,column,reason = at
        lines, fixed = src.split('\n'), ''
        line = lines[number-1] if number<=len(lines) else ''
        if len(src)<=100_000:  # each try reads the whole file again
            for i in sorted((i for i,c in enumerate(line) if c=='.'),key=lambda i:abs(i+1-column))[:4]:
                attempt = '\n'.join([*lines[:number-1],line[:i]+','+line[i+1:],*lines[number:]])
                after = stop(attempt,parse)
                if not after or after[:2]>(number,column):
                    src, fixed = attempt, line[:i]+','+line[i+1:]
                    break
        if found and found[-1][0]==number:  # several slips in one line are one problem
            found[-1] = (number,found[-1][1],fixed or line)
        else:
            found.append((number,reason,fixed))
        if not fixed:
            break
    return found

def spaced(text):
    return f'There is a space after the dot in "{text}". A dot may have replaced a comma.'

def odd_python(tree, src):
    """Valid Python that fails when it runs, or that looks like a comma typed as a dot: {line: message}."""
    found, nodes = {}, list(ast.walk(tree))
    imports = [n for n in nodes if isinstance(n,(ast.Import,ast.ImportFrom))]
    bound = Counter([n.name for n in nodes if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
                    +[n.id for n in nodes if isinstance(n,ast.Name) and not isinstance(n.ctx,ast.Load)]
                    +[n.arg for n in nodes if isinstance(n,ast.arg)]
                    +[(a.asname or a.name).split('.')[0] for n in imports for a in n.names])
    known = {f.name:f.args for f in tree.body if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)) and not f.decorator_list and bound[f.name]==1}
    functions = [n for n in nodes if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
    def names_in(body):
        body = list(body)
        return {n.id for n in body if isinstance(n,ast.Name) and not isinstance(n.ctx,ast.Load)}|{n.arg for n in body if isinstance(n,ast.arg)}
    local = [(f.lineno,f.end_lineno,names_in(ast.walk(f))) for f in functions]
    shared = names_in(n for s in tree.body if not isinstance(s,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) for n in ast.walk(s))
    def variable(name, line):
        return name in shared or any(name in names for start,end,names in local if start<=line<=end)
    for c in nodes:
        if not isinstance(c,ast.Call) or not isinstance(c.func,ast.Name) or c.func.id not in known:
            continue
        if any(isinstance(a,ast.Starred) for a in c.args) or any(k.arg is None for k in c.keywords):
            continue
        wants = known[c.func.id]
        names = [a.arg for a in wants.posonlyargs+wants.args]
        needed = names[len(c.args):len(names)-len(wants.defaults)]+[a.arg for a,d in zip(wants.kwonlyargs,wants.kw_defaults) if d is None]
        missing = [n for n in needed if n not in {k.arg for k in c.keywords}]
        if missing:
            dotted = next((ast.unparse(a) for a in c.args if isinstance(a,ast.Attribute) and a.end_lineno==c.lineno and variable(a.attr,c.lineno)),'')  # self.order is no slip if there is no variable called order
            found.setdefault(c.lineno,f"{c.func.id} also needs {', '.join(missing)}, and this call does not pass it."
                             +(f' A dot may have replaced a comma in "{dotted[-60:]}".' if dotted else ''))
    raw = [line.encode() for line in src.split('\n')]
    waiting = [(tree,False)]  # only inside (...) or [...], where a comma could belong
    while waiting:
        n,inside = waiting.pop()
        within = inside or isinstance(n,(ast.Call,ast.List,ast.Tuple,ast.Set))
        waiting += [(child,inside if isinstance(n,ast.Call) and child is n.func else within) for child in ast.iter_child_nodes(n)]
        if inside and isinstance(n,ast.Attribute):
            line, name = raw[n.end_lineno-1], n.attr.encode()
            start = n.end_col_offset-len(name)
            if line[start-1:start] in (b' ',b'\t') and line[start:n.end_col_offset]==name and line[:start].rstrip().endswith(b'.'):
                found.setdefault(n.end_lineno,spaced(line[:n.end_col_offset].decode().strip()[-60:]))
    for n in imports:
        m = re.search(r'\w+\.[ \t]+\w+',raw[n.lineno-1].decode().split('#')[0])
        if m:
            found.setdefault(n.lineno,spaced(m[0]))
    return found

BRACES = ('.js','.jsx','.mjs','.cjs','.ts','.tsx','.java','.kt','.kts','.scala','.groovy','.go','.rs','.c','.h','.cc','.cpp','.cxx','.hpp','.cs','.swift','.dart')
quiet = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`',re.S)
DOTTED = re.compile(r'[\w$]\(([^(){};<>]*[\w$\])]\.[ \t]+[\w$][^(){};<>]*)\)')  # no < or >: page text in JSX has full stops
PARAMETERS = re.compile(r'\bfunction\b[\s*]*[\w$]*\s*\(([\w$\s,]*[\w$]\.[\w$][\w$\s,.]*)\)')

def odd_braces(name, src):
    """The same slip in languages without a parser here. Only the inside of (...) is read, with strings and comments blanked."""
    code = quiet.sub(lambda m:re.sub(r'[^\n]',' ' if m[0][0]=='/' else '_',m[0]),src)
    found = {}
    for m in DOTTED.finditer(code):
        at = m.start(1)+re.search(r'[\w$\])]\.[ \t]+[\w$]',m[1]).start()
        start, end = max(m.start(1),src.rfind('\n',0,at)+1), min(m.end(1),(src+'\n').find('\n',at))
        found[code.count('\n',0,at)+1] = spaced(src[start:end].strip()[:60])
    if name.endswith(BRACES[:6]):
        for m in PARAMETERS.finditer(code):
            found.setdefault(code.count('\n',0,m.start(1))+1,f'The parameters "{m[1].strip()[:60]}" contain a dot. A dot may have replaced a comma.')
    return found

def comma_line(line):
    """The line with its one suspicious dot turned into a comma, or nothing if it is not clear which dot is meant."""
    for slip in (r'(?<=[\w$\])"\'])\.[ \t]+(?=[\w$"\'])',r'(?<=[\w$\])])\.(?=[A-Za-z_$])'):
        dots = list(re.finditer(slip,line))
        if dots:
            return line[:dots[0].start()]+', '+line[dots[0].end():] if len(dots)==1 else ''
    return ''

def with_lines(text, changes):
    lines = lines_of(text)
    for number,line in changes.items():
        lines[number-1] = line
    return '\n'.join(lines)

def suggest(files, problems, fixes):
    """Whole replacement lines as [place, line], and the files in which the same check then finds nothing."""
    by, kept, cleared = {}, [], []
    for at,line in fixes:
        name,number = at.rsplit(':',1)
        by.setdefault(name,{})[int(number)] = line
    for name,changes in by.items():
        left = {p[0] for p in check_code({name:with_lines(files[name],changes)})[0]}
        kept += [[f'{name}:{n}',line] for n,line in changes.items() if f'{name}:{n}' not in left]
        if not left:
            cleared.append(name)
    return kept,cleared

def near_first(events, errors):
    """The log up to where a different known error begins. A code line named after that belongs to the later error."""
    named = [(next((k for k,s in signatures.items() if s.search(e[3])),None),e[0]) for e in errors]
    named = [x for x in named if x[0]]
    later = next((at for k,at in named if k!=named[0][0]),None)
    if not later:
        return events
    ids = [e[0] for e in events]
    start, end = ids.index(named[0][1]), ids.index(later)
    return events[:next((i for i in range(start+1,end) if 'Traceback' in events[i][3]),end)]  # Python names the lines before the error

def weigh(problems, errors, locations, suspects, risky=(), earlier=None, guesses=()):
    """Every possible cause with how well the evidence supports it: Strong, Medium or Weak. The order is the order to check them."""
    causes = []
    def add(name, level, why, evidence):
        causes.append(dict(name=name,level=level,why=why,evidence=evidence[:5],meaning=plain[name][0],step=plain[name][1]))
    broken = [p[0] for p in problems if p[1]=='Syntax or build error']
    likely = [p for p in problems if p[1]!='Syntax or build error']
    if broken:
        add('Syntax or build error','Strong','The file was read with a real parser, and it stopped here.',broken)
    if likely:
        certain = any('also needs' in p[2] or 'contain a dot' in p[2] for p in likely)
        add('Likely coding mistake','Medium' if certain else 'Weak','The code does not fit together as written, but it was not run.' if certain else 'It only looks unusual. The line could be correct.',[p[0] for p in likely])
    named = [(next((k for k,s in signatures.items() if s.search(e[3])),None),e[0]) for e in errors]
    order = list(dict.fromkeys(k for k,_ in named if k))
    for i,name in enumerate(order[:4]):
        lines = [at for k,at in named if k==name]
        if any(c['name']==name for c in causes):
            continue
        if i:
            add(name,'Weak',f'It appears only after "{order[0]}", so it may be a result of that.',lines)
        elif name=='Pool exhaustion' and suspects:
            add('Possible connection leak','Medium','An error came before the connections ran out, and the code gives its connection back only when nothing fails.' if earlier else 'The log shows no free connections, and the code takes one without giving it back.',[*([earlier[0]] if earlier else []),*lines[:2],*(s.split(' · ')[0] for s in suspects[:2])])
            add('Slow work or a small pool','Weak','It would give the same message. These files neither show it nor rule it out.',lines)
        elif name=='Pool exhaustion' and risky:
            add(name,'Medium','The log shows no free connections. The code gives them back unless something fails first, and no earlier error is in the log.',[*lines[:3],*(s.split(' · ')[0] for s in risky[:2])])
        elif named[0][0]!=name:
            add(name,'Medium','The log has this known error, but an earlier error line was not recognised.',lines)
        elif locations and name!='Pool exhaustion':
            add(name,'Strong','The first error is a known one, and the log points to a line in your code.',[*lines[:3],*(l[0] for l in locations[:2])])
        elif guesses:
            add(name,'Medium',f"The first error is a known one. The log gives no line number, but {'only one line' if len(guesses)==1 else f'{len(guesses)} lines'} in your Python code could cause it.",[*lines[:3],*(l[0] for l in guesses)])
        else:
            add(name,'Medium','The first error is a known one, but the log does not tie it to a line of your code.',lines)
    return causes

def lines_of(text):
    return text.lstrip('\ufeff').replace('\r\n','\n').split('\n')

def check_code(files):
    """Mistakes visible in the files themselves, without any log: [place, kind, message, line], the files whose syntax was not checked, and suggested lines."""
    broken, likely, unchecked, fixes = [], [], [], []
    for name,text in files.items():
        lines, kind = lines_of(text), name.lower()
        src, stops, odd = '\n'.join(lines), [], {}
        try:
            if kind.endswith('.py'):
                reader = f'Python {sys.version_info[0]}.{sys.version_info[1]} cannot read this line'
                stops = unreadable(src,ast.parse)
                odd = {} if stops else odd_python(ast.parse(src),src)
            elif kind.endswith('.json'):
                reader = 'This is not valid JSON'
                stops = [] if json_lines(lines) else unreadable(src,json.loads)
                if any(re.search(r'//|/\*',lines[n-1]) for n,_,_ in stops if n<=len(lines)):
                    stops = []  # settings files that allow comments
            elif kind.endswith(SOURCES) and not kind.endswith('.md'):
                unchecked.append(name)
                odd = odd_braces(kind,src) if kind.endswith(BRACES) else {}
        except (ValueError,RecursionError,MemoryError):
            unchecked.append(name)
        def row(n, kind, message):
            return [f'{name}:{n}',kind,message,lines[n-1].strip()[:200] if n<=len(lines) else '']
        broken += [row(n,'Syntax or build error',f'{reader}: {reason[:1].lower()+reason[1:]}.'.replace('?.','?')+(f' A dot may have replaced a comma. Try: {fixed.strip()[:200]}' if fixed else '')) for n,reason,fixed in stops]
        likely += [row(n,'Likely coding mistake',odd[n]) for n in sorted(odd)]
        fixes += [[f'{name}:{n}',fixed] for n,_,fixed in stops if fixed]
        fixes += [[f'{name}:{n}',line] for n in sorted(odd) if 'comma' in odd[n] and (line := comma_line(lines[n-1]))]
    problems = (broken+likely)[:12]
    return problems,unchecked,[f for f in fixes if f[0] in {p[0] for p in problems}]

def json_lines(lines):
    """True for logs that hold one JSON object per line, and for .json files that are not JSON at all."""
    first = next((l.strip() for l in lines if l.strip()),'')
    if first[:1] not in ('{','['):
        return True
    try:
        json.loads(first)
        return sum(bool(l.strip()) for l in lines)>1
    except ValueError:
        return False

def inspect_code(files):
    edges, suspects, notes, risky, trees = [], [], [], [], {}
    for name, src in files.items():
        if not name.endswith('.py'):
            continue
        try:
            tree = ast.parse(src)
        except (SyntaxError, ValueError, RecursionError):
            notes.append(f'{name} could not be read as Python, so its calls and connection leaks were not checked.')
            continue
        trees[name] = tree
        for f in ast.walk(tree):
            if not isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):
                continue
            calls = [n for n in ast.walk(f) if isinstance(n,ast.Call)]
            targets = [ast.unparse(c.func)[:90] for c in calls if isinstance(c.func,(ast.Attribute,ast.Name))]
            edges.extend([[f.name,t,f'{name}:{f.lineno}'] for t in targets])
            lost, skipped = unreleased(f)
            risky += [f'{name}:{c.lineno} · {f.name} gives this resource back only if nothing fails before the release. Put the release in a finally block.' for c in skipped]
            for c in lost:
                suspects.append(f'{name}:{c.lineno} · {f.name} acquires a resource without a visible release. Check ownership and context managers.')
    return edges[:150],suspects[:40],notes,risky[:40],trees

def retrieve(query, corpus):
    def tokens(s):
        return set(re.findall('[a-z0-9]+',s.lower()))
    q = tokens(query)
    ranked = sorted(((len(q & tokens(v)),k,v) for k,v in corpus.items()),reverse=True)
    return [[k,v[:900]] for score,k,v in ranked if score][:4]

def analyse(files, hide=None):
    """hide removes secrets. The code is checked before that, because a removed secret can leave code that does not parse."""
    problems, unchecked, fixes = check_code(files)
    fixes, cleared = suggest(files,problems,fixes)
    if hide:
        shown = {k:hide(v) for k,v in files.items()}
        problems, found = [], problems
        for at,kind,message,line in found:  # a message quotes only its own line, and a quoted part of a secret is not recognisable
            name,number = at.rsplit(':',1)
            safe, full = ((lines_of(t[name])+[''])[int(number)-1] for t in (shown,files))
            if safe!=full:
                fixes = [f for f in fixes if f[0]!=at]
            problems.append([at,kind,message if safe==full else 'There is a mistake in this line. The details are left out because it holds private data.',safe.strip()[:200]])
        files = shown
    edges, suspects, notes, risky, trees = inspect_code(files)
    events, chunks = [], {}
    for name,src in files.items():
        lines = src.splitlines()
        for i in range(0,len(lines),12):
            chunks[f'{name}:{i+1}'] = '\n'.join(lines[i:i+12])
        if name.lower().endswith(SOURCES):
            continue
        stamps = [re.search(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?Z?',line) for line in lines]
        clocks = [None if any(stamps) else re.match(r'\s*\[?(\d\d:\d\d:\d\d(?:[.,]\d+)?)(?!\S*:)',line) for line in lines]  # without a date these cannot be sorted safely past midnight
        place = next((m[0] for m in stamps if m),'~')  # undated lines, such as stack traces, stay with the line above
        for i,line in enumerate(lines,1):
            if not line.strip(): continue
            stamp = stamps[i-1]
            place = stamp[0] if stamp else place
            events.append((place.replace(' ','T'),[f'{name}:{i}',stamp[0] if stamp else clocks[i-1][1] if clocks[i-1] else '',level_of(line[:450]),line[:450]]))
    events = [e for _,e in sorted(events,key=lambda x:x[0])]
    errors = [e for e in events if e[2]=='error']
    query = ' '.join(e[3] for e in errors[-8:])
    refs = [[k,guides[k]] for k in diagnose(errors)[:4]]
    evidence = retrieve(query,{k:v for k,v in chunks.items() if k.endswith(':1') or k.rsplit(':',1)[0].lower().endswith(SOURCES)})
    pool = bool(refs) and refs[0][0]=='Pool exhaustion'
    earlier = next((e for e in errors[:next((i for i,e in enumerate(errors) if signatures['Pool exhaustion'].search(e[3])),0)]),None) if pool else None
    skipped = bool(risky and earlier and not suspects)  # an error came first, and the code loses a connection when something fails
    if skipped:
        suspects, risky = risky, []
    cause = 'Possible connection leak' if pool and suspects else refs[0][0] if refs else 'Insufficient evidence'
    repair = refs[0][1] if refs else 'Collect a timestamped traceback and matching source revision.'
    if problems and not refs:  # nothing in the log explains the failure, but the code does
        cause, repair = problems[0][1], f'{problems[0][0]}: {problems[0][2]}'
    located = locate(files,events)
    if skipped:
        repair = 'Put the release in a finally block, so that it runs even when the work fails. Then find out why the earlier error happened.'
    likely = []
    if refs and not located and not problems:
        said = next(e for e in errors if signatures[refs[0][0]].search(e[3]))
        likely = [[f'{name}:{n}',lines_of(files[name])[n-1].strip()[:200]] for name,n in could_raise(refs[0][0],said[3],trees)]
    return dict(causes=weigh(problems,errors,locate(files,near_first(events,errors)),suspects,risky,earlier if skipped else None,likely),likely=likely,risky=risky,fixes=fixes,cleared=cleared,problems=problems,unchecked=unchecked,cause=cause,repair=repair,pool=pool,events=events,errors=errors,edges=edges,suspects=suspects,notes=notes,refs=refs,evidence=evidence,locations=located)
