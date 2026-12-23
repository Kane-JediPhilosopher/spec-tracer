class Download:
    """State kept as bare string literals."""

    def __init__(self, url) -> None:
        self.url = url
        self.status = "idle"

    def start(self) -> None:
        if self.status != "idle":
            raise RuntimeError("already started")
        self.status = "running"

    def finish(self, ok) -> None:
        if self.status == "running":
            if ok:
                self.status = "done"
            else:
                self.status = "failed"

    def retry(self) -> None:
        if self.status == "failed":
            self.status = "idle"
