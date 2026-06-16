from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from ..database import get_db
from ..schemas import SearchRequest, SearchResult
from ..services import search_service

router = APIRouter(prefix="/search", tags=["Search"])


@router.post("/", response_model=SearchResult)
def search_resources(req: SearchRequest, db: Session = Depends(get_db)):
    return search_service.search_resources(
        db,
        and_tag_ids=req.and_tag_ids,
        or_tag_ids=req.or_tag_ids,
        not_tag_ids=req.not_tag_ids,
        include_children=req.include_children,
        resource_type=req.resource_type,
        title_keyword=req.title_keyword,
        created_after=req.created_after,
        created_before=req.created_before,
        page=req.page,
        page_size=req.page_size,
    )
