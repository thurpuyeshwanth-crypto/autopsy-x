"""AUTOPSY X as a remote connector for claude.ai, the phone apps and Claude Desktop.

Runs on Vercel at /mcp. To try it on this computer: python api/mcp.py
It keeps nothing: each request is analysed in memory and forgotten. Standard library only.
"""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'plugin'))
from server import MAX_BYTES, TEXT_TOOL, VERSIONS, answer, investigate_text

ORIGINS = ('https://claude.ai', 'https://claude.com')
MAX_BODY = 2 * MAX_BYTES  # room for JSON escaping


class handler(BaseHTTPRequestHandler):
    def reply(self, status, body=None):
        data = b'' if body is None else json.dumps(body).encode()
        self.send_response(status)
        if data:
            self.send_header('Content-Type', 'application/json')
        if status == 405:
            self.send_header('Allow', 'POST')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def refuse(self, status, text):
        self.close_connection = True  # the body may be unread
        self.reply(status, {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': text}})

    def do_POST(self):
        length = self.headers.get('Content-Length', '')
        if not length.isdigit():
            return self.refuse(411, 'Content-Length required')
        if int(length) > MAX_BODY:
            return self.refuse(413, f'Send at most {MAX_BYTES // 1000} KB of files')
        body = self.rfile.read(int(length))  # read before refusing, or the caller may see a dropped connection
        origin, version = self.headers.get('Origin'), self.headers.get('MCP-Protocol-Version')
        if origin and origin not in ORIGINS:
            return self.refuse(403, 'Origin not allowed')
        if version and version not in VERSIONS:
            return self.refuse(400, 'Unsupported protocol version. Supported: ' + ', '.join(VERSIONS))
        result = answer(body, TEXT_TOOL, investigate_text)
        self.reply(202 if result is None else 200, result)

    def do_GET(self):
        self.reply(405)

    do_DELETE = do_GET


if __name__ == '__main__':
    print('Connector running at http://127.0.0.1:8049/mcp. Close with Ctrl+C.')
    ThreadingHTTPServer(('127.0.0.1', 8049), handler).serve_forever()
