import os
import hashlib
import secrets
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, status, Header, Cookie, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, EmailStr

import config
from clients import db_client, storage_client, vector_store
from agents import prompts_manager, chat_agent
import worker

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Multi-User Market Research Agent API", version="2.0.0")

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    logger.info("Initializing database tables...")
    db_client.init_db()
    logger.info("Initializing vector store (pgvector)...")
    vector_store.ensure_collection()


# ==========================================
# AUTHENTICATION & DEPENDENCIES
# ==========================================

def hash_code(code: str) -> str:
    salt = config.JWT_SECRET or "default_salt"
    return hashlib.sha256(f"{code}:{salt}".encode()).hexdigest()


def send_otp_email(to_email: str, code: str):
    """Sends OTP code via SMTP or prints to log if SMTP is unconfigured."""
    smtp_user = config.MAIL_USER or config.MAIL_FROM
    if not config.MAIL_HOST or not smtp_user:
        logger.info(f"\n==================================================")
        logger.info(f"  [OTP DISPATCH - DEV MODE] Email: {to_email} | OTP CODE: {code}")
        logger.info(f"==================================================\n")
        return

    try:
        msg = MIMEMultipart()
        msg["From"] = config.MAIL_FROM
        msg["To"] = to_email
        msg["Subject"] = f"Your Market Research Agent OTP Code: {code}"

        body = f"Your single-use login code for the Market Research Platform is: {code}\nThis code will expire in {config.OTP_EXPIRE_MINUTES} minutes."
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP(config.MAIL_HOST, config.MAIL_PORT) as server:
            if config.MAIL_PORT == 587:
                server.starttls()
            if smtp_user and config.MAIL_PASSWORD:
                server.login(smtp_user, config.MAIL_PASSWORD)
            server.send_message(msg)
        logger.info(f"OTP code email successfully sent to {to_email}")
    except Exception as err:
        logger.error(f"Failed sending OTP email to {to_email}: {err}")
        # Log code as fallback so user is never locked out
        logger.info(f"  [OTP FALLBACK LOG] Email: {to_email} | OTP CODE: {code}")


async def get_current_user(
    authorization: Optional[str] = Header(None),
    session_token: Optional[str] = Cookie(None),
) -> dict:
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]
    elif session_token:
        token = session_token

    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication credentials required.")

    sess = db_client.get_session(token)
    if not sess:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or invalid.")

    return {
        "id": sess["user_id"],
        "email": sess["email"],
        "role": sess["role"],
        "session_token": token,
    }


async def get_admin_user(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator privileges required.")
    return current_user


# ==========================================
# PYDANTIC SCHEMAS
# ==========================================

class RequestOTPBody(BaseModel):
    email: EmailStr

class VerifyOTPBody(BaseModel):
    email: EmailStr
    code: str

class CreateRunBody(BaseModel):
    topic: str
    skill_override: Optional[str] = None

class ChatBody(BaseModel):
    message: str
    session_id: Optional[int] = None

class CreateSessionBody(BaseModel):
    title: Optional[str] = "New Research Chat"

class PreferenceBody(BaseModel):
    agent_name: str
    preference_text: str

class TemplateBody(BaseModel):
    core_instructions: str

class GuardrailBody(BaseModel):
    rule_type: str
    value: str

class UserRoleBody(BaseModel):
    role: str

class PreferenceStatusBody(BaseModel):
    status: str


# ==========================================
# AUTH ENDPOINTS
# ==========================================
@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/auth/request-otp")
def request_otp(body: RequestOTPBody):
    email = body.email.strip().lower()
    user = db_client.get_or_create_user(email)

    code = f"{secrets.randbelow(900000) + 100000:06d}"
    code_h = hash_code(code)

    db_client.create_otp(user["id"], code_h, expires_in_minutes=config.OTP_EXPIRE_MINUTES)
    send_otp_email(email, code)

    return {"message": f"OTP sent to {email}", "email": email}


@app.post("/api/auth/verify-otp")
def verify_otp(body: VerifyOTPBody, response: Response):
    email = body.email.strip().lower()
    code = body.code.strip()

    user = db_client.get_user_by_email(email)
    if not user:
        raise HTTPException(status_code=400, detail="User not found.")

    code_h = hash_code(code)
    success = db_client.verify_otp(user["id"], code_h)
    if not success:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP code.")

    token = secrets.token_hex(32)
    session = db_client.create_session(user["id"], token, expire_hours=72)

    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        max_age=72 * 3600,
        samesite="lax",
    )

    return {
        "message": "Authentication successful",
        "token": token,
        "user": {
            "id": user["id"],
            "email": user["email"],
            "role": user["role"],
        },
    }


