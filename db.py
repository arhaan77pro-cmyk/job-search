import re
import sqlite3

DB = "data/app.db"

SKILLS = ["python", "java", "javascript", "typescript", "react", "node", "sql", "mongodb",
          "postgresql", "aws", "azure", "gcp", "docker", "kubernetes", "git", "linux",
          "machine learning", "deep learning", "nlp", "llm", "pytorch", "tensorflow",
          "pandas", "spark", "tableau", "power bi", "excel", "django", "flask", "fastapi",
          "spring", "golang", "c++", "rest", "api", "ci/cd", "terraform", "android", "kotlin"]


def conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA foreign_keys = ON")
    return c


def skills_in(text):
    t = text.lower()
    return {s for s in SKILLS
            if re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", t)}


def ensure_user(uid=1):
    with conn() as c:
        c.execute("INSERT OR IGNORE INTO users(id, target_role) VALUES (?, '')", (uid,))


def create_user():
    with conn() as c:
        return c.execute("INSERT INTO users(target_role) VALUES ('')").lastrowid


def get_profile(uid):
    with conn() as c:
        row = c.execute("SELECT target_role FROM users WHERE id = ?", (uid,)).fetchone()
        skills = [r[0] for r in c.execute(
            "SELECT skill FROM user_skills WHERE user_id = ? ORDER BY skill", (uid,))]
    return {"user_id": uid, "target_role": (row[0] if row and row[0] else ""), "skills": skills}


def update_profile(uid, skills, target_role=""):
    with conn() as c:
        c.executemany("INSERT OR IGNORE INTO user_skills(user_id, skill) VALUES (?, ?)",
                      [(uid, s.lower().strip()) for s in skills if s.strip()])
        if target_role:
            c.execute("UPDATE users SET target_role = ? WHERE id = ?", (target_role, uid))


def mark_job(uid, job_id, kind):
    try:
        with conn() as c:
            c.execute("INSERT INTO interactions(user_id, job_id, kind) VALUES (?, ?, ?)",
                      (uid, job_id, kind))
        return True
    except sqlite3.IntegrityError:  # unknown job or user
        return False


def excluded_ids(uid):
    with conn() as c:
        return {r[0] for r in c.execute(
            "SELECT DISTINCT job_id FROM interactions WHERE user_id = ? AND kind = 'rejected'",
            (uid,))}


def job_skill_gap(job_id, uid):
    with conn() as c:
        job = c.execute("SELECT title FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not job:
            return None
        need = {r[0] for r in c.execute("SELECT skill FROM job_skills WHERE job_id = ?", (job_id,))}
        have = {r[0] for r in c.execute("SELECT skill FROM user_skills WHERE user_id = ?", (uid,))}
    return {"job": job[0], "matching": sorted(need & have), "missing": sorted(need - have)}


def missing_skills_for_saved(uid):
    # join + GROUP BY: which skills am I missing most often across jobs I saved?
    with conn() as c:
        return c.execute("""
            SELECT js.skill, COUNT(*) AS n
            FROM interactions i
            JOIN job_skills js ON js.job_id = i.job_id
            WHERE i.user_id = ? AND i.kind = 'saved'
              AND js.skill NOT IN (SELECT skill FROM user_skills WHERE user_id = ?)
            GROUP BY js.skill
            ORDER BY n DESC
        """, (uid, uid)).fetchall()