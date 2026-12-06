from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    email: str
    password: str


class LoginOut(BaseModel):
    token: str
    name: str
    role: str = "jeweller"


class GenerateIn(BaseModel):
    prompt: str = Field(min_length=3, max_length=500)
    count: int = Field(default=4, ge=1, le=4)


class DesignOut(BaseModel):
    id: str
    prompt: str
    similarity: float
    similarity_level: str
    quality: str
    status: str
    created_at: str
    can_approve: bool
    attempts: int = 1
    match_source: str = "reference"
    review_note: str = ""


class RecordOut(BaseModel):
    record_id: str
    design_id: str
    prompt: str
    fingerprint: str
    similarity: float
    quality: str
    created_at: str
    downloads: int
    reviewed_by: str = ""


class ReviewItem(BaseModel):
    design_id: str
    tenant_id: str
    prompt: str
    similarity: float
    similarity_level: str
    quality: str
    match_source: str
    attempts: int
    created_at: str


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    note: str = Field(default="", max_length=500)
