"""Bounded Gmail operations for the authorized user's mailbox."""
import base64
import binascii
import hashlib
import re
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from typing import Annotated

import httpx
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from pydantic import Field, field_validator, model_validator

from integrations.google_models import GmailDelivery
from integrations.google_oauth import GMAIL_READ, GoogleError, access_token, send_credentials
from workforce.models import Employee
from .llm_factory import get_llm, structured_llm
from .plan_schemas import Contract


GMAIL_URL = 'https://gmail.googleapis.com/gmail/v1/users/me'
GmailID = Annotated[str, Field(pattern=r'^[a-zA-Z0-9_-]{1,128}$')]
Mailbox = Annotated[str, Field(min_length=3, max_length=254)]
Header = Annotated[str, Field(min_length=1, max_length=250, pattern=r'^[^\x00-\x1f\x7f]+$')]
Body = Annotated[str, Field(min_length=1, max_length=12000)]


class SearchRequest(Contract):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=5, ge=1, le=10)
    page_token: str | None = Field(default=None, max_length=500)


class SearchResult(Contract):
    message_ids: list[str]
    next_page_token: str | None = None


class MessageRequest(Contract):
    message_id: GmailID


class ThreadRequest(Contract):
    thread_id: GmailID


class Mail(Contract):
    message_id: str
    thread_id: str
    sender: str
    subject: str
    body: str


class ThreadResult(Contract):
    messages: list[Mail]
    truncated: bool


class ComposeRequest(Contract):
    brief: str = Field(min_length=1, max_length=3000)


class Draft(Contract):
    subject: Header
    body: Body


class Summary(Contract):
    summary: str = Field(max_length=3000)


class EmployeeRequest(Contract):
    employee_ids: list[Annotated[int, Field(gt=0, le=2**63 - 1)]] = Field(min_length=1, max_length=25)


class EmployeeAddress(Contract):
    employee_id: int
    email: str


class EmployeeAddresses(Contract):
    addresses: list[EmployeeAddress]


