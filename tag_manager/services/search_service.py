from sqlalchemy.orm import Session
from sqlalchemy import func
from ..models import Resource, ResourceTag, Tag
from ..schemas import SearchResult, ResourceOut, TagOut
from .tag_service import get_all_descendant_ids


def search_resources(db: Session, and_tag_ids: list[int], or_tag_ids: list[int],
                     not_tag_ids: list[int], include_children: bool = True,
                     page: int = 1, page_size: int = 20) -> SearchResult:
    and_sets = []
    for tid in and_tag_ids:
        expanded = _expand_single_tag(db, tid, include_children)
        union_set: set[int] = set()
        for eid in expanded:
            union_set |= _get_resource_ids_for_tag(db, eid)
        and_sets.append(union_set)

    or_sets = []
    for tid in or_tag_ids:
        expanded = _expand_single_tag(db, tid, include_children)
        union_set: set[int] = set()
        for eid in expanded:
            union_set |= _get_resource_ids_for_tag(db, eid)
        or_sets.append(union_set)

    not_set: set[int] = set()
    for tid in not_tag_ids:
        expanded = _expand_single_tag(db, tid, include_children)
        for eid in expanded:
            not_set |= _get_resource_ids_for_tag(db, eid)

    if and_sets:
        result_ids = set.intersection(*and_sets)
    else:
        if or_sets:
            result_ids = set.union(*or_sets)
        else:
            result_ids = {r[0] for r in db.query(Resource.id).all()}

    if or_sets and and_sets:
        or_result = set.union(*or_sets)
        result_ids = result_ids & or_result

    result_ids = result_ids - not_set

    total = len(result_ids)
    sorted_ids = sorted(result_ids)
    start = (page - 1) * page_size
    end = start + page_size
    page_ids = sorted_ids[start:end]

    resources = db.query(Resource).filter(Resource.id.in_(page_ids)).all() if page_ids else []
    id_order = {rid: idx for idx, rid in enumerate(page_ids)}
    resources.sort(key=lambda r: id_order.get(r.id, 0))

    resource_outs = [_resource_to_out_light(db, r) for r in resources]

    return SearchResult(total=total, page=page, page_size=page_size, resources=resource_outs)


def _expand_single_tag(db: Session, tag_id: int, include_children: bool) -> list[int]:
    if not include_children:
        return [tag_id]
    return get_all_descendant_ids(db, tag_id)


def _get_resource_ids_for_tag(db: Session, tag_id: int) -> set[int]:
    rows = db.query(ResourceTag.resource_id).filter(ResourceTag.tag_id == tag_id).all()
    return {r[0] for r in rows}


def _resource_to_out_light(db: Session, resource: Resource) -> ResourceOut:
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
