from fastapi_users import FastAPIUsers

from app.auth.backend import auth_backend
from app.auth.manager import get_user_manager
from app.auth.models import User

fastapi_users = FastAPIUsers[User, int](get_user_manager, [auth_backend])
