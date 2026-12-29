
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.models import User, Account, Transaction
from app.database import get_db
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
    DatabaseOperationError,
)

router = APIRouter()


# ---------------- TRANSACTION COMMIT WITH ROLLBACK ----------------

def commit_with_rollback(db: Session):
    try:
        db.commit()

    except SQLAlchemyError as exc:
        logger.exception("Database commit failed")

        try:
            db.rollback()
        except SQLAlchemyError:
            logger.exception("Database rollback failed")

        raise DatabaseOperationError(
            "Database transaction failed"
        ) from exc


# ---------------- REQUEST MODELS ----------------

class LoginRequest(BaseModel):
    username: str
    password: str


class DepositRequest(BaseModel):
    account_number: str
    amount: Decimal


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
def login(data: LoginRequest, db: Session = Depends(get_db)):
    logger.info("Login attempt | Username: %s", data.username)

    user = db.query(User).filter(
        User.username == data.username
    ).first()

    if user and verify_password(data.password, user.password):
        token = create_token({
            "username": user.username,
            "role": user.role,
        })

        logger.info(
            "Login successful | User: %s | Role: %s",
            user.username,
            user.role,
        )

        return {"access_token": token}

    logger.warning("Login failed | Username: %s", data.username)
    raise HTTPException(status_code=401, detail="Invalid Credentials")


# ---------------- USER MANAGEMENT ----------------

@router.get("/users")
def get_users(
    user=Depends(admin_required),
    db: Session = Depends(get_db),
):
    logger.info("Admin accessed user list | User: %s", user["username"])

    users = db.query(User).all()

    return [
        {
            "id": u.id,
            "username": u.username,
            "role": u.role,
        }
        for u in users
    ]


@router.post("/users")
def create_user(
    data: UserCreateRequest,
    user=Depends(admin_required),
    db: Session = Depends(get_db),
):
    existing_user = db.query(User).filter(
        User.username == data.username
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Username Already Exists",
        )

    new_user = User(
        username=data.username,
        password=hash_password(data.password),
        role=data.role,
    )

    db.add(new_user)
    commit_with_rollback(db)
    db.refresh(new_user)

    logger.info(
        "User created | Username: %s | Role: %s | Created by: %s",
        data.username,
        data.role,
        user["username"],
    )

    return {"message": "User Created Successfully"}


# ---------------- ACCOUNTS ----------------

@router.get("/accounts")
def get_accounts(
    user=Depends(manager_required),
    db: Session = Depends(get_db),
):
    logger.info("Accounts accessed | User: %s", user["username"])

    accounts = (
        db.query(Account, User.username)
        .join(User, Account.customer_id == User.id)
        .all()
    )

    return [
        {
            "account_number": account.account_number,
            "customer": username,
            "balance": account.balance,
        }
        for account, username in accounts
    ]


@router.get("/my-account")
def get_my_account(
    user=Depends(customer_required),
    db: Session = Depends(get_db),
):
    account = (
        db.query(Account)
        .join(User, Account.customer_id == User.id)
        .filter(User.username == user["username"])
        .first()
    )

    if not account:
        raise AccountNotFoundError()

    logger.info(
        "Customer accessed account | User: %s",
        user["username"],
    )

    return {
        "account_number": account.account_number,
        "customer": user["username"],
        "balance": account.balance,
    }


# ---------------- DEPOSIT ----------------

@router.post("/deposit")
def deposit(
    data: DepositRequest,
    user=Depends(teller_required),
    db: Session = Depends(get_db),
):
    logger.info(
        "Deposit initiated | User: %s | Account: %s",
        user["username"],
        data.account_number,
    )

    if not data.amount.is_finite() or data.amount <= 0:
        raise InvalidAmountError()

    account = db.query(Account).filter(
        Account.account_number == data.account_number
    ).with_for_update().first()

    if not account:
        raise AccountNotFoundError()

    account.balance += data.amount

    transaction = Transaction(
        account_id=account.id,
        type="DEPOSIT",
        amount=data.amount,
        performed_by=user["username"],
    )

    db.add(transaction)
    commit_with_rollback(db)
    db.refresh(account)

    logger.info(
        "Deposit successful | User: %s | Account: %s",
        user["username"],
        data.account_number,
    )

    transaction_logger.info(
        "DEPOSIT SUCCESS | User: %s | Account: %s | Amount: %.2f | Balance: %.2f",
        user["username"],
        data.account_number,
        data.amount,
        account.balance,
    )

    return {
        "message": "Deposit Successful",
        "new_balance": account.balance,
    }


# ---------------- WITHDRAWAL ----------------

@router.post("/withdraw")
def withdraw(
    data: DepositRequest,
    user=Depends(teller_required),
    db: Session = Depends(get_db),
):
    logger.info(
        "Withdrawal initiated | User: %s | Account: %s",
        user["username"],
        data.account_number,
    )

    if not data.amount.is_finite() or data.amount <= 0:
        raise InvalidAmountError()

    account = db.query(Account).filter(
        Account.account_number == data.account_number
    ).with_for_update().first()

    if not account:
        raise AccountNotFoundError()

    if account.balance < data.amount:
        logger.warning(
            "Insufficient balance | User: %s | Account: %s",
            user["username"],
            data.account_number,
        )
        raise InsufficientBalanceError()

    account.balance -= data.amount

    transaction = Transaction(
        account_id=account.id,
        type="WITHDRAWAL",
        amount=data.amount,
        performed_by=user["username"],
    )

    db.add(transaction)
    commit_with_rollback(db)
    db.refresh(account)

    logger.info(
        "Withdrawal successful | User: %s | Account: %s",
        user["username"],
        data.account_number,
    )

    transaction_logger.info(
        "WITHDRAWAL SUCCESS | User: %s | Account: %s | Amount: %.2f | Balance: %.2f",
        user["username"],
        data.account_number,
        data.amount,
        account.balance,
    )

    return {
        "message": "Withdrawal Successful",
        "new_balance": account.balance,
    }


# ---------------- TRANSACTION HISTORY ----------------

@router.get("/transactions")
def get_transactions(
    user=Depends(auditor_required),
    db: Session = Depends(get_db),
):
    logger.info(
        "Transaction history accessed | Auditor: %s",
        user["username"],
    )

    transactions = (
        db.query(Transaction, Account.account_number)
        .join(Account, Transaction.account_id == Account.id)
        .order_by(Transaction.created_at.desc())
        .all()
    )

    return [
        {
            "account_number": account_number,
            "type": transaction.type,
            "amount": transaction.amount,
            "performed_by": transaction.performed_by,
            "created_at": transaction.created_at,
        }
        for transaction, account_number in transactions
    ]