class Attachment(Contract):
    filename: Header
    content_type: Annotated[str, Field(pattern=r'^[a-zA-Z0-9.+-]+/[a-zA-Z0-9.+-]+$', max_length=100)]
    content_base64: str = Field(min_length=1, max_length=12000)

    @field_validator('content_base64')
    @classmethod
    def valid_base64(cls, value):
        try:
            base64.b64decode(value, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError('Invalid attachment encoding') from None
        return value


class SendRequest(Draft):
    to: list[Mailbox] = Field(min_length=1, max_length=25)
    cc: list[Mailbox] = Field(default_factory=list, max_length=25)
    bcc: list[Mailbox] = Field(default_factory=list, max_length=25)
    attachments: list[Attachment] = Field(default_factory=list, max_length=3)
    reply_to_message_id: GmailID | None = None

    @model_validator(mode='after')
    def valid_addresses(self):
        for value in self.to + self.cc + self.bcc:
            try:
                validate_email(value)
            except ValidationError:
                raise ValueError('Invalid recipient email address') from None
        return self


class SendResult(Contract):
    message_id: str
    recovered: bool = False


def _request(method, path, token, **options):
    try:
        response = httpx.request(method, GMAIL_URL + path,
                                 headers={'Authorization': f'Bearer {token}'}, timeout=15, **options)
    except httpx.HTTPError:
        raise GoogleError('gmail_request_unavailable') from None
    expected_errors = {401: 'google_reconnect_required', 403: 'gmail_access_denied',
                       404: 'gmail_not_found', 429: 'rate_limited'}
    if response.status_code == 200:
        try:
            data = response.json()
            if isinstance(data, dict):
                return data
        except ValueError:
            pass
    raise GoogleError(expected_errors.get(response.status_code, 'gmail_request_failed'),
                      response.status_code if 400 <= response.status_code < 500 else 502)


def search(inputs, user, company):
    token = access_token(user, company, GMAIL_READ)
    params = {'q': inputs.query, 'maxResults': inputs.limit}
    if inputs.page_token:
        params['pageToken'] = inputs.page_token
    data = _request('GET', '/messages', token, params=params)
    return SearchResult(message_ids=[item['id'] for item in data.get('messages', [])],
                        next_page_token=data.get('nextPageToken'))


def _parse(item):
    raw = item['raw']
    if len(raw) > 2_000_000:
        raise GoogleError('gmail_message_too_large', 413)
    message = BytesParser(policy=policy.default).parsebytes(
        base64.urlsafe_b64decode(raw + '=' * (-len(raw) % 4)))
    part = message.get_body(preferencelist=('plain',))
    body = part.get_content(errors='replace') if part is not None else ''
    return message, Mail(message_id=item['id'], thread_id=item['threadId'],
                         sender=str(message.get('From', ''))[:500],
                         subject=str(message.get('Subject', ''))[:500], body=body[:12000])


def _get(token, message_id):
    return _parse(_request('GET', f'/messages/{message_id}', token, params={'format': 'raw'}))


def get_message(inputs, user, company):
    return _get(access_token(user, company, GMAIL_READ), inputs.message_id)[1]


def get_thread(inputs, user, company):
    token = access_token(user, company, GMAIL_READ)
    info = _request('GET', f'/threads/{inputs.thread_id}', token, params={'format': 'minimal'})
    messages = info.get('messages', [])
    return ThreadResult(messages=[_get(token, entry['id'])[1] for entry in messages[-5:]],
                        truncated=len(messages) > 5)


def compose(inputs, user, company):
    return Draft.model_validate(structured_llm(get_llm(provider='groq'), Draft).invoke([
        ('system', 'Draft a professional email. Do not invent facts or contact details.'),
        ('human', inputs.brief),
    ]), strict=True)


def summarize(inputs, user, company):
    # Extractive summary keeps mailbox content out of external model prompts.
    mail = get_message(inputs, user, company)
    paragraphs = [line.strip() for line in mail.body.splitlines() if line.strip()]
    return Summary(summary='\n'.join(paragraphs[:5])[:3000])


def resolve_employees(inputs, user, company):
    rows = Employee.objects.filter(company_id=company, id__in=inputs.employee_ids).exclude(
        email__isnull=True).exclude(email='').order_by('id')
    addresses = []
    for row in rows:
        try:
            validate_email(row.email)
        except ValidationError:
            continue
        addresses.append(EmployeeAddress(employee_id=row.pk, email=row.email))
    return EmployeeAddresses(addresses=addresses)


def approval_review(payload):
    review = dict(payload)
    review['attachments'] = [{
        'filename': item['filename'], 'content_type': item['content_type'],
        'size': len(content), 'sha256': hashlib.sha256(content).hexdigest(),
    } for item in payload['attachments'] for content in [base64.b64decode(item['content_base64'])]]
    return review


def _mime(inputs, user, company, sender):
    message = EmailMessage(policy=policy.SMTP)
    message['From'] = sender
    message['To'] = ', '.join(inputs.to)
    for name in ('cc', 'bcc'):
        addresses = getattr(inputs, name)
        if addresses:
            message[name] = ', '.join(addresses)
    message['Subject'] = inputs.subject
    message.set_content(inputs.body)
    for item in inputs.attachments:
        major, minor = item.content_type.lower().split('/')
        message.add_attachment(base64.b64decode(item.content_base64), maintype=major,
                               subtype=minor, filename=item.filename)
    payload = {}
    if inputs.reply_to_message_id:
        original, mail = _get(access_token(user, company, GMAIL_READ), inputs.reply_to_message_id)
        message_id = str(original.get('Message-ID', ''))
        if (not re.fullmatch(r'<[^<>\s]+>', message_id)
                or inputs.subject.removeprefix('Re: ') != mail.subject.removeprefix('Re: ')):
            raise GoogleError('gmail_reply_subject_or_thread_invalid', 400)
        refs = re.findall(r'<[^<>\s]+>', str(original.get('References', '')))[:20]
        message['In-Reply-To'] = message_id
        message['References'] = ' '.join([*refs, message_id])
        payload['threadId'] = mail.thread_id
    payload['raw'] = base64.urlsafe_b64encode(message.as_bytes()).decode()
    return payload


def send(inputs, context, key):
    previous = GmailDelivery.objects.filter(operation_key=key, user_id=context.user_id,
                                            company_id=context.company_id).first()
    if previous:
        if previous.status == 'sent':
            return SendResult(message_id=previous.message_id, recovered=True)
        raise GoogleError('gmail_delivery_unconfirmed', 409)
    token, sender = send_credentials(context.user_id, context.company_id)
    payload = _mime(inputs, context.user_id, context.company_id, sender)
    with transaction.atomic(durable=True):
        receipt, created = GmailDelivery.objects.get_or_create(
            operation_key=key, defaults={'user_id': context.user_id, 'company_id': context.company_id})
    if not created:
        raise GoogleError('gmail_delivery_unconfirmed', 409)
    # Commit the receipt before the HTTP request. Never retry an attempted send.
    try:
        data = _request('POST', '/messages/send', token, json=payload)
    except GoogleError as exc:
        if exc.status >= 500:
            raise GoogleError('gmail_delivery_unconfirmed', 409) from None
        receipt.status = 'rejected'
        receipt.save(update_fields=['status'])
        raise
    message_id = data.get('id')
    if not isinstance(message_id, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,128}', message_id):
        raise GoogleError('gmail_delivery_unconfirmed', 409)
    receipt.message_id = message_id
    receipt.status = 'sent'
    receipt.save(update_fields=['message_id', 'status'])
    return SendResult(message_id=message_id)
