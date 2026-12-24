from fastapi import Request

from app.config import settings
from app.core.errors import ForbiddenError, UnauthorizedError


def get_optional_user(request: Request) -> dict | None:
    return getattr(request.state, 'user', None)


def require_user(request: Request) -> dict:
    user = get_optional_user(request)
    if user:
        return user
    if settings.auth_mode == 'required':
        raise UnauthorizedError('请先登录')
    return dict(id=0, username='__anonymous__', role='user', email='')


def require_admin(request: Request) -> dict:
    user = get_optional_user(request)
    if not user:
        raise UnauthorizedError('请先登录运营者账号')
    if user.get('role') != 'admin':
        raise ForbiddenError('该操作仅限运营者账号')
    return user


def require_kb_admin(request: Request):
    # Single-user installations historically allow anonymous KB maintenance.
    if settings.auth_mode == 'required':
        return require_admin(request)
    return get_optional_user(request)
