from rest_framework import serializers
from django.utils import timezone

from companies.models import Company
from .models import Connection


class ConnectionSerializer(serializers.ModelSerializer):
    company = serializers.PrimaryKeyRelatedField(queryset=Company.objects.none())

    class Meta:
        model = Connection
        fields = (
            'id',
            'company',
            'provider',
            'connection_type',
            'account_name',
            'status',
            'connected_at',
        )
        read_only_fields = ('id',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request:
            self.fields['company'].queryset = Company.objects.filter(
                memberships__user=request.user,
                memberships__role__in=('owner', 'admin', 'manager'),
            ).distinct()

    def _apply_gmail_authority(self, validated_data, company):
        if str(validated_data.get('provider') or '').strip().lower() not in {
            'gmail', 'google', 'google gmail', 'google-gmail', 'google_gmail',
        }:
            return validated_data
        from . import google_oauth as oauth

        request = self.context.get('request')
        status = oauth.grant_status_without_sync(request.user.pk, company.pk)
        validated_data['provider'] = 'Gmail'
        validated_data['connection_type'] = 'email'
        if status['connected']:
            validated_data['status'] = 'connected'
            validated_data['account_name'] = status['email']
            validated_data['connected_at'] = timezone.now()
        else:
            validated_data['status'] = 'disconnected'
            validated_data['account_name'] = None
            validated_data['connected_at'] = None
        return validated_data

    def create(self, validated_data):
        return super().create(
            self._apply_gmail_authority(validated_data, validated_data['company'])
        )

    def update(self, instance, validated_data):
        company = validated_data.get('company', instance.company)
        provider = validated_data.get('provider', instance.provider)
        if str(provider).strip().lower() in {
            'gmail', 'google', 'google gmail', 'google-gmail', 'google_gmail',
        }:
            return super().update(
                instance,
                self._apply_gmail_authority(
                    {**validated_data, 'provider': provider},
                    company,
                ),
            )
        return super().update(instance, validated_data)
