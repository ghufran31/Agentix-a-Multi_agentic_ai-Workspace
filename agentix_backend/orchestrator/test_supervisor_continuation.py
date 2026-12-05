from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TransactionTestCase

from agents.models import AIAgent
from companies.models import Company, CompanyUser
from orchestrator.core.agent_registry import specialist_registry
from orchestrator.core.execution_context import ExecutionContext
from orchestrator.graph.checkpoints import open_postgres_checkpoints
from orchestrator.graph.clarifications import continue_draft
from orchestrator.graph.conversations import SupervisorConversations
from orchestrator.graph.entities import entity_lookup, resolve_entity
from projects.models import Project, ProjectRequirement
from workforce.models import Department, Employee, EmployeeAIProfile, Skill


class ClarificationSchemaTests(SimpleTestCase):
    def test_direct_entity_lookup_preserves_multi_operation_and_profile_intent(self):
        visible = {'database.get_employee': True}
        self.assertIsNotNone(entity_lookup('Find employee Noor.', visible))
        self.assertIsNone(entity_lookup('Show employee profile for Noor.', visible))
        self.assertIsNone(entity_lookup('Find employee Noor and update her title.', visible))

    def test_opaque_gmail_id_is_parsed_by_the_registered_schema(self):
        name = 'gmail.get_message'
        registry = specialist_registry()
        context = ExecutionContext(1, 2, frozenset({name}), frozenset({'gmail.read'}))
        pending = {'task_id': 'mail', 'field': 'message_id', 'draft': {
            'goal': 'Retrieve an email', 'tasks': [{
                'task_id': 'mail', 'capability': name, 'description': 'Retrieve the requested email.',
            }],
        }}
        decision = continue_draft(pending, 'Message id: 18d0abc123', registry.visible(context), None)
        self.assertEqual(decision.plan.tasks[0].inputs, {'message_id': '18d0abc123'})
        self.assertEqual(continue_draft(pending, '18d0abc123', {}, None).outcome, 'unsupported')