@app.post("/api/auth/logout")
def logout(response: Response, user: dict = Depends(get_current_user)):
    db_client.revoke_session(user["session_token"])
    response.delete_cookie("session_token")
    return {"message": "Logged out successfully"}


@app.get("/api/auth/me")
def get_me(user: dict = Depends(get_current_user)):
    return {"user": user}


# ==========================================
# RESEARCH RUNS ENDPOINTS
# ==========================================

@app.post("/api/runs")
def create_run(body: CreateRunBody, user: dict = Depends(get_current_user)):
    topic = body.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Topic cannot be empty.")

    run_id = db_client.save_run(topic, user_id=user["id"])
    job_id = worker.enqueue_job(
        run_id=run_id,
        user_id=user["id"],
        topic=topic,
        skill_override=body.skill_override,
    )

    return {
        "run_id": run_id,
        "job_id": job_id,
        "topic": topic,
        "status": "queued",
    }


@app.get("/api/runs")
def list_user_runs(user: dict = Depends(get_current_user)):
    is_admin = (user["role"] == "admin")
    runs = db_client.list_runs(user_id=user["id"], is_admin=is_admin)
    return {"runs": runs}


@app.get("/api/runs/{run_id}")
def get_run_details(run_id: int, user: dict = Depends(get_current_user)):
    is_admin = (user["role"] == "admin")
    run = db_client.get_run(run_id, user_id=user["id"], is_admin=is_admin)
    if not run:
        raise HTTPException(status_code=404, detail="Research run not found.")

    download_url = None
    if run.get("pdf_path"):
        download_url = f"/api/runs/{run_id}/download"

    job = db_client.get_job_by_run_id(run_id)

    return {
        "run": run,
        "job": job,
        "download_url": download_url,
    }


@app.get("/api/runs/{run_id}/status")
def get_run_status(run_id: int, user: dict = Depends(get_current_user)):
    is_admin = (user["role"] == "admin")
    run = db_client.get_run(run_id, user_id=user["id"], is_admin=is_admin)
    if not run:
        raise HTTPException(status_code=404, detail="Research run not found.")

    job = db_client.get_job_by_run_id(run_id)
    return {
        "run_id": run_id,
        "status": run.get("status", "queued"),
        "current_stage": job.get("current_stage") if job else "select_skill",
        "last_heartbeat_at": job.get("last_heartbeat_at") if job else None,
        "error": job.get("error") if job else None,
    }


@app.get("/api/runs/{run_id}/download")
def download_pdf(run_id: int, user: dict = Depends(get_current_user)):
    is_admin = (user["role"] == "admin")
    run = db_client.get_run(run_id, user_id=user["id"], is_admin=is_admin)
    if not run or not run.get("pdf_path"):
        raise HTTPException(status_code=404, detail="PDF report not found for this run.")

    pdf_bytes = storage_client.get_pdf_bytes(run["pdf_path"])
    if not pdf_bytes:
        raise HTTPException(status_code=404, detail="Could not retrieve PDF file.")

    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=report_{run_id}.pdf"},
    )


@app.delete("/api/runs/{run_id}")
def cancel_run(run_id: int, user: dict = Depends(get_current_user)):
    is_admin = (user["role"] == "admin")
    cancelled = db_client.cancel_run(run_id, user_id=user["id"], is_admin=is_admin)
    if not cancelled:
        raise HTTPException(
            status_code=404,
            detail="Research run not found, already completed, or access denied.",
        )
    return {"message": f"Research run #{run_id} has been cancelled.", "run_id": run_id, "status": "cancelled"}


