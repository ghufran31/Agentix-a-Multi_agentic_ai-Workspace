# Gmail Agent

The Gmail specialist uses the signed-in Agentix user's Google grant for the
selected company. The existing company integration metadata API retains its
contract. Google OAuth grants, one-time authorization attempts, and delivery
receipts use separate internal tables.

| Capability | Input | Result |
| --- | --- | --- |
| `gmail.search` | `query`, optional `limit` (1–10) and `page_token` | `message_ids`, `next_page_token` |
| `gmail.get_message` | `message_id` | `message_id`, `thread_id`, `sender`, `subject`, `body` |
| `gmail.get_thread` | `thread_id` | Latest five messages and `truncated` |
| `gmail.summarize` | `message_id` | Extractive `summary` |
| `gmail.compose` | User's `brief` | Suggested `subject` and `body` |
| `gmail.resolve_employees` | `employee_ids` | Company-scoped `addresses` with employee ID and email |
| `gmail.send` | `to`, `subject`, `body`, optional `cc`, `bcc`, `attachments`, `reply_to_message_id` | Gmail `message_id` and `recovered` |

## Approval and privacy

Sending and replying require the existing Supervisor approval. Review the
exact To, Cc, Bcc, subject and body, the original message ID for a reply, and
attachment names, MIME types, lengths and SHA-256 digests. The approval binds
the complete validated input, including attachment bytes, to this execution.
Gmail sends an RFC 2822 MIME payload. Replies include the Gmail thread ID and
original message headers. Use the original subject with an optional `Re: `
prefix. [Google sending guide](https://developers.google.com/workspace/gmail/api/guides/sending),
[Gmail Message reference](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages).

The adapter reserves a durable receipt before submission. The same approved
operation cannot send twice. A timeout, malformed success response, or
interrupted process requires checking Gmail Sent before approving a fresh
operation. A successful receipt records the Gmail message ID. It does not
confirm receipt by the destination mail server.

Read results are bounded plain text. Email content stays in the authorized
task result and is treated as untrusted. The planner receives execution status,
and the graph blocks downstream references from message, thread and summary
results. The configured specialist model handles composition from the user's brief. The summaries use local
extraction. Drafts are proposals in Agentix. They do not create Gmail drafts.

Supervisor checkpoints can retain mail results, draft bodies and attachment
payloads. Restrict database and backup access, encrypt storage and backups,
and define a retention and deletion policy before giving users access.
[Google Workspace user data policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy).

## Console examples

Connect a synthetic mailbox with read permission. Open a real-mode development
console as an authorized staff user and try “Search my Gmail for
subject:Synthetic welcome note”. Open the task result to inspect message IDs.
Then ask “Retrieve Gmail message ID …” or “Draft a short welcome email for a
new engineer”. To test an approval screen with synthetic addresses, submit a
draft and reject it. Approve sends only when the exact authorized test message
and recipients have been reviewed.

See [OAuth setup](GOOGLE_OAUTH_SETUP.md) and [API guide](GMAIL_API_GUIDE.md).

## Verification

Seven focused tests passed with mocked providers on disposable PostgreSQL.
The manual Supervisor browser test displayed the synthetic To, Cc, Bcc,
subject and body, then recorded approval rejection and blocked delivery.
Live Google consent and Gmail reads remain unverified pending an authorized
test account and configured Google OAuth client. No test email was sent.
