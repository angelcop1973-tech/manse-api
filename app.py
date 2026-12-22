import os
from fastapi import FastAPI, Header, HTTPException

app = FastAPI(title="manse-api")

API_KEYS = {k.strip() for k in os.getenv("MANSE_API_KEYS", "").split(",") if k.strip()}


@app.get("/")
def root():
    return {"status": "ok", "service": "manse-api"}


@app.get("/health")
def health():
    return {"status": "ok"}
