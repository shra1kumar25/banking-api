
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.models import users, accounts, transactions
from app.auth import (
    create_token,
    get_current_user,
    verify_password,
    hash_password,
)
from app.core.logger import logger, transaction_logger

from app.exceptions.custom_exceptions import (
    InsufficientBalanceError,
    AccountNotFoundError,
    InvalidAmountError,
)

router = APIRouter()


# ---------------- REQUEST MODELS ----------------

class LoginRequest(BaseModel):
    username: str
    password: str


class DepositRequest(BaseModel):
    account_number: str
    amount: float


class UserCreateRequest(BaseModel):
    username: str
    password: str
    role: str


# ---------------- ROLE CHECKS ----------------

def admin_required(user=Depends(get_current_user)):
    if user["role"] != "ADMIN":
        logger.warning("Admin access denied | User: %s", user["username"])
        raise HTTPException(status_code=403, detail="Admin Access Required")
    return user


def manager_required(user=Depends(get_current_user)):
    if user["role"] != "BANK_MANAGER":
        logger.warning("Manager access denied | User: %s", user["username"])
        raise HTTPException(status_code=403, detail="Manager Access Required")
    return user


def customer_required(user=Depends(get_current_user)):
    if user["role"] != "CUSTOMER":
        logger.warning("Customer access denied | User: %s", user["username"])
        raise HTTPException(status_code=403, detail="Customer Access Required")
    return user


def teller_required(user=Depends(get_current_user)):
    if user["role"] not in ["BANK_MANAGER", "TELLER"]:
        logger.warning("Transaction access denied | User: %s", user["username"])
        raise HTTPException(status_code=403, detail="Transaction Access Denied")
    return user


def transaction_required(user=Depends(get_current_user)):
    if user["role"] not in ["BANK_MANAGER", "TELLER"]:
        logger.warning("Transaction access denied | User: %s", user["username"])
        raise HTTPException(status_code=403, detail="Transaction Access Denied")
    return user


def auditor_required(user=Depends(get_current_user)):
    if user["role"] != "AUDITOR":
        logger.warning("Auditor access denied | User: %s", user["username"])
        raise HTTPException(status_code=403, detail="Auditor Access Required")
    return user


# ---------------- LOGIN ----------------

@router.post("/login")
def login(data: LoginRequest):
    logger.info("Login attempt | Username: %s", data.username)

    for user in users:
        if user["username"] == data.username:
            if verify_password(data.password, user["password"]):
                token = create_token(user)

                logger.info(
                    "Login successful | User: %s | Role: %s",
                    user["username"],
                    user["role"],
                )

                return {"access_token": token}

            break

    logger.warning("Login failed | Username: %s", data.username)
    raise HTTPException(status_code=401, detail="Invalid Credentials")


# ---------------- USER MANAGEMENT ----------------

@router.get("/users")
def get_users(user=Depends(admin_required)):
    logger.info("Admin accessed user list | User: %s", user["username"])

    return [
        {
            "id": u["id"],
            "username": u["username"],
            "role": u["role"],
        }
        for u in users
    ]


@router.post("/users")
def create_user(data: UserCreateRequest, user=Depends(admin_required)):

    for existing_user in users:
        if existing_user["username"] == data.username:
            raise HTTPException(
                status_code=409,
                detail="Username Already Exists",
            )

    new_user = {
        "id": max((u["id"] for u in users), default=0) + 1,
        "username": data.username,
        "password": hash_password(data.password),
        "role": data.role,
    }

    users.append(new_user)

    logger.info(
        "User created | Username: %s | Role: %s | Created by: %s",
        data.username,
        data.role,
        user["username"],
    )

    return {"message": "User Created Successfully"}


# ---------------- ACCOUNTS ----------------

@router.get("/accounts")
def get_accounts(user=Depends(manager_required)):
    logger.info("Accounts accessed | User: %s", user["username"])
    return accounts


@router.get("/my-account")
def get_my_account(user=Depends(customer_required)):

    for account in accounts:
        if account["customer"] == user["username"]:
            logger.info(
                "Customer accessed account | User: %s",
                user["username"],
            )
            return account

    raise AccountNotFoundError()


# ---------------- DEPOSIT ----------------

@router.post("/deposit")
def deposit(data: DepositRequest, user=Depends(teller_required)):

    logger.info(
        "Deposit initiated | User: %s | Account: %s",
        user["username"],
        data.account_number,
    )

    if data.amount <= 0:
        raise InvalidAmountError()

    for account in accounts:
        if account["account_number"] == data.account_number:

            account["balance"] += data.amount

            transactions.append({
                "account_number": data.account_number,
                "type": "DEPOSIT",
                "amount": data.amount,
                "performed_by": user["username"],
            })

            logger.info(
                "Deposit successful | User: %s | Account: %s",
                user["username"],
                data.account_number,
            )

            transaction_logger.info(
                "DEPOSIT SUCCESS | User: %s | Account: %s | "
                "Amount: %.2f | Balance: %.2f",
                user["username"],
                data.account_number,
                data.amount,
                account["balance"],
            )

            return {
                "message": "Deposit Successful",
                "new_balance": account["balance"],
            }

    raise AccountNotFoundError()


# ---------------- WITHDRAWAL ----------------

@router.post("/withdraw")
def withdraw(data: DepositRequest, user=Depends(teller_required)):

    logger.info(
        "Withdrawal initiated | User: %s | Account: %s",
        user["username"],
        data.account_number,
    )

    if data.amount <= 0:
        raise InvalidAmountError()

    for account in accounts:
        if account["account_number"] == data.account_number:

            if account["balance"] < data.amount:
                logger.warning(
                    "Insufficient balance | User: %s | Account: %s | "
                    "Requested: %.2f | Available: %.2f",
                    user["username"],
                    data.account_number,
                    data.amount,
                    account["balance"],
                )

                raise InsufficientBalanceError()

            account["balance"] -= data.amount

            transactions.append({
                "account_number": data.account_number,
                "type": "WITHDRAWAL",
                "amount": data.amount,
                "performed_by": user["username"],
            })

            logger.info(
                "Withdrawal successful | User: %s | Account: %s",
                user["username"],
                data.account_number,
            )

            transaction_logger.info(
                "WITHDRAWAL SUCCESS | User: %s | Account: %s | "
                "Amount: %.2f | Balance: %.2f",
                user["username"],
                data.account_number,
                data.amount,
                account["balance"],
            )

            return {
                "message": "Withdrawal Successful",
                "new_balance": account["balance"],
            }

    raise AccountNotFoundError()


# ---------------- TRANSACTION HISTORY ----------------

@router.get("/transactions")
def get_transactions(user=Depends(auditor_required)):

    logger.info(
        "Transaction history accessed | Auditor: %s",
        user["username"],
    )

    return transactions
