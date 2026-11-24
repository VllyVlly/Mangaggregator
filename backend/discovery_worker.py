import logging
import time

from backend import database


POLL_INTERVAL_SECONDS = 5

logger = logging.getLogger(__name__)


def process_discovery_job(job):
    from backend.scrapper import discover_work

    try:
        results = discover_work(job["search_title"])
        database.complete_discovery_job(job["job_id"], results)
    except Exception as error:
        logger.exception("Discovery job %s failed", job["job_id"])
        database.fail_discovery_job(
            job["job_id"],
            f"{type(error).__name__}: discovery failed",
        )


def process_pending_discovery_jobs(limit=5):
    processed = 0

    for job_id in database.get_pending_discovery_jobs(limit):
        job = database.claim_discovery_job(job_id)
        if job is None:
            continue

        process_discovery_job(job)
        processed += 1

    return processed


def run_discovery_worker():
    database.init_database()
    next_recovery = 0

    while True:
        now = time.monotonic()
        if now >= next_recovery:
            database.recover_stale_discovery_jobs()
            next_recovery = now + 60

        if process_pending_discovery_jobs() == 0:
            time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_discovery_worker()
