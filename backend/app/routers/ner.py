from typing import Any, Callable

from fastapi import APIRouter, HTTPException

import mock.ner as mock_ner
from app.deps import dispatch
from app.nlp import ner as real_ner
from app.schemas.ner import (
    AnnotationsRequest,
    AnnotationsResponse,
    NerCompareRequest,
    NerCompareResponse,
    NerMetricsRequest,
    NerMetricsResponse,
    NerRequest,
    NerResponse,
    SaveAnnotationsRequest,
    SaveAnnotationsResponse,
    SentencesRequest,
    SentencesResponse,
)

router = APIRouter(prefix="/ner", tags=["4 · NER"])


def _always_real(fn: Callable[[Any], Any], req: Any) -> Any:
    """Annotation endpoints work on real files in both mock and real mode."""
    try:
        return fn(req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "ANNOTATION_INVALID", "message": str(exc)}) from exc


@router.post("/predict", response_model=NerResponse)
def predict(req: NerRequest):
    return dispatch("ner", mock_ner.predict, req, real_fn=real_ner.predict)


@router.post("/compare", response_model=NerCompareResponse)
def compare(req: NerCompareRequest):
    return dispatch("ner", mock_ner.compare, req, real_fn=real_ner.compare)


@router.post("/metrics", response_model=NerMetricsResponse)
def metrics(req: NerMetricsRequest):
    return dispatch("ner", mock_ner.metrics, req, real_fn=real_ner.metrics)


@router.post("/sentences", response_model=SentencesResponse)
def sentences(req: SentencesRequest):
    return _always_real(real_ner.sentences, req)


@router.post("/annotations", response_model=AnnotationsResponse)
def annotations(req: AnnotationsRequest):
    return _always_real(real_ner.annotations, req)


@router.post("/annotations/save", response_model=SaveAnnotationsResponse)
def save_annotations(req: SaveAnnotationsRequest):
    return _always_real(real_ner.save_annotations, req)
