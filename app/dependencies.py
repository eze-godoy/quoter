from app.auth.models import User
from app.auth.router import fastapi_users

current_active_user = fastapi_users.current_user(active=True)
current_optional_user = fastapi_users.current_user(active=True, optional=True)
current_superuser = fastapi_users.current_user(active=True, superuser=True)

# Re-export get_session for convenience
from app.db import get_session  # noqa: E402, F401
