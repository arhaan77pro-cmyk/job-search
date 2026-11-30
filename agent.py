import json
import re
from typing import Annotated, Literal, Union
from pydantic import BaseModel, Field, TypeAdapter
from search import search
from llm import llm
import db

STATS = {"steps": 0, "invalid": 0}  # for the README: how often the LLM broke the format
LAST = {}  # uid -> the most recent search results, so "the second one" can be resolved


def results_note(uid):
    res = LAST.get(uid)
    if not res:
        return ""
    lines = [f"{i}. id={r['id']} {r['title']} - {r['company']}" for i, r in enumerate(res, 1)]
    return ("LAST SEARCH RESULTS (use these ids for 'the first/second one'):\n"
            + "\n".join(lines) + "\n\n")


# ---- structured actions the LLM may produce (validated by Pydantic) ----
class SearchJobs(BaseModel):
    action: Literal["search_jobs"]
    query: str
    k: int = Field(5, ge=1, le=10)

class SkillGap(BaseModel):
    action: Literal["skill_gap"]
    job_id: int

class UpdateProfile(BaseModel):
    action: Literal["update_profile"]
    skills: list[str] = []
    target_role: str = ""

class MarkJob(BaseModel):
    action: Literal["mark_job"]
    job_id: int
    kind: Literal["saved", "rejected"]

class Final(BaseModel):
    action: Literal["final"]
    answer: str

Step = Annotated[Union[SearchJobs, SkillGap, UpdateProfile, MarkJob, Final],
                 Field(discriminator="action")]
adapter = TypeAdapter(Step)

SYSTEM = """You are a career assistant that helps job seekers find jobs.
Reply with exactly ONE JSON object and nothing else. Allowed objects:
{"action":"search_jobs","query":"...","k":5}
{"action":"skill_gap","job_id":123}
{"action":"update_profile","skills":["python"],"target_role":"backend developer"}
{"action":"mark_job","job_id":123,"kind":"saved"}
{"action":"final","answer":"message to the user"}
Rules: use search_jobs before recommending jobs. Use skill_gap when the user asks what
they are missing for a job. Save skills or target role the user mentions with update_profile.
When the user wants to save a job, or is not interested in one, use mark_job with kind
"saved" or "rejected" and the job id from LAST SEARCH RESULTS. Rejected jobs are hidden from
later searches. Only mention jobs that appeared in tool results.
Never say a job was saved or rejected unless you called mark_job for it in this turn.
When listing jobs, always include each job id.
Finish with "final"."""


def load_profile(uid=1):
    return db.get_profile(uid)


def run_tool(step, profile):
    uid = profile["user_id"]
    if isinstance(step, SearchJobs):
        res = search(step.query, "hybrid", step.k, exclude=db.excluded_ids(uid))
        LAST[uid] = res
        return json.dumps([{k: r[k] for k in ("id", "title", "company", "location")} for r in res])
    if isinstance(step, SkillGap):
        info = db.job_skill_gap(step.job_id, uid)
        return json.dumps(info) if info else "error: no job with that id"
    if isinstance(step, UpdateProfile):
        db.update_profile(uid, step.skills, step.target_role)
        return "profile updated: " + json.dumps(db.get_profile(uid))
    if isinstance(step, MarkJob):
        known = {r["id"] for r in LAST.get(uid, [])}
        if known and step.job_id not in known:
            return "error: job id not in the last search results; use an id from LAST SEARCH RESULTS"
        ok = db.mark_job(uid, step.job_id, step.kind)
        return f"job {step.job_id} marked {step.kind}" if ok else "error: no job with that id"


def extract_json(raw):
    s, e = raw.find("{"), raw.rfind("}")
    return json.loads(raw[s:e + 1])


def get_step(prompt):
    raw = llm(prompt)
    for attempt in range(2):
        STATS["steps"] += 1
        try:
            return adapter.validate_python(extract_json(raw))
        except ValueError as e:  # bad JSON or Pydantic validation error
            STATS["invalid"] += 1
            if attempt == 0:
                raw = llm(prompt + f"\nYour last reply was invalid ({str(e)[:200]}). "
                                   "Reply with ONE valid JSON object only.")
    return None


def turn(user_msg, history, uid=1):
    transcript = f"{history}USER: {user_msg}\n"
    wants_mark = bool(re.search(r"\b(save|saved|not interested|reject|hide|remove|dislike)\b",
                                user_msg, re.I))
    used, nudges = set(), 0
    for _ in range(8):  # max steps per turn
        profile = db.get_profile(uid)
        prompt = (f"{SYSTEM}\n\nUSER PROFILE: {json.dumps(profile)}\n\n"
                  f"{results_note(uid)}{transcript}")
        step = get_step(prompt)
        if step is None:
            return "Sorry, I couldn't produce a valid action. Try rephrasing."
        if isinstance(step, Final):
            if wants_mark and "mark_job" not in used:
                if nudges < 2:
                    nudges += 1
                    transcript += ("SYSTEM NOTE: the user asked to save or reject a job. "
                                   "Reply with a mark_job action now, using ids from "
                                   "LAST SEARCH RESULTS.\n")
                    continue
                return ("I couldn't save or reject that, so nothing was changed. "
                        "Try searching first, then say e.g. 'save job 2'.")
            return step.answer
        result = run_tool(step, profile)
        used.add(step.action)
        print(f"  [tool] {step.model_dump_json()}")
        transcript += f"ASSISTANT ACTION: {step.model_dump_json()}\nTOOL RESULT: {result}\n"
    return "I couldn't finish in time. Try a more specific question."


if __name__ == "__main__":
    db.ensure_user(1)
    history = ""
    print("Career agent. Type 'quit' to exit.")
    while True:
        msg = input("\nyou> ").strip()
        if msg.lower() in ("", "quit", "exit"):
            break
        try:
            ans = turn(msg, history)
        except Exception as e:
            import traceback; traceback.print_exc()
            ans = f"Error: {e}"
        print("\nagent>", ans)
        history += f"USER: {msg}\nASSISTANT: {ans}\n"
    print(f"\nLLM calls: {STATS['steps']}, invalid replies: {STATS['invalid']}")