from fastapi import APIRouter

import mock.evaluation as mock_evaluation
from app.deps import dispatch
from app.schemas.evaluation import EvaluationRequest, EvaluationResponse

router = APIRouter(prefix="/evaluation", tags=["9 · Evaluation"])


@router.post("/summary", response_model=EvaluationResponse)
def summary(req: EvaluationRequest):
    return dispatch("evaluation", mock_evaluation.summary, req)