# ==========================================
# CHAT & CHAT SESSIONS ENDPOINTS
# ==========================================

@app.get("/api/chat/sessions")
def list_chat_sessions(user: dict = Depends(get_current_user)):
    sessions = db_client.list_chat_sessions(user_id=user["id"])
    return {"sessions": sessions}


@app.post("/api/chat/sessions")
def create_chat_session(body: CreateSessionBody, user: dict = Depends(get_current_user)):
    title = (body.title or "New Research Chat").strip()
    session = db_client.create_chat_session(user_id=user["id"], title=title)
    return {"session": session}


@app.get("/api/chat/sessions/{session_id}")
def get_chat_session_details(session_id: int, user: dict = Depends(get_current_user)):
    sess = db_client.get_chat_session(session_id=session_id, user_id=user["id"])
    if not sess:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    messages = db_client.get_chat_messages(session_id=session_id)
    return {"session": sess, "messages": messages}


@app.delete("/api/chat/sessions/{session_id}")
def delete_chat_session(session_id: int, user: dict = Depends(get_current_user)):
    success = db_client.delete_chat_session(session_id=session_id, user_id=user["id"])
    if not success:
        raise HTTPException(status_code=404, detail="Chat session not found or access denied.")
    return {"message": "Chat session deleted"}


@app.post("/api/chat")
def chat_with_agent(body: ChatBody, user: dict = Depends(get_current_user)):
    message = body.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    # 1. Obtain or create session
    session_id = body.session_id
    sess = None
    if session_id:
        sess = db_client.get_chat_session(session_id=session_id, user_id=user["id"])

    if not sess:
        # Create new chat session automatically
        initial_title = message[:35] + ("..." if len(message) > 35 else "")
        sess = db_client.create_chat_session(user_id=user["id"], title=initial_title)
        session_id = sess["id"]

    # 2. Get past message history for session
    db_messages = db_client.get_chat_messages(session_id=session_id)
    history = [{"role": m["role"], "content": m["content"]} for m in db_messages]

    # Save user message to database
    db_client.save_chat_message(session_id=session_id, role="user", content=message)

    # 3. Update session title if default
    if sess["title"] == "New Research Chat" and len(db_messages) == 0:
        new_title = message[:35] + ("..." if len(message) > 35 else "")
        db_client.update_chat_session_title(session_id=session_id, title=new_title)
        sess["title"] = new_title

    # 4. Invoke agent
    is_admin = (user["role"] == "admin")
    agent_session = chat_agent.ChatSession(user_id=user["id"], is_admin=is_admin, history=history)
    result = agent_session.handle(message)

    response_text = result.get("response", "") if isinstance(result, dict) else str(result)
    citations = result.get("citations", []) if isinstance(result, dict) else []

    # 5. Save assistant reply to database
    db_client.save_chat_message(session_id=session_id, role="assistant", content=response_text, citations=citations)

    action = result.get("action") if isinstance(result, dict) else None
    suggested_topic = result.get("suggested_topic") if isinstance(result, dict) else None

    return {
        "response": response_text,
        "citations": citations,
        "session_id": session_id,
        "title": sess["title"],
        **({"action": action, "suggested_topic": suggested_topic} if action else {}),
    }



# ==========================================
# PROMPT CUSTOMIZATION ENDPOINTS
# ==========================================

@app.get("/api/prompts/preferences")
def get_user_preferences(user: dict = Depends(get_current_user)):
    prefs = db_client.list_prompt_preferences(user_id=user["id"])
    return {"preferences": prefs}


@app.post("/api/prompts/preferences")
def submit_prompt_preference(body: PreferenceBody, user: dict = Depends(get_current_user)):
    try:
        pref, status_str = prompts_manager.submit_user_preference(
            user_id=user["id"],
            agent_name=body.agent_name.strip(),
            preference_text=body.preference_text.strip(),
            auto_approve=False,
        )
        return {"preference": pref, "status": status_str, "message": "Preference submitted for admin review."}
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))


