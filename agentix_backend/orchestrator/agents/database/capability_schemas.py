from datetime import date
from typing import Literal

from pydantic import Field, model_validator

from orchestrator.core.plan_schemas import Contract


class PageInput(Contract):
    limit: int = Field(default=25, ge=1, le=25)
    offset: int = Field(default=0, ge=0, le=1_000_000)


class ProjectGetInput(Contract):
    project_id: int = Field(gt=0)


class ProjectListInput(PageInput):
    search: str | None = Field(default=None, max_length=255)
    status: str | None = Field(default=None, max_length=50)


class ProjectUpdateInput(ProjectGetInput):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    status: str | None = Field(default=None, max_length=50)
    priority: str | None = Field(default=None, max_length=50)
    start_date: str | None = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$')
    deadline: str | None = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$')

    @model_validator(mode='after')
    def validate_changes(self):
        if not self.model_fields_set.intersection({
            'name', 'description', 'status', 'priority', 'start_date', 'deadline',
        }):
            raise ValueError('At least one project field must be provided.')
        for field in ('start_date', 'deadline'):
            value = getattr(self, field)
            if value is not None:
                date.fromisoformat(value)
        return self


class EmployeeGetInput(Contract):
    employee_id: int = Field(gt=0)


class EmployeeListInput(PageInput):
    search: str | None = Field(default=None, max_length=255)
    department_id: int | None = Field(default=None, gt=0)
    skill: str | None = Field(default=None, max_length=150)
    order_by: Literal['performance_score', 'experience_years', 'completed_projects'] | None = None


class EmployeeCreateInput(Contract):
    department_id: int = Field(gt=0)
    employee_code: str = Field(min_length=1, max_length=50)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=5000)
    date_of_birth: str | None = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$')

    @model_validator(mode='after')
    def validate_birth_date(self):
        if self.date_of_birth is not None:
            date.fromisoformat(self.date_of_birth)
        return self


class EmployeeUpdateInput(EmployeeGetInput):
    department_id: int | None = Field(default=None, gt=0)
    employee_code: str | None = Field(default=None, min_length=1, max_length=50)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=5000)
    date_of_birth: str | None = Field(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$')

    @model_validator(mode='after')
    def validate_changes(self):
        fields = self.model_fields_set - {'employee_id'}
        if not fields:
            raise ValueError('At least one employee field must be provided.')
        if 'date_of_birth' in fields and self.date_of_birth is not None:
            date.fromisoformat(self.date_of_birth)
        return self


class EmployeeProfileGetInput(EmployeeGetInput):
    pass


class EmployeeProfileFields(Contract):
    job_title: str | None = Field(default=None, max_length=150)
    education: str | None = Field(default=None, max_length=255)
    experience_years: float | None = Field(default=None, allow_inf_nan=False)
    performance_score: float | None = Field(default=None, allow_inf_nan=False)
    availability_status: Literal[
        'available', 'partially_available', 'unavailable',
    ] | None = None
    current_workload: float | None = Field(default=None, allow_inf_nan=False)
    previous_project_score: float | None = Field(default=None, allow_inf_nan=False)
    completed_projects: int | None = Field(default=None, ge=0)
    employment_status: Literal['active', 'inactive', 'on_leave'] | None = None


class EmployeeProfileCreateInput(EmployeeProfileFields):
    employee_id: int = Field(gt=0)


class EmployeeProfileUpdateInput(EmployeeProfileFields):
    employee_id: int = Field(gt=0)

    @model_validator(mode='after')
    def validate_changes(self):
        if not self.model_fields_set.intersection({
            'job_title', 'education', 'experience_years', 'performance_score',
            'availability_status', 'current_workload', 'previous_project_score',
            'completed_projects', 'employment_status',
        }):
            raise ValueError('At least one profile field must be provided.')
        return self


class EmployeeSkillListInput(PageInput):
    employee_id: int | None = Field(default=None, gt=0)
    skill_id: int | None = Field(default=None, gt=0)


class EmployeeSkillAssignInput(Contract):
    employee_id: int = Field(gt=0)
    skill_id: int = Field(gt=0)
    proficiency: float | None = Field(default=None, allow_inf_nan=False)
    years_experience: float = Field(default=0, allow_inf_nan=False)


class EmployeeSkillUpdateInput(Contract):
    employee_skill_id: int = Field(gt=0)
    employee_id: int | None = Field(default=None, gt=0)
    skill_id: int | None = Field(default=None, gt=0)
    proficiency: float | None = Field(default=None, allow_inf_nan=False)
    years_experience: float | None = Field(default=None, allow_inf_nan=False)

    @model_validator(mode='after')
    def validate_changes(self):
        if not self.model_fields_set.intersection({
            'employee_id', 'skill_id', 'proficiency', 'years_experience',
        }):
            raise ValueError('At least one skill-assignment field must be provided.')
        return self


class EmployeeSkillRemoveInput(Contract):
    employee_skill_id: int = Field(gt=0)


class DepartmentGetInput(Contract):
    department_id: int = Field(gt=0)


class DepartmentListInput(PageInput):
    search: str | None = Field(default=None, max_length=150)


class DepartmentCreateInput(Contract):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)


class DepartmentUpdateInput(DepartmentGetInput):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)

    @model_validator(mode='after')
    def validate_changes(self):
        if not self.model_fields_set.intersection({'name', 'description'}):
            raise ValueError('At least one department field must be provided.')
        return self


class SkillGetInput(Contract):
    skill_id: int = Field(gt=0)


