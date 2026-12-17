import json
import re
import datetime
from typing import Optional, Dict, Any, List, Tuple
import psycopg
from psycopg.rows import dict_row

import config

INIT_DB_LOCK_KEY = 8439215761043


def _connect():
    return psycopg.connect(
        host=config.RESEARCH_DB_HOST,
        port=config.RESEARCH_DB_PORT,
        dbname=config.RESEARCH_DB_NAME,
        user=config.RESEARCH_DB_USER,
        password=config.RESEARCH_DB_PASSWORD,
    )


def _ensure_database_exists():
    try:
        with psycopg.connect(
            host=config.RESEARCH_DB_HOST,
            port=config.RESEARCH_DB_PORT,
            dbname="postgres",
            user=config.RESEARCH_DB_USER,
            password=config.RESEARCH_DB_PASSWORD,
            autocommit=True,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (config.RESEARCH_DB_NAME,))
                if not cur.fetchone():
                    cur.execute(f'CREATE DATABASE "{config.RESEARCH_DB_NAME}"')
    except Exception:
        pass


def init_db():
    """Initializes and migrates all database tables required for multi-tenant deployment."""
    _ensure_database_exists()
    with _connect() as conn:
        with conn.cursor() as cur:
            # Serialize schema bootstrapping so multiple containers do not race on SERIAL sequences.
            cur.execute("SELECT pg_advisory_lock(%s)", (INIT_DB_LOCK_KEY,))

            # 1. Users table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    role TEXT NOT NULL DEFAULT 'customer',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    last_login_at TIMESTAMPTZ
                )
                """
            )

            # 2. OTP Codes table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS otp_codes (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    code_hash TEXT NOT NULL,
                    channel TEXT NOT NULL DEFAULT 'email',
                    expires_at TIMESTAMPTZ NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    consumed_at TIMESTAMPTZ
                )
                """
            )

            # 3. Sessions table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    session_token TEXT UNIQUE NOT NULL,
                    expires_at TIMESTAMPTZ NOT NULL,
                    revoked_at TIMESTAMPTZ
                )
                """
            )

            # 4. Research Runs table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS research_runs (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                    topic TEXT NOT NULL,
                    core_subject TEXT,
                    report_markdown TEXT,
                    pdf_path TEXT,
                    status TEXT NOT NULL DEFAULT 'queued',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
            # Safe schema migrations for existing research_runs table
            cur.execute("ALTER TABLE research_runs ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id) ON DELETE CASCADE")
            cur.execute("ALTER TABLE research_runs ADD COLUMN IF NOT EXISTS core_subject TEXT")
            cur.execute("ALTER TABLE research_runs ADD COLUMN IF NOT EXISTS report_markdown TEXT")
            cur.execute("ALTER TABLE research_runs ADD COLUMN IF NOT EXISTS pdf_path TEXT")
            cur.execute("ALTER TABLE research_runs ADD COLUMN IF NOT EXISTS status TEXT DEFAULT 'queued'")

            # 5. Companies table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS companies (
                    id SERIAL PRIMARY KEY,
                    run_id INTEGER REFERENCES research_runs(id) ON DELETE CASCADE,
                    company_name TEXT,
                    data JSONB,
                    source_url TEXT
                )
                """
            )

            # 6. Research Jobs table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS research_jobs (
                    id SERIAL PRIMARY KEY,
                    run_id INTEGER NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    status TEXT NOT NULL DEFAULT 'queued',
                    current_stage TEXT DEFAULT 'select_skill',
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    last_heartbeat_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    error TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )

            # 7. Agent Prompt Templates table (Fixed core instructions per agent)
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_prompt_templates (
                    id SERIAL PRIMARY KEY,
                    agent_name TEXT UNIQUE NOT NULL,
                    core_instructions TEXT NOT NULL,
                    is_editable BOOLEAN NOT NULL DEFAULT true,
                    updated_by INTEGER REFERENCES users(id),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )

            # 8. User Prompt Preferences table (Customer custom preference slot per agent)
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_prompt_preferences (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    agent_name TEXT NOT NULL,
                    preference_text TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending_review',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    CONSTRAINT user_agent_unique UNIQUE(user_id, agent_name)
                )
                """
            )

            # 9. Guardrail Rules table (Admin managed safety rules)
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS guardrail_rules (
                    id SERIAL PRIMARY KEY,
                    rule_type TEXT NOT NULL,
                    value TEXT NOT NULL,
                    active BOOLEAN NOT NULL DEFAULT true,
                    created_by INTEGER REFERENCES users(id),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )

            # 10. Prompt Audit Log table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS prompt_audit_log (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    agent_name TEXT NOT NULL,
                    old_text TEXT,
                    new_text TEXT,
                    action TEXT NOT NULL,
                    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )

            # 11. Chat Sessions table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    title TEXT NOT NULL DEFAULT 'New Research Chat',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )

            # 12. Chat Messages table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id SERIAL PRIMARY KEY,
                    session_id INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    citations JSONB,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )

            # Seed default admin user if specified
            if config.ADMIN_EMAIL:
                cur.execute(
                    """
                    INSERT INTO users (email, role)
                    VALUES (%s, 'admin')
                    ON CONFLICT (email) DO UPDATE SET role = 'admin'
                    """,
                    (config.ADMIN_EMAIL,),
                )

        conn.commit()



# ==========================================
# USER & AUTHENTICATION METHODS
# ==========================================

def get_or_create_user(email: str, role: str = "customer") -> Dict[str, Any]:
    email_clean = email.strip().lower()
    is_admin_email = (email_clean == config.ADMIN_EMAIL.strip().lower())
    assigned_role = "admin" if is_admin_email else role

    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT id, email, role, created_at, last_login_at FROM users WHERE email = %s", (email_clean,))
            user = cur.fetchone()
            if user:
                return dict(user)

            cur.execute(
                "INSERT INTO users (email, role) VALUES (%s, %s) RETURNING id, email, role, created_at, last_login_at",
                (email_clean, assigned_role),
            )
            new_user = cur.fetchone()
        conn.commit()
    return dict(new_user)


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT id, email, role, created_at, last_login_at FROM users WHERE id = %s", (user_id,))
            row = cur.fetchone()
            return dict(row) if row else None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT id, email, role, created_at, last_login_at FROM users WHERE email = %s", (email.strip().lower(),))
            row = cur.fetchone()
            return dict(row) if row else None


def create_otp(user_id: int, code_hash: str, expires_in_minutes: int = 10) -> int:
    expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=expires_in_minutes)
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO otp_codes (user_id, code_hash, channel, expires_at)
                VALUES (%s, %s, 'email', %s) RETURNING id
                """,
                (user_id, code_hash, expires_at),
            )
            otp_id = cur.fetchone()[0]
        conn.commit()
    return otp_id


