
from decimal import Decimal

from app.database import SessionLocal
from app.models import User, Account
from app.auth import hash_password


def seed_database():
    db = SessionLocal()

    demo_users = [
        ("admin", "admin123", "ADMIN"),
        ("manager", "manager123", "BANK_MANAGER"),
        ("teller", "teller123", "TELLER"),
        ("john", "john123", "CUSTOMER"),
        ("auditor", "audit123", "AUDITOR"),
    ]

    try:
        # Create demo users
        for username, password, role in demo_users:
            existing_user = db.query(User).filter(
                User.username == username
            ).first()

            if not existing_user:
                db.add(User(
                    username=username,
                    password=hash_password(password),
                    role=role,
                ))
                print(f"Created user: {username}")
            else:
                print(f"User already exists: {username}")

        db.flush()

        # Create John's bank account
        john = db.query(User).filter(
            User.username == "john"
        ).first()

        existing_account = db.query(Account).filter(
            Account.account_number == "10001"
        ).first()

        if john and not existing_account:
            db.add(Account(
                account_number="10001",
                customer_id=john.id,
                balance=Decimal("50000.00"),
            ))
            print("Created account: 10001")

        db.commit()
        print("Database seeding completed successfully!")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()

