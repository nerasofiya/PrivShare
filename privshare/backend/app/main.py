# app/main.py
from fastapi import FastAPI
from app.core.db import get_db_connection
from app.routers import auth, upload

app = FastAPI(title="PrivShare API", version="0.1.0")
app.include_router(auth.router)
app.include_router(upload.router)


@app.get("/health")
def health_check():
    conn = get_db_connection()
    conn.close()
    return {"status": "ok", "database": "privshare_db"}


from fastapi import FastAPI
from app.core.db import get_db_connection
from app.routers import auth, profile, upload

app = FastAPI(title="PrivShare API", version="0.1.0")
app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(profile.router)


@app.get("/health")
def health_check():
    conn = get_db_connection()
    conn.close()
    return {"status": "ok", "database": "privshare_db"}

from fastapi import FastAPI
from app.core.db import get_db_connection
from app.routers import auth, mask, profile, upload

app = FastAPI(title="PrivShare API", version="0.1.0")
app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(profile.router)
app.include_router(mask.router)


@app.get("/health")
def health_check():
    conn = get_db_connection()
    conn.close()
    return {"status": "ok", "database": "privshare_db"}
from fastapi import FastAPI
from app.core.db import get_db_connection
from app.routers import auth, dp, mask, metrics, profile, upload

app = FastAPI(title="PrivShare API", version="0.1.0")
app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(profile.router)
app.include_router(mask.router)
app.include_router(metrics.router)
app.include_router(dp.router)


@app.get("/health")
def health_check():
    conn = get_db_connection()
    conn.close()
    return {"status": "ok", "database": "privshare_db"}
