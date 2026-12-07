"""Method transitions for redirects."""


def finding(status, current, following):
    if status in (301, 302) and current == 'POST':
        if following in ('POST', 'GET'):
            return None
        return 'method-not-allowed' if following == 'HEAD' else 'method-changed'
    if status == 303:
        return None if following in ('GET', 'HEAD') else 'method-not-allowed'
    return None if following == current else 'method-changed'
