import os
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from app.core import brain, helplines, memory

SESSION_ID = "web"
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static")

app = FastAPI(title="RAAHAT")


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/helplines")
def get_helplines():
    return {"helplines": helplines.HELPLINES, "emergency": helplines.EMERGENCY_NUMBER}


@app.get("/api/history")
def get_history():
    try:
        return {"messages": memory.fetch_history(SESSION_ID, limit=100)}
    except Exception as e:
        brain.log_failure("Loading history", e)
        raise HTTPException(503, "History is unavailable right now.") from None


@app.post("/api/chat")
def chat(req: ChatRequest):
    result = brain.chat(SESSION_ID, req.message)
    return {"response": result["response"], "is_crisis": result["is_crisis"]}


@app.delete("/api/history")
def delete_history():
    try:
        memory.clear_history(SESSION_ID)
    except Exception as e:
        brain.log_failure("Clearing history", e)
        raise HTTPException(503, "History could not be deleted.") from None
    return {"status": "cleared"}


if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))
