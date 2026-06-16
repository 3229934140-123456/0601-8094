from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..schemas import TagFrequency, RelatedTag, NextCandidateRequest, NextCandidateTag
from ..services import recommend_service

router = APIRouter(prefix="/recommend", tags=["Recommendation"])


@router.get("/frequencies", response_model=list[TagFrequency])
def get_tag_frequencies(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return recommend_service.get_tag_frequencies(db, limit)


@router.get("/related/{tag_id}", response_model=list[RelatedTag])
def get_related_tags(tag_id: int, limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)):
    try:
        return recommend_service.get_related_tags(db, tag_id, limit)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/next-candidates", response_model=list[NextCandidateTag])
def get_next_candidates(data: NextCandidateRequest, db: Session = Depends(get_db)):
    try:
        return recommend_service.get_next_candidates(db, data.selected_tag_ids, data.limit)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/rebuild-co-occurrence")
def rebuild_co_occurrence(db: Session = Depends(get_db)):
    recommend_service.rebuild_co_occurrence(db)
    return {"detail": "co-occurrence matrix rebuilt"}
