"""Strict URL parsing and redirect resolution."""
import re

ALLOWED = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~:/?#[]" + chr(64) + "!$&'()*+,;=%")
SCHEME = re.compile(r'^([A-Za-z][A-Za-z0-9+.-]*):')
HEX = set('0123456789abcdefABCDEF')


def valid_chars(value):
    return all(c in ALLOWED for c in value)


def valid_escapes(value):
    return all(c != '%' or (i + 2 < len(value) and value[i + 1] in HEX and value[i + 2] in HEX) for i, c in enumerate(value))


def parse(value):
    fragment = None
    if '#' in value:
        value, fragment = value.split('#', 1)
    query = None
    if '?' in value:
        value, query = value.split('?', 1)
    scheme = None
    match = SCHEME.match(value)
    if match:
        scheme = match.group(1).lower()
        value = value[match.end():]
    authority = None
    if value.startswith('//'):
        authority, sep, tail = value[2:].partition('/')
        value = '/' + tail if sep else ''
    return scheme, authority, value, query, fragment


def dots(path):
    result = ''
    while path:
        if path.startswith('../'):
            path = path[3:]
        elif path.startswith('./'):
            path = path[2:]
        elif path.startswith('/./'):
            path = path[2:]
        elif path == '/.':
            path = '/'
        elif path.startswith('/../'):
            path = path[3:]
            result = result.rsplit('/', 1)[0]
        elif path == '/..':
            path = '/'
            result = result.rsplit('/', 1)[0]
        elif path in ('.', '..'):
            path = ''
        else:
            pos = path.find('/', 1 if path.startswith('/') else 0)
            if pos < 0:
                result += path
                break
            result += path[:pos]
            path = path[pos:]
    return result


def authority_normal(authority, scheme):
    if not authority or chr(64) in authority:
        return None
    if authority.startswith('['):
        end = authority.find(']')
        if end < 0:
            return None
        host, rest = authority[:end + 1], authority[end + 1:]
        inner = host[1:-1]
        if '::' in inner:
            if inner.count('::') != 1:
                return None
            left, right = inner.split('::')
            groups = ([*left.split(':')] if left else []) + ([*right.split(':')] if right else [])
            if len(groups) > 7:
                return None
        else:
            groups = inner.split(':')
            if len(groups) != 8:
                return None
        if any(not 1 <= len(g) <= 4 or any(c not in HEX for c in g) for g in groups):
            return None
    else:
        host, sep, tail = authority.partition(':')
        rest = ':' + tail if sep else ''
        labels = host.split('.')
        ipv4 = len(labels) == 4 and all(re.fullmatch(r'[0-9]+', x) for x in labels)
        if ipv4:
            if any(len(x) > 3 or (len(x) > 1 and x[0] == '0') or int(x) > 255 for x in labels):
                return None
        elif (len(host) > 253 or not re.search(r'[A-Za-z]', host) or
              any(not re.fullmatch(r'[A-Za-z0-9_-]{1,63}', x) or x.startswith('-') or x.endswith('-') for x in labels)):
            return None
    port = ''
    if rest:
        if not rest.startswith(':') or not re.fullmatch(r'[1-9][0-9]{0,4}', rest[1:]):
            return None
        number = int(rest[1:])
        if number > 65535:
            return None
        if not (scheme == 'http' and number == 80 or scheme == 'https' and number == 443):
            port = rest
    return host.lower() + port


def render(parts):
    scheme, authority, path, query, fragment = parts
    result = (scheme + ':' if scheme is not None else '')
    if authority is not None:
        result += '//' + authority
        if not path:
            path = '/'
    result += path
    if query is not None:
        result += '?' + query
    if fragment is not None:
        result += '#' + fragment
    return result


def normalize(parts):
    scheme, authority, path, query, fragment = parts
    if scheme not in ('http', 'https') or authority is None:
        return None
    host = authority_normal(authority, scheme)
    if host is None:
        return None
    return render((scheme, host, dots(path), query, fragment))


def request_url(value):
    if not isinstance(value, str) or not value.startswith(('http://', 'https://')) or not valid_chars(value) or not valid_escapes(value):
        return None
    return normalize(parse(value))


def transform(base, reference, strict=True):
    bs, ba, bp, bq, bf = parse(base)
    rs, ra, rp, rq, rf = parse(reference)
    if not strict and rs == bs:
        rs = None
    if rs is not None:
        target = (rs, ra, dots(rp), rq)
    elif ra is not None:
        target = (bs, ra, dots(rp), rq)
    elif not rp:
        target = (bs, ba, bp, bq if rq is None else rq)
    else:
        path = rp if rp.startswith('/') else bp.rsplit('/', 1)[0] + '/' + rp
        target = (bs, ba, dots(path), rq)
    return (*target, bf if rf is None else rf)


def location(base, value):
    if not value:
        return None, 'location-empty', None
    if len(value.encode('utf-8')) > 2048:
        return None, 'location-long', None
    if not valid_chars(value):
        return None, 'location-char', None
    if not valid_escapes(value):
        return None, 'location-escape', None
    if ',' in value:
        return None, 'location-comma', None
    parts = transform(base, value)
    if parts[1] is not None and chr(64) in parts[1]:
        return None, 'location-userinfo', None
    target = normalize(parts)
    if target is None:
        loose = transform(base, value, False)
        note = render(loose) if loose[0] in ('http', 'https') and loose[1] else None
        return None, 'location-scheme', note
    return target, None, None
