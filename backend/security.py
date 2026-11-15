from urllib.parse import urlsplit, urlunsplit
import socket
import ipaddress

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
    netloc = f"[{hostname}]" if ":" in hostname else hostname

    if port is not None:
        netloc += f":{port}"

    return urlunsplit((
        scheme,
        netloc,
        parsed.path or "/",
        parsed.query,
        ""  # Remove fragment
    ))


def resolve_hostname(hostname):
    try:
        addresses = socket.getaddrinfo(hostname, None)

        return list(set(address[4][0] for address in addresses))

    except socket.gaierror:
        return []


def validate_ip_address(ip):
    try:
        address = ipaddress.ip_address(ip)

        return (
            address.is_global
            and not address.is_multicast
            and not address.is_reserved
            and not address.is_loopback
            and not address.is_link_local
            and not address.is_unspecified
        )

    except ValueError:
        return False
    

def validate_destination(url):
    if not validate_url(url):
        return None

    parsed = urlsplit(url.strip())
    hostname = parsed.hostname

    addresses = resolve_hostname(hostname)

    if not addresses:
        return None

    if not all(validate_ip_address(ip) for ip in addresses):
        return None

    return addresses