"""Command line interface and saved chain validation."""
import json
import re
import sys

from . import headers, method, origin, resolve


class Unreadable(Exception):
    pass


def fail(code):
    raise Unreadable(code)


def arguments(argv):
    args = argv[1:]
    mode = bool(args and args[0] == '--json')
    if mode:
        args = args[1:]
    limit = None
    sensitive = set()
    while args and args[0].startswith('-'):
        flag, args = args[0], args[1:]
        if flag == '--limit':
            if limit is not None:
                fail('argv')
            if not args or not re.fullmatch(r'(?:[1-9]|1[0-9]|20)', args[0]):
                fail('limit')
            limit, args = int(args[0]), args[1:]
        elif flag == '--sensitive-header':
            if not args or not re.fullmatch(r"[A-Za-z0-9!#$%&'*+\-.^_|~`]{1,64}", args[0]):
                fail('sensitive-token')
            sensitive.add(args[0].lower())
            args = args[1:]
        else:
            fail('argv')
    if len(args) != 1:
        fail('argv')
    return mode, limit or 20, sensitive, args[0]


def default_open(path):
    with open(path, 'rb') as source:
        return source.read(65537)


def read_document(raw):
    if len(raw) > 65536:
        fail('too-large')
    if b'\0' in raw:
        fail('nul')
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        fail('utf8')
    depth = 0
    string = False
    escaped = False
    for char in text:
        if string:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                string = False
        elif char == '"':
            string = True
        elif char in '[{':
            depth += 1
            if depth > 8:
                fail('too-deep')
        elif char in ']}':
            depth = max(0, depth - 1)
    duplicate = [False]
    invalid_number = [False]
    captured = []

    def pairs(items):
        result = {}
        captured.extend(items)
        for key, value in items:
            if key in result:
                duplicate[0] = True
            else:
                result[key] = value
        return result

    def number(value):
        if len(value.lstrip('-')) > 20:
            invalid_number[0] = True
            return None
        return int(value)

    def bad_number(value):
        invalid_number[0] = True
        return None

    try:
        data = json.loads(text, object_pairs_hook=pairs, parse_int=number, parse_float=bad_number, parse_constant=bad_number)
    except (ValueError, json.JSONDecodeError):
        fail('json')
    def scan(value):
        if isinstance(value, str):
            if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
                fail('utf8')
        elif isinstance(value, dict):
            for key, item in value.items():
                scan(key)
                scan(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                scan(item)
    scan(data)
    scan(captured)
    if duplicate[0]:
        fail('dup-key')
    if invalid_number[0] or not isinstance(data, dict):
        fail('json')
    if set(data) != {'hops'}:
        fail('file-key')
    hops = data['hops']
    if not isinstance(hops, list) or not 1 <= len(hops) <= 21 or any(not isinstance(h, dict) for h in hops):
        fail('hop-count')
    return hops


def read_hop(hop):
    if set(hop) != {'request', 'response'} or not isinstance(hop['request'], dict) or not isinstance(hop['response'], dict):
        fail('file-key')
    req, resp = hop['request'], hop['response']
    if set(req) != {'method', 'url', 'headers', 'body'}:
        fail('file-key')
    if req['method'] not in ('GET', 'HEAD', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS', 'TRACE'):
        fail('method')
    url = resolve.request_url(req['url'])
    if url is None:
        fail('url')
    headers = req['headers']
    if not isinstance(headers, list) or len(headers) > 64 or any(not isinstance(p, list) or len(p) != 2 or any(not isinstance(v, str) for v in p) for p in headers):
        fail('headers-shape')
    if any(not 1 <= len(name) <= 64 or any(not 33 <= ord(c) <= 126 or c == ':' for c in name) for name, value in headers):
        fail('header-name')
    if any(len(value) > 128 or any(not 32 <= ord(c) <= 126 for c in value) for name, value in headers):
        fail('header-value')
    body = req['body']
    if body is not None and (not isinstance(body, dict) or set(body) != {'content_type'} or not isinstance(body['content_type'], str) or not re.fullmatch(r'[A-Za-z0-9!#$&^_.+/-]{1,64}', body['content_type'])):
        fail('body')
    if set(resp) != {'status', 'location'}:
        fail('file-key')
    if type(resp['status']) is not int or not 100 <= resp['status'] <= 599:
        fail('status')
    loc = resp['location']
    if not isinstance(loc, list) or len(loc) > 4 or any(not isinstance(x, str) for x in loc):
        fail('location-type')
    return req, resp, url


def walk(hops, limit, sensitive):
    findings, notes = [], []
    def add(hop, code, detail='-', index=0):
        findings.append(dict(hop=hop, code=code, detail=detail, header_index=index))
    req, resp, url = read_hop(hops[0])
    seen = {url.split('#', 1)[0]}
    accepted = 0
    i = 0
    redirects = (301, 302, 303, 307, 308)
    while True:
        status, loc = resp['status'], resp['location']
        if status in redirects and accepted >= limit:
            add(i + 1, 'hop-limit', str(limit))
            break
        if status not in redirects:
            if loc:
                add(i + 1, 'location-unexpected')
            elif i + 1 < len(hops):
                add(i + 2, 'chain-after-stop')
            break
        if len(loc) != 1:
            add(i + 1, 'location-missing' if not loc else 'location-count')
            break
        target, error, note = resolve.location(url, loc[0])
        if error:
            add(i + 1, error)
            if note is not None:
                notes.append(dict(hop=i + 1, lenient=note))
            break
        if i + 1 == len(hops):
            add(i + 1, 'chain-short')
            break
        next_req, next_resp, next_url = read_hop(hops[i + 1])
        if next_url != target:
            add(i + 2, 'target-mismatch')
            break
        key = next_url.split('#', 1)[0]
        if key in seen:
            add(i + 2, 'loop', key)
            break
        current, following = req['method'], next_req['method']
        code = method.finding(status, current, following)
        if code:
            add(i + 2, code, following)
        if following in ('GET', 'HEAD') and next_req['body'] is not None:
            add(i + 2, 'body-on-retrieval')
        current_origin = origin.parts(url)
        next_origin = origin.parts(next_url)
        same_origin = current_origin == next_origin
        if origin.body_cross_origin(url, next_url, next_req['body']):
            add(i + 2, 'body-cross-origin')
        if current_origin[0] == 'https' and next_origin[0] == 'http':
            add(i + 2, 'downgrade')
        content_change = following in ('GET', 'HEAD') and following != current
        for code, name, index in headers.findings(next_req['headers'], same_origin, next_origin[1], next_origin[2], content_change, sensitive):
            add(i + 2, code, name, index)
        accepted += 1
        seen.add(key)
        req, resp, url = next_req, next_resp, next_url
        i += 1
    return findings, notes


def main(argv=None, stdout=None, stderr=None, opener=None):
    argv = sys.argv if argv is None else argv
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    opener = default_open if opener is None else opener
    try:
        mode, limit, sensitive, path = arguments(argv)
        hops = read_document(opener(path))
        findings, notes = walk(hops, limit, sensitive)
    except OSError:
        stderr.write('unreadable: io\n')
        return 2
    except RecursionError:
        stderr.write('unreadable: recursion\n')
        return 2
    except Unreadable as error:
        stderr.write('unreadable: ' + str(error) + '\n')
        return 2
    if mode:
        stdout.write(json.dumps(dict(findings=findings, notes=notes), separators=(',', ':')) + '\n')
    else:
        for item in findings:
            stdout.write('hop {hop} {code} {detail}\n'.format(**item))
        for item in notes:
            stdout.write('note hop {hop} lenient-differs {lenient}\n'.format(**item))
    return int(bool(findings))
