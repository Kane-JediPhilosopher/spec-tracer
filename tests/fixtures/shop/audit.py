class AuditLog:
    def __init__(self) -> None:
        self.entries: list[str] = []

    def record(self, message: str) -> None:
        self.entries.append(message)