def verify_otp(user_id: int, code_hash: str) -> bool:
    now = datetime.datetime.now(datetime.timezone.utc)
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT id, code_hash, expires_at, attempts, consumed_at
                FROM otp_codes
                WHERE user_id = %s AND consumed_at IS NULL AND expires_at > %s
                ORDER BY expires_at DESC LIMIT 1
                """,
                (user_id, now),
            )
            row = cur.fetchone()
            if not row:
                return False

            if row["attempts"] >= 5:
                return False

            if row["code_hash"] == code_hash:
                cur.execute("UPDATE otp_codes SET consumed_at = %s WHERE id = %s", (now, row["id"]))
                cur.execute("UPDATE users SET last_login_at = %s WHERE id = %s", (now, user_id))
                conn.commit()
                return True
            else:
                cur.execute("UPDATE otp_codes SET attempts = attempts + 1 WHERE id = %s", (row["id"],))
                conn.commit()
                return False


def create_session(user_id: int, session_token: str, expire_hours: int = 72) -> Dict[str, Any]:
    expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=expire_hours)
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO sessions (user_id, session_token, expires_at)
                VALUES (%s, %s, %s)
                RETURNING id, user_id, session_token, expires_at
                """,
                (user_id, session_token, expires_at),
            )
            session = cur.fetchone()
        conn.commit()
    return dict(session)


