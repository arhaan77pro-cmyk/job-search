# Job Search: hybrid retrieval, an eval harness and a career agent

Live demo: <your Streamlit URL>

Search over 4,000 LinkedIn postings with three modes: BM25, embeddings (all-MiniLM-L6-v2) and hybrid (reciprocal rank fusion). A small career agent sits on top, with tool calling, validated JSON actions and per-user profiles stored in SQL.

## Results (35 hand-labeled queries)

| mode | MRR | Recall@10 | Precision@10 |
|---|---|---|---|
| bm25 | 0.861 | 0.540 | 0.711 |
| vector | 0.874 | 0.615 | 0.763 |
| hybrid | 0.900 | 0.602 | 0.760 |

- On 25 keyword-style queries, all three modes tie (recall@10 about 0.61).
- On 10 descriptive queries ("protect company systems from hackers"), BM25 drops to about 0.37 recall@10 versus about 0.63 for embeddings. Hybrid sits in between and is never catastrophic.
- Hybrid has the best MRR. Vector is slightly ahead on recall. Differences under 0.03 are not significant at this sample size.

## Schema

`companies`, `jobs` (with a `status` column so expired postings drop out of search), `job_skills`, `users`, `user_skills` and `interactions` (saved, rejected, viewed). Indexes cover `jobs(status, experience_level)`, `job_skills(skill)` and `interactions(user_id, kind)`.

Example query, "which skills am I missing most across the jobs I saved": a join, a subquery and `GROUP BY` (`db.missing_skills_for_saved`).

Moving storage from a flat table to this schema left the eval numbers unchanged.

## Agent

Tools: `search_jobs`, `skill_gap`, `update_profile`, `mark_job`. Every model reply is validated with Pydantic and retried once if invalid. In one test session, 1 of 8 model replies was invalid and the retry caught it. LLM calls retry with backoff on 429 and 5xx errors.

## Failure cases found and fixed

- **Retrieval:** "work with large language models" pulled in Speech Language Pathologist jobs through the keyword "language" in BM25. "protect company systems from hackers" returned alarm technicians.
- **Agent claimed an action it never took:** asked to save a job, it said "Got it!" without calling `mark_job`, then guessed job ids because the history held no tool results. Fixes: a `LAST SEARCH RESULTS` note in the prompt, id validation inside `mark_job`, and a guard that forces the tool call or admits that nothing changed.

## Limitations

- Labels are pooled from the top 10 of all three modes, so recall is relative to that pool.
- 35 queries, one labeler, judged mainly on job title.
- The index is a static 4,000-job sample. Expiry is modelled with `status`, but there is no live ingestion yet.

## Run locally

    pip install -r requirements.txt
    python prep.py && python embed.py && python migrate.py
    python eval.py
    python -m streamlit run app.py

## Next steps

Cross-encoder reranking, incremental indexing for a changing jobs feed, LLM query rewriting for vague queries, LLM-as-judge evals for agent replies.