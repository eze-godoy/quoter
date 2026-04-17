from fastapi_users.authentication import AuthenticationBackend, CookieTransport, JWTStrategy

from app.config import settings

cookie_transport = CookieTransport(
    cookie_name="quoter_auth",
    cookie_max_age=7 * 24 * 3600,  # 7 days
    cookie_httponly=True,
    cookie_secure=True,
    cookie_samesite="lax",
)


def get_jwt_strategy() -> JWTStrategy:
    return JWTStrategy(secret=settings.app_secret, lifetime_seconds=7 * 24 * 3600)


auth_backend = AuthenticationBackend(
    name="jwt",
    transport=cookie_transport,
    get_strategy=get_jwt_strategy,
)
