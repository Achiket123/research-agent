import re

from clients import db_client, vector_store
from llm import call_llm
from agents import prompts_manager

SYSTEM = (
    "You are a friendly market research assistant with access to a database of "
    "past research runs and a vector store of scraped evidence. For greetings, "
    "small talk, thanks, goodbyes, or questions about who you are and what you "
    "can do, respond conversationally and briefly in your own words. For "
    "research or factual questions, answer using only the context provided "
    "below the question. If the context does not contain enough information to "
    "answer, say so plainly rather than guessing or using outside knowledge. "
    "When you state a fact, mention which source URL or report it came from."
)

_TOPIC_INFER_SYSTEM = (
    "You are a topic extraction assistant. Given a user's question about a "
    "market, product, or commodity, output ONLY a concise research topic "
    "phrase (3–8 words) suitable as the title for a market research run. "
    "Do not include punctuation, quotes, or any explanation — just the topic phrase."
)

_LEGACY_SYSTEM = (
    "You are a market research assistant with access to a database of "
    "past research runs and a vector store of scraped evidence. Answer "
    "the user's question using only the context provided below the "
    "question. If the context does not contain enough information to "
    "answer, say so plainly rather than guessing or using outside "
    "knowledge. When you state a fact, mention which source URL or "
    "report it came from."
)

_template_checked = False


def _ensure_template_current():
    """Re-seed the stored chat_agent template if it still holds the legacy text."""
    global _template_checked
    if _template_checked:
        return
    _template_checked = True
    try:
        template = db_client.get_agent_template("chat_agent")
        if template and template.get("core_instructions") == _LEGACY_SYSTEM:
            db_client.set_agent_template("chat_agent", SYSTEM)
    except Exception:
        pass


HELP_TEXT = (
    "Commands:\n"
    "  /reports            List past research runs\n"
    "  /report <id>        Show the full report for a given run id\n"
    "  /research <topic>   Run a brand new research pipeline on this topic\n"
    "  /help               Show this message\n"
    "  /exit               Quit\n"
    "Anything else is treated as a question, answered using stored "
    "evidence and past reports."
)

_HISTORY_TURNS = 6

_NAME = "market research assistant"

_SMALL_TALK_PATTERNS = [
    (
        "identity",
        re.compile(
            r"^(so|hey|hi|hello|ok|okay|umm*|well)?[,!\s]*"
            r"(who|what) (are|r) (you|u)\b[\s!.,?]*$"
            r"|^(who am i (talking|speaking|chatting) (to|with))\b[\s!.,?]*$"
            r"|^(what('s| is) your name)\b[\s!.,?]*$"
            r"|^(tell me about yourself|introduce yourself|describe yourself)\b[\s!.,?]*$",
            re.IGNORECASE,
        ),
    ),
    (
        "capabilities",
        re.compile(
            r"^(what|who|how) can (you|u) (do|help)( with)?\b[\s!.,?]*$"
            r"|^what can (you|u) do (for me|here)\b[\s!.,?]*$"
            r"|^what do (you|u) do\b[\s!.,?]*$"
            r"|^what are (you|u) able to do\b[\s!.,?]*$"
            r"|^what are your (features|capabilities|skills)\b[\s!.,?]*$"
            r"|^how do (you|u) work\b[\s!.,?]*$"
            r"|^what can i ask (you|u)\b[\s!.,?]*$"
            r"|^how (do|can) i use (you|u|this)\b[\s!.,?]*$",
            re.IGNORECASE,
        ),
    ),
    (
        "how_are_you",
        re.compile(
            r"^(how are (you|u)( doing| today| doing today)?)\b[\s!.,?]*$"
            r"|^(how are things|how is it going|how's it going|hows it going|how do you do|how have you been)\b[\s!.,?]*$"
            r"|^(what('s| is) up|wassup|wasup)\b[\s!.,?]*$",
            re.IGNORECASE,
        ),
    ),
    (
        "thanks",
        re.compile(
            r"^(thanks|thank you|thankyou|thx|ty|tysm|appreciate it|great job|good job|nice work|well done|awesome|perfect|got it)"
            r"(\s+(a lot|so much|very much|agent|bot|assistant))*[\s!.,?]*$",
            re.IGNORECASE,
        ),
    ),
    (
        "bye",
        re.compile(
            r"^(bye+|goodbye|good bye|bye bye|see (ya|you)|see you later|see ya|cya|farewell|good night|goodnight|take care|peace)\b[\s!.,?]*$",
            re.IGNORECASE,
        ),
    ),
    (
        "greeting",
        re.compile(
            r"^(hi+|hello+|hey+|hiya|yo|sup|howdy|namaste|greetings|good (morning|afternoon|evening|day))\b"
            r"(,?\s*(there|bot|assistant|agent|team|folks|friend|buddy|guys|everyone|all|dear))*[\s!,.?]*$",
            re.IGNORECASE,
        ),
    ),
]

