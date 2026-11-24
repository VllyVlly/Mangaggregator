import base64
import os
import requests

from dotenv import load_dotenv
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

from backend.database import (
    create_reputation_job,
    get_domain_by_name,
    get_domain_safety_report,
    get_url_safety_report,
)
from backend.security import normalize_url, validate_url


class RetryableVirusTotalError(RuntimeError):
    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


def init_virustotal():

    load_dotenv()

    api_key = os.getenv("VIRUSTOTAL_API_KEY")

    if not api_key:
        raise ValueError("VirusTotal API key is missing")

    session = requests.Session()

    session.headers.update({
        "x-apikey": api_key,
        "accept": "application/json"
    })

    return session


def encode_url(url):

    encoded = base64.urlsafe_b64encode(
        url.encode("utf-8")
    ).decode("utf-8")

    return encoded.rstrip("=")


def get_url_report(session, url):

    url_id = encode_url(url)

    endpoint = f"https://www.virustotal.com/api/v3/urls/{url_id}"

    response = session.get(
        endpoint,
        timeout=15
    )

    return handle_api_response(response)


def get_domain_report(session, domain):

    domain = domain.strip().lower()

    encoded_domain = quote(domain, safe="")

    endpoint = f"https://www.virustotal.com/api/v3/domains/{encoded_domain}"

    response = session.get(
        endpoint,
        timeout=15
    )

    return handle_api_response(response)


def submit_url(session, url):

    endpoint = "https://www.virustotal.com/api/v3/urls"

    response = session.post(
        endpoint,
        data={"url": url},
        timeout=15
    )

    result = handle_api_response(response)

    return result["data"]["id"]


def get_analysis(session, analysis_id):

    endpoint = f"https://www.virustotal.com/api/v3/analyses/{analysis_id}"

    response = session.get(
        endpoint,
        timeout=15
    )

    return handle_api_response(response)


def handle_api_response(response):

    if response.status_code == 404:
        return None

    if response.status_code == 401:
        raise ValueError("VirusTotal API authentication failed")

    if response.status_code == 403:
        raise PermissionError("VirusTotal API access forbidden")

    if response.status_code == 429:
        raise RetryableVirusTotalError(
            "VirusTotal API rate limit exceeded",
            response.headers.get("Retry-After")
        )

    try:
        response.raise_for_status()

    except requests.exceptions.HTTPError as e:
        try:
            response_data = response.json()
        except (AttributeError, requests.exceptions.JSONDecodeError):
            response_data = {}

        error_data = (
            response_data.get("error", {})
            if isinstance(response_data, dict)
            else {}
        )
        if not isinstance(error_data, dict):
            error_data = {}

        if error_data.get("code") == "NotAvailableYet":
            raise RetryableVirusTotalError(
                "VirusTotal report is not available yet",
                response.headers.get("Retry-After")
            ) from e

        if response.status_code in (408, 425) or response.status_code >= 500:
            raise RetryableVirusTotalError(
                f"VirusTotal API request failed: {response.status_code}",
                response.headers.get("Retry-After")
            ) from e

        raise RuntimeError(
            f"VirusTotal API request failed: {response.status_code}"
        ) from e

    try:
        return response.json()

    except requests.exceptions.JSONDecodeError as e:
        raise RetryableVirusTotalError(
            "VirusTotal returned invalid JSON"
        ) from e


def _report_is_fresh(report, now):
    if report is None:
        return False

    expires_at = report.get("expires_at")
    if not isinstance(expires_at, str) or not expires_at.strip():
        return False

    try:
        expires_at = datetime.fromisoformat(
            expires_at.replace("Z", "+00:00")
        )
    except ValueError:
        return False

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    return expires_at > now


def check_url_reputation(url):
    if not validate_url(url):
        raise ValueError("url must be a valid HTTP or HTTPS URL")

    url = normalize_url(url)
    domain_name = urlsplit(url).hostname.lower()

    url_report = get_url_safety_report(url)

    domain = get_domain_by_name(domain_name)
    domain_report = None

    if domain is not None:
        domain_report = get_domain_safety_report(domain["domain_id"])

    now = datetime.now(timezone.utc)
    url_is_fresh = _report_is_fresh(url_report, now)
    domain_is_fresh = _report_is_fresh(domain_report, now)

    job_id = None
    if not url_is_fresh or not domain_is_fresh:
        job_id = create_reputation_job(url)

    return {
        "url": url,
        "domain": domain_name,
        "status": (
            "cached"
            if url_is_fresh and domain_is_fresh
            else "pending"
        ),
        "url_report": url_report if url_is_fresh else None,
        "domain_report": domain_report if domain_is_fresh else None,
        "job_id": job_id,
    }
