"""Apply deployment migrations once before the web and queue worker start."""
import django
from django.core.management import call_command
from django.db import connections


def main():
    django.setup()
    # Keep the lock on a separate session so Django migration transactions
    # and the checkpointer's independent setup session cannot release it.
    lock = connections['default'].copy(alias='deployment_lock')
    try:
        with lock.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_lock(9235383050661654)')
        call_command('migrate', interactive=False)
        call_command('setup_supervisor_checkpoints')
    finally:
        lock.close()


if __name__ == '__main__':
    main()
