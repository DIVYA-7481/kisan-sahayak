from fastapi import APIRouter

import mock.lm as mock_lm
from app.deps import dispatch
from app.schemas.lm import PerplexityRequest, PerplexityResponse

router = APIRouter(prefix="/lm", tags=["3 · Language models"])


@router.post("/perplexity", response_model=PerplexityResponse)
def perplexity(req: PerplexityRequest):
    return dispatch("lm", mock_lm.perplexity, req)