def get_session(session_token: str) -> Optional[Dict[str, Any]]:
    now = datetime.datetime.now(datetime.timezone.utc)
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT s.id as session_id, s.session_token, s.expires_at,
                       u.id as user_id, u.email, u.role
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.session_token = %s
                  AND s.revoked_at IS NULL
                  AND s.expires_at > %s
                """,
                (session_token, now),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def revoke_session(session_token: str):
    now = datetime.datetime.now(datetime.timezone.utc)
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE sessions SET revoked_at = %s WHERE session_token = %s", (now, session_token))
        conn.commit()


# ==========================================
# RESEARCH RUNS & JOBS (MULTI-TENANT)
# ==========================================

def save_run(topic: str, user_id: Optional[int] = None) -> int:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO research_runs (topic, user_id, status) VALUES (%s, %s, 'queued') RETURNING id",
                (topic, user_id),
            )
            run_id = cur.fetchone()[0]
        conn.commit()
    return run_id


def create_job(run_id: int, user_id: int) -> int:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO research_jobs (run_id, user_id, status, current_stage)
                VALUES (%s, %s, 'queued', 'select_skill')
                RETURNING id
                """,
                (run_id, user_id),
            )
            job_id = cur.fetchone()[0]
        conn.commit()
    return job_id


def update_job_status(job_id: int, status: str, current_stage: Optional[str] = None, error: Optional[str] = None):
    now = datetime.datetime.now(datetime.timezone.utc)
    with _connect() as conn:
        with conn.cursor() as cur:
            updates = ["status = %s", "updated_at = %s", "last_heartbeat_at = %s"]
            params = [status, now, now]
            if current_stage:
                updates.append("current_stage = %s")
                params.append(current_stage)
            if error is not None:
                updates.append("error = %s")
                params.append(error)
            params.append(job_id)

            cur.execute(f"UPDATE research_jobs SET {', '.join(updates)} WHERE id = %s", params)

            # Also sync status to research_runs
            cur.execute("UPDATE research_runs SET status = %s WHERE id = (SELECT run_id FROM research_jobs WHERE id = %s)", (status, job_id))
        conn.commit()


def update_job_heartbeat(job_id: int, stage: Optional[str] = None):
    now = datetime.datetime.now(datetime.timezone.utc)
    with _connect() as conn:
        with conn.cursor() as cur:
            if stage:
                cur.execute(
                    "UPDATE research_jobs SET last_heartbeat_at = %s, current_stage = %s, updated_at = %s WHERE id = %s",
                    (now, stage, now, job_id),
                )
            else:
                cur.execute(
                    "UPDATE research_jobs SET last_heartbeat_at = %s, updated_at = %s WHERE id = %s",
                    (now, now, job_id),
                )
        conn.commit()


def increment_job_attempt(job_id: int) -> int:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE research_jobs SET attempt_count = attempt_count + 1, updated_at = now() WHERE id = %s RETURNING attempt_count",
                (job_id,),
            )
            attempts = cur.fetchone()[0]
        conn.commit()
    return attempts


def get_job_by_run_id(run_id: int) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM research_jobs WHERE run_id = %s ORDER BY id DESC LIMIT 1", (run_id,))
            row = cur.fetchone()
            return dict(row) if row else None


def get_stale_running_jobs(stale_seconds: int = 300) -> List[Dict[str, Any]]:
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=stale_seconds)
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "SELECT * FROM research_jobs WHERE status = 'running' AND last_heartbeat_at < %s",
                (cutoff,),
            )
            return [dict(r) for r in cur.fetchall()]


