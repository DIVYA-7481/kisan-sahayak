from typing import Optional

from fastapi import APIRouter

import mock.intent as mock_intent
from app.deps import body_or_default, dispatch
from app.nlp import intent as real_intent
from app.schemas.intent import IntentMetricsRequest, IntentMetricsResponse, IntentRequest, IntentResponse

router = APIRouter(prefix="/intent", tags=["5 · Intent"])


@router.post("/predict", response_model=IntentResponse)
def predict(req: IntentRequest):
    return dispatch("intent", mock_intent.predict, req, real_fn=real_intent.predict)


@router.post("/metrics", response_model=IntentMetricsResponse)
def metrics(req: Optional[IntentMetricsRequest] = None):
    req = body_or_default(req, IntentMetricsRequest)
    return dispatch("intent", mock_intent.metrics, req, real_fn=real_intent.metrics)
