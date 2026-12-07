"""Find header carry-over issues in request order."""

FORBIDDEN = set('authorization proxy-authorization cookie host referer origin connection keep-alive proxy-connection transfer-encoding te trailer upgrade if-match if-none-match if-modified-since if-unmodified-since if-range'.split())
SENSITIVE = set('x-api-key api-key x-auth-token mcp-session-id'.split())
CONTENT = set('content-encoding content-language content-location content-type content-length digest last-modified'.split())


def findings(headers, same_origin, host, port, content_change, sensitive):
    for index, (name, value) in enumerate(headers, 1):
        name = name.lower()
        code = None
        if same_origin and name == 'host' and value.lower() not in (host, host + ':' + str(port)):
            code = 'host-mismatch'
        elif not same_origin and name in FORBIDDEN:
            code = 'header-forbid'
        elif content_change and name in CONTENT:
            code = 'content-header'
        elif not same_origin and name in SENSITIVE.union(sensitive):
            code = 'header-sensitive'
        if code:
            yield code, name, index
