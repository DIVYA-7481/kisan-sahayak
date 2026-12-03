from fastapi import APIRouter

import mock.embeddings as mock_embeddings
from app.deps import dispatch
from app.nlp import embeddings as real_embeddings
from app.schemas.embeddings import (
    AnalogyRequest,
    AnalogyResponse,
    CompareRequest,
    CompareResponse,
    NeighborsRequest,
    NeighborsResponse,
    ProjectRequest,
    ProjectResponse,
)

router = APIRouter(prefix="/embeddings", tags=["2 · Embeddings"])


@router.post("/neighbors", response_model=NeighborsResponse)
def neighbors(req: NeighborsRequest):
    return dispatch("embeddings", mock_embeddings.neighbors, req, real_fn=real_embeddings.neighbors)


@router.post("/analogy", response_model=AnalogyResponse)
def analogy(req: AnalogyRequest):
    return dispatch("embeddings", mock_embeddings.analogy, req, real_fn=real_embeddings.analogy)


@router.post("/project", response_model=ProjectResponse)
def project(req: ProjectRequest):
    return dispatch("embeddings", mock_embeddings.project, req, real_fn=real_embeddings.project)


@router.post("/compare", response_model=CompareResponse)
def compare(req: CompareRequest):
    return dispatch("embeddings", mock_embeddings.compare, req, real_fn=real_embeddings.compare)
