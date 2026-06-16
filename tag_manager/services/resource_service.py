from sqlalchemy.orm import Session
from sqlalchemy import func
from ..models import Resource, Tag, ResourceTag, TagCoOccurrence
from ..schemas import ResourceCreate, ResourceUpdate, ResourceOut, TagOut


def create_resource(db: Session, data: ResourceCreate) -> Resource:
    resource = Resource(title=data.title, resource_type=data.resource_type, url=data.url)
    db.add(resource)
    db.flush()

    for tid in data.tag_ids:
        tag = db.query(Tag).filter(Tag.id == tid).first()
        if not tag:
            raise ValueError(f"Tag {tid} not found")
        db.add(ResourceTag(resource_id=resource.id, tag_id=tid))

    _update_co_occurrence_on_add(db, resource.id, data.tag_ids)
    db.commit()
    db.refresh(resource)
    return resource


def get_resource(db: Session, resource_id: int) -> Resource | None:
    return db.query(Resource).filter(Resource.id == resource_id).first()


def list_resources(db: Session, page: int = 1, page_size: int = 20) -> tuple[list[Resource], int]:
    total = db.query(func.count(Resource.id)).scalar() or 0
    offset = (page - 1) * page_size
    resources = db.query(Resource).offset(offset).limit(page_size).all()
    return resources, total


def update_resource(db: Session, resource_id: int, data: ResourceUpdate) -> Resource:
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        raise ValueError(f"Resource {resource_id} not found")

    if data.title is not None:
        resource.title = data.title
    if data.resource_type is not None:
        resource.resource_type = data.resource_type
    if data.url is not None:
        resource.url = data.url

    if data.tag_ids is not None:
        old_tag_ids = {
            r[0]
            for r in db.query(ResourceTag.tag_id)
            .filter(ResourceTag.resource_id == resource_id)
            .all()
        }
        new_tag_ids = set(data.tag_ids)

        for tid in data.tag_ids:
            tag = db.query(Tag).filter(Tag.id == tid).first()
            if not tag:
                raise ValueError(f"Tag {tid} not found")

        removed = old_tag_ids - new_tag_ids
        added = new_tag_ids - old_tag_ids

        for tid in removed:
            db.query(ResourceTag).filter(
                ResourceTag.resource_id == resource_id, ResourceTag.tag_id == tid
            ).delete()

        for tid in added:
            db.add(ResourceTag(resource_id=resource_id, tag_id=tid))

        if removed or added:
            _update_co_occurrence_on_remove(db, resource_id, list(removed))
            current_tags = new_tag_ids
            _update_co_occurrence_on_add(db, resource_id, list(current_tags))

    db.commit()
    db.refresh(resource)
    return resource


def delete_resource(db: Session, resource_id: int) -> bool:
    resource = db.query(Resource).filter(Resource.id == resource_id).first()
    if not resource:
        return False

    tag_ids = [
        r[0]
        for r in db.query(ResourceTag.tag_id)
        .filter(ResourceTag.resource_id == resource_id)
        .all()
    ]
    _update_co_occurrence_on_remove(db, resource_id, tag_ids)

    db.query(ResourceTag).filter(ResourceTag.resource_id == resource_id).delete()
    db.delete(resource)
    db.commit()
    return True


def resource_to_out(resource: Resource, db: Session) -> ResourceOut:
    tag_links = db.query(ResourceTag).filter(ResourceTag.resource_id == resource.id).all()
    tags = []
    for tl in tag_links:
        t = db.query(Tag).filter(Tag.id == tl.tag_id).first()
        if t:
            cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == t.id).scalar() or 0
            tags.append(
                TagOut(id=t.id, name=t.name, parent_id=t.parent_id, created_at=t.created_at, resource_count=cnt)
            )
    return ResourceOut(
        id=resource.id,
        title=resource.title,
        resource_type=resource.resource_type,
        url=resource.url,
        created_at=resource.created_at,
        updated_at=resource.updated_at,
        tags=tags,
    )


def _update_co_occurrence_on_add(db: Session, resource_id: int, tag_ids: list[int]):
    if len(tag_ids) < 2:
        return
    for i in range(len(tag_ids)):
        for j in range(i + 1, len(tag_ids)):
            a, b = min(tag_ids[i], tag_ids[j]), max(tag_ids[i], tag_ids[j])
            co = db.query(TagCoOccurrence).filter(
                TagCoOccurrence.tag_id_a == a, TagCoOccurrence.tag_id_b == b
            ).first()
            if co:
                co.count += 1
            else:
                db.add(TagCoOccurrence(tag_id_a=a, tag_id_b=b, count=1))


def _update_co_occurrence_on_remove(db: Session, resource_id: int, tag_ids: list[int]):
    if len(tag_ids) < 2:
        return
    for i in range(len(tag_ids)):
        for j in range(i + 1, len(tag_ids)):
            a, b = min(tag_ids[i], tag_ids[j]), max(tag_ids[i], tag_ids[j])
            co = db.query(TagCoOccurrence).filter(
                TagCoOccurrence.tag_id_a == a, TagCoOccurrence.tag_id_b == b
            ).first()
            if co:
                co.count -= 1
                if co.count <= 0:
                    db.delete(co)
