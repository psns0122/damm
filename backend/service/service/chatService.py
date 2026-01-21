from typing import Protocol


class ChatService(Protocol):

    async def ask(self, session_id: str, question: str) -> str: pass
    def rebuild(self) -> None: pass
    def list_sources(self) -> list[str]: pass