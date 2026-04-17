from fastapi import FastAPI

from app.auth.backend import auth_backend
from app.auth.router import fastapi_users
from app.auth.schemas import UserCreate, UserRead, UserUpdate

app = FastAPI(title="Quoter", version="0.1.0")

# Auth routes
app.include_router(
    fastapi_users.get_auth_router(auth_backend),
    prefix="/auth/jwt",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/auth",
    tags=["auth"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