@patch.dict('os.environ', {'AGENTIX_CHECKPOINT_DSN': ''})
class SupervisorContinuationTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='continuation-owner')
        self.company = Company.objects.create(name='Continuation', created_by_user=self.user)
        CompanyUser.objects.create(user=self.user, company=self.company, role=CompanyUser.Role.OWNER)
        self.project = Project.objects.create(
            pk=4, company=self.company, name='Fixture', deadline=date.today() + timedelta(days=30),
        )
        self.planner = Mock()
        self.registry = specialist_registry()

    def service(self, store):
        return SupervisorConversations(
            self.registry, store, mode='real', planner=self.planner,
            grants=lambda _: ({'matching.rank', 'database.list_employees', 'database.get_employee', 'database.get_employee_profile',
                               'project.get_requirement', 'database.update_employee'},
                              {'projects.read', 'workforce.read', 'workforce.write', 'approvals.decide'}),
        )

    def test_new_topics_and_cancellation_do_not_resume_old_drafts(self):
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            caller = (self.user, self.company.pk)
            thread = service.create_thread(*caller)
            question = 'Find the best employees for my project.'
            self.assertEqual(service.turn(thread, *caller, question)['pending_request']['field'], 'project_id')
            greeting = service.turn(thread, *caller, 'Good morning, Agentix!')
            self.assertEqual(greeting['decision'].outcome, 'direct_response')
            self.assertIsNotNone(greeting['pending_request'])
            self.planner.invoke.return_value = {'parsed': {'outcome': 'unsupported', 'response': 'Not supported'}}
            changed = service.turn(thread, *caller, 'Research cloud deployment options.')
            self.assertIsNone(changed['pending_request'])
            self.assertEqual(changed['decision'].outcome, 'unsupported')
            self.planner.invoke.assert_not_called()
            service.turn(thread, *caller, question)
            cancelled = service.turn(thread, *caller, 'Please cancel that request.')
            self.assertIsNone(cancelled['pending_request'])
            self.assertEqual(cancelled['decision'].outcome, 'direct_response')

    def test_repeated_acknowledgements_end_the_clarification_without_dispatch(self):
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            caller = (self.user, self.company.pk)
            thread = service.create_thread(*caller)
            requested = service.turn(thread, *caller, 'Find employees for my project.')
            pending = requested['pending_request']
            self.assertIsNotNone(pending)
            for acknowledgement in (1, 2):
                state = service.turn(thread, *caller, 'Okay.')
                self.assertIsNone(state['plan'])
                self.assertEqual(state['pending_request']['acknowledgements'], acknowledgement)
                self.assertEqual(state['pending_request']['question'], pending['question'])
            state = service.turn(thread, *caller, 'Okay.')
            self.assertIsNone(state['plan'])
            self.assertIsNone(state['pending_request'])
            self.assertEqual(state['decision'].outcome, 'direct_response')
            self.planner.invoke.assert_not_called()

    def test_repeated_acknowledgements_also_clear_ambiguous_entity_choices(self):
        department = Department.objects.create(company=self.company, name='Ambiguous')
        for index, last in enumerate(('Saleh', 'Ahmed')):
            Employee.objects.create(department=department, employee_code=f'ACK-{index}',
                                    first_name='Noor', last_name=last)
        caller = (self.user, self.company.pk)
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(*caller)
            first = service.turn(thread, *caller, 'Find employee Noor.')
            token = first['pending_request']['entity_choices']['token']
            for _ in range(2):
                state = service.turn(thread, *caller, 'Okay.')
                self.assertEqual(state['pending_request']['entity_choices']['token'], token)
                self.assertIsNone(state['plan'])
        with open_postgres_checkpoints() as store:
            state = self.service(store).turn(thread, *caller, 'Okay.')
        self.assertIsNone(state['pending_request'])
        self.assertIsNone(state['plan'])
        self.planner.invoke.assert_not_called()

    def test_general_ranking_uses_recorded_metrics_in_active_company(self):
        dept = Department.objects.create(company=self.company, name='Backend Engineering')
        ambiguous_dept = Department.objects.create(company=self.company, name='Platform Engineering')
        other_owner = get_user_model().objects.create_user(username='outside-ranking-owner')
        other = Company.objects.create(name='Outside ranking', created_by_user=other_owner)
        other_dept = Department.objects.create(company=other, name='Outside')
        ids = []
        for index, score in enumerate((70, 91, 91, None, 99)):
            employee = Employee.objects.create(department=other_dept if index == 4 else dept,
                                               employee_code=f'R-{index}', first_name='Fixture', last_name=str(index))
            EmployeeAIProfile.objects.create(
                employee=employee, performance_score=score, job_title=f'Role {index}',
                experience_years=Decimal(index + 1),
                availability_status='partially_available', current_workload=Decimal(20 + index),
            )
            ids.append(employee.pk)
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(self.user, self.company.pk)
            state = service.turn(thread, self.user, self.company.pk, 'Show the top 2 employes.')
        self.assertEqual(state['plan'].tasks[0].capability, 'database.list_employees')
        output = state['results']['employee_ranking'].output
        self.assertEqual([employee['id'] for employee in output['employees']], ids[1:3])
        self.assertEqual([employee['rank'] for employee in output['employees']], [1, 2])
        self.assertEqual(output['employees'][0]['employee_name'], 'Fixture 1')
        self.assertEqual(output['employees'][0]['department_name'], dept.name)
        self.assertEqual(output['employees'][0]['job_title'], 'Role 1')
        self.assertEqual(output['employees'][0]['experience_years'], '2.00')
        self.assertEqual(output['employees'][0]['performance_score'], '91.00')
        self.assertEqual(output['employees'][0]['availability_status'], 'partially_available')
        self.assertEqual(output['employees'][0]['current_workload'], '21.00')
        self.assertEqual(output['total'], 3)
        self.assertEqual(output['order_by'], 'performance_score')
        self.planner.invoke.assert_not_called()

        with open_postgres_checkpoints() as store:
            service = self.service(store)
            for prompt in (
                'Find the top 3 employees in the Backend Engineering department based on their performance scores.',
                'Show the top 3 employees within Backend Eng using their performance scores.',
                f'List top 3 employees from department ID {dept.pk} ranked by performance score.',
            ):
                with self.subTest(prompt=prompt):
                    department_thread = service.create_thread(self.user, self.company.pk)
                    department_state = service.turn(
                        department_thread, self.user, self.company.pk, prompt,
                    )
                    self.assertIsNotNone(
                        department_state['plan'],
                        f"decision={department_state['decision']!r}; "
                        f"pending={department_state['pending_request']!r}",
                    )
                    task = department_state['plan'].tasks[0]
                    self.assertEqual(task.capability, 'database.list_employees')
                    self.assertEqual(task.inputs['department_id'], dept.pk)
                    self.assertEqual(task.inputs['order_by'], 'performance_score')
                    self.assertEqual(department_state['results']['employee_ranking'].output['total'], 3)
                    self.assertTrue(all(
                        employee['department_id'] == dept.pk
                        for employee in department_state['results']['employee_ranking'].output['employees']
                    ))

            ambiguous_thread = service.create_thread(self.user, self.company.pk)
            ambiguous = service.turn(
                ambiguous_thread, self.user, self.company.pk,
                'Find the top 3 employees in Engineering based on their performance scores.',
            )
            choices = ambiguous['pending_request']['entity_choices']
            self.assertEqual(ambiguous['decision'].outcome, 'clarification')
            self.assertEqual({row['id'] for row in choices['records']}, {dept.pk, ambiguous_dept.pk})
            self.assertNotIn('employee_ranking', ambiguous['results'])

        with open_postgres_checkpoints() as store:
            selected = self.service(store).turn(
                ambiguous_thread, self.user, self.company.pk,
                f"Select entity {dept.pk} {choices['token']}",
            )
        self.assertEqual(
            selected['results']['employee_ranking'].output['employees'][0]['department_id'],
            dept.pk,
        )
        self.assertEqual(selected['results']['employee_ranking'].output['total'], 3)
        self.planner.invoke.assert_not_called()

    @patch('orchestrator.graph.nodes.dispatch_real')
    def test_project_reply_restores_matching_intent_after_reopen(self, dispatch):
        self.planner.invoke.side_effect = [
            {'parsed': {'outcome': 'clarification', 'response': 'Which project?'}},
            {'parsed': {'outcome': 'plan', 'response': 'Prepare ranking', 'plan': {
                'goal': 'Find employees', 'tasks': [{
                    'task_id': 'rank', 'capability': 'matching.rank', 'description': 'Rank employees',
                    'inputs': {'project_id': 4, 'top_n': 'not-a-number'},
                }],
            }}},
        ]
        dispatch.return_value = ({'success': True, 'answer': 'Fixture'}, {})
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(self.user, self.company.pk)
            first = service.turn(thread, self.user, self.company.pk, 'Find the best employees for my project.')
        self.assertEqual(first['decision'].outcome, 'clarification')
        with open_postgres_checkpoints() as store:
            continued = self.service(store).turn(thread, self.user, self.company.pk, 'Project 4.')
        self.assertEqual(continued['decision'].outcome, 'plan')
        self.assertEqual(dispatch.call_args.args[2].project_id, 4)
        self.assertIn('project', first['final_response'].lower())
        self.assertIsNone(continued['pending_request'])
        self.planner.invoke.assert_not_called()

    @patch('orchestrator.graph.nodes.dispatch_real')
    def test_schema_driven_clarification_resumes_a_different_capability(self, dispatch):
        department = Department.objects.create(company=self.company, name='Continuation team')
        Employee.objects.create(pk=27, department=department, employee_code='CONT-27',
                                first_name='Noor', last_name='Fixture')
        dispatch.return_value = ({'profile': {
            'id': 1, 'employee_id': 27, 'job_title': 'Engineer', 'education': None,
            'experience_years': '4', 'performance_score': None, 'availability_status': 'available',
            'current_workload': '0', 'previous_project_score': None, 'completed_projects': 0,
            'employment_status': 'active', 'updated_at': '2026-12-04',
        }}, {})
        self.planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Look up profile.', 'plan': {
            'goal': 'Get employee profile', 'tasks': [{
                'task_id': 'profile', 'capability': 'database.get_employee_profile',
                'description': 'Read the employee profile.', 'inputs': {},
            }],
        }}}
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(self.user, self.company.pk)
            first = service.turn(thread, self.user, self.company.pk, 'Show an employee AI profile.')
            self.assertEqual(first['decision'].outcome, 'clarification')
            self.assertIn('employee name, code, or id', first['final_response'].lower())
            self.assertEqual(first['pending_request']['field'], 'employee_id')
        with open_postgres_checkpoints() as store:
            service = self.service(store)
            invalid = service.turn(thread, self.user, self.company.pk, 'unknown')
            self.assertEqual(invalid['decision'].outcome, 'clarification')
            dispatch.assert_not_called()
            continued = service.turn(thread, self.user, self.company.pk, 'Employee #27.')
        self.assertEqual(continued['decision'].plan.tasks[0].inputs, {'employee_id': 27})
        self.assertEqual(continued['results']['profile'].status, 'done')
        self.assertIsNone(continued['pending_request'])
        dispatch.assert_called_once()
        self.planner.invoke.assert_called_once()

    def test_name_and_ambiguous_selection_across_checkpoint_reopen(self):
        department = Department.objects.create(company=self.company, name='Engineering')
        first = Employee.objects.create(department=department, employee_code='ENG-01',
                                        first_name='Noor', last_name='Saleh')
        second = Employee.objects.create(department=department, employee_code='ENG-02',
                                         first_name='Noor', last_name='Ahmed')
        caller = (self.user, self.company.pk)
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(*caller)
            exact = service.turn(thread, *caller, 'Find employee eng-01.')
            self.assertEqual(exact['results']['entity_lookup'].output['employee']['id'], first.pk)
            state = service.turn(thread, *caller, 'Find employee Noor.')
            choices = state['pending_request']['entity_choices']
            self.assertEqual({row['id'] for row in choices['records']}, {first.pk, second.pk})
        with open_postgres_checkpoints() as store:
            service = self.service(store)
            stale = service.turn(thread, *caller, f'Select entity {second.pk} 0000000000000000')
            self.assertIsNone(stale['plan'])
            continued = service.turn(thread, *caller, f"Select entity {second.pk} {choices['token']}")
        self.assertEqual(continued['results']['entity_lookup'].output['employee']['id'], second.pk)
        self.assertIsNone(continued['pending_request'])
        self.planner.invoke.assert_not_called()

    def test_foreign_project_reply_keeps_pending_request_without_disclosure(self):
        foreign_owner = get_user_model().objects.create_user(username='other-continuation-owner')
        foreign_company = Company.objects.create(name='Other', created_by_user=foreign_owner)
        Project.objects.create(pk=77, company=foreign_company, name='Hidden')
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(self.user, self.company.pk)
            service.turn(thread, self.user, self.company.pk, 'Find the best employees for my project.')
            foreign = service.turn(thread, self.user, self.company.pk, 'Project 77.')
            missing = service.turn(thread, self.user, self.company.pk, 'Project 78.')
        self.assertEqual(foreign['decision'].outcome, 'clarification')
        self.assertEqual(foreign['final_response'], missing['final_response'])
        self.assertIsNone(missing.get('project_id'))
        self.assertEqual(missing['pending_request']['field'], 'project_id')
        self.planner.invoke.assert_not_called()

    def test_two_required_fields_resume_the_same_real_lookup(self):
        requirement = ProjectRequirement.objects.create(project=self.project, requirement='Review access roles.')
        self.planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Look up requirement.', 'plan': {
            'goal': 'Read requirement', 'tasks': [{
                'task_id': 'lookup', 'capability': 'project.get_requirement',
                'description': 'Read the selected requirement.', 'inputs': {},
            }],
        }}}
        caller = (self.user, self.company.pk)
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(*caller)
            first = service.turn(thread, *caller, 'Show a project requirement.')
            self.assertEqual(first['pending_request']['field'], 'project_id')
            second = service.turn(thread, *caller, '4')
            self.assertEqual(second['pending_request']['field'], 'requirement_id')
        with open_postgres_checkpoints() as store:
            state = self.service(store).turn(thread, *caller, f'Requirement #{requirement.pk}')
        result = state['results']['lookup']
        self.assertEqual(result.output['requirement']['id'], requirement.pk)
        self.assertEqual(result.output['requirement']['project_id'], self.project.pk)
        self.assertIsNone(state['pending_request'])
        self.planner.invoke.assert_called_once()

    def test_entity_resolution_supports_titles_partial_names_and_typos_without_crossing_scope(self):
        context = ExecutionContext(self.user.pk, self.company.pk, frozenset(),
                                   frozenset({'projects.read', 'workforce.read', 'agents.read'}))
        department = Department.objects.create(company=self.company, name='Engineering')
        employee = Employee.objects.create(department=department, employee_code='ENG-09',
                                           first_name='Noor', last_name='Saleh')
        EmployeeAIProfile.objects.create(employee=employee, job_title='Lead Engineer')
        skill = Skill.objects.create(company=self.company, name='PostgreSQL')
        agent = AIAgent.objects.create(company=self.company, name='Research Desk', agent_type='Analyst')
        owner = get_user_model().objects.create_user(username='entity-scope-foreign')
        foreign = Company.objects.create(name='Outside company', created_by_user=owner)
        Department.objects.create(company=foreign, name='Engineering')
        Department.objects.create(company=foreign, name='Outside Only')
        for field, reference, expected in (
            ('project_id', 'FIXTURE', self.project.pk), ('department_id', 'engineering', department.pk),
            ('employee_id', 'lead engineer', employee.pk), ('skill_id', f'#{skill.pk}', skill.pk),
            ('ai_agent_id', 'Analyst', agent.pk),
        ):
            with self.subTest(field=field):
                row, choices = resolve_entity(field, reference, context)
                self.assertEqual(row['id'], expected)
                self.assertEqual(choices, [])
        for fragment in ('Postgre', 'PostgresQLL'):
            row, choices = resolve_entity('skill_id', fragment, context)
            self.assertIsNone(row)
            self.assertEqual([choice['id'] for choice in choices], [skill.pk])
        self.assertEqual(resolve_entity('department_id', 'Outside Only', context), (None, []))

    def test_named_write_target_still_requires_human_approval(self):
        department = Department.objects.create(company=self.company, name='Engineering')
        employee = Employee.objects.create(department=department, employee_code='ENG-10',
                                           first_name='Noor', last_name='Saleh')
        self.planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Prepare update.', 'plan': {
            'goal': 'Change the first name', 'tasks': [{
                'task_id': 'edit', 'capability': 'database.update_employee', 'description': 'Update employee name.',
                'inputs': {'employee_id': 'ENG-10', 'first_name': 'Hana'},
            }],
        }}}
        caller = (self.user, self.company.pk)
        with open_postgres_checkpoints(setup=True) as store:
            service = self.service(store)
            thread = service.create_thread(*caller)
            state = service.turn(thread, *caller, 'Change the first name on ENG-10 to Hana.',
                                 execution_id='entity-update')
            proposal, = state['pending_approvals']
            self.assertEqual(proposal['capability'], 'database.update_employee')
            self.assertEqual(proposal['inputs']['employee_id'], employee.pk)
            employee.refresh_from_db()
            self.assertEqual(employee.first_name, 'Noor')
            service.resume(thread, *caller, approval_id=proposal['approval_id'],
                           execution_id='entity-update', approved=False)
        employee.refresh_from_db()
        self.assertEqual(employee.first_name, 'Noor')
