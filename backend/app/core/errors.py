from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, IntegrityError
from starlette.exceptions import HTTPException


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def not_found(what: str) -> AppError:
    return AppError(404, "not_found", f"{what} was not found.")


def _body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def handle_framework_error(_: Request, exc: HTTPException):
        """Unknown addresses and unreadable requests, in the same shape as every other error."""
        code = {400: "bad_request", 404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return JSONResponse(_body(code, str(exc.detail)), exc.status_code, headers=exc.headers)

    @app.exception_handler(DBAPIError)
    async def handle_database_error(_: Request, exc: DBAPIError):
        # Class 22 means a value the database cannot store, such as text with a null character.
        if str(getattr(exc.orig, "sqlstate", None) or "").startswith("22"):
            return JSONResponse(_body("bad_value", "The request has a character or value that cannot be stored."), 422)
        raise exc

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError):
        return JSONResponse(_body(exc.code, exc.message), status_code=exc.status)

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(_: Request, exc: IntegrityError):
        return JSONResponse(
            _body("conflict", "That name is already taken, or this item is still used by something else."),
            status_code=409,
        )