def list_runs(user_id: Optional[int] = None, is_admin: bool = False, limit: int = 50) -> List[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            if is_admin or user_id is None:
                cur.execute(
                    """
                    SELECT r.id, r.user_id, r.topic, r.core_subject, r.created_at, r.pdf_path, r.status, u.email as user_email
                    FROM research_runs r
                    LEFT JOIN users u ON u.id = r.user_id
                    ORDER BY r.created_at DESC LIMIT %s
                    """,
                    (limit,),
                )
            else:
                cur.execute(
                    """
                    SELECT r.id, r.user_id, r.topic, r.core_subject, r.created_at, r.pdf_path, r.status, u.email as user_email
                    FROM research_runs r
                    LEFT JOIN users u ON u.id = r.user_id
                    WHERE r.user_id = %s
                    ORDER BY r.created_at DESC LIMIT %s
                    """,
                    (user_id, limit),
                )
            return [dict(r) for r in cur.fetchall()]


def get_run(run_id: int, user_id: Optional[int] = None, is_admin: bool = False) -> Optional[Dict[str, Any]]:
    try:
        run_id_int = int(run_id)
    except (TypeError, ValueError):
        return None
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            if is_admin or user_id is None:
                cur.execute(
                    """
                    SELECT r.id, r.user_id, r.topic, r.core_subject, r.created_at, r.pdf_path, r.report_markdown, r.status, u.email as user_email
                    FROM research_runs r
                    LEFT JOIN users u ON u.id = r.user_id
                    WHERE r.id = %s
                    """,
                    (run_id_int,),
                )
            else:
                cur.execute(
                    """
                    SELECT r.id, r.user_id, r.topic, r.core_subject, r.created_at, r.pdf_path, r.report_markdown, r.status, u.email as user_email
                    FROM research_runs r
                    LEFT JOIN users u ON u.id = r.user_id
                    WHERE r.id = %s AND r.user_id = %s
                    """,
                    (run_id_int, user_id),
                )
            row = cur.fetchone()
            return dict(row) if row else None


def cancel_run(run_id: int, user_id: Optional[int] = None, is_admin: bool = False) -> bool:
    """Cancels a queued or running research run. Returns True if cancelled, False if not found/not allowed."""
    with _connect() as conn:
        with conn.cursor() as cur:
            if is_admin or user_id is None:
                cur.execute(
                    "UPDATE research_runs SET status = 'cancelled' WHERE id = %s AND status IN ('queued', 'running') RETURNING id",
                    (run_id,),
                )
            else:
                cur.execute(
                    "UPDATE research_runs SET status = 'cancelled' WHERE id = %s AND user_id = %s AND status IN ('queued', 'running') RETURNING id",
                    (run_id, user_id),
                )
            cancelled = cur.fetchone()
            if cancelled:
                cur.execute(
                    "UPDATE research_jobs SET status = 'cancelled', updated_at = now() WHERE run_id = %s AND status IN ('queued', 'running')",
                    (run_id,),
                )
        conn.commit()
    return bool(cancelled)


def update_run_pdf(run_id: int, pdf_path: str):
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE research_runs SET pdf_path = %s WHERE id = %s",
                (pdf_path, run_id),
            )
        conn.commit()


def update_run_subject(run_id: int, core_subject: str):
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE research_runs SET core_subject = %s WHERE id = %s",
                (core_subject, run_id),
            )
        conn.commit()


def save_report_markdown(run_id: int, markdown: str):
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE research_runs SET report_markdown = %s WHERE id = %s",
                (markdown, run_id),
            )
        conn.commit()


def save_company(run_id: int, data: dict, source_url: str):
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO companies (run_id, company_name, data, source_url) "
                "VALUES (%s, %s, %s, %s)",
                (run_id, data.get("company_name"), json.dumps(data), source_url),
            )
        conn.commit()


def delete_companies_for_run(run_id: int):
    """Idempotency helper: clears company records inserted in previous attempts before node_extract rerun."""
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM companies WHERE run_id = %s", (run_id,))
        conn.commit()


def get_price_history(core_subject: str, user_id: Optional[int] = None, limit_runs: int = 10) -> List[Tuple[Any, ...]]:
    if not core_subject:
        return []
    with _connect() as conn:
        with conn.cursor() as cur:
            if user_id:
                cur.execute(
                    """
                    SELECT c.run_id, r.created_at, c.data->>'pricing_model',
                           c.data->'normalized_price'
                    FROM companies c
                    JOIN research_runs r ON r.id = c.run_id
                    WHERE r.user_id = %s AND r.id IN (
                        SELECT id FROM research_runs
                        WHERE user_id = %s AND core_subject ILIKE %s
                        ORDER BY created_at DESC
                        LIMIT %s
                    )
                    """,
                    (user_id, user_id, core_subject, limit_runs),
                )
            else:
                cur.execute(
                    """
                    SELECT c.run_id, r.created_at, c.data->>'pricing_model',
                           c.data->'normalized_price'
                    FROM companies c
                    JOIN research_runs r ON r.id = c.run_id
                    WHERE r.id IN (
                        SELECT id FROM research_runs
                        WHERE core_subject ILIKE %s
                        ORDER BY created_at DESC
                        LIMIT %s
                    )
                    """,
                    (core_subject, limit_runs),
                )
            return cur.fetchall()


