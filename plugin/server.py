"""AUTOPSY X as an MCP server over stdio (one JSON-RPC message per line). api/mcp.py serves the same analysis over HTTPS.

Standard library only, so the plugin works without installing anything.
"""
import json, os, sys
from pathlib import Path

from autopsy_core import LOGS, SOURCES, analyse

VERSIONS = ('2025-06-18', '2025-03-26', '2024-11-05')
SUFFIXES = LOGS + SOURCES
MAX_FILES, MAX_BYTES = 30, 500_000

ABOUT = (
    'Analyse logs together with the related source code, in any common programming language. Returns an ordered timeline '
    'of errors and warnings, a lead based on known error signatures, the source lines the errors point to, mistakes in the '
    'code itself (syntax errors in Python and JSON, and likely slips such as a dot typed for a comma), and for Python '
    'the call map and calls that acquire a resource without a visible release. Works on source files alone when there is '
    'no log. The lead is a hint, not a proven cause: confirm it against the code. ')

TOOL = {
    'name': 'investigate_failure',
    'title': 'Investigate a software failure',
    'description': (
        ABOUT + f'Accepts up to {MAX_FILES} log and source files and {MAX_BYTES // 1000} KB in total, '
        'inside the current project. Files are read, never executed or sent anywhere by this tool.'),
    'inputSchema': {
        'type': 'object',
        'properties': {'paths': {
            'type': 'array', 'items': {'type': 'string'}, 'minItems': 1, 'maxItems': MAX_FILES,
            'description': 'Log and source files, absolute or relative to the project folder. Include the log if there is one.'}},
        'required': ['paths']},
    'annotations': {'readOnlyHint': True, 'openWorldHint': False},
}

TEXT_TOOL = {
    'name': 'investigate_failure',
    'title': 'Investigate a software failure',
    'description': (
        ABOUT + f'Pass the text of up to {MAX_FILES} files, {MAX_BYTES // 1000} KB in total, copied exactly, with their real '
        'names. If the user pasted only an error or log, pass it as error.log. Leave out passwords, keys and personal data. '
        'The text is analysed in memory and not stored.'),
    'inputSchema': {
        'type': 'object',
        'properties': {'files': {
            'type': 'array', 'minItems': 1, 'maxItems': MAX_FILES,
            'items': {'type': 'object', 'required': ['name', 'content'], 'properties': {
                'name': {'type': 'string', 'description': 'File name with its extension, such as app.log or main.go'},
                'content': {'type': 'string', 'description': 'The full text of the file'}}}}},
        'required': ['files']},
    'annotations': TOOL['annotations'],
}


def read_files(paths):
    if not isinstance(paths, list) or not 1 <= len(paths) <= MAX_FILES or not all(isinstance(p, str) for p in paths):
        raise ValueError(f'paths must list 1 to {MAX_FILES} files.')
    project = Path(os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd()).resolve()
    files, total = {}, 0
    for p in paths:
        path = (project / p).resolve()  # resolves links too, so they cannot lead outside the project
        if not path.is_relative_to(project):
            raise ValueError(f'{p} is outside the project folder.')
        if path.suffix.lower() not in SUFFIXES:
            raise ValueError(f'{p} is not a supported log or source file.')
        if not path.is_file():
            raise ValueError(f'{p} was not found.')
        total += path.stat().st_size
        if total > MAX_BYTES:
            raise ValueError(f'The files exceed {MAX_BYTES // 1000} KB in total. Pass the relevant part of the log instead.')
        files[path.relative_to(project).as_posix()] = path.read_text(encoding='utf-8-sig', errors='replace')
    return files


def investigate(paths):
    return summarise(read_files(paths))


def investigate_text(files):
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES or not all(
            isinstance(f, dict) and isinstance(f.get('name'), str) and isinstance(f.get('content'), str) for f in files):
        raise ValueError(f'files must list 1 to {MAX_FILES} items, each with a name and content.')
    texts = {f['name'][:180]: f['content'] for f in files}
    if len(texts) < len(files):
        raise ValueError('Give every file a different name.')
    if sum(len(t.encode('utf8', 'replace')) for t in texts.values()) > MAX_BYTES:
        raise ValueError(f'The files exceed {MAX_BYTES // 1000} KB in total. Pass the relevant part instead.')
    return summarise(texts)


