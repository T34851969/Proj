from uuid import uuid4

from fastapi import Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders


class AppError(Exception):
    def __init__(self, status_code: int, code: str, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail


class BadRequestError(AppError):
    def __init__(self, detail: str, code: str = "BAD_REQUEST"):
        super().__init__(400, code, detail)


class UnauthorizedError(AppError):
    def __init__(self, detail: str, code: str = "UNAUTHORIZED"):
        super().__init__(401, code, detail)


class ForbiddenError(AppError):
    def __init__(self, detail: str, code: str = "FORBIDDEN"):
        super().__init__(403, code, detail)


class NotFoundError(AppError):
    def __init__(self, detail: str, code: str = "NOT_FOUND"):
        super().__init__(404, code, detail)


class UpstreamLlmError(AppError):
    def __init__(self, detail: str, code: str = "UPSTREAM_LLM"):
        super().__init__(502, code, detail)


class UpstreamTimeoutError(AppError):
    def __init__(self, detail: str, code: str = "UPSTREAM_TIMEOUT"):
        super().__init__(504, code, detail)


class RequestIDMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        request_id = uuid4().hex
        scope.setdefault('state', {})['request_id'] = request_id

        async def send_with_id(message):
            if message['type'] == 'http.response.start':
                MutableHeaders(scope=message)['X-Request-ID'] = request_id
            await send(message)

        await self.app(scope, receive, send_with_id)


def register_exception_handlers(app):
    @app.exception_handler(AppError)
    async def handle_error(request: Request, exc: AppError):
        return JSONResponse(dict(detail=exc.detail, code=exc.code,
                                 requestId=request.state.request_id), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation(request, exc):
        if request.url.path.startswith('/api/v1/'):
            error = exc.errors()[0]
            field = '.'.join(map(str, error['loc']))
            return await handle_error(request, AppError(422, 'INVALID_INPUT', f"{field} {error['msg']}"))
        return await request_validation_exception_handler(request, exc)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        if request.url.path.startswith('/api/v1/'):
            response = await handle_error(request, AppError(exc.status_code, f'HTTP_{exc.status_code}', str(exc.detail)))
            response.headers.update(exc.headers or {})
            return response
        return await http_exception_handler(request, exc)
