"""Expected business errors. Services raise these; app/main.py maps them to HTTP responses."""


class ServiceError(Exception):
    """Base class. The message is always safe to show to users."""
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFound(ServiceError):
    status_code = 404


class Conflict(ServiceError):
    """The request is valid but not allowed in the ticket's current state."""
    status_code = 409


class Invalid(ServiceError):
    status_code = 422


class RateLimited(ServiceError):
    status_code = 429


class Unavailable(ServiceError):
    status_code = 503
