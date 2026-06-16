from sqlalchemy.orm import Session
from sqlalchemy import func
from ..models import Tag, ResourceTag, TagCoOccurrence
from ..schemas import TagCreate, TagUpdate, TagOut, TagTreeNode, TagMergeRequest, BatchMoveRequest


def create_tag(db: Session, data: TagCreate) -> Tag:
    if data.parent_id is not None:
        parent = db.query(Tag).filter(Tag.id == data.parent_id).first()
        if not parent:
            raise ValueError(f"Parent tag {data.parent_id} not found")
    tag = Tag(name=data.name, parent_id=data.parent_id)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def get_tag(db: Session, tag_id: int) -> Tag | None:
    return db.query(Tag).filter(Tag.id == tag_id).first()


def list_tags(db: Session, parent_id: int | None = None) -> list[TagOut]:
    query = db.query(Tag)
    if parent_id is not None:
        query = query.filter(Tag.parent_id == parent_id)
    else:
        query = query.filter(Tag.parent_id.is_(None))
    tags = query.all()
    result = []
    for t in tags:
        cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == t.id).scalar() or 0
        result.append(TagOut(id=t.id, name=t.name, parent_id=t.parent_id, created_at=t.created_at, resource_count=cnt))
    return result


def update_tag(db: Session, tag_id: int, data: TagUpdate) -> Tag:
    tag = db.query(Tag).filter(Tag.id == tag_id).first()
    if not tag:
        raise ValueError(f"Tag {tag_id} not found")
    if data.name is not None:
        existing = db.query(Tag).filter(Tag.name == data.name, Tag.id != tag_id).first()
        if existing:
            raise ValueError(f"Tag name '{data.name}' already exists")
        tag.name = data.name
    if data.parent_id is not None:
        if data.parent_id == tag_id:
            raise ValueError("Tag cannot be its own parent")
        if data.parent_id != 0:
            _check_circular(db, tag_id, data.parent_id)
            tag.parent_id = data.parent_id
        else:
            tag.parent_id = None
    db.commit()
    db.refresh(tag)
    return tag


def _check_circular(db: Session, tag_id: int, new_parent_id: int):
    visited = set()
    current = new_parent_id
    while current is not None:
        if current == tag_id:
            raise ValueError("Circular parent reference detected")
        if current in visited:
            break
        visited.add(current)
        parent = db.query(Tag.parent_id).filter(Tag.id == current).first()
        current = parent[0] if parent else None


def delete_tag(db: Session, tag_id: int) -> bool:
    tag = db.query(Tag).filter(Tag.id == tag_id).first()
    if not tag:
        return False
    children = db.query(Tag).filter(Tag.parent_id == tag_id).all()
    for child in children:
        child.parent_id = tag.parent_id
    db.query(ResourceTag).filter(ResourceTag.tag_id == tag_id).delete()
    db.query(TagCoOccurrence).filter(
        (TagCoOccurrence.tag_id_a == tag_id) | (TagCoOccurrence.tag_id_b == tag_id)
    ).delete()
    db.delete(tag)
    db.commit()
    return True


def get_tag_tree(db: Session, root_id: int | None = None) -> list[TagTreeNode]:
    if root_id is not None:
        root = db.query(Tag).filter(Tag.id == root_id).first()
        if not root:
            return []
        return [_build_tree_node(db, root)]
    roots = db.query(Tag).filter(Tag.parent_id.is_(None)).all()
    return [_build_tree_node(db, r) for r in roots]


def _build_tree_node(db: Session, tag: Tag) -> TagTreeNode:
    cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == tag.id).scalar() or 0
    children = db.query(Tag).filter(Tag.parent_id == tag.id).all()
    child_nodes = [_build_tree_node(db, c) for c in children]
    total = cnt + sum(cn.total_resource_count for cn in child_nodes)
    return TagTreeNode(
        id=tag.id,
        name=tag.name,
        parent_id=tag.parent_id,
        created_at=tag.created_at,
        resource_count=cnt,
        total_resource_count=total,
        children=child_nodes,
    )


def get_all_descendant_ids(db: Session, tag_id: int) -> list[int]:
    result = []
    queue = [tag_id]
    while queue:
        current = queue.pop(0)
        result.append(current)
        children = db.query(Tag.id).filter(Tag.parent_id == current).all()
        queue.extend(c[0] for c in children)
    return result


