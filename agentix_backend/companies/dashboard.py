from django.db.models import Count, Exists, OuterRef, Q
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from documents.models import CompanyDocument, DocumentChunk
from documents.rag import RagError, embedding_space
from integrations.models import Connection
from projects.models import Project
from workforce.models import Department, Employee, EmployeeAIProfile

from .models import CompanyUser


PROJECT_FIELDS = ('id', 'name', 'status', 'deadline', 'created_at')
TERMINAL_PROJECT_STATUSES = ('complete', 'completed', 'cancelled', 'canceled')
PROJECT_LIST_LIMIT = 5


def workforce_distributions(company_id):
    employees = Employee.objects.filter(department__company_id=company_id)
    availability = {
        f'availability_{key}': Q(ai_profile__availability_status=key)
        for key in EmployeeAIProfile.AvailabilityStatus.values
    }
    employment = {
        f'employment_{key}': Q(ai_profile__employment_status=key)
        for key in EmployeeAIProfile.EmploymentStatus.values
    }
    workload = {
        'workload_under_50': Q(ai_profile__current_workload__lt=50),
        'workload_from_50_to_99': Q(
            ai_profile__current_workload__gte=50,
            ai_profile__current_workload__lt=100,
        ),
        'workload_at_least_100': Q(ai_profile__current_workload__gte=100),
    }
    counts = employees.aggregate(
        total=Count('pk'),
        **{
            key: Count('pk', filter=condition)
            for key, condition in {**availability, **employment, **workload}.items()
        },
    )

    def distribution(categories, prefix):
        rows = [
            {'key': key.removeprefix(prefix), 'count': counts[key]}
            for key in categories
        ]
        rows.append({'key': 'unknown', 'count': counts['total'] - sum(row['count'] for row in rows)})
        return rows

    return {
        'availability_distribution': distribution(availability, 'availability_'),
        'employment_distribution': distribution(employment, 'employment_'),
        'workload_distribution': distribution(workload, 'workload_'),
    }, counts['total']


def document_indexing(company_id):
    chunks = DocumentChunk.objects.filter(document_id=OuterRef('pk'))
    try:
        space = embedding_space()
    except RagError:
        space = None
    incompatible = chunks.exclude(space=space) if space else chunks
    documents = CompanyDocument.objects.filter(company_id=company_id).annotate(
        has_chunks=Exists(chunks),
        has_incompatible_chunks=Exists(incompatible),
    )
    return documents.aggregate(
        indexed=Count('pk', filter=Q(has_chunks=True, has_incompatible_chunks=False)),
        stale=Count('pk', filter=Q(has_incompatible_chunks=True)),
        not_indexed=Count('pk', filter=Q(has_chunks=False)),
    )


class CompanyDashboardView(APIView):
    permission_classes = (IsAuthenticated,)
    http_method_names = ('get', 'head', 'options')

    def get(self, request, pk):
        membership = get_object_or_404(
            CompanyUser.objects.only('company_id'),
            user=request.user,
            company_id=pk,
        )
        company_id = membership.company_id
        departments = list(
            Department.objects.filter(company_id=company_id)
            .values('id', 'name')
            .annotate(count=Count('employees'))
            .order_by('name', 'id')
        )
        workforce, employee_count = workforce_distributions(company_id)
        projects = Project.objects.filter(company_id=company_id)
        statuses = list(
            projects.values(key=Lower('status'))
            .annotate(count=Count('pk'))
            .order_by('key')
        )
        recent = list(projects.order_by('-created_at', '-id').values(*PROJECT_FIELDS)[:PROJECT_LIST_LIMIT])
        deadlines = list(
            projects.filter(deadline__gte=timezone.localdate())
            .alias(status_key=Lower('status'))
            .exclude(status_key__in=TERMINAL_PROJECT_STATUSES)
            .order_by('deadline', 'id')
            .values(*PROJECT_FIELDS)[:PROJECT_LIST_LIMIT]
        )
        connections = list(
            Connection.objects.filter(company_id=company_id, status__iexact='connected')
            .order_by('provider', 'id')
            .values('id', 'provider', 'account_name')
        )
        for connection in connections:
            # Gmail OAuth mirrors a user's private mailbox into legacy company metadata.
            provider_key = ''.join(char for char in connection['provider'].lower() if char.isalnum())
            if provider_key in {'gmail', 'google', 'googlegmail'}:
                connection['account_name'] = None
        indexing = document_indexing(company_id)
        return Response({
            'totals': {
                'employees': employee_count,
                'departments': len(departments),
                'projects': sum(row['count'] for row in statuses),
                'documents': sum(indexing.values()),
            },
            'department_distribution': departments,
            **workforce,
            'project_status_distribution': statuses,
            'recent_projects': recent,
            'upcoming_deadlines': deadlines,
            'connected_integrations': connections,
            'document_indexing': indexing,
        })
