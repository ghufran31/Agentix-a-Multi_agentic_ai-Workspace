from django.db import models
from django.db.models.functions import Now
from django.utils import timezone

from companies.models import Company
from .vector import EmbeddingVector


class CompanyDocument(models.Model):
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name='documents',
    )
    title = models.CharField(max_length=255)
    document_type = models.CharField(max_length=100, null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    file_path = models.TextField(null=True, blank=True)
    uploaded_at = models.DateTimeField(default=timezone.now, db_default=Now())

    class Meta:
        db_table = 'company_documents'

    def __str__(self):
        return self.title

class DocumentChunk(models.Model):
    document = models.ForeignKey(CompanyDocument, on_delete=models.CASCADE, related_name='chunks')
    position = models.PositiveIntegerField()
    page = models.PositiveIntegerField(null=True)
    text = models.TextField()
    vector = EmbeddingVector()
    digest = models.CharField(max_length=64)
    space = models.CharField(max_length=255)
    chunk_size = models.PositiveIntegerField()
    chunk_overlap = models.PositiveIntegerField()

    class Meta:
        db_table = 'document_chunks'
        constraints = [
            models.UniqueConstraint(fields=('document', 'position'), name='document_chunk_position_unique'),
        ]
