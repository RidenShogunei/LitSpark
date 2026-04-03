"""API schemas."""

from pydantic import BaseModel, Field


class CreateThreadFromTextRequest(BaseModel):
    topic: str = Field(min_length=3)
    title: str = Field(min_length=3)
    text: str = Field(min_length=50)
    authors: list[str] = Field(default_factory=list)
    source_url: str | None = None
    year: int | None = None


class CreateThreadFromDoiRequest(BaseModel):
    topic: str = Field(min_length=3)
    doi: str = Field(min_length=5)


class CreateThreadFromArxivRequest(BaseModel):
    topic: str = Field(min_length=3)
    arxiv_id: str = Field(min_length=5)


class CreateThreadFromPdfRequest(BaseModel):
    topic: str = Field(min_length=3)
    pdf_path: str = Field(min_length=3)


class ReviewIdeaRequest(BaseModel):
    status: str = Field(min_length=4)
    review_note: str = ""


class UpdateProviderSettingsRequest(BaseModel):
    anthropic_base_url: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = Field(default="claude-sonnet-4-5", min_length=3)


class ArxivSearchRequest(BaseModel):
    query: str = Field(min_length=3)
    max_results: int = Field(default=6, ge=1, le=12)


class DiscoverySearchRequest(BaseModel):
    query: str = Field(min_length=3)
    max_results: int = Field(default=8, ge=1, le=12)
    source: str = Field(default="all", min_length=3)


class TopicCollectionRequest(BaseModel):
    topic: str = Field(min_length=3)
    rounds: int = Field(default=3, ge=1, le=6)
    source: str = Field(default="all", min_length=3)
    per_round: int = Field(default=6, ge=1, le=12)
    min_score: float = Field(default=0.2, ge=0.0, le=1.0)
    include_expansion: bool = True


class ExpandPaperNetworkRequest(BaseModel):
    doi: str = ""
    title: str = ""
    max_results: int = Field(default=6, ge=1, le=12)


class BulkImportItem(BaseModel):
    import_kind: str = ""
    import_value: str = ""
    title: str = ""
    source_url: str = ""
    pdf_url: str = ""
    doi: str = ""


class BulkImportRequest(BaseModel):
    topic: str = Field(min_length=3)
    items: list[BulkImportItem] = Field(default_factory=list)
    prefer_pdf_download: bool = False
    combine_into_one: bool = False
