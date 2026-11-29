from django.conf import settings
from django.db import models


class GoogleGrant(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    company = models.ForeignKey('companies.Company', on_delete=models.CASCADE)
    encrypted_tokens = models.BinaryField()

    class Meta:
        app_label = 'integrations'
        constraints = [
            models.UniqueConstraint(fields=['user', 'company'], name='google_grant_user_company'),
        ]


class GoogleOAuthAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    company = models.ForeignKey('companies.Company', on_delete=models.CASCADE)
    state_digest = models.CharField(max_length=64, unique=True)
    requested_scope = models.CharField(max_length=150)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        app_label = 'integrations'


class GmailDelivery(models.Model):
    operation_key = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    company = models.ForeignKey('companies.Company', on_delete=models.CASCADE)
    status = models.CharField(max_length=16, default='pending')
    message_id = models.CharField(max_length=128, blank=True)

    class Meta:
        app_label = 'integrations'
