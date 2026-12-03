from fastapi import APIRouter

import mock.summarize as mock_summarize
from app.deps import dispatch
from app.nlp import summarize as real_summarize
from app.schemas.summarize import SummarizeRequest, SummarizeResponse

router = APIRouter(prefix="/summarize", tags=["8 · Summarizer"])


@router.post("", response_model=SummarizeResponse)
def summarize(req: SummarizeRequest):
    return dispatch("summarize", mock_summarize.summarize, req, real_fn=real_summarize.summarize)
