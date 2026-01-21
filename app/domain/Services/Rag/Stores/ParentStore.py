from __future__ import annotations

import json
import os


class ParentStore:
    """
    parent 원문 저장소(단일 진실).
    - JSON 파일 기반(Thin Slice)
    """

    def __init__(self, path: str):
        self._path = path
        self._data: dict = self._load()

    def _load(self) -> dict:
        if not os.path.exists(self._path):
            return {}
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def save(self) -> None:
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def getParent(self, docId: str, parentId: str) -> dict | None:
        return (self._data.get(docId) or {}).get(parentId)

    def putParent(self, docId: str, parentId: str, record: dict) -> None:
        self._data.setdefault(docId, {})
        self._data[docId][parentId] = record
