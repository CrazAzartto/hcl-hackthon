"""Uniform error shape (ARCHITECTURE.md §6): Owner: Monika (Member 1 – Backend & System Integration).
{"error": {"code": "...", "message": "...", "details": [...]}}
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("policylens")

_CODE_BY_STATUS = {
    400: "VALIDATION_ERROR",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    501: "NOT_IMPLEMENTED",
}


class ApiError(Exception):
    """Raise anywhere: ApiError(404, "NOT_FOUND", "document not found")."""

    def __init__(self, status: int, code: str, message: str, details: list | None = None):
        self.status, self.code, self.message, self.details = status, code, message, details or []
        super().__init__(message)


def NotFound(what: str = "resource") -> ApiError:
    return ApiError(404, "NOT_FOUND", f"{what} not found")


def Forbidden(message: str = "you do not have access to this resource") -> ApiError:
    return ApiError(403, "FORBIDDEN", message)


def _body(code: str, message: str, details: list | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or []}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(_body(exc.code, exc.message, exc.details), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"][1:]) or None, "issue": e["msg"]} for e in exc.errors()]
        first = details[0] if details else {"field": None, "issue": "invalid request"}
        message = f"{first['field']}: {first['issue']}" if first["field"] else first["issue"]
        return JSONResponse(_body("VALIDATION_ERROR", message, details), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = _CODE_BY_STATUS.get(exc.status_code, "INTERNAL")
        return JSONResponse(_body(code, str(exc.detail)), status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.exception("unhandled error")
        return JSONResponse(_body("INTERNAL", "internal server error"), status_code=500)
