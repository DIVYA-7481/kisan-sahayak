from fastapi import APIRouter

import mock.ner as mock_ner
from app.deps import dispatch
from app.schemas.ner import NerRequest, NerResponse

router = APIRouter(prefix="/ner", tags=["4 · NER"])


@router.post("/predict", response_model=NerResponse)
def predict(req: NerRequest):
    return dispatch("ner", mock_ner.predict, req)
