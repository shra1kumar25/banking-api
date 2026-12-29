from contextlib import asynccontextmanager
from sqlalchemy.exc import SQLAlchemyError

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routes import router
from app.core.logger import logger

from app.exceptions.custom_exceptions import (
    InsufficientBalanceError,
    AccountNotFoundError,
    InvalidAmountError,
    DatabaseOperationError,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Banking API application starting")
    yield
    logger.info("Banking API application shutting down")


app = FastAPI(lifespan=lifespan)

app.include_router(router)


@app.exception_handler(InsufficientBalanceError)
async def insufficient_balance_handler(request: Request, exc: InsufficientBalanceError):
    logger.warning("Insufficient balance: %s", exc.message)

    return JSONResponse(
        status_code=400,
        content={"detail": exc.message},
    )


@app.exception_handler(AccountNotFoundError)
async def account_not_found_handler(request: Request, exc: AccountNotFoundError):
    logger.error("Account not found: %s", exc.message)

    return JSONResponse(
        status_code=404,
        content={"detail": exc.message},
    )


@app.exception_handler(InvalidAmountError)
async def invalid_amount_handler(request: Request, exc: InvalidAmountError):
    logger.warning("Invalid amount: %s", exc.message)

    return JSONResponse(
        status_code=400,
        content={"detail": exc.message},
    )


@app.get("/")
def home():
    logger.info("Home endpoint accessed")
    return {"message": "Banking API Running"}


@app.exception_handler(DatabaseOperationError)
async def database_operation_handler(request: Request, exc: DatabaseOperationError):
    logger.exception("Database operation failed: %s", exc.message)

    return JSONResponse(
        status_code=500,
        content={"detail": "Database operation failed"},
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
    logger.exception("Database error occurred")

    return JSONResponse(
        status_code=500,
        content={"detail": "A database error occurred"},
    )


@app.exception_handler(Exception)
async def unexpected_exception_handler(request: Request, exc: Exception):
    logger.exception("Unexpected application error")

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error"},
    )