def get_ancestors(db: Session, tag_id: int) -> list[Tag]:
    ancestors = []
    current_tag = db.query(Tag).filter(Tag.id == tag_id).first()
    while current_tag and current_tag.parent_id is not None:
        parent = db.query(Tag).filter(Tag.id == current_tag.parent_id).first()
        if parent:
            ancestors.append(parent)
            current_tag = parent
        else:
            break
    return ancestors


def batch_move_tags(db: Session, data: BatchMoveRequest) -> list[TagOut]:
    if data.new_parent_id is not None:
        parent = db.query(Tag).filter(Tag.id == data.new_parent_id).first()
        if not parent:
            raise ValueError(f"Parent tag {data.new_parent_id} not found")

    result = []
    for tid in data.tag_ids:
        tag = db.query(Tag).filter(Tag.id == tid).first()
        if not tag:
            raise ValueError(f"Tag {tid} not found")
        if tid == data.new_parent_id:
            raise ValueError(f"Tag {tid} cannot be its own parent")
        _check_circular(db, tid, data.new_parent_id) if data.new_parent_id is not None else None
        tag.parent_id = data.new_parent_id
        cnt = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == tag.id).scalar() or 0
        result.append(TagOut(id=tag.id, name=tag.name, parent_id=tag.parent_id, created_at=tag.created_at, resource_count=cnt))

    db.commit()
    return result


def get_tag_with_descendant_stats(db: Session, tag_id: int) -> TagTreeNode:
    tag = db.query(Tag).filter(Tag.id == tag_id).first()
    if not tag:
        raise ValueError(f"Tag {tag_id} not found")
    return _build_tree_node(db, tag)


def merge_tags(db: Session, data: TagMergeRequest) -> Tag:
    source = db.query(Tag).filter(Tag.id == data.source_tag_id).first()
    target = db.query(Tag).filter(Tag.id == data.target_tag_id).first()
    if not source or not target:
        raise ValueError("Source or target tag not found")
    if data.source_tag_id == data.target_tag_id:
        raise ValueError("Cannot merge a tag into itself")

    source_resource_ids = {
        r[0]
        for r in db.query(ResourceTag.resource_id)
        .filter(ResourceTag.tag_id == data.source_tag_id)
        .all()
    }
    target_resource_ids = {
        r[0]
        for r in db.query(ResourceTag.resource_id)
        .filter(ResourceTag.tag_id == data.target_tag_id)
        .all()
    }
    only_in_source = source_resource_ids - target_resource_ids

    for rid in only_in_source:
        db.add(ResourceTag(resource_id=rid, tag_id=data.target_tag_id))

    db.query(ResourceTag).filter(ResourceTag.tag_id == data.source_tag_id).delete()

    children = db.query(Tag).filter(Tag.parent_id == data.source_tag_id).all()
    for child in children:
        child.parent_id = data.target_tag_id

    _merge_co_occurrence(db, data.source_tag_id, data.target_tag_id)

    db.delete(source)
    db.commit()
    db.refresh(target)
    return target


def _merge_co_occurrence(db: Session, source_id: int, target_id: int):
    source_rows = db.query(TagCoOccurrence).filter(
        (TagCoOccurrence.tag_id_a == source_id) | (TagCoOccurrence.tag_id_b == source_id)
    ).all()

    for row in source_rows:
        other_id = row.tag_id_b if row.tag_id_a == source_id else row.tag_id_a
        if other_id == target_id:
            db.delete(row)
            continue

        a, b = min(target_id, other_id), max(target_id, other_id)
        existing = db.query(TagCoOccurrence).filter(
            TagCoOccurrence.tag_id_a == a, TagCoOccurrence.tag_id_b == b
        ).first()

        if existing:
            existing.count += row.count
        else:
            db.add(TagCoOccurrence(tag_id_a=a, tag_id_b=b, count=row.count))
        db.delete(row)

    db.query(TagCoOccurrence).filter(
        (TagCoOccurrence.tag_id_a == source_id) | (TagCoOccurrence.tag_id_b == source_id)
    ).delete()
