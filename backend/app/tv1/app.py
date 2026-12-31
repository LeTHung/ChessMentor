"""Standalone FastAPI app for TV1 (Learner, Assessment A/B, and Progress)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db import init_db
from .routes import (
    ApiError,
    error_response,
    standalone_assessment_rec_router,
    standalone_attempt_router,
    standalone_sessions_router,
    tv1_learners_router,
)


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db()
        yield

    app = FastAPI(title="ChessMentor TV1 API", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:4173",
            "http://localhost:4173",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "X-Device-Token",
            "X-Profile-Token",
            "Content-Type",
            "Idempotency-Key",
        ],
    )

    @app.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return error_response(exc)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Dữ liệu đầu vào không hợp lệ.",
                    "request_id": str(uuid4()),
                    "details": {"issues": [e.get("msg", "") for e in exc.errors()]},
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Lỗi hệ thống nội bộ.",
                    "request_id": str(uuid4()),
                    "details": {},
                }
            },
        )

    app.include_router(tv1_learners_router)
    app.include_router(standalone_assessment_rec_router)
    app.include_router(standalone_sessions_router)
    app.include_router(standalone_attempt_router)
    return app


app = create_app()
