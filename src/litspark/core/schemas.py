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