# ==========================================
# ADMIN ENDPOINTS
# ==========================================

@app.get("/api/admin/users")
def admin_list_users(admin: dict = Depends(get_admin_user)):
    users = db_client.list_all_users()
    return {"users": users}


@app.patch("/api/admin/users/{user_id}")
def admin_update_user_role(user_id: int, body: UserRoleBody, admin: dict = Depends(get_admin_user)):
    if body.role not in ("customer", "admin"):
        raise HTTPException(status_code=400, detail="Role must be 'customer' or 'admin'.")
    updated = db_client.update_user_role(user_id, body.role)
    if not updated:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"user": updated}


@app.get("/api/admin/prompt-templates")
def admin_list_prompt_templates(admin: dict = Depends(get_admin_user)):
    agents = ["planner", "extractor_agent", "analyst_agent", "fact_checker_agent", "report_writer_agent", "chat_agent"]
    templates = []
    for a in agents:
        tmpl = db_client.get_agent_template(a)
        templates.append({
            "agent_name": a,
            "core_instructions": tmpl["core_instructions"] if tmpl else "",
            "is_editable": tmpl["is_editable"] if tmpl else True,
        })
    return {"templates": templates}


@app.put("/api/admin/prompt-templates/{agent_name}")
def admin_update_prompt_template(agent_name: str, body: TemplateBody, admin: dict = Depends(get_admin_user)):
    db_client.set_agent_template(
        agent_name=agent_name,
        core_instructions=body.core_instructions,
        updated_by=admin["id"],
    )
    db_client.add_audit_log(
        user_id=None,
        agent_name=agent_name,
        action="update_core_template",
        new_text=body.core_instructions,
        actor_id=admin["id"],
    )
    return {"message": f"Core instructions updated for agent '{agent_name}'."}


@app.get("/api/admin/prompt-preferences")
def admin_list_prompt_preferences(status: Optional[str] = None, admin: dict = Depends(get_admin_user)):
    prefs = db_client.list_prompt_preferences(status=status)
    return {"preferences": prefs}


@app.patch("/api/admin/prompt-preferences/{pref_id}")
def admin_update_preference_status(pref_id: int, body: PreferenceStatusBody, admin: dict = Depends(get_admin_user)):
    if body.status not in ("active", "rejected", "pending_review"):
        raise HTTPException(status_code=400, detail="Invalid status.")
    updated = db_client.update_preference_status(pref_id, body.status)
    if not updated:
        raise HTTPException(status_code=404, detail="Preference not found.")

    db_client.add_audit_log(
        user_id=updated["user_id"],
        agent_name=updated["agent_name"],
        action=f"admin_set_{body.status}",
        new_text=updated["preference_text"],
        actor_id=admin["id"],
    )
    return {"preference": updated}


@app.get("/api/admin/guardrails")
def admin_list_guardrails(admin: dict = Depends(get_admin_user)):
    rules = db_client.list_guardrail_rules(active_only=False)
    return {"guardrails": rules}


@app.post("/api/admin/guardrails")
def admin_create_guardrail(body: GuardrailBody, admin: dict = Depends(get_admin_user)):
    if body.rule_type not in ("blocked_keyword", "max_length", "disabled_agent"):
        raise HTTPException(status_code=400, detail="Invalid rule_type.")
    rule = db_client.create_guardrail_rule(
        rule_type=body.rule_type,
        value=body.value.strip(),
        created_by=admin["id"],
    )
    return {"guardrail": rule}


@app.delete("/api/admin/guardrails/{rule_id}")
def admin_delete_guardrail(rule_id: int, admin: dict = Depends(get_admin_user)):
    db_client.delete_guardrail_rule(rule_id)
    return {"message": "Guardrail deleted"}


@app.get("/api/admin/audit-logs")
def admin_list_audit_logs(limit: int = 100, admin: dict = Depends(get_admin_user)):
    logs = db_client.list_audit_logs(limit=limit)
    return {"audit_logs": logs}
