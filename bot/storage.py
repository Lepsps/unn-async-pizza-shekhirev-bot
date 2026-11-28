from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class OrderDraft:
    pizza: str | None = None
    size: str | None = None


class OrderStorage(Protocol):
    def get(self, user_id: int) -> OrderDraft | None: ...

    def save(self, user_id: int, draft: OrderDraft) -> None: ...

    def remove(self, user_id: int) -> None: ...
