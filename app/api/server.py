import logging
import os

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.core import brain, memory

logger = logging.getLogger(__name__)

SESSION_ID = "web"
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "static")

app = FastAPI(title="RAAHAT")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/history")
def get_history():
    return {"messages": memory.fetch_history(SESSION_ID, limit=100)}


@app.post("/api/chat")
def chat(req: ChatRequest):
    result = brain.chat(SESSION_ID, req.message.strip())
    return {"response": result["response"], "is_crisis": result["is_crisis"]}


@app.delete("/api/history")
def delete_history():
    memory.clear_history(SESSION_ID)
    return {"status": "cleared"}


if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))
