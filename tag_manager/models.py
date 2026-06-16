from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from .database import Base


class Resource(Base):
    __tablename__ = "resources"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(256), nullable=False)
    resource_type = Column(String(32), nullable=False)
    url = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    tags = relationship("Tag", secondary="resource_tags", back_populates="resources")


class Tag(Base):
    __tablename__ = "tags"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(128), nullable=False, unique=True)
    parent_id = Column(Integer, ForeignKey("tags.id"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    parent = relationship("Tag", remote_side=[id], backref="children")
    resources = relationship("Resource", secondary="resource_tags", back_populates="tags")


class ResourceTag(Base):
    __tablename__ = "resource_tags"
    __table_args__ = (
        UniqueConstraint("resource_id", "tag_id", name="uq_resource_tag"),
        Index("ix_resource_tags_tag_id", "tag_id"),
        Index("ix_resource_tags_resource_id", "resource_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    resource_id = Column(Integer, ForeignKey("resources.id", ondelete="CASCADE"), nullable=False)
    tag_id = Column(Integer, ForeignKey("tags.id", ondelete="CASCADE"), nullable=False)


class TagCoOccurrence(Base):
    __tablename__ = "tag_co_occurrence"
    __table_args__ = (
        UniqueConstraint("tag_id_a", "tag_id_b", name="uq_co_occurrence_pair"),
        Index("ix_co_occ_tag_a", "tag_id_a"),
        Index("ix_co_occ_tag_b", "tag_id_b"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    tag_id_a = Column(Integer, ForeignKey("tags.id", ondelete="CASCADE"), nullable=False)
    tag_id_b = Column(Integer, ForeignKey("tags.id", ondelete="CASCADE"), nullable=False)
    count = Column(Integer, nullable=False, default=0)
