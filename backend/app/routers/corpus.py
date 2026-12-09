from typing import Optional

from fastapi import APIRouter

import mock.corpus as mock_corpus
from app.deps import body_or_default, dispatch, run_mapped
from app.nlp import corpus as real_corpus
from app.schemas.corpus import (
    CorpusAnalyzeRequest,
    CorpusStatsRequest,
    CorpusStatsResponse,
)

router = APIRouter(prefix="/corpus", tags=["1 · Corpus analysis"])


@router.post("/stats", response_model=CorpusStatsResponse)
def corpus_stats(req: Optional[CorpusStatsRequest] = None):
    req = body_or_default(req, CorpusStatsRequest)
    return dispatch("corpus", mock_corpus.stats, req, real_fn=real_corpus.stats)


@router.post("/analyze", response_model=CorpusStatsResponse)
def corpus_analyze(req: CorpusAnalyzeRequest):
    """Analyse an uploaded text file with the real pipeline, even in mock mode."""
    return run_mapped("corpus", real_corpus.analyze_uploaded, req)
