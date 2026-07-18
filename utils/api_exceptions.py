class ApiError(Exception):
    def __init__(self, message: str, status_code: int | None = None, api_name: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.api_name = api_name

    def __str__(self) -> str:
        prefix = f"[{self.api_name}] " if self.api_name else ""
        suffix = f" (Status: {self.status_code})" if self.status_code else ""
        return f"{prefix}{self.message}{suffix}"