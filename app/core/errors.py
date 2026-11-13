class AssessmentError(ValueError):
    """Business failure translated to HTTP by the route boundary."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class DevelopmentError(ValueError):
    """Activity, recommendation or progress failure translated at the HTTP boundary."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code
