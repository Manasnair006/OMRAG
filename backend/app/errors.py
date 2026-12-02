from fastapi import HTTPException

_CODES = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found", 409: "conflict",
          413: "too_large", 415: "unsupported_type", 422: "validation_error", 423: "locked", 429: "too_many_requests"}


def err(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def default_code(status: int) -> str:
    return _CODES.get(status, "error")
