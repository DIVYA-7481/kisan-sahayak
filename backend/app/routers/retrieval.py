from fastapi import APIRouter

import mock.retrieval as mock_retrieval
from app.deps import dispatch
from app.schemas.retrieval import RetrievalRequest, RetrievalResponse

router = APIRouter(prefix="/retrieval", tags=["6 · Retrieval"])


@router.post("/search", response_model=RetrievalResponse)
def search(req: RetrievalRequest):
    return dispatch("retrieval", mock_retrieval.search, req)
