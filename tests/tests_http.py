
import pytest
import pycurl

from backend import scraper as scr


class FakeCurl:

    def __init__(self, headers, chunks):
        self.options = {}
        self.headers = headers
        self.chunks = chunks
        self.closed = False

    def setopt(self, option, value):
        self.options[option] = value

    def perform(self):

        # Simulate incoming response headers
        for header in self.headers:
            result = self.options[pycurl.HEADERFUNCTION](header)

            if result == 0:
                raise pycurl.error(
                    pycurl.E_WRITE_ERROR,
                    "Header callback aborted"
                )

        # Simulate incoming response body
        for chunk in self.chunks:
            result = self.options[pycurl.WRITEFUNCTION](chunk)

            if result == 0:
                raise pycurl.error(
                    pycurl.E_WRITE_ERROR,
                    "Body callback aborted"
                )

    def close(self):
        self.closed = True



@pytest.fixture
def fake_curl_factory(monkeypatch):

    created_clients = []

    def create_fake_curl(
        headers=None,
        chunks=None
    ):

        if headers is None:
            headers = [
                b"HTTP/1.1 200 OK\r\n",
                b"Content-Type: text/html; charset=UTF-8\r\n",
                b"\r\n"
            ]

        if chunks is None:
            chunks = [b"<html>Hello</html>"]

        client = FakeCurl(headers, chunks)
        created_clients.append(client)

        monkeypatch.setattr(
            scr,
            "init_curl",
            lambda url, ip: client
        )

        monkeypatch.setattr(
            scr,
            "validate_destination",
            lambda url: ["8.8.8.8"]
        )

        return client

    return create_fake_curl



def test_parse_valid_html(fake_curl_factory):

    fake_curl_factory()

    result = scr.parse("https://example.com")

    assert result == "<html>Hello</html>"



def test_parse_rejects_redirect(fake_curl_factory):

    headers = [
        b"HTTP/1.1 302 Found\r\n",
        b"Location: http://127.0.0.1/admin\r\n",
        b"\r\n"
    ]

    fake_curl_factory(headers=headers, chunks=[])

    result = scr.parse("https://example.com")

    assert result is None



def test_parse_rejects_unsupported_content_type(fake_curl_factory):

    headers = [
        b"HTTP/1.1 200 OK\r\n",
        b"Content-Type: application/pdf\r\n",
        b"\r\n"
    ]

    fake_curl_factory(headers=headers)

    result = scr.parse("https://example.com")

    assert result is None



def test_parse_rejects_oversized_response(
    fake_curl_factory,
    monkeypatch
):

    monkeypatch.setattr(scr, "MAX_RESPONSE_SIZE", 10)

    chunks = [
        b"A" * 8,
        b"B" * 8
    ]

    fake_curl_factory(chunks=chunks)

    result = scr.parse("https://example.com")

    assert result is None



def test_parse_handles_timeout(fake_curl_factory):

    client = fake_curl_factory()

    def simulate_timeout():
        raise pycurl.error(
            pycurl.E_OPERATION_TIMEDOUT,
            "Operation timed out"
        )

    client.perform = simulate_timeout

    result = scr.parse("https://example.com")

    assert result is None
    assert client.closed is True



def test_parse_closes_connection(fake_curl_factory):

    client = fake_curl_factory()

    scr.parse("https://example.com")

    assert client.closed is True



def test_init_curl_ip_pinning(monkeypatch):

    fake = FakeCurl([], [])

    monkeypatch.setattr(
        scr.pycurl,
        "Curl",
        lambda: fake
    )

    scr.init_curl(
        "https://example.com",
        "8.8.8.8"
    )

    resolve = fake.options[pycurl.RESOLVE]

    assert resolve == ["example.com:443:8.8.8.8"]
    assert fake.options[pycurl.FOLLOWLOCATION] == 0
    assert fake.options[pycurl.PROXY] == ""
    assert fake.options[pycurl.SSL_VERIFYPEER] == 1
    assert fake.options[pycurl.SSL_VERIFYHOST] == 2
