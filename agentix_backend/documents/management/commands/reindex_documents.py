from django.core.management.base import BaseCommand, CommandError
from django.db.models import Exists, OuterRef

from companies.models import Company
from documents.models import CompanyDocument, DocumentChunk
from documents.rag import RagError, embedding_space, index_document


class Command(BaseCommand):
    help = 'Preview or rebuild stale document embeddings for one company using retained text.'

    def add_arguments(self, parser):
        parser.add_argument('--company', type=int, required=True)
        parser.add_argument('--apply', action='store_true', help='Send retained text to the configured embedding provider.')
        parser.add_argument('--limit', type=int, default=10, help='Maximum stale documents to process per invocation.')

    def handle(self, *args, **options):
        company = options['company']
        limit = options['limit']
        if limit < 1 or not Company.objects.filter(pk=company).exists():
            raise CommandError('Specify an existing company and a positive limit.')
        try:
            space = embedding_space()
        except RagError as exc:
            raise CommandError(str(exc)) from None
        stale = CompanyDocument.objects.filter(company_id=company).filter(Exists(
            DocumentChunk.objects.filter(document_id=OuterRef('pk')).exclude(space=space),
        )).order_by('pk')
        self.stdout.write(f'Embedding space: {space}. Stale documents: {stale.count()}.')
        if not options['apply']:
            return
        for document in stale[:limit]:
            try:
                count = index_document(document, only_stale=True)
            except CompanyDocument.DoesNotExist:
                continue
            except RagError as exc:
                raise CommandError(f'Document {document.pk}: {exc.code}. Earlier completed documents are retained.') from None
            self.stdout.write(f'Document {document.pk}: {count} indexed chunks.')