def find_runs_by_keyword(query_text: str, user_id: Optional[int] = None, is_admin: bool = False, limit: int = 5) -> List[Tuple[Any, ...]]:
    words = [w for w in re.findall(r"[A-Za-z0-9\-]+", query_text.lower()) if len(w) > 4]
    if not words:
        return []
    with _connect() as conn:
        with conn.cursor() as cur:
            conditions = " OR ".join(["(topic ILIKE %s OR core_subject ILIKE %s)"] * len(words))
            params = []
            for w in words:
                params.extend([f"%{w}%", f"%{w}%"])

            if not is_admin and user_id is not None:
                user_condition = "AND user_id = %s"
                params.append(user_id)
            else:
                user_condition = ""

            params.append(limit)
            cur.execute(
                f"SELECT id, topic, core_subject, created_at FROM research_runs "
                f"WHERE ({conditions}) {user_condition} ORDER BY created_at DESC LIMIT %s",
                params,
            )
            return cur.fetchall()


# ==========================================
# PROMPT CUSTOMIZATION & GUARDRAILS
# ==========================================

def get_agent_template(agent_name: str) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM agent_prompt_templates WHERE agent_name = %s", (agent_name,))
            row = cur.fetchone()
            return dict(row) if row else None


def set_agent_template(agent_name: str, core_instructions: str, updated_by: Optional[int] = None, is_editable: bool = True):
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO agent_prompt_templates (agent_name, core_instructions, is_editable, updated_by, updated_at)
                VALUES (%s, %s, %s, %s, now())
                ON CONFLICT (agent_name) DO UPDATE SET
                    core_instructions = EXCLUDED.core_instructions,
                    is_editable = EXCLUDED.is_editable,
                    updated_by = EXCLUDED.updated_by,
                    updated_at = now()
                """,
                (agent_name, core_instructions, is_editable, updated_by),
            )
        conn.commit()


def get_user_prompt_preference(user_id: int, agent_name: str) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "SELECT * FROM user_prompt_preferences WHERE user_id = %s AND agent_name = %s",
                (user_id, agent_name),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def set_user_prompt_preference(user_id: int, agent_name: str, preference_text: str, status: str = "pending_review") -> Dict[str, Any]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO user_prompt_preferences (user_id, agent_name, preference_text, status, updated_at)
                VALUES (%s, %s, %s, %s, now())
                ON CONFLICT (user_id, agent_name) DO UPDATE SET
                    preference_text = EXCLUDED.preference_text,
                    status = EXCLUDED.status,
                    updated_at = now()
                RETURNING *
                """,
                (user_id, agent_name, preference_text, status),
            )
            row = cur.fetchone()
        conn.commit()
    return dict(row)


def list_prompt_preferences(status: Optional[str] = None, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            query = """
                SELECT p.*, u.email as user_email
                FROM user_prompt_preferences p
                JOIN users u ON u.id = p.user_id
            """
            conds = []
            params = []
            if status:
                conds.append("p.status = %s")
                params.append(status)
            if user_id:
                conds.append("p.user_id = %s")
                params.append(user_id)
            if conds:
                query += " WHERE " + " AND ".join(conds)
            query += " ORDER BY p.updated_at DESC"
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]


def update_preference_status(pref_id: int, status: str) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                "UPDATE user_prompt_preferences SET status = %s, updated_at = now() WHERE id = %s RETURNING *",
                (status, pref_id),
            )
            row = cur.fetchone()
        conn.commit()
    return dict(row) if row else None


