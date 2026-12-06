"""HTTP nho, gioi han request; stream bat dong bo de PID tiep tuc chay."""
import asyncio
import json


class HTTPError(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


class WebServer:
    def __init__(self, robot, config, html):
        self.robot, self.config, self.html = robot, config, html
        self.active_clients = 0
        self.server = None

    async def start(self, host='0.0.0.0', port=80):
        self.server = await asyncio.start_server(self.handle, host, port, backlog=4)

    async def close(self):
        if self.server:
            self.server.close()
            await self.server.wait_closed()

    async def read_request(self, reader):
        data = b''
        while b'\r\n\r\n' not in data:
            chunk = await reader.read(128)
            if not chunk:
                raise HTTPError(400, 'incomplete_headers')
            data += chunk
            if len(data) > 4096:
                raise HTTPError(431, 'headers_too_large')
        head, body = data.split(b'\r\n\r\n', 1)
        lines = head.split(b'\r\n')
        parts = lines[0].split()
        if len(parts) != 3 or parts[2] not in (b'HTTP/1.1', b'HTTP/1.0'):
            raise HTTPError(400, 'bad_request')
        headers = {}
        for line in lines[1:]:
            if b':' not in line:
                raise HTTPError(400, 'bad_header')
            key, value = line.split(b':', 1)
            key = key.strip().lower()
            if key in headers:
                raise HTTPError(400, 'duplicate_header')
            headers[key] = value.strip()
        if b'transfer-encoding' in headers:
            raise HTTPError(400, 'chunked_not_supported')
        try:
            length = int(headers.get(b'content-length', b'0'))
        except ValueError:
            raise HTTPError(400, 'bad_length')
        if length < 0 or length > 512:
            raise HTTPError(413, 'body_too_large')
        while len(body) < length:
            chunk = await reader.read(length - len(body))
            if not chunk:
                raise HTTPError(400, 'incomplete_body')
            body += chunk
        return parts[0], parts[1].split(b'?', 1)[0], headers, body[:length]

    def route(self, method, path, headers, body):
        if method == b'GET' and path == b'/':
            return 200, 'text/html; charset=utf-8', self.html
        if method == b'GET' and path == b'/api/status':
            self.robot.check_timeout()
            return 200, 'application/json', json.dumps(self.robot.status()).encode()
        if method == b'GET' and path == b'/api/ping':
            return 200, 'application/json', b'{"message":"ESP32 online"}'
        if path not in (b'/api/arm', b'/api/control', b'/api/stop'):
            raise HTTPError(404, 'not_found')
        if method != b'POST':
            raise HTTPError(405, 'use_post')
        secret = self.config.CONTROL_KEY
        if not secret or headers.get(b'x-control-key') != secret.encode():
            raise HTTPError(401, 'invalid_control_key')
        if headers.get(b'content-type', b'').split(b';', 1)[0] != b'application/json':
            raise HTTPError(415, 'use_application_json')
        try:
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError('expected_object')
        except (ValueError, TypeError):
            raise HTTPError(400, 'invalid_json')
        try:
            if path == b'/api/arm':
                result = {'session': self.robot.arm()}
            elif path == b'/api/control':
                self.robot.command(data.get('session'), data.get('sequence'),
                                   data.get('throttle'), data.get('steering'), data.get('max_rpm'))
                result = {'ok': True}
            else:
                self.robot.release(data.get('session'))
                result = {'ok': True}
        except ValueError as error:
            raise HTTPError(409, str(error))
        return 200, 'application/json', json.dumps(result).encode()

    async def respond(self, writer, status, content_type, body):
        reason = {200: 'OK', 400: 'Bad Request', 401: 'Unauthorized', 404: 'Not Found',
                  405: 'Method Not Allowed', 408: 'Request Timeout', 409: 'Conflict',
                  413: 'Payload Too Large', 415: 'Unsupported Media Type',
                  431: 'Request Header Fields Too Large', 500: 'Internal Server Error',
                  503: 'Service Unavailable'}.get(status, 'Error')
        header = ('HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %d\r\n'
                  'Cache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n'
                  'Connection: close\r\n\r\n') % (status, reason, content_type, len(body))
        writer.write(header.encode())
        await writer.drain()
        for offset in range(0, len(body), 1024):
            writer.write(body[offset:offset + 1024])
            await writer.drain()

    async def handle(self, reader, writer):
        if self.active_clients >= 4:
            writer.close()
            return
        self.active_clients += 1
        try:
            try:
                request = await asyncio.wait_for(self.read_request(reader), 2)
                status, content_type, body = self.route(*request)
            except HTTPError as error:
                status, content_type, body = error.status, 'application/json', json.dumps({'error': error.message}).encode()
            except asyncio.TimeoutError:
                status, content_type, body = 408, 'application/json', b'{"error":"request_timeout"}'
            except Exception as error:
                self.robot.stop('server_error')
                print('HTTP error:', error)
                status, content_type, body = 500, 'application/json', b'{"error":"server_error"}'
            await asyncio.wait_for(self.respond(writer, status, content_type, body), 2)
        except (OSError, asyncio.TimeoutError):
            pass
        finally:
            self.active_clients -= 1
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), 0.2)
            except (OSError, asyncio.TimeoutError):
                pass
