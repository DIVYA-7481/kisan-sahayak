"""Domain errors shared by mock and real implementations."""


class ResourceNotFound(Exception):
    """Raised when a requested entity (crop, source, doc...) does not exist. Mapped to HTTP 404."""
