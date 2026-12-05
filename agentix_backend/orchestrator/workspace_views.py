"""Private workspace transcripts and execution controls."""
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.pagination import CursorPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from companies.models import CompanyUser

from .core.permissions import WRITER_ROLES
from .conversation_titles import DEFAULT_TITLE, title_pending
from .models import WorkspaceConversation, WorkspaceMessage, WorkspaceRun
from .workspace_runs import ACTIVE, RunConflict, change_run, enqueue_run


class RunSubmission(serializers.Serializer):
    request_id = serializers.UUIDField()
    message = serializers.CharField(max_length=4000)


class RunAction(serializers.Serializer):
    action = serializers.ChoiceField(choices=('approve', 'reject', 'cancel', 'retry'))
    approval_id = serializers.CharField(max_length=64, required=False)

    def validate(self, attrs):
        if attrs['action'] in {'approve', 'reject'} and 'approval_id' not in attrs:
            raise serializers.ValidationError({'approval_id': 'Required for an approval decision.'})
        return attrs


class ConversationSerializer(serializers.ModelSerializer):
    title = serializers.CharField(max_length=160, required=False, default=DEFAULT_TITLE)

    class Meta:
        model = WorkspaceConversation
        fields = ('id', 'title', 'created_at')
        read_only_fields = ('id', 'created_at')


class MessageSerializer(serializers.ModelSerializer):
    content = serializers.CharField(max_length=12000, trim_whitespace=False)

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError('Message content cannot be blank.')
        return value

    class Meta:
        model = WorkspaceMessage
        fields = ('client_id', 'role', 'content', 'created_at')
        read_only_fields = ('created_at',)


class ConversationPages(CursorPagination):
    page_size = 25
    ordering = ('-created_at', '-id')


class MessagePages(CursorPagination):
    page_size = 30
    ordering = '-id'


class CompanyScope:
    permission_classes = (IsAuthenticated,)

    def conversations(self):
        company_id = self.kwargs['company_id']
        get_object_or_404(CompanyUser, company_id=company_id, user=self.request.user)
        return WorkspaceConversation.objects.filter(company_id=company_id, user=self.request.user)


class ConversationList(CompanyScope, generics.ListCreateAPIView):
    serializer_class = ConversationSerializer
    pagination_class = ConversationPages

    def get_queryset(self):
        return self.conversations()

    def perform_create(self, serializer):
        self.conversations()
        serializer.save(company_id=self.kwargs['company_id'], user=self.request.user,
                        title_is_manual=serializer.validated_data['title'] != DEFAULT_TITLE)


class ConversationDetail(CompanyScope, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ConversationSerializer
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        queryset = self.conversations()
        return queryset.select_for_update() if self.request.method == 'PATCH' else queryset

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    def perform_update(self, serializer):
        if 'title' in serializer.validated_data:
            serializer.save(title_is_manual=True)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        conversation = get_object_or_404(self.conversations().select_for_update(), pk=self.kwargs['pk'])
        if conversation.runs.filter(status__in=ACTIVE).exists():
            return Response({'detail': 'This conversation has an active run.'}, status=409)
        conversation.delete()
        return Response(status=204)


class RunList(CompanyScope, generics.GenericAPIView):
    serializer_class = RunSubmission

    def post(self, request, *args, **kwargs):
        conversation = get_object_or_404(self.conversations(), pk=self.kwargs['pk'])
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            run, created = enqueue_run(conversation.pk, serializer.validated_data['request_id'],
                                       serializer.validated_data['message'])
        except RunConflict as exc:
            return Response({'detail': str(exc)}, status=409)
        except WorkspaceConversation.DoesNotExist:
            return Response(status=404)
        return Response({'run_id': str(run.pk), 'status': run.status, 'conversation_title': run.conversation.title},
                        status=202 if created else 200)


class RunDetail(CompanyScope, generics.GenericAPIView):
    def get(self, request, *args, **kwargs):
        conversation = get_object_or_404(self.conversations(), pk=self.kwargs['pk'])
        run = get_object_or_404(conversation.runs, pk=self.kwargs['run_id'])
        pending = None
        if run.status == WorkspaceRun.Status.WAITING:
            pending = run.events.filter(event_type='approval_requested', data__approval_id=run.approval_id
                                        ).values_list('data', flat=True).first()
        return Response({'run_id': str(run.pk), 'status': run.status,
                         'cancel_requested': run.cancel_requested, 'pending_approval': pending})


class RunControl(CompanyScope, generics.GenericAPIView):
    serializer_class = RunAction

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        membership = get_object_or_404(CompanyUser.objects.select_for_update(),
                                       company_id=self.kwargs['company_id'], user=request.user)
        conversation = get_object_or_404(self.conversations(), pk=self.kwargs['pk'])
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            run = change_run(conversation.pk, self.kwargs['run_id'],
                             can_decide=membership.role in WRITER_ROLES, **serializer.validated_data)
        except WorkspaceRun.DoesNotExist:
            return Response(status=404)
        except PermissionError as exc:
            return Response({'detail': str(exc)}, status=403)
        except RunConflict as exc:
            return Response({'detail': str(exc)}, status=409)
        return Response({'run_id': str(run.pk), 'status': run.status,
                         'cancel_requested': run.cancel_requested})


class MessageList(CompanyScope, generics.ListCreateAPIView):
    serializer_class = MessageSerializer
    pagination_class = MessagePages

    def get_queryset(self):
        conversation = get_object_or_404(self.conversations(), pk=self.kwargs['pk'])
        return conversation.messages.all()

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        conversation = get_object_or_404(self.conversations().select_for_update(), pk=self.kwargs['pk'])
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        message, created = conversation.messages.get_or_create(client_id=data['client_id'], defaults=data)
        if not created and (message.role, message.content) != (data['role'], data['content']):
            return Response({'detail': 'Message ID already exists with different content.'}, status=status.HTTP_409_CONFLICT)
        if created and message.role == WorkspaceMessage.Role.USER:
            title_pending(conversation)
        return Response(self.get_serializer(message).data,
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
