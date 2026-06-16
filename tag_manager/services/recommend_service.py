from sqlalchemy.orm import Session
from sqlalchemy import func
from ..models import Tag, ResourceTag, TagCoOccurrence
from ..schemas import TagFrequency, RelatedTag


def get_tag_frequencies(db: Session, limit: int = 50) -> list[TagFrequency]:
    query = (
        db.query(ResourceTag.tag_id, func.count(ResourceTag.id).label("cnt"))
        .group_by(ResourceTag.tag_id)
        .order_by(func.count(ResourceTag.id).desc())
        .limit(limit)
    )
    results = []
    for tag_id, cnt in query.all():
        tag = db.query(Tag).filter(Tag.id == tag_id).first()
        if tag:
            results.append(TagFrequency(tag_id=tag_id, tag_name=tag.name, count=cnt))
    return results


def get_related_tags(db: Session, tag_id: int, limit: int = 10) -> list[RelatedTag]:
    tag = db.query(Tag).filter(Tag.id == tag_id).first()
    if not tag:
        raise ValueError(f"Tag {tag_id} not found")

    tag_count = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == tag_id).scalar() or 0
    if tag_count == 0:
        return []

    co_rows = db.query(TagCoOccurrence).filter(
        (TagCoOccurrence.tag_id_a == tag_id) | (TagCoOccurrence.tag_id_b == tag_id)
    ).all()

    related = []
    for row in co_rows:
        other_id = row.tag_id_b if row.tag_id_a == tag_id else row.tag_id_a
        other_tag = db.query(Tag).filter(Tag.id == other_id).first()
        if not other_tag:
            continue
        other_count = db.query(func.count(ResourceTag.id)).filter(ResourceTag.tag_id == other_id).scalar() or 0
        union = tag_count + other_count - row.count
        jaccard = row.count / union if union > 0 else 0.0
        related.append(
            RelatedTag(
                tag_id=other_id,
                tag_name=other_tag.name,
                co_occurrence_count=row.count,
                jaccard_similarity=round(jaccard, 4),
            )
        )

    related.sort(key=lambda x: x.jaccard_similarity, reverse=True)
    return related[:limit]


def rebuild_co_occurrence(db: Session):
    db.query(TagCoOccurrence).delete()

    resource_tags = db.query(ResourceTag).all()
    resource_tag_map: dict[int, list[int]] = {}
    for rt in resource_tags:
        resource_tag_map.setdefault(rt.resource_id, []).append(rt.tag_id)

    co_counts: dict[tuple[int, int], int] = {}
    for _rid, tids in resource_tag_map.items():
        sorted_tids = sorted(set(tids))
        for i in range(len(sorted_tids)):
            for j in range(i + 1, len(sorted_tids)):
                pair = (sorted_tids[i], sorted_tids[j])
                co_counts[pair] = co_counts.get(pair, 0) + 1

    for (a, b), count in co_counts.items():
        db.add(TagCoOccurrence(tag_id_a=a, tag_id_b=b, count=count))

    db.commit()
