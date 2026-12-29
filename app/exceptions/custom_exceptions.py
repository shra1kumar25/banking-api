class InsufficientBalanceError(Exception):
    def __init__(self, message="Insufficient Funds"):
        self.message = message
        super().__init__(self.message)


class AccountNotFoundError(Exception):
    def __init__(self, message="Account Not Found"):
        self.message = message
        super().__init__(self.message)


class InvalidAmountError(Exception):
    def __init__(self, message="Amount must be greater than zero"):
        self.message = message
        super().__init__(self.message)


class DatabaseOperationError(Exception):
    def __init__(self, message="Database operation failed"):
        self.message = message
        super().__init__(self.message)
