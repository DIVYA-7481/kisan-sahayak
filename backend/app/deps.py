"""Mock/real dispatch used by every router."""
from typing import Any, Callable, Optional

from fastapi import HTTPException

from app.config import get_settings
from app.errors import ResourceNotFound


def is_mock(module: str) -> bool:
    return get_settings().is_mock(module)


def not_implemented(module: str) -> HTTPException:
    return HTTPException(
        status_code=501,
        detail={
            "code": "NOT_IMPLEMENTED",
            "module": module,
            "message": (
                f"The real '{module}' implementation is not built yet. "
                f"Set USE_MOCK=true or USE_MOCK_{module.upper()}=true to use mock responses."
            ),
        },
    )


def dispatch(
    module: str,
    mock_fn: Callable[[Any], Any],
    req: Any,
    real_fn: Optional[Callable[[Any], Any]] = None,
) -> Any:
    """Run the mock when enabled, else the real function, else 501.

    Later modules only pass real_fn=...; routers do not change.
    """
    if is_mock(module):
        fn = mock_fn
    elif real_fn is not None:
        fn = real_fn
    else:
        raise not_implemented(module)
    try:
        return fn(req)
    except ResourceNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
