from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..schemas import ResourceCreate, ResourceUpdate, ResourceOut
from ..services import resource_service

router = APIRouter(prefix="/resources", tags=["Resources"])


@router.post("/", response_model=ResourceOut)
def create_resource(data: ResourceCreate, db: Session = Depends(get_db)):
    try:
        resource = resource_service.create_resource(db, data)
        return resource_service.resource_to_out(resource, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/", response_model=dict)
def list_resources(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                   db: Session = Depends(get_db)):
    resources, total = resource_service.list_resources(db, page, page_size)
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "resources": [resource_service.resource_to_out(r, db) for r in resources],
    }


@router.get("/{resource_id}", response_model=ResourceOut)
def get_resource(resource_id: int, db: Session = Depends(get_db)):
    resource = resource_service.get_resource(db, resource_id)
    if not resource:
        raise HTTPException(status_code=404, detail="Resource not found")
    return resource_service.resource_to_out(resource, db)


@router.put("/{resource_id}", response_model=ResourceOut)
def update_resource(resource_id: int, data: ResourceUpdate, db: Session = Depends(get_db)):
    try:
        resource = resource_service.update_resource(db, resource_id, data)
        return resource_service.resource_to_out(resource, db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{resource_id}")
def delete_resource(resource_id: int, db: Session = Depends(get_db)):
    ok = resource_service.delete_resource(db, resource_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Resource not found")
    return {"detail": "deleted"}
