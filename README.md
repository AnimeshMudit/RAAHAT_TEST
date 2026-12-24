# RAAHAT (राहत)

Mental-health support companion: deterministic crisis check, FAISS retrieval over clinical PDFs,
one Groq call, chat history in Supabase. Surfaces: web (React), terminal CLI, Telegram bot.

```
app/core/   safety.py (crisis check) · helplines.py (numbers, one place) · brain.py (chat pipeline)
            · knowledge.py (FAISS RAG) · memory.py (chat history) · auth.py (sign-in)
app/api/    server.py (FastAPI)      app/cli/ · app/bot/
frontend/   Vite + React chat UI (builds into static/)
data/       source PDFs (see DATA_SOURCES.md)              faiss_index/  built vector index
tests/      pytest suite (fully mocked); safety_cases.py lists crisis wording
demo/       fictional patients           docs/  wireframes, api.md (guide for the frontend)
supabase/   database tables and access rules
```

## Setup
Python 3.10/3.11, Node 20+.
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt -c constraints.txt
cp .env.example .env     # set GROQ_API_KEY, SUPABASE_URL, SUPABASE_ANON_KEY, TELEGRAM_TOKEN (HF_TOKEN optional)
cd frontend && npm ci && npm run build && cd ..
```
In the Supabase SQL editor, run each file in `supabase/migrations/` once, in order. Then add each doctor's email:
```sql
insert into private.doctor_emails values ('doctor@example.com');  -- lowercase
```
Everyone else who signs up is a patient and needs an invite code from a doctor.

## Run
```bash
python run_api.py   # web UI + API at http://127.0.0.1:8000
python run_cli.py   # terminal chat
python run_bot.py   # Telegram bot
pytest -q tests     # tests
scripts/test_db.sh  # who-can-see-what tests on a throwaway database (needs Docker)
```

Rebuild the vector index after changing `data/`:
```bash
python -c "from app.core.knowledge import build_vector_store_from_folder; build_vector_store_from_folder('data')"
```

## Safety
The crisis check matches explicit statements only and will miss indirect ones. It is not a
risk-detection tool, and RAAHAT is not ready for real patients. After changing `helplines.py`, update
`frontend/src/helplines.json` to match (a test checks this) and rebuild the frontend.
