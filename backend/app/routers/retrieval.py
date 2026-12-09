from typing import Optional

from fastapi import APIRouter, Query

import mock.retrieval as mock_retrieval
from app.deps import body_or_default, dispatch
from app.nlp import retrieval as real_retrieval
from app.schemas.retrieval import (
    RetrievalMetricsRequest,
    RetrievalMetricsResponse,
    RetrievalMethod,
    RetrievalRequest,
    RetrievalResponse,
)

router = APIRouter(prefix="/retrieval", tags=["6 · Retrieval QA"])


@router.post("/search", response_model=RetrievalResponse)
def search(
    req: RetrievalRequest,
    method: Optional[RetrievalMethod] = Query(None, description="Overrides `method` in the body"),
):
    if method:
        req = req.model_copy(update={"method": method})
    return dispatch("retrieval", mock_retrieval.search, req, real_fn=real_retrieval.search)


@router.post("/metrics", response_model=RetrievalMetricsResponse)
def metrics(req: Optional[RetrievalMetricsRequest] = None):
    req = body_or_default(req, RetrievalMetricsRequest)
    return dispatch("retrieval", mock_retrieval.metrics, req, real_fn=real_retrieval.metrics)
