import logging
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import requests

from backend import database, reputation
from backend.security import validate_url


POLL_INTERVAL_SECONDS = 5
ANALYSIS_POLL_INTERVAL_SECONDS = 30
REPORT_TTL_SECONDS = 24 * 60 * 60
UNKNOWN_REPORT_TTL_SECONDS = 60 * 60
MAX_RETRY_DELAY_SECONDS = 60 * 60

logger = logging.getLogger(__name__)


def _timestamp_after(seconds):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def _analysis_attributes(payload):
    data = payload.get("data")
    if not isinstance(data, dict):
        return {}

    attributes = data.get("attributes")
    return attributes if isinstance(attributes, dict) else {}


def _report_verdict(payload):
    attributes = _analysis_attributes(payload)
    stats = attributes.get("last_analysis_stats")
    if not isinstance(stats, dict):
        stats = attributes.get("stats")
    if not isinstance(stats, dict):
        return "unknown"

    malicious = stats.get("malicious", 0)
    suspicious = stats.get("suspicious", 0)
    harmless = stats.get("harmless", 0)
    undetected = stats.get("undetected", 0)

    if isinstance(malicious, int) and malicious > 0:
        return "malicious"
    if isinstance(suspicious, int) and suspicious > 0:
        return "suspicious"
    if (
        isinstance(harmless, int) and harmless > 0
    ) or (
        isinstance(undetected, int) and undetected > 0
    ):
        return "no_known_threats"
    return "unknown"


def _domain_for_url(url):
    if not validate_url(url):
        raise ValueError("Job contains an invalid URL")

    parsed = urlsplit(url)
    domain_name = parsed.hostname.lower()
    base_url = f"{parsed.scheme}://{parsed.netloc}/"
    return domain_name, base_url


def _store_domain_report(url, report):
    domain_name, base_url = _domain_for_url(url)
    domain = database.get_or_create_domain(domain_name, base_url)

    database.add_domain_safety_report(
        domain["domain_id"],
        _report_verdict(report),
        report,
        _timestamp_after(REPORT_TTL_SECONDS)
    )


def _store_unknown_domain_report(url):
    domain_name, base_url = _domain_for_url(url)
    domain = database.get_or_create_domain(domain_name, base_url)

    database.add_domain_safety_report(
        domain["domain_id"],
        "unknown",
        {"provider": "virustotal", "status": "not_found"},
        _timestamp_after(UNKNOWN_REPORT_TTL_SECONDS)
    )


def _schedule_analysis_poll(job, analysis_id):
    scheduled = database.schedule_analysis_poll(
        job["job_id"],
        analysis_id,
        _timestamp_after(ANALYSIS_POLL_INTERVAL_SECONDS)
    )
    if not scheduled:
        raise RuntimeError("Could not schedule the VirusTotal analysis poll")


def _process_report_check(job, session):
    url = job["url"]
    domain_name, _ = _domain_for_url(url)

    url_report = reputation.get_url_report(session, url)
    if url_report is not None:
        database.save_url_safety_report(
            url,
            _report_verdict(url_report),
            url_report,
            _timestamp_after(REPORT_TTL_SECONDS)
        )

    domain_report = reputation.get_domain_report(session, domain_name)
    if domain_report is not None:
        _store_domain_report(url, domain_report)
    else:
        _store_unknown_domain_report(url)

    if url_report is None:
        analysis_id = reputation.submit_url(session, url)
        _schedule_analysis_poll(job, analysis_id)
        return

    database.complete_reputation_job(job["job_id"])


def _process_url_submission(job, session):
    analysis_id = reputation.submit_url(session, job["url"])
    _schedule_analysis_poll(job, analysis_id)


def _process_analysis_poll(job, session):
    analysis_id = job.get("analysis_id")
    if not analysis_id:
        raise ValueError("Polling job is missing its analysis ID")

    result = reputation.get_analysis(session, analysis_id)
    if result is None:
        raise ValueError("VirusTotal could not find the saved analysis ID")

    status = _analysis_attributes(result).get("status")
    if status in ("queued", "in-progress"):
        _schedule_analysis_poll(job, analysis_id)
        return

    if status != "completed":
        raise ValueError("VirusTotal returned an invalid analysis status")

    database.save_url_safety_report(
        job["url"],
        _report_verdict(result),
        result,
        _timestamp_after(REPORT_TTL_SECONDS)
    )
    database.complete_reputation_job(job["job_id"])


def _is_retryable(error):
    if isinstance(error, requests.exceptions.SSLError):
        return False

    return isinstance(
        error,
        (
            reputation.RetryableVirusTotalError,
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
        )
    )


def _retry_delay(job, error):
    retry_after = getattr(error, "retry_after", None)
    if retry_after:
        try:
            delay = int(retry_after)
            if delay > 0:
                return delay
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(retry_after)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                delay = int((retry_at - datetime.now(timezone.utc)).total_seconds())
                if delay > 0:
                    return delay
            except (TypeError, ValueError, OverflowError):
                pass

    return min(30 * (2 ** job["attempts"]), MAX_RETRY_DELAY_SECONDS)


def _error_message(job, error):
    message = str(error).replace(job["url"], "[target URL]")
    return f"{type(error).__name__}: {message}"[:1000]


def process_reputation_job(job, session):
    try:
        operation = job["operation"]
        if operation == "check_reports":
            _process_report_check(job, session)
        elif operation == "submit_url":
            _process_url_submission(job, session)
        elif operation == "poll_analysis":
            _process_analysis_poll(job, session)
        else:
            raise ValueError(f"Unsupported reputation operation: {operation}")
    except Exception as error:
        message = _error_message(job, error)

        if _is_retryable(error):
            next_retry_at = _timestamp_after(_retry_delay(job, error))
            database.schedule_retry(
                job["job_id"],
                message,
                next_retry_at
            )
            updated_job = database.get_reputation_job(job["job_id"])
            if updated_job is not None and updated_job["status"] == "failed":
                logger.error(
                    "Reputation job %s exhausted its retry limit",
                    job["job_id"]
                )
            else:
                logger.warning("Reputation job %s will retry", job["job_id"])
        else:
            database.fail_reputation_job(job["job_id"], message)
            logger.error("Reputation job %s failed permanently", job["job_id"])


def process_pending_jobs(session, limit=20):
    processed = 0

    for job in database.get_pending_jobs(limit):
        claimed_job = database.claim_reputation_job(job["job_id"])
        if claimed_job is None:
            continue

        process_reputation_job(claimed_job, session)
        processed += 1

    return processed


def run_worker():
    database.init_database()
    session = reputation.init_virustotal()
    next_recovery = 0

    try:
        while True:
            now = time.monotonic()
            if now >= next_recovery:
                database.recover_stale_reputation_jobs()
                next_recovery = now + 60

            processed = process_pending_jobs(session)
            if processed == 0:
                time.sleep(POLL_INTERVAL_SECONDS)
    finally:
        session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_worker()
