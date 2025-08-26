from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from sqlmodel import Session
from .db import create_db_and_tables, engine
from .seed import seed
from .routers.command import router as command_router
from .routers.player import router as player_router
from .routers.ai import router as ai_router
from admin import setup_admin
import os

app = FastAPI(title="Chronicles of Aethel — AI RPG", version="2.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_headers=["*"],
    allow_methods=["*"],
)
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SESSION_SECRET", "dev_secret"))

@app.on_event("startup")
def on_startup():
    create_db_and_tables()
    with Session(engine) as s:
        seed(s)
    setup_admin(app)

app.include_router(command_router)
app.include_router(player_router)
app.include_router(ai_router)