from fastapi import APIRouter

import mock.intent as mock_intent
from app.deps import dispatch
from app.schemas.intent import IntentRequest, IntentResponse

router = APIRouter(prefix="/intent", tags=["5 · Intent"])


@router.post("/predict", response_model=IntentResponse)
def predict(req: IntentRequest):
    return dispatch("intent", mock_intent.predict, req)
