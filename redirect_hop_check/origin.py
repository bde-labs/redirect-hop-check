"""Origin comparisons for normalized request URLs."""
from . import resolve


def parts(url):
    scheme, authority, _, _, _ = resolve.parse(url)
    if authority.startswith('['):
        end = authority.index(']') + 1
        host, port = authority[:end], authority[end:]
    else:
        host, sep, number = authority.partition(':')
        port = ':' + number if sep else ''
    return scheme, host.lower(), int(port[1:]) if port else (80 if scheme == 'http' else 443)


def body_cross_origin(current, following, body):
    return body is not None and parts(current) != parts(following)