def summarise(files):
    a = analyse(files)
    events = a['events']
    marked = [i for i, e in enumerate(events) if e[2] != 'info']
    first = marked[0] if marked else len(events)
    keep = sorted({*range(max(0, first - 10), first), *marked[:20], *marked[-20:]})
    return {
        'lead': a['cause'],
        'lead_basis': ('Matches the earliest known error signature in the log.' if a['refs'] else 'No known error in a log.' + (' Based on the code itself.' if a['problems'] else '')) + ' Verify before relying on it.',
        'possible_causes': [{k: c[k] for k in ('name', 'level', 'why', 'evidence')} for c in a['causes']],
        'guidance': a['repair'],
        'code_problems': [dict(zip(('at', 'kind', 'problem', 'code'), p)) for p in a['problems']],
        'suggested_lines': [dict(zip(('at', 'code'), f)) for f in a['fixes']],
        'syntax_not_checked': a['unchecked'],
        'log_lines': len(events),
        'error_lines': len(a['errors']),
        'timeline': [dict(zip(('id', 'time', 'level', 'text'), events[i])) for i in keep],
        'timeline_note': f'{len(keep)} of {len(events)} log lines: up to 10 before the first warning or error, then the first and last 20 warnings or errors.',
        'failing_code': [dict(zip(('at', 'code'), l)) for l in a['locations']],
        'likely_code': [dict(zip(('at', 'code'), l)) for l in a['likely']],
        'unreleased_resources': a['suspects'] + a['risky'],
        'calls': [dict(zip(('caller', 'calls', 'at'), e)) for e in a['edges']],
        'notes': a['notes'],
    }


def handle(message, tool=TOOL, run=investigate):
    """Return the reply for one JSON-RPC message, or None for notifications."""
    if not isinstance(message, dict) or 'method' not in message:
        return None
    if 'id' not in message:
        return None
    method, params = message['method'], message.get('params') or {}
    reply = {'jsonrpc': '2.0', 'id': message['id']}
    if method == 'initialize':
        wanted = params.get('protocolVersion')
        reply['result'] = {
            'protocolVersion': wanted if wanted in VERSIONS else VERSIONS[0],
            'capabilities': {'tools': {}},
            'serverInfo': {'name': 'autopsy', 'title': 'AUTOPSY X', 'version': '0.3.0'}}
    elif method == 'ping':
        reply['result'] = {}
    elif method == 'tools/list':
        reply['result'] = {'tools': [tool]}
    elif method == 'tools/call' and params.get('name') == tool['name']:
        try:
            text, failed = json.dumps(run((params.get('arguments') or {}).get(tool['inputSchema']['required'][0])), ensure_ascii=False), False
        except (ValueError, OSError) as e:
            text, failed = str(e), True
        reply['result'] = {'content': [{'type': 'text', 'text': text}], 'isError': failed}
    elif method == 'tools/call':
        reply['error'] = {'code': -32602, 'message': f"Unknown tool: {params.get('name')}"}
    else:
        reply['error'] = {'code': -32601, 'message': f'Method not found: {method}'}
    return reply


def answer(line, tool=TOOL, run=investigate):
    message = None
    try:
        message = json.loads(line)
        return handle(message, tool, run)
    except Exception as e:  # one bad request must not stop the server
        code, text = (-32603, f'Internal error: {type(e).__name__}') if message else (-32700, 'Parse error')
        return {'jsonrpc': '2.0', 'id': message.get('id') if isinstance(message, dict) else None, 'error': {'code': code, 'message': text}}


def main():
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        reply = answer(line)
        if reply is not None:
            sys.stdout.buffer.write(json.dumps(reply).encode() + b'\n')
            sys.stdout.buffer.flush()


if __name__ == '__main__':
    main()
