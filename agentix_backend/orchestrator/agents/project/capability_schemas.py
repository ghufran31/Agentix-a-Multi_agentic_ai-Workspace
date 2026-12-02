from datetime import date
from typing import Literal

from pydantic import Field, field_validator, model_validator

from orchestrator.agents.project.schemas import ProjectAgentOutput
from orchestrator.core.plan_schemas import Contract


class ProjectInput(Contract):
    project_id: int = Field(gt=0)


class RequirementListInput(ProjectInput):
    limit: int = Field(default=25, ge=1, le=25)
    offset: int = Field(default=0, ge=0, le=1_000_000)


class RequirementGetInput(ProjectInput):
    requirement_id: int = Field(gt=0)


class RequirementCreateInput(ProjectInput):
    requirement: str = Field(min_length=1, max_length=10000)
    required_skills: str | None = Field(default=None, max_length=5000)
    required_roles: str | None = Field(default=None, max_length=5000)
    priority: str = Field(default='medium', min_length=1, max_length=50)
    deadline: str | None = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$')

    @field_validator('deadline')
    @classmethod
    def validate_deadline(cls, value):
        if value is not None:
            date.fromisoformat(value)
        return value


class RequirementUpdateInput(RequirementGetInput):
    requirement: str | None = Field(default=None, min_length=1, max_length=10000)
    required_skills: str | None = Field(default=None, max_length=5000)
    required_roles: str | None = Field(default=None, max_length=5000)
    priority: str | None = Field(default=None, min_length=1, max_length=50)
    deadline: str | None = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$')

    @field_validator('deadline')
    @classmethod
    def validate_deadline(cls, value):
        if value is not None:
            date.fromisoformat(value)
        return value

    @model_validator(mode='after')
    def validate_changes(self):
        fields = self.model_fields_set - {'project_id', 'requirement_id'}
        if not fields:
            raise ValueError('At least one requirement field must be provided.')
        if 'requirement' in fields and self.requirement is None:
            raise ValueError('Requirement text cannot be null.')
        if 'priority' in fields and self.priority is None:
            raise ValueError('Requirement priority cannot be null.')
        return self


class RequirementRecord(Contract):
    id: int = Field(gt=0)
    project_id: int = Field(gt=0)
    requirement: str = Field(max_length=10000)
    required_skills: str | None = Field(max_length=5000)
    required_roles: str | None = Field(max_length=5000)
    priority: str = Field(max_length=50)
    deadline: str | None = Field(max_length=10)
    created_at: str = Field(max_length=40)


class RequirementListOutput(Contract):
    project_id: int = Field(gt=0)
    requirements: list[RequirementRecord] = Field(max_length=25)
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=25)
    offset: int = Field(ge=0)


class RequirementGetOutput(Contract):
    requirement: RequirementRecord


class RequirementMutationOutput(Contract):
    requirement: RequirementRecord
    duplicate_recovered: bool = False


class RequirementDeleteOutput(Contract):
    project_id: int = Field(gt=0)
    requirement_id: int = Field(gt=0)
    deleted: bool
    duplicate_recovered: bool = False


class ProjectTeamInput(ProjectInput):
    limit: int = Field(default=25, ge=1, le=25)
    offset: int = Field(default=0, ge=0, le=1_000_000)


class ProjectTeamMember(Contract):
    project_member_id: int = Field(gt=0)
    employee_id: int | None = Field(default=None, gt=0)
    ai_agent_id: int | None = Field(default=None, gt=0)
    candidate_type: Literal['employee', 'ai_agent']
    candidate_name: str = Field(max_length=300)
    role: str | None = Field(max_length=150)
    member_type: str = Field(max_length=50)
    status: str = Field(max_length=50)
    assigned_at: str = Field(max_length=40)

    @model_validator(mode='after')
    def candidate_matches_type(self):
        if (self.employee_id is None) == (self.ai_agent_id is None):
            raise ValueError('A project team row must have exactly one candidate.')
        if (self.candidate_type == 'employee') != (self.employee_id is not None):
            raise ValueError('Candidate type must match the assigned candidate.')
        return self


class ProjectTeamOutput(Contract):
    project_id: int = Field(gt=0)
    members: list[ProjectTeamMember] = Field(max_length=25)
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=25)
    offset: int = Field(ge=0)


class ProjectAnalyzeInput(ProjectInput):
    requested_changes: str = Field(min_length=1, max_length=4000)


class ProjectSummary(Contract):
    id: int = Field(gt=0)
    name: str = Field(max_length=255)
    description: str | None = Field(max_length=10000)
    status: str = Field(max_length=50)
    priority: str = Field(max_length=50)
    start_date: str | None = Field(max_length=10)
    deadline: str | None = Field(max_length=10)


class ProjectAnalysisOutput(Contract):
    project: ProjectSummary
    current_requirement_count: int = Field(ge=0)
    answer: str = Field(max_length=10000)
    proposal: ProjectAgentOutput
