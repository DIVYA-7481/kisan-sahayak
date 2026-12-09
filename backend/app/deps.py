"""Mock/real dispatch used by every router."""
import logging
from typing import Any, Callable, Optional, TypeVar

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from app.config import get_settings
from app.errors import ResourceNotFound, error_detail

log = logging.getLogger("kisan.api")
R = TypeVar("R", bound=BaseModel)


def is_mock(module: str) -> bool:
    return get_settings().is_mock(module)


def not_implemented(module: str) -> HTTPException:
    return HTTPException(
        status_code=501,
        detail=error_detail(
            "NOT_IMPLEMENTED",
            f"The real '{module}' implementation is not built yet. "
            f"Set USE_MOCK=true or USE_MOCK_{module.upper()}=true to use mock responses.",
            module=module,
        ),
    )


def body_or_default(req: Optional[R], model: type[R]) -> R:
    """Endpoints whose request fields are all optional accept a missing body as ``{}``."""
    return req if req is not None else model()


def run_mapped(module: str, fn: Callable[[Any], Any], req: Any) -> Any:
    """Call ``fn`` and translate domain errors into the API's ``{code, message}`` error bodies.

    * ``ResourceNotFound``   -> 404 with the exception's code (default ``NOT_FOUND``)
    * pydantic ``ValidationError`` raised *inside* a handler -> 500 ``INTERNAL_SCHEMA_ERROR``. Request
      bodies are validated before the handler runs, so this is a server bug (a mock or module built a
      response or sub-request that violates its own schema), not bad client input.
    * any other ``ValueError`` -> 422 ``INVALID_INPUT`` (e.g. text with no word tokens after normalization)
    """
    try:
        return fn(req)
    except ResourceNotFound as exc:
        raise HTTPException(status_code=404, detail=error_detail(exc.code, str(exc))) from exc
    except ValidationError as exc:
        log.exception("Schema violation inside the %s module", module)
        raise HTTPException(
            status_code=500,
            detail=error_detail(
                "INTERNAL_SCHEMA_ERROR",
                f"The {module} module produced data that does not match its schema. See the server log.",
                module=module,
                errors=exc.error_count(),
            ),
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=error_detail("INVALID_INPUT", str(exc), module=module)) from exc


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
    return run_mapped(module, fn, req)
