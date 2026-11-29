import json

from django.db import models


def vector_literal(values):
    return json.dumps(values, allow_nan=False, separators=(',', ':'))


class EmbeddingVector(models.TextField):
    def db_type(self, connection):
        return 'vector(768)' if connection.vendor == 'postgresql' else 'text'


    def get_placeholder_sql(self, value, compiler, connection):
        placeholder = '%s::vector' if connection.vendor == 'postgresql' else '%s'
        return placeholder, [value]