_SMALL_TALK_REPLIES = {
    "greeting": (
        "Hello! I'm your market research assistant. Ask me about past research "
        "runs, pricing, or suppliers — or type /help to see what I can do."
    ),
    "how_are_you": (
        "I'm doing great, thanks for asking! Want to dig into a past research "
        "run, compare pricing, or find suppliers? Just ask."
    ),
    "identity": (
        f"I'm the {_NAME} for this workspace. I answer questions using your "
        "past research runs and the evidence collected during them, and I can "
        "launch a brand-new research run with /research <topic>."
    ),
    "capabilities": (
        "I can answer questions about your past research runs, pricing, and "
        "suppliers using stored evidence and reports. Useful commands:\n"
        "  /reports            List past research runs\n"
        "  /report <id>        Show the full report for a run\n"
        "  /research <topic>   Launch a new research run\n"
        "  /help               Show all commands"
    ),
    "thanks": "You're welcome! Let me know if you need anything else.",
    "bye": "Goodbye! Come back anytime you need research help.",
}


class ChatSession:
    def __init__(self, user_id: int, is_admin=False, history=None):
        self.history = history or []
        self.user_id: int = user_id
        self.is_admin = is_admin

    def handle(self, user_input):
        stripped = user_input.strip()
        if stripped in ("/help", "help"):
            return {"response": HELP_TEXT, "citations": []}
        if stripped == "/reports":
            return {"response": self._list_reports(), "citations": []}
        if stripped.startswith("/report "):
            return {
                "response": self._show_report(stripped.split(" ", 1)[1].strip()),
                "citations": [],
            }
        if stripped.startswith("/research "):
            return {
                "response": self._run_research(stripped.split(" ", 1)[1].strip()),
                "citations": [],
            }
        small_talk = self._small_talk_reply(stripped)
        if small_talk:
            self.history.append({"role": "user", "content": stripped})
            self.history.append({"role": "assistant", "content": small_talk})
            return {"response": small_talk, "citations": []}
        return self._answer(stripped)

    @staticmethod
    def _small_talk_reply(message):
        for kind, pattern in _SMALL_TALK_PATTERNS:
            if pattern.match(message):
                return _SMALL_TALK_REPLIES[kind]
        return None

    def _list_reports(self):
        runs = db_client.list_runs(user_id=self.user_id, is_admin=self.is_admin)
        if not runs:
            return "No research runs found yet. Try /research <topic> to start one."
        lines = []
        for r in runs:
            run_id = r["id"]
            topic = r["topic"]
            core_subject = r["core_subject"]
            created_at = r["created_at"]
            subject_label = core_subject or "unknown subject"
            date_str = (
                created_at.strftime("%Y-%m-%d")
                if hasattr(created_at, "strftime")
                else str(created_at)
            )
            lines.append(f"#{run_id} - {topic} (subject: {subject_label}, {date_str})")
        return "\n".join(lines)

    def _show_report(self, run_id):
        run = db_client.get_run(run_id, user_id=self.user_id, is_admin=self.is_admin)
        if not run:
            return f"No run found with id {run_id} or access denied. Use /reports to see available runs."
        if not run.get("report_markdown"):
            return (
                f"Run {run_id} has no stored report text, only a PDF reference at "
                f"{run.get('pdf_path')}."
            )
        return run["report_markdown"]

    def _run_research(self, topic):
        if not topic:
            return "Usage: /research <topic>"
        import worker

        run_id = db_client.save_run(topic, user_id=self.user_id)
        job_id = worker.enqueue_job(run_id=run_id, user_id=self.user_id, topic=topic)
        return (
            f"Research run #{run_id} enqueued (Job #{job_id}) on topic '{topic}'.\n"
            f"You will be able to poll progress or view report #{run_id} once processing completes."
        )

    def _answer(self, question):
        if not question:
            return {
                "response": "Ask me something about past research, or use /help to see commands.",
                "citations": [],
            }

        _ensure_template_current()
        evidence = vector_store.search_evidence(question, top_k=5)
        matching_runs = db_client.find_runs_by_keyword(
            question, user_id=self.user_id, is_admin=self.is_admin
        )

        # ── No evidence at all → suggest launching a research run ───────────
        if not evidence and not matching_runs:
            suggested_topic = self._infer_research_topic(question)
            return {
                "response": (
                    f"I don't have any stored evidence or past reports on that topic yet. "
                    f"Would you like me to launch a new research run on **\"{suggested_topic}\"**?"
                ),
                "citations": [],
                "action": "suggest_research",
                "suggested_topic": suggested_topic,
            }

        context_parts = []
        citations = []

        if evidence:
            context_parts.append("Relevant scraped online evidence:")
            for idx, item in enumerate(evidence):
                url = item.get("source_url") or "Online Source"
                snippet = item.get("content", "")[:500]
                cite_id = f"src-{idx + 1}"
                context_parts.append(f"- [{cite_id}] ({url}): {snippet}")
                citations.append(
                    {
                        "id": cite_id,
                        "type": "online",
                        "title": url.split("/")[2] if "://" in url else url,
                        "url": url,
                        "snippet": item.get("content", "")[:500],
                    }
                )

        if matching_runs:
            context_parts.append("\nRelevant past generated reports:")
            for run_id, topic, core_subject, created_at in matching_runs:
                cite_id = f"report-{run_id}"
                context_parts.append(
                    f"- [{cite_id}] Report #{run_id}: {topic} (subject: {core_subject})"
                )

                # Retrieve report excerpt if available
                full_run = db_client.get_run(
                    run_id, user_id=self.user_id, is_admin=self.is_admin
                )
                report_snippet = (
                    (full_run.get("report_markdown", )or "")[:400]
                    if full_run
                    else f"Report on {topic}"
                )

                citations.append(
                    {
                        "id": cite_id,
                        "type": "report",
                        "run_id": run_id,
                        "title": f"Report #{run_id}: {topic}",
                        "snippet": report_snippet,
                    }
                )

        context = (
            "\n".join(context_parts)
            if context_parts
            else "No matching stored evidence or reports were found for this question."
        )

        history_text = "\n".join(
            f"{turn['role']}: {turn['content']}"
            for turn in self.history[-_HISTORY_TURNS:]
        )

        user_prompt = (
            f"Conversation so far:\n{history_text}\n\n"
            f"Context retrieved from storage:\n{context}\n\n"
            f"User question: {question}"
        )

        system_prompt = prompts_manager.get_effective_system_prompt(
            "chat_agent", SYSTEM, user_id=self.user_id
        )
        answer = call_llm(system_prompt, user_prompt, max_tokens=800)
        self.history.append({"role": "user", "content": question})
        self.history.append({"role": "assistant", "content": answer})
        return {"response": answer, "citations": citations}

    def _infer_research_topic(self, question: str) -> str:
        """Ask the LLM to distil the user's question into a concise research topic phrase."""
        try:
            topic = call_llm(
                _TOPIC_INFER_SYSTEM,
                f"User question: {question}",
                max_tokens=30,
            ).strip().strip('"\'')
            # Fallback to raw question if LLM returns something too long or empty
            if not topic or len(topic) > 120:
                return question[:100]
            return topic
        except Exception:
            return question[:100]
