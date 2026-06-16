from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class TagCreate(BaseModel):
    name: str = Field(..., max_length=128)
    parent_id: Optional[int] = None


class TagUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=128)
    parent_id: Optional[int] = None


class TagOut(BaseModel):
    id: int
    name: str
    parent_id: Optional[int] = None
    created_at: datetime
    resource_count: int = 0

    model_config = {"from_attributes": True}


class TagTreeNode(TagOut):
    children: list["TagTreeNode"] = []
    total_resource_count: int = 0

    model_config = {"from_attributes": True}


class TagMergeRequest(BaseModel):
    source_tag_id: int
    target_tag_id: int


class BatchMoveRequest(BaseModel):
    tag_ids: list[int]
    new_parent_id: Optional[int] = None


class ResourceCreate(BaseModel):
    title: str = Field(..., max_length=256)
    resource_type: str = Field(..., max_length=32)
    url: str = ""
    tag_ids: list[int] = []


class ResourceUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=256)
    resource_type: Optional[str] = Field(None, max_length=32)
    url: Optional[str] = None
    tag_ids: Optional[list[int]] = None


class ResourceOut(BaseModel):
    id: int
    title: str
    resource_type: str
    url: str
    created_at: datetime
    updated_at: datetime
    tags: list[TagOut] = []

    model_config = {"from_attributes": True}


class SearchRequest(BaseModel):
    and_tag_ids: list[int] = Field(default_factory=list)
    or_tag_ids: list[int] = Field(default_factory=list)
    not_tag_ids: list[int] = Field(default_factory=list)
    include_children: bool = True
    resource_type: Optional[str] = None
    title_keyword: Optional[str] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class MatchedTagInfo(BaseModel):
    tag_id: int
    tag_name: str
    match_type: str


class SearchResourceOut(BaseModel):
    id: int
    title: str
    resource_type: str
    url: str
    created_at: datetime
    updated_at: datetime
    tags: list[TagOut] = []
    matched_tags: list[MatchedTagInfo] = []

    model_config = {"from_attributes": True}


class SearchResult(BaseModel):
    total: int
    page: int
    page_size: int
    resources: list[SearchResourceOut]


class TagFrequency(BaseModel):
    tag_id: int
    tag_name: str
    count: int


class RelatedTag(BaseModel):
    tag_id: int
    tag_name: str
    co_occurrence_count: int
    jaccard_similarity: float


class NextCandidateRequest(BaseModel):
    selected_tag_ids: list[int]
    limit: int = Field(10, ge=1, le=50)


class NextCandidateTag(BaseModel):
    tag_id: int
    tag_name: str
    score: float
    co_occurrence_count: int
