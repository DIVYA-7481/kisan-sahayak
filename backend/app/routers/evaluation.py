from typing import Optional

from fastapi import APIRouter

import mock.evaluation as mock_evaluation
from app.deps import body_or_default, dispatch
from app.nlp import evaluation_report
from app.schemas.evaluation import EvaluationRequest, EvaluationResponse

router = APIRouter(prefix="/evaluation", tags=["9 · Evaluation"])


@router.post("/summary", response_model=EvaluationResponse)
def summary(req: Optional[EvaluationRequest] = None):
    req = body_or_default(req, EvaluationRequest)
    return dispatch("evaluation", mock_evaluation.summary, req, real_fn=evaluation_report.build)