def list_guardrail_rules(active_only: bool = True) -> List[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            if active_only:
                cur.execute("SELECT * FROM guardrail_rules WHERE active = true ORDER BY id DESC")
            else:
                cur.execute("SELECT * FROM guardrail_rules ORDER BY id DESC")
            return [dict(r) for r in cur.fetchall()]


def create_guardrail_rule(rule_type: str, value: str, created_by: Optional[int] = None) -> Dict[str, Any]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO guardrail_rules (rule_type, value, active, created_by)
                VALUES (%s, %s, true, %s)
                RETURNING *
                """,
                (rule_type, value, created_by),
            )
            row = cur.fetchone()
        conn.commit()
    return dict(row)


def delete_guardrail_rule(rule_id: int):
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM guardrail_rules WHERE id = %s", (rule_id,))
        conn.commit()


def add_audit_log(user_id: Optional[int], agent_name: str, action: str, old_text: Optional[str] = None, new_text: Optional[str] = None, actor_id: Optional[int] = None):
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO prompt_audit_log (user_id, agent_name, old_text, new_text, action, actor_id)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (user_id, agent_name, old_text, new_text, action, actor_id),
            )
        conn.commit()


def list_audit_logs(limit: int = 100) -> List[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT a.*, u.email as user_email, act.email as actor_email
                FROM prompt_audit_log a
                LEFT JOIN users u ON u.id = a.user_id
                LEFT JOIN users act ON act.id = a.actor_id
                ORDER BY a.created_at DESC LIMIT %s
                """,
                (limit,),
            )
            return [dict(r) for r in cur.fetchall()]


def list_all_users(limit: int = 100) -> List[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT id, email, role, created_at, last_login_at FROM users ORDER BY id ASC LIMIT %s", (limit,))
            return [dict(r) for r in cur.fetchall()]


def update_user_role(user_id: int, new_role: str) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("UPDATE users SET role = %s WHERE id = %s RETURNING id, email, role", (new_role, user_id))
            row = cur.fetchone()
        conn.commit()
    return dict(row) if row else None


# ==========================================
# CHAT SESSIONS & MESSAGES METHODS
# ==========================================

def create_chat_session(user_id: int, title: str = "New Research Chat") -> Dict[str, Any]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO chat_sessions (user_id, title)
                VALUES (%s, %s)
                RETURNING id, user_id, title, created_at, updated_at
                """,
                (user_id, title),
            )
            session = cur.fetchone()
        conn.commit()
    return dict(session)


def list_chat_sessions(user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT id, user_id, title, created_at, updated_at
                FROM chat_sessions
                WHERE user_id = %s
                ORDER BY updated_at DESC LIMIT %s
                """,
                (user_id, limit),
            )
            return [dict(r) for r in cur.fetchall()]


def get_chat_session(session_id: int, user_id: int) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT id, user_id, title, created_at, updated_at
                FROM chat_sessions
                WHERE id = %s AND user_id = %s
                """,
                (session_id, user_id),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def update_chat_session_title(session_id: int, title: str):
    now = datetime.datetime.now(datetime.timezone.utc)
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE chat_sessions SET title = %s, updated_at = %s WHERE id = %s",
                (title, now, session_id),
            )
        conn.commit()


def delete_chat_session(session_id: int, user_id: int) -> bool:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chat_sessions WHERE id = %s AND user_id = %s", (session_id, user_id))
            deleted = cur.rowcount > 0
        conn.commit()
    return deleted


def save_chat_message(session_id: int, role: str, content: str, citations: Optional[list] = None) -> Dict[str, Any]:
    now = datetime.datetime.now(datetime.timezone.utc)
    citations_json = json.dumps(citations) if citations else None
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                INSERT INTO chat_messages (session_id, role, content, citations)
                VALUES (%s, %s, %s, %s)
                RETURNING id, session_id, role, content, citations, created_at
                """,
                (session_id, role, content, citations_json),
            )
            msg = cur.fetchone()
            cur.execute("UPDATE chat_sessions SET updated_at = %s WHERE id = %s", (now, session_id))
        conn.commit()
    return dict(msg)


def get_chat_messages(session_id: int) -> List[Dict[str, Any]]:
    with _connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT id, session_id, role, content, citations, created_at
                FROM chat_messages
                WHERE session_id = %s
                ORDER BY created_at ASC
                """,
                (session_id,),
            )
            rows = cur.fetchall()
            messages = []
            for r in rows:
                m = dict(r)
                if isinstance(m.get("citations"), str):
                    try:
                        m["citations"] = json.loads(m["citations"])
                    except Exception:
                        pass
                messages.append(m)
            return messages
