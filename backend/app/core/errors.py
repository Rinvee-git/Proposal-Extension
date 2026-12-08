from typing import NoReturn

from fastapi import HTTPException


def fail(
    code: str, message: str, status: int = 400, *, headers: dict[str, str] | None = None
) -> NoReturn:
    raise HTTPException(status, detail={"code": code, "message": message}, headers=headers)
