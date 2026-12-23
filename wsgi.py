"""WSGI entry point for the application server."""
from app import Handler, init, security_headers

init()

class RequestAdapter(Handler):
    def reply(self, status, body, kind='application/json; charset=utf-8', cookie=None):
        import json
        if not isinstance(body, bytes):
            body = (json.dumps(body, ensure_ascii=False) if kind.startswith('application/json') else body).encode()
        self.response = (status, body, kind, cookie)

def application(environ, start_response):
    request = RequestAdapter.__new__(RequestAdapter)
    request.path = environ.get('PATH_INFO', '/') or '/'
    request.headers = {
        'Cookie': environ.get('HTTP_COOKIE', ''),
        'Content-Length': environ.get('CONTENT_LENGTH', '0') or '0',
    }
    request.rfile = environ['wsgi.input']
    method = environ.get('REQUEST_METHOD', 'GET')
    if method == 'GET':
        request.do_GET()
    elif method == 'POST':
        request.do_POST()
    else:
        request.response = (405, b'Method not allowed', 'text/plain; charset=utf-8', None)
    status, body, kind, cookie = request.response
    from http import HTTPStatus
    headers = [('Content-Type', kind), ('Content-Length', str(len(body))), ('Cache-Control', 'no-store')]
    headers.extend(security_headers().items())
    if cookie:
        headers.append(('Set-Cookie', cookie))
    start_response(str(status) + ' ' + HTTPStatus(status).phrase, headers)
    return [body]
