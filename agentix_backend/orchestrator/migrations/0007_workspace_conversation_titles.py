from itertools import groupby
from operator import itemgetter

from django.db import migrations, models

from orchestrator.conversation_titles import DEFAULT_TITLE, title_from_request


def backfill_default_titles(apps, schema_editor):
    database = schema_editor.connection.alias
    conversations = apps.get_model('orchestrator', 'WorkspaceConversation').objects.using(database)
    messages = apps.get_model('orchestrator', 'WorkspaceMessage').objects.using(database)
    eligible = conversations.filter(title=DEFAULT_TITLE, title_is_manual=False)
    history = messages.filter(conversation_id__in=eligible.values('pk'), role='user').order_by(
        'conversation_id', 'pk',
    ).values_list('conversation_id', 'content').iterator(chunk_size=200)
    for conversation_id, transcript in groupby(history, key=itemgetter(0)):
        for _, content in transcript:
            if title := title_from_request(content):
                eligible.filter(pk=conversation_id).update(title=title)
                break


class Migration(migrations.Migration):
    dependencies = [('orchestrator', '0006_alter_projectcreationreceipt_project_and_more')]

    operations = [
        migrations.AddField(
            model_name='workspaceconversation',
            name='title_is_manual',
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(backfill_default_titles, migrations.RunPython.noop),
    ]
