import time
import logging

import config
from clients import db_client
import worker

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [WATCHDOG] %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def check_and_recover_stale_jobs(stale_seconds: int = 300):
    """
    Scans research_jobs table for jobs marked as 'running' whose last_heartbeat_at
    is older than stale_seconds (default 5 minutes), indicating a worker crash.
    Re-enqueues them so they resume from the last LangGraph checkpoint.
    """
    try:
        stale_jobs = db_client.get_stale_running_jobs(stale_seconds=stale_seconds)
        if not stale_jobs:
            return

        logger.info(f"Found {len(stale_jobs)} stale running jobs exceeding {stale_seconds}s heartbeat threshold.")
        for job in stale_jobs:
            job_id = job["id"]
            run_id = job["run_id"]
            user_id = job["user_id"]
            
            run = db_client.get_run(run_id, is_admin=True)
            if not run:
                continue

            logger.warning(f"Recovering stale job #{job_id} for run #{run_id} ('{run.get('topic')}')...")
            
            # Reset job status to queued & reset heartbeat
            db_client.update_job_status(job_id, "queued", error="Worker heartbeat lost (>5m), auto-recovered by watchdog.")
            db_client.update_job_heartbeat(job_id)
            
            # Re-enqueue
            worker.enqueue_job(
                run_id=run_id,
                user_id=user_id,
                topic=run["topic"],
                existing_job_id=job_id,
            )
    except Exception as err:
        logger.error(f"Error running watchdog recovery pass: {err}")


def run_watchdog_loop(interval_seconds: int = 60, stale_seconds: int = 300):
    logger.info(f"Starting stale job watchdog daemon (checking every {interval_seconds}s for >{stale_seconds}s stale jobs)...")
    db_client.init_db()
    while True:
        check_and_recover_stale_jobs(stale_seconds=stale_seconds)
        time.sleep(interval_seconds)


if __name__ == "__main__":
    run_watchdog_loop()
