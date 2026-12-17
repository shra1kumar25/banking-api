from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routes import router
from app.core.logger import logger

from app.exceptions.custom_exceptions import (
    InsufficientBalanceError,
    AccountNotFoundError,
    InvalidAmountError,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Banking API application starting")
    yield
    logger.info("Banking API application shutting down")


app = FastAPI(lifespan=lifespan)

app.include_router(router)


@app.exception_handler(InsufficientBalanceError)
async def insufficient_balance_handler(
    request: Request, exc: InsufficientBalanceError
):
    logger.warning("Insufficient balance: %s", exc.message)

    return JSONResponse(
        status_code=400,
        content={"detail": exc.message},
    )


@app.exception_handler(AccountNotFoundError)
async def account_not_found_handler(
    request: Request, exc: AccountNotFoundError
):
    logger.error("Account not found: %s", exc.message)

    return JSONResponse(
        status_code=404,
        content={"detail": exc.message},
    )


@app.exception_handler(InvalidAmountError)
async def invalid_amount_handler(
    request: Request, exc: InvalidAmountError
):
    logger.warning("Invalid amount: %s", exc.message)

    return JSONResponse(
        status_code=400,
        content={"detail": exc.message},
    )


@app.get("/")
def home():
    logger.info("Home endpoint accessed")
    return {"message": "Banking API Running"}