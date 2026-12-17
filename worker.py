import time
import logging
import traceback
from typing import Optional

from redis import Redis
from rq import Worker, Queue

import config
from clients import db_client, vector_store
import graph

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


import threading

class HeartbeatThread(threading.Thread):
    """Background thread that updates last_heartbeat_at every interval_seconds while a job is running."""
    def __init__(self, job_id: int, interval_seconds: int = 25):
        super().__init__(daemon=True)
        self.job_id = job_id
        self.interval_seconds = interval_seconds
        self.stopped = threading.Event()

    def run(self):
        while not self.stopped.wait(self.interval_seconds):
            try:
                db_client.update_job_heartbeat(self.job_id)
            except Exception as e:
                logger.warning(f"Heartbeat update failed for job #{self.job_id}: {e}")

    def stop(self):
        self.stopped.set()


def process_research_job(job_id: int, run_id: int, user_id: int, topic: str, skill_override: Optional[str] = None):
    """
    Worker task function invoked by Redis RQ or directly.
    Runs the research graph with Postgres checkpoint state persistence and handles retries on failures.
    """
    logger.info(f"Worker starting research job #{job_id} (run_id #{run_id}) for topic: '{topic}'")
    db_client.init_db()

    # Check if the run was cancelled before we even got to it (e.g. queued then cancelled)
    run = db_client.get_run(run_id)
    if run and run.get("status") == "cancelled":
        logger.info(f"Job #{job_id} (run #{run_id}) was cancelled before execution started. Skipping.")
        db_client.update_job_status(job_id, "cancelled", current_stage="cancelled")
        return None

    db_client.update_job_status(job_id, "running", current_stage="select_skill")
    vector_store.ensure_collection()

    hb = HeartbeatThread(job_id=job_id, interval_seconds=25)
    hb.start()

    try:
        final_state = graph.run_research(
            topic=topic,
            skill_override=skill_override,
            user_id=user_id,
            run_id=run_id,
            job_id=job_id,
        )
        hb.stop()
        logger.info(f"Job #{job_id} completed successfully! PDF path: {final_state.get('pdf_path')}")
        db_client.update_job_status(job_id, "succeeded", current_stage="completed")
        return final_state

    except Exception as err:
        hb.stop()
        err_msg = f"{type(err).__name__}: {str(err)}\n{traceback.format_exc()}"
        logger.error(f"Error executing job #{job_id}: {err_msg}")

        # Don't retry if the run was cancelled mid-flight
        current_run = db_client.get_run(run_id)
        if current_run and current_run.get("status") == "cancelled":
            logger.info(f"Job #{job_id} aborted due to cancellation.")
            db_client.update_job_status(job_id, "cancelled", current_stage="cancelled")
            return None

        attempts = db_client.increment_job_attempt(job_id)
        if attempts < 3:
            logger.info(f"Cooling down 10s before re-enqueuing job #{job_id} for retry attempt {attempts + 1}/3...")
            db_client.update_job_status(job_id, "queued", error=f"Attempt {attempts} failed: {str(err)}")
            time.sleep(10)
            # Enqueue retry
            enqueue_job(run_id=run_id, user_id=user_id, topic=topic, skill_override=skill_override, existing_job_id=job_id)
        else:
            logger.error(f"Job #{job_id} failed after maximum retry attempts ({attempts}).")
            db_client.update_job_status(job_id, "failed", error=f"Max retries reached: {str(err)}")
        raise err



def enqueue_job(run_id: int, user_id: int, topic: str, skill_override: Optional[str] = None, existing_job_id: Optional[int] = None) -> int:
    """Enqueues a job into Redis RQ queue, creating a research_jobs DB row if needed."""
    if existing_job_id:
        job_id = existing_job_id
    else:
        job_id = db_client.create_job(run_id, user_id)

    try:
        r = Redis.from_url(config.REDIS_URL)
        q = Queue("research_jobs", connection=r)
        q.enqueue(
            process_research_job,
            job_id=f"research-job-{job_id}",
            kwargs={
                "job_id": job_id,
                "run_id": run_id,
                "user_id": user_id,
                "topic": topic,
                "skill_override": skill_override,
            },
            job_timeout="30m",
        )
        logger.info(f"Enqueued job #{job_id} into Redis RQ queue 'research_jobs'")
    except Exception as err:
        logger.warning(f"Could not enqueue job #{job_id} into Redis ({err}). Running in fallback mode.")
        # If Redis is unavailable in local test, run asynchronously or synchronously
        import threading
        thread = threading.Thread(
            target=process_research_job,
            kwargs={
                "job_id": job_id,
                "run_id": run_id,
                "user_id": user_id,
                "topic": topic,
                "skill_override": skill_override,
            },
            daemon=True,
        )
        thread.start()

    return job_id


def start_worker():
    """Starts RQ worker process listening on 'research_jobs' queue."""
    logger.info(f"Starting RQ Worker connecting to Redis at: {config.REDIS_URL}")
    r = Redis.from_url(config.REDIS_URL)
    worker = Worker(["research_jobs"], connection=r)
    worker.work()


if __name__ == "__main__":
    start_worker()