class SkillListInput(PageInput):
    search: str | None = Field(default=None, max_length=150)
    category: str | None = Field(default=None, max_length=100)


class SkillCreateInput(Contract):
    name: str = Field(min_length=1, max_length=150)
    category: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=5000)


class SkillUpdateInput(SkillGetInput):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    category: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=5000)

    @model_validator(mode='after')
    def validate_changes(self):
        if not self.model_fields_set.intersection({'name', 'category', 'description'}):
            raise ValueError('At least one skill field must be provided.')
        return self


class AIAgentGetInput(Contract):
    ai_agent_id: int = Field(gt=0)


class AIAgentListInput(PageInput):
    search: str | None = Field(default=None, max_length=255)
    status: str | None = Field(default=None, max_length=50)


class AIAgentCreateInput(Contract):
    name: str = Field(min_length=1, max_length=150)
    agent_type: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=10000)
    capabilities: str | None = Field(default=None, max_length=10000)
    status: str = Field(default='active', max_length=50)


class AIAgentUpdateInput(AIAgentGetInput):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    agent_type: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=10000)
    capabilities: str | None = Field(default=None, max_length=10000)
    status: str | None = Field(default=None, max_length=50)

    @model_validator(mode='after')
    def validate_changes(self):
        if not self.model_fields_set.intersection({
            'name', 'agent_type', 'description', 'capabilities', 'status',
        }):
            raise ValueError('At least one AI agent field must be provided.')
        return self


class ProjectSummary(Contract):
    id: int
    name: str
    description: str | None
    status: str
    priority: str
    start_date: str | None
    deadline: str | None
    created_at: str
    requirement_count: int
    member_count: int


class ProjectListOutput(Contract):
    projects: list[ProjectSummary]
    total: int
    limit: int
    offset: int


class ProjectMutationOutput(Contract):
    project: ProjectSummary
    duplicate_recovered: bool = False


class ProjectDeleteOutput(Contract):
    project_id: int
    deleted: Literal[True]
    duplicate_recovered: bool = False


class EmployeeRecord(Contract):
    id: int
    department_id: int
    department_name: str
    employee_code: str
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    address: str | None
    date_of_birth: str | None
    created_at: str


class EmployeeRankingRecord(EmployeeRecord):
    employee_name: str
    rank: int
    job_title: str | None
    experience_years: str | None
    performance_score: str | None
    availability_status: str | None
    current_workload: str | None


class EmployeeListOutput(Contract):
    employees: list[EmployeeRecord | EmployeeRankingRecord]
    total: int
    limit: int
    offset: int
    order_by: Literal['performance_score', 'experience_years', 'completed_projects'] | None = None


class EmployeeOutput(Contract):
    employee: EmployeeRecord
    duplicate_recovered: bool = False


class EmployeeDeleteOutput(Contract):
    employee_id: int
    deleted: Literal[True]
    duplicate_recovered: bool = False


class EmployeeProfileRecord(Contract):
    id: int
    employee_id: int
    job_title: str | None
    education: str | None
    experience_years: str
    performance_score: str | None
    availability_status: str
    current_workload: str
    previous_project_score: str | None
    completed_projects: int
    employment_status: str
    updated_at: str


class EmployeeProfileOutput(Contract):
    profile: EmployeeProfileRecord
    duplicate_recovered: bool = False


class EmployeeProfileDeleteOutput(Contract):
    employee_id: int
    deleted: Literal[True]
    duplicate_recovered: bool = False


class EmployeeSkillRecord(Contract):
    id: int
    employee_id: int
    employee_name: str
    skill_id: int
    skill_name: str
    proficiency: str | None
    years_experience: str


class EmployeeSkillListOutput(Contract):
    assignments: list[EmployeeSkillRecord]
    total: int
    limit: int
    offset: int


class EmployeeSkillOutput(Contract):
    assignment: EmployeeSkillRecord
    duplicate_recovered: bool = False


class EmployeeSkillDeleteOutput(Contract):
    employee_skill_id: int
    removed: Literal[True]
    duplicate_recovered: bool = False


class DepartmentRecord(Contract):
    id: int
    name: str
    description: str | None
    created_at: str
    employee_count: int


class DepartmentListOutput(Contract):
    departments: list[DepartmentRecord]
    total: int
    limit: int
    offset: int


class DepartmentOutput(Contract):
    department: DepartmentRecord
    duplicate_recovered: bool = False


class DepartmentDeleteOutput(Contract):
    department_id: int
    deleted: Literal[True]
    duplicate_recovered: bool = False


class SkillRecord(Contract):
    id: int
    name: str
    category: str | None
    description: str | None
    created_at: str
    assignment_count: int


class SkillListOutput(Contract):
    skills: list[SkillRecord]
    total: int
    limit: int
    offset: int


class SkillOutput(Contract):
    skill: SkillRecord
    duplicate_recovered: bool = False


class SkillDeleteOutput(Contract):
    skill_id: int
    deleted: Literal[True]
    duplicate_recovered: bool = False


class AIAgentRecord(Contract):
    id: int
    name: str
    agent_type: str | None
    description: str | None
    capabilities: str | None
    status: str
    created_at: str
    project_member_count: int
    recommendation_count: int


class AIAgentListOutput(Contract):
    agents: list[AIAgentRecord]
    total: int
    limit: int
    offset: int


class AIAgentOutput(Contract):
    ai_agent: AIAgentRecord
    duplicate_recovered: bool = False


class AIAgentDeleteOutput(Contract):
    ai_agent_id: int
    deleted: Literal[True]
    duplicate_recovered: bool = False
