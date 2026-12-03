from fastapi import APIRouter

import mock.schemes as mock_schemes
from app.deps import dispatch
from app.nlp import schemes
from app.schemas.schemes import SchemesSearchRequest, SchemesSearchResponse

router = APIRouter(prefix="/schemes", tags=["8 · Schemes"])


@router.post("/search", response_model=SchemesSearchResponse)
def search(req: SchemesSearchRequest):
    return dispatch("schemes", mock_schemes.search, req, real_fn=schemes.search)
