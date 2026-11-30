import os
import sqlite3
import pandas as pd
from db import DB, skills_in

SCHEMA = """
CREATE TABLE companies (
  id INTEGER PRIMARY KEY,
  name TEXT UNIQUE NOT NULL
);
CREATE TABLE jobs (
  id INTEGER PRIMARY KEY,
  company_id INTEGER NOT NULL REFERENCES companies(id),
  title TEXT NOT NULL,
  description TEXT,
  location TEXT,
  experience_level TEXT,
  work_type TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  posted_at TEXT
);
CREATE TABLE job_skills (
  job_id INTEGER NOT NULL REFERENCES jobs(id),
  skill TEXT NOT NULL,
  PRIMARY KEY (job_id, skill)
);
CREATE TABLE users (
  id INTEGER PRIMARY KEY,
  target_role TEXT NOT NULL DEFAULT ''
);
CREATE TABLE user_skills (
  user_id INTEGER NOT NULL REFERENCES users(id),
  skill TEXT NOT NULL,
  PRIMARY KEY (user_id, skill)
);
CREATE TABLE interactions (
  user_id INTEGER NOT NULL REFERENCES users(id),
  job_id INTEGER NOT NULL REFERENCES jobs(id),
  kind TEXT NOT NULL CHECK (kind IN ('saved', 'rejected', 'viewed')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_jobs_status ON jobs(status, experience_level);
CREATE INDEX idx_job_skills_skill ON job_skills(skill);
CREATE INDEX idx_interactions_user ON interactions(user_id, kind);
"""

src = pd.read_sql("SELECT * FROM jobs ORDER BY id", sqlite3.connect("data/jobs.db")).fillna("")

if os.path.exists(DB):
    os.remove(DB)
con = sqlite3.connect(DB)
con.executescript(SCHEMA)

con.executemany("INSERT INTO companies(name) VALUES (?)",
                [(n,) for n in sorted(src["company_name"].unique())])
cid = dict(con.execute("SELECT name, id FROM companies"))

for r in src.to_dict("records"):
    con.execute(
        "INSERT INTO jobs(id, company_id, title, description, location, experience_level, work_type)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (int(r["id"]), cid[r["company_name"]], r["title"], r["description"], r["location"],
         r.get("formatted_experience_level", ""), r.get("work_type", "")))
    con.executemany("INSERT INTO job_skills(job_id, skill) VALUES (?, ?)",
                    [(int(r["id"]), s) for s in sorted(skills_in(r["text"]))])

con.execute("INSERT INTO users(id, target_role) VALUES (1, '')")
con.commit()

for t in ("companies", "jobs", "job_skills", "users"):
    print(t, con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])