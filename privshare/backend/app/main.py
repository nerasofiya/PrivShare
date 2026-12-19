from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.db import get_db_connection
from app.routers import auth, dp, mask, metrics, profile, upload, wizard

app = FastAPI(title="PrivShare API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(profile.router)
app.include_router(mask.router)
app.include_router(metrics.router)
app.include_router(dp.router)
app.include_router(wizard.router)


@app.get("/health")
def health_check():
    conn = get_db_connection()
    conn.close()
    return {"status": "ok", "database": "privshare_db"}
