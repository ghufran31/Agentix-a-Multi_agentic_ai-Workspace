from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from companies.models import Company, CompanyUser
from documents.models import CompanyDocument, DocumentChunk
from documents.rag import embedding_space
from documents.vector import vector_literal
from integrations.models import Connection
from projects.models import Project
from workforce.models import Department, Employee, EmployeeAIProfile


class CompanyDashboardTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.owner = users.objects.create_user(username='dashboard-owner', password='Check-only-peer-29!')
        cls.member = users.objects.create_user(username='dashboard-member')
        cls.outsider = users.objects.create_user(username='dashboard-other', is_superuser=True)
        cls.company = Company.objects.create(created_by_user=cls.owner, name='Design Studio')
        cls.other = Company.objects.create(created_by_user=cls.outsider, name='Other Company')
        CompanyUser.objects.bulk_create([
            CompanyUser(company=cls.company, user=cls.owner, role=CompanyUser.Role.OWNER),
            CompanyUser(company=cls.company, user=cls.member, role=CompanyUser.Role.MEMBER),
            CompanyUser(company=cls.other, user=cls.outsider, role=CompanyUser.Role.OWNER),
        ])

    def get_dashboard(self, company=None):
        return self.client.get(reverse('company-dashboard', args=[(company or self.company).pk]))

    def test_authentication_and_membership(self):
        self.assertEqual(self.get_dashboard().status_code, 401)
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.get_dashboard().status_code, 404)
        self.client.force_authenticate(self.member)
        self.assertEqual(self.get_dashboard(self.other).status_code, 404)
        self.assertEqual(self.get_dashboard().status_code, 200)
        self.assertEqual(
            self.client.post(reverse('company-dashboard', args=[self.company.pk]), {}).status_code,
            405,
        )

    def test_aggregates_isolation_cutoffs_and_query_bound(self):
        dept = Department.objects.create(company=self.company, name='Engineering')
        Department.objects.create(company=self.company, name='Operations')
        other_dept = Department.objects.create(company=self.other, name='External')
        Employee.objects.create(department=other_dept, employee_code='X', first_name='X', last_name='Y')
        for index, settings in enumerate((
            {'availability_status': 'available', 'employment_status': 'active', 'current_workload': 49.5},
            {'availability_status': 'partially_available', 'employment_status': 'on_leave', 'current_workload': 99.99},
            {'availability_status': 'unavailable', 'employment_status': 'inactive', 'current_workload': 100},
            None,
        )):
            employee = Employee.objects.create(
                department=dept, employee_code=str(index), first_name='A', last_name='B',
            )
            if settings is not None:
                EmployeeAIProfile.objects.create(employee=employee, **settings)

        today = timezone.localdate()
        active = Project.objects.create(company=self.company, name='Due today', status='active', deadline=today)
        Project.objects.create(company=self.company, name='Past', status='active', deadline=today - timedelta(days=1))
        Project.objects.create(company=self.company, name='Finished', status='Completed', deadline=today)
        Project.objects.create(company=self.other, name='External', status='active', deadline=today)
        integration = Connection.objects.create(
            company=self.company, provider='Google', status='connected', account_name='private@example.test',
        )
        Connection.objects.create(company=self.company, provider='Inactive', status='disconnected')
        Connection.objects.create(company=self.other, provider='External', status='connected')
        space = embedding_space()
        for title, spaces in [('Indexed', [space]), ('Stale', [space, 'mismatched']), ('Pending', [])]:
            doc = CompanyDocument.objects.create(company=self.company, title=title)
            DocumentChunk.objects.bulk_create([
                DocumentChunk(document=doc, position=position, text='fixture',
                              vector=vector_literal([1] + [0] * 767),
                              digest='test', space=chunk_space, chunk_size=900, chunk_overlap=120)
                for position, chunk_space in enumerate(spaces)
            ])
        CompanyDocument.objects.create(company=self.other, title='External')
        self.client.force_authenticate(self.member)
        with self.assertNumQueries(8):
            response = self.get_dashboard()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['totals'], {'employees': 4, 'departments': 2, 'projects': 3, 'documents': 3})
        self.assertEqual([(row['name'], row['count']) for row in data['department_distribution']],
                         [('Engineering', 4), ('Operations', 0)])
        distributions = {
            'availability_distribution': ('available', 'partially_available', 'unavailable', 'unknown'),
            'employment_distribution': ('active', 'inactive', 'on_leave', 'unknown'),
            'workload_distribution': ('under_50', 'from_50_to_99', 'at_least_100', 'unknown'),
        }
        for field, keys in distributions.items():
            self.assertEqual({row['key']: row['count'] for row in data[field]}, dict.fromkeys(keys, 1))
        self.assertEqual(data['project_status_distribution'],
                         [{'key': 'active', 'count': 2}, {'key': 'completed', 'count': 1}])
        self.assertEqual({row['id'] for row in data['recent_projects']},
                         set(Project.objects.filter(company=self.company).values_list('id', flat=True)))
        self.assertEqual([row['id'] for row in data['upcoming_deadlines']], [active.pk])
        self.assertEqual(data['connected_integrations'],
                         [{'id': integration.pk, 'provider': 'Google', 'account_name': None}])
        self.assertEqual(data['document_indexing'], {'indexed': 1, 'stale': 1, 'not_indexed': 1})

    def test_empty_company_with_actual_jwt(self):
        token_response = self.client.post(
            reverse('login'), {'username': self.owner.username, 'password': 'Check-only-peer-29!'},
            format='json',
        )
        self.assertEqual(token_response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + token_response.data['access'])
        data = self.get_dashboard().json()
        self.assertTrue(all(value == 0 for value in data['totals'].values()))
        self.assertTrue(all(value == 0 for value in data['document_indexing'].values()))
        for key in ('department_distribution', 'project_status_distribution',
                    'recent_projects', 'upcoming_deadlines', 'connected_integrations'):
            self.assertEqual(data[key], [])
        for key in ('availability_distribution', 'employment_distribution', 'workload_distribution'):
            self.assertTrue(all(row['count'] == 0 for row in data[key]))
