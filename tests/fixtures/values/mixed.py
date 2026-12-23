LOST = "lost"


class Parcel:
    """Guards written with ==, !=, in, is not and not in; one value spelled both as a constant and as its literal."""

    stage = "packed"

    def send(self) -> None:
        if self.stage == "packed":
            self.stage = "sent"

    def arrive(self) -> None:
        if self.stage != "sent":
            raise ValueError("not on its way")
        self.stage = "arrived"

    def lose(self) -> None:
        if self.stage in ("sent", "arrived"):
            self.stage = LOST

    def find(self) -> None:
        if self.stage is not LOST:
            return
        self.stage = "sent"

    def give_back(self) -> None:
        if self.stage not in ("packed", "lost", "returned"):
            self.stage = "returned"

    def is_lost(self) -> bool:
        return self.stage is LOST
