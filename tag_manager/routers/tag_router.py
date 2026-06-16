from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..schemas import TagCreate, TagUpdate, TagOut, TagTreeNode, TagMergeRequest, BatchMoveRequest
from ..services import tag_service

router = APIRouter(prefix="/tags", tags=["Tags"])


@router.post("/", response_model=TagOut)
def create_tag(data: TagCreate, db: Session = Depends(get_db)):
    try:
        tag = tag_service.create_tag(db, data)
        cnt = 0
        return TagOut(id=tag.id, name=tag.name, parent_id=tag.parent_id, created_at=tag.created_at, resource_count=cnt)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/", response_model=list[TagOut])
def list_tags(parent_id: int | None = None, db: Session = Depends(get_db)):
    return tag_service.list_tags(db, parent_id)


@router.get("/tree", response_model=list[TagTreeNode])
def get_tag_tree(root_id: int | None = None, db: Session = Depends(get_db)):
    return tag_service.get_tag_tree(db, root_id)


@router.get("/{tag_id}", response_model=TagOut)
def get_tag(tag_id: int, db: Session = Depends(get_db)):
    from sqlalchemy import func
    from ..models import ResourceTag
    tag = tag_service.get_tag(db, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == tag.id).scalar() or 0
    return TagOut(id=tag.id, name=tag.name, parent_id=tag.parent_id, created_at=tag.created_at, resource_count=cnt)


@router.put("/{tag_id}", response_model=TagOut)
def update_tag(tag_id: int, data: TagUpdate, db: Session = Depends(get_db)):
    try:
        tag = tag_service.update_tag(db, tag_id, data)
        from sqlalchemy import func
        from ..models import ResourceTag
        cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == tag.id).scalar() or 0
        return TagOut(id=tag.id, name=tag.name, parent_id=tag.parent_id, created_at=tag.created_at, resource_count=cnt)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{tag_id}")
def delete_tag(tag_id: int, db: Session = Depends(get_db)):
    ok = tag_service.delete_tag(db, tag_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Tag not found")
    return {"detail": "deleted"}


@router.post("/merge", response_model=TagOut)
def merge_tags(data: TagMergeRequest, db: Session = Depends(get_db)):
    try:
        tag = tag_service.merge_tags(db, data)
        from sqlalchemy import func
        from ..models import ResourceTag
        cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == tag.id).scalar() or 0
        return TagOut(id=tag.id, name=tag.name, parent_id=tag.parent_id, created_at=tag.created_at, resource_count=cnt)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/batch-move", response_model=list[TagOut])
def batch_move_tags(data: BatchMoveRequest, db: Session = Depends(get_db)):
    try:
        return tag_service.batch_move_tags(db, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{tag_id}/descendants", response_model=list[int])
def get_descendants(tag_id: int, db: Session = Depends(get_db)):
    tag = tag_service.get_tag(db, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    return tag_service.get_all_descendant_ids(db, tag_id)


@router.get("/{tag_id}/ancestors", response_model=list[TagOut])
def get_ancestors(tag_id: int, db: Session = Depends(get_db)):
    from sqlalchemy import func
    from ..models import ResourceTag
    tag = tag_service.get_tag(db, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    ancestors = tag_service.get_ancestors(db, tag_id)
    result = []
    for a in ancestors:
        cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == a.id).scalar() or 0
        result.append(TagOut(id=a.id, name=a.name, parent_id=a.parent_id, created_at=a.created_at, resource_count=cnt))
    return result


@router.get("/{tag_id}/stats", response_model=TagTreeNode)
def get_tag_stats(tag_id: int, db: Session = Depends(get_db)):
    try:
        return tag_service.get_tag_with_descendant_stats(db, tag_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
