from django.db import transaction
from django.db.models import Count, Q
from rest_framework import generics, permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from companies.models import CompanyUser
from .models import CompanyDocument
from .permissions import IsCompanyDocumentWriter
from .rag import RagError, embedding_space, index_document
from .serializers import CompanyDocumentIndexStatusSerializer, CompanyDocumentSerializer


def readable_companies(user):
    return CompanyUser.objects.filter(user=user).values('company_id')


class CompanyDocumentListCreateView(generics.ListCreateAPIView):
    serializer_class = CompanyDocumentSerializer
    permission_classes = (permissions.IsAuthenticated, IsCompanyDocumentWriter)

    def include_index_status(self):
        return (self.request.method in ('GET', 'HEAD')
                and self.request.query_params.get('include_index_status') == 'true')

    def get_serializer_class(self):
        if self.include_index_status():
            return CompanyDocumentIndexStatusSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        documents = CompanyDocument.objects.filter(
            company_id__in=readable_companies(self.request.user),
        ).select_related('company')
        if not self.include_index_status():
            return documents
        try:
            space = embedding_space()
        except RagError:
            space = ''
        return documents.annotate(
            indexed_chunks=Count('chunks'),
            compatible_chunks=Count('chunks', filter=Q(chunks__space=space)),
        )


class CompanyDocumentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CompanyDocumentSerializer
    permission_classes = (permissions.IsAuthenticated, IsCompanyDocumentWriter)

    def get_queryset(self):
        return CompanyDocument.objects.filter(
            company_id__in=readable_companies(self.request.user),
        ).select_related('company')


    def lock_document(self, document):
        current = CompanyDocument.objects.select_for_update().filter(
            pk=document.pk, company_id=document.company_id,
        ).first()
        if current is None:
            raise NotFound()
        self.check_object_permissions(self.request, current)
        return current

    @transaction.atomic
    def perform_destroy(self, instance):
        self.lock_document(instance).delete()

    @transaction.atomic
    def perform_update(self, serializer):
        current = self.lock_document(serializer.instance)
        if (serializer.validated_data.get('company', current.company).pk != current.company_id
                and current.chunks.exists()):
            raise ValidationError({'company': 'Indexed documents cannot move between companies.'})
        serializer.instance = current
        serializer.save()


class CompanyDocumentIndexView(CompanyDocumentDetailView):
    http_method_names = ['post', 'options']
    parser_classes = (MultiPartParser, FormParser, JSONParser)

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        document = self.lock_document(self.get_object())
        if 'file' in request.data and 'file' not in request.FILES:
            raise ValidationError({'file': 'Send the file as a multipart upload.'})
        try:
            count = index_document(document, request.FILES.get('file'))
        except CompanyDocument.DoesNotExist:
            return Response({'code': 'not_found'}, status=status.HTTP_404_NOT_FOUND)
        except RagError as exc:
            response_status = {
                'invalid_document': status.HTTP_400_BAD_REQUEST,
                'rate_limited': status.HTTP_429_TOO_MANY_REQUESTS,
                'embedding_configuration': status.HTTP_503_SERVICE_UNAVAILABLE,
            }.get(exc.code, status.HTTP_502_BAD_GATEWAY)
            return Response({'code': exc.code, 'detail': str(exc)}, status=response_status)
        return Response({'document_id': document.pk, 'chunks': count})