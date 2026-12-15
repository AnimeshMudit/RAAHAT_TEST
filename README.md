# RAAHAT (राहत)

Mental-health support companion: deterministic crisis check, FAISS retrieval over clinical PDFs,
one Groq call, chat history in Supabase. Surfaces: web (React), terminal CLI, Telegram bot.

```
app/core/   brain.py (chat pipeline) · knowledge.py (FAISS RAG) · memory.py (Supabase history)
app/api/    server.py (FastAPI)      app/cli/ · app/bot/
frontend/   Vite + React chat UI (builds into static/)
data/       source PDFs              faiss_index/  built vector index
tests/      pytest suite (fully mocked)
```

## Setup
Python 3.10/3.11, Node 20+.
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt -c constraints.txt
cp .env.example .env     # set GROQ_API_KEY, SUPABASE_URL, SUPABASE_KEY, TELEGRAM_TOKEN (HF_TOKEN optional)
cd frontend && npm ci && npm run build && cd ..
```
Supabase needs `users` and `messages` tables (`messages.user_id` → `users.id`).

## Run
```bash
python run_api.py   # web UI + API at http://127.0.0.1:8000
python run_cli.py   # terminal chat
python run_bot.py   # Telegram bot
pytest -q tests     # tests
```

Rebuild the vector index after changing `data/`:
```bash
python -c "from app.core.knowledge import build_vector_store_from_folder; build_vector_store_from_folder('data')"
```
