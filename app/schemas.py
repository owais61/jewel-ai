from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    email: str
    password: str


class LoginOut(BaseModel):
    token: str
    name: str
    role: str = "jeweller"


class GenerateIn(BaseModel):
    prompt: str = Field(min_length=3, max_length=1000)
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


class StoneIn(BaseModel):
    kind: str = Field(min_length=1, max_length=60)
    count: int = Field(ge=1, le=10000)
    carat: float = Field(default=0, ge=0, le=10000)


class PassportIn(BaseModel):
    gold_carat: int = Field(ge=1, le=24)
    gold_weight_g: float = Field(gt=0, le=100000)
    stones: list[StoneIn] = Field(default_factory=list, max_length=30)
    maker: str = Field(min_length=1, max_length=120)
    made_on: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    notes: str = Field(default="", max_length=500)


class PassportOut(BaseModel):
    record_id: str
    public_id: str
    url: str
