def withdraw(balance, amount):

    try:
        amount = float(amount)

        if amount <= 0:
            raise ValueError("Amount must be positive")

        if amount > balance:
            raise ValueError("Insufficient balance")

        balance -= amount

        print("Withdrawal successful!")
        print("Remaining balance:", balance)

    except ValueError as error:
        print("Transaction failed:", error)

    finally:
        print("Transaction process completed")


withdraw(50000, "10000")
withdraw(50000, "-500")
withdraw(50000, "invalid")
withdraw(50000, "60000")