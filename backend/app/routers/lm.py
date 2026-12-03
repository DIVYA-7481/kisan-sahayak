from fastapi import APIRouter

import mock.lm as mock_lm
from app.deps import dispatch
from app.nlp import lm as real_lm
from app.schemas.lm import (
    GenerateRequest,
    GenerateResponse,
    PerplexityRequest,
    PerplexityResponse,
    ScoreRequest,
    ScoreResponse,
)

router = APIRouter(prefix="/lm", tags=["3 · Language models"])


@router.post("/perplexity", response_model=PerplexityResponse)
def perplexity(req: PerplexityRequest):
    return dispatch("lm", mock_lm.perplexity, req, real_fn=real_lm.perplexity)


@router.post("/generate", response_model=GenerateResponse)
def generate(req: GenerateRequest):
    return dispatch("lm", mock_lm.generate, req, real_fn=real_lm.generate)


@router.post("/score", response_model=ScoreResponse)
def score(req: ScoreRequest):
    return dispatch("lm", mock_lm.score, req, real_fn=real_lm.score)
