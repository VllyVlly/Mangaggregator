from urllib.parse import urlsplit, urlunsplit

def validate_url(url) -> bool:
    if not isinstance(url, str) or not url.strip():
        return False

    try:
        parsed = urlsplit(url.strip())

        if parsed.scheme not in ("http", "https"):
            return False

        if not parsed.hostname:
            return False

        if parsed.username is not None or parsed.password is not None:
            return False

        if parsed.port not in (None, 80, 443):
            return False

        return True

    except ValueError:
        return False


def normalize_url(url):
    parsed = urlsplit(url.strip())

    scheme = parsed.scheme.lower()
    hostname = parsed.hostname.lower()

    # Remove default ports
    port = parsed.port

    if (scheme == "http" and port == 80) or \
       (scheme == "https" and port == 443):
        port = None

    # Rebuild network location
    netloc = hostname

    if port is not None:
        netloc += f":{port}"

    return urlunsplit((
        scheme,
        netloc,
        parsed.path or "/",
        parsed.query,
        ""  # Remove fragment
    ))
