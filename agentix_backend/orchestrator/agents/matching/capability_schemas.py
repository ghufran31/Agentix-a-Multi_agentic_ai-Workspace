from typing import Self

from pydantic import Field, field_validator, model_validator

from orchestrator.core.plan_schemas import Contract
from .schemas import MatchingResponse


class SaveRecommendationsInput(Contract):
    ranking: MatchingResponse


class SaveRecommendationsOutput(Contract):
    project_id: int
    recommendation_ids: list[int] = Field(max_length=25)
    saved_count: int = Field(ge=0, le=25)
    duplicate_recovered: bool = False


class RecommendationListInput(Contract):
    project_id: int = Field(gt=0)
    status: str | None = Field(default=None, min_length=1, max_length=50)
    offset: int = Field(default=0, ge=0, le=10000)
    limit: int = Field(default=10, ge=1, le=25)


class RecommendationRecord(Contract):
    id: int
    project_id: int
    employee_id: int | None
    ai_agent_id: int | None
    recommended_role: str | None
    score: str
    rank: int
    reason: str | None
    status: str
    created_at: str

    @model_validator(mode='after')
    def require_one_candidate(self) -> Self:
        if (self.employee_id is None) == (self.ai_agent_id is None):
            raise ValueError('A recommendation must contain exactly one candidate.')
        return self


class RecommendationListOutput(Contract):
    project_id: int
    recommendations: list[RecommendationRecord] = Field(max_length=25)
    total: int = Field(ge=0)
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=25)


class UpdateRecommendationStatusInput(Contract):
    project_id: int = Field(gt=0)
    recommendation_id: int = Field(gt=0)
    status: str = Field(min_length=1, max_length=50)

    @field_validator('status')
    @classmethod
    def non_whitespace_status(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError('Status must not be blank.')
        return value


class UpdateRecommendationStatusOutput(Contract):
    recommendation: RecommendationRecord
    duplicate_recovered: bool = False


class AssignProjectMemberInput(Contract):
    project_id: int = Field(gt=0)
    recommendation_id: int = Field(gt=0)
    role: str | None = Field(default=None, max_length=150)


class AssignProjectMemberOutput(Contract):
    project_id: int
    project_member_id: int
    recommendation_id: int
    employee_id: int | None
    ai_agent_id: int | None
    role: str | None
    member_type: str
    status: str
    duplicate_recovered: bool = False

    @model_validator(mode='after')
    def require_one_candidate(self) -> Self:
        if (self.employee_id is None) == (self.ai_agent_id is None):
            raise ValueError('A project assignment must contain exactly one candidate.')
        return self


class RemoveProjectMemberInput(Contract):
    project_id: int = Field(gt=0)
    project_member_id: int = Field(gt=0)


class RemoveProjectMemberOutput(Contract):
    project_id: int
    project_member_id: int
    removed: bool
    duplicate_recovered: bool = False
