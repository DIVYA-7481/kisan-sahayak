from datetime import datetime, timezone

from fastapi import APIRouter

from app.config import MODULES, get_settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    s = get_settings()
    return HealthResponse(
        status="ok",
        version=s.app_version,
        use_mock=s.use_mock,
        mock_modules={m: s.is_mock(m) for m in MODULES},
        time=datetime.now(timezone.utc).isoformat(),
    )
