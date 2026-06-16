from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from ..models import Resource, ResourceTag, Tag
from ..schemas import SearchResult, SearchResourceOut, TagOut, MatchedTagInfo
from .tag_service import get_all_descendant_ids


def search_resources(
    db: Session,
    and_tag_ids: list[int],
    or_tag_ids: list[int],
    not_tag_ids: list[int],
    include_children: bool = True,
    resource_type: str | None = None,
    title_keyword: str | None = None,
    created_after=None,
    created_before=None,
    page: int = 1,
    page_size: int = 20,
) -> SearchResult:
    and_expanded_map = {}
    for tid in and_tag_ids:
        expanded = _expand_single_tag(db, tid, include_children)
        union_set: set[int] = set()
        for eid in expanded:
            union_set |= _get_resource_ids_for_tag(db, eid)
        and_expanded_map[tid] = (expanded, union_set)

    and_sets = [v[1] for v in and_expanded_map.values()]

    or_expanded_map = {}
    for tid in or_tag_ids:
        expanded = _expand_single_tag(db, tid, include_children)
        union_set: set[int] = set()
        for eid in expanded:
            union_set |= _get_resource_ids_for_tag(db, eid)
        or_expanded_map[tid] = (expanded, union_set)

    or_sets = [v[1] for v in or_expanded_map.values()]

    not_set: set[int] = set()
    not_expanded_ids: set[int] = set()
    for tid in not_tag_ids:
        expanded = _expand_single_tag(db, tid, include_children)
        not_expanded_ids.update(expanded)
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

    if resource_type is not None:
        filtered = {
            r[0]
            for r in db.query(Resource.id)
            .filter(Resource.id.in_(result_ids), Resource.resource_type == resource_type)
            .all()
        }
        result_ids = result_ids & filtered

    if title_keyword is not None:
        filtered = {
            r[0]
            for r in db.query(Resource.id)
            .filter(Resource.id.in_(result_ids), Resource.title.contains(title_keyword))
            .all()
        }
        result_ids = result_ids & filtered

    if created_after is not None:
        filtered = {
            r[0]
            for r in db.query(Resource.id)
            .filter(Resource.id.in_(result_ids), Resource.created_at >= created_after)
            .all()
        }
        result_ids = result_ids & filtered

    if created_before is not None:
        filtered = {
            r[0]
            for r in db.query(Resource.id)
            .filter(Resource.id.in_(result_ids), Resource.created_at <= created_before)
            .all()
        }
        result_ids = result_ids & filtered

    all_query_tag_ids: set[int] = set()
    for expanded, _ in and_expanded_map.values():
        all_query_tag_ids.update(expanded)
    for expanded, _ in or_expanded_map.values():
        all_query_tag_ids.update(expanded)
    all_query_tag_ids.update(not_expanded_ids)

    tag_name_cache = _build_tag_name_cache(db, all_query_tag_ids)

    total = len(result_ids)
    sorted_ids = sorted(result_ids)
    start = (page - 1) * page_size
    end = start + page_size
    page_ids = sorted_ids[start:end]

    resources = db.query(Resource).filter(Resource.id.in_(page_ids)).all() if page_ids else []
    id_order = {rid: idx for idx, rid in enumerate(page_ids)}
    resources.sort(key=lambda r: id_order.get(r.id, 0))

    resource_outs = [_resource_to_search_out(db, r, and_expanded_map, or_expanded_map, not_expanded_ids, tag_name_cache) for r in resources]

    return SearchResult(total=total, page=page, page_size=page_size, resources=resource_outs)


def _build_tag_name_cache(db: Session, tag_ids: set[int]) -> dict[int, str]:
    if not tag_ids:
        return {}
    rows = db.query(Tag.id, Tag.name).filter(Tag.id.in_(tag_ids)).all()
    return {r[0]: r[1] for r in rows}


def _expand_single_tag(db: Session, tag_id: int, include_children: bool) -> list[int]:
    if not include_children:
        return [tag_id]
    return get_all_descendant_ids(db, tag_id)


def _get_resource_ids_for_tag(db: Session, tag_id: int) -> set[int]:
    rows = db.query(ResourceTag.resource_id).filter(ResourceTag.tag_id == tag_id).all()
    return {r[0] for r in rows}


def _resource_to_search_out(
    db: Session,
    resource: Resource,
    and_expanded_map: dict[int, tuple[list[int], set[int]]],
    or_expanded_map: dict[int, tuple[list[int], set[int]]],
    not_expanded_ids: set[int],
    tag_name_cache: dict[int, str],
) -> SearchResourceOut:
    tag_links = db.query(ResourceTag).filter(ResourceTag.resource_id == resource.id).all()
    resource_tag_ids = {tl.tag_id for tl in tag_links}

    tags = []
    for tl in tag_links:
        t = db.query(Tag).filter(Tag.id == tl.tag_id).first()
        if t:
            cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == t.id).scalar() or 0
            tags.append(
                TagOut(id=t.id, name=t.name, parent_id=t.parent_id, created_at=t.created_at, resource_count=cnt)
            )

    matched_tags: list[MatchedTagInfo] = []

    for query_tid, (expanded, res_set) in and_expanded_map.items():
        if resource.id in res_set:
            for eid in expanded:
                if eid in resource_tag_ids:
                    matched_tags.append(
                        MatchedTagInfo(tag_id=eid, tag_name=tag_name_cache.get(eid, ""), match_type="and")
                    )

    for query_tid, (expanded, res_set) in or_expanded_map.items():
        if resource.id in res_set:
            for eid in expanded:
                if eid in resource_tag_ids and not any(m.tag_id == eid for m in matched_tags):
                    matched_tags.append(
                        MatchedTagInfo(tag_id=eid, tag_name=tag_name_cache.get(eid, ""), match_type="or")
                    )

    return SearchResourceOut(
        id=resource.id,
        title=resource.title,
        resource_type=resource.resource_type,
        url=resource.url,
        created_at=resource.created_at,
        updated_at=resource.updated_at,
        tags=tags,
        matched_tags=matched_tags,
    )
