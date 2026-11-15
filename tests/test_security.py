import pytest
from backend import security as sec


@pytest.mark.parametrize("url, expected", [
    # Valid protocols
    ("https://example.com", True),
    ("http://example.com", True),

    # Invalid protocols
    ("ftp://example.com", False),
    ("file:///etc/passwd", False),

    # Missing hostname
    ("https://", False),
    ("example.com", False),

    # Embedded credentials
    ("https://user:password@example.com", False),
    ("https://user@example.com", False),

    # Port validation
    ("http://example.com:80", True),
    ("https://example.com:443", True),
    ("https://example.com:8080", False),
    ("https://example.com:abc", False),
    ("https://example.com:99999", False),

    # Invalid inputs
    ("", False),
    ("   ", False),
    (None, False),
    (12345, False),
])
def test_validate_url(url, expected):
    assert sec.validate_url(url) is expected


@pytest.mark.parametrize("url, expected", [
    # Lowercase scheme and hostname
    ("HTTPS://EXAMPLE.COM", "https://example.com/"),

    # Remove default ports
    ("http://example.com:80", "http://example.com/"),
    ("https://example.com:443", "https://example.com/"),

    # Preserve non-default allowed ports
    ("https://example.com:80", "https://example.com:80/"),

    # Remove fragments
    ("https://example.com/#section", "https://example.com/"),

    # Preserve query parameters
    ("https://example.com?q=manga", "https://example.com/?q=manga"),

    # Preserve paths and case sensitivity
    ("https://example.com/Manga/Title", "https://example.com/Manga/Title"),

    # Empty path
    ("https://example.com", "https://example.com/"),

    # Leading and trailing whitespace
    ("  https://example.com  ", "https://example.com/"),

    # Preserve IPv6 brackets
    ("https://[::1]/", "https://[::1]/"),
])
def test_normalize_url(url, expected):
    assert sec.normalize_url(url) == expected


@pytest.mark.parametrize("ip, expected", [
    # Public IPv4
    ("8.8.8.8", True),
    ("1.1.1.1", True),

    # Private IPv4
    ("192.168.1.1", False),
    ("10.0.0.1", False),
    ("172.16.0.1", False),

    # Loopback
    ("127.0.0.1", False),
    ("::1", False),

    # Link-local
    ("169.254.169.254", False),
    ("fe80::1", False),

    # Other restricted addresses
    ("224.0.0.1", False),
    ("0.0.0.0", False),
    ("240.0.0.1", False),

    # Public IPv6
    ("2001:4860:4860::8888", True),

    # Invalid addresses
    ("999.999.999.999", False),
    ("not-an-ip", False),
])
def test_validate_ip_address(ip, expected):
    assert sec.validate_ip_address(ip) is expected


def test_resolve_hostname_success(monkeypatch):

    def mock_getaddrinfo(hostname, port):
        return [
            (None, None, None, None, ("8.8.8.8", 0)),
            (None, None, None, None, ("1.1.1.1", 0)),
        ]

    monkeypatch.setattr(
        sec.socket,
        "getaddrinfo",
        mock_getaddrinfo
    )

    result = sec.resolve_hostname("example.com")

    assert set(result) == {"8.8.8.8", "1.1.1.1"}


def test_resolve_hostname_failure(monkeypatch):

    def mock_getaddrinfo(hostname, port):
        raise sec.socket.gaierror("DNS lookup failed")

    monkeypatch.setattr(
        sec.socket,
        "getaddrinfo",
        mock_getaddrinfo
    )

    assert sec.resolve_hostname("invalid.example") == []


@pytest.mark.parametrize("addresses, expected", [
    (["8.8.8.8"], True),
    (["1.1.1.1"], True),
    (["127.0.0.1"], False),
    (["192.168.1.1"], False),
    (["169.254.169.254"], False),
    (["8.8.8.8", "127.0.0.1"], False),
    ([], False),
])
def test_validate_destination(monkeypatch, addresses, expected):

    monkeypatch.setattr(
        sec,
        "resolve_hostname",
        lambda hostname: addresses
    )

    result = sec.validate_destination("https://example.com")

    assert bool(result) is expected


def test_invalid_url_does_not_resolve_dns(monkeypatch):

    def unexpected_dns_call(hostname):
        pytest.fail("DNS should not be called for an invalid URL")

    monkeypatch.setattr(
        sec,
        "resolve_hostname",
        unexpected_dns_call
    )

    result = sec.validate_destination("ftp://example.com")

    assert result is None
