"""FastAPI entry point. Run: uvicorn app.main:app --reload --port 8011"""

from fastapi import FastAPI

from app.api.routes import router

app = FastAPI(title="Earshot (UC13)", version="0.1.0")
app.include_router(router, prefix="/api")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
