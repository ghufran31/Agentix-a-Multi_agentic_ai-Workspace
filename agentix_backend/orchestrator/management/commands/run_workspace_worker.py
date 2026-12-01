import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from orchestrator.workspace_runs import claim_next_run, execute_claimed_run


class Command(BaseCommand):
    help = 'Process queued Workspace Supervisor runs independently of WebSocket clients.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true', help='Process at most one queued run.')

    def handle(self, *args, **options):
        while True:
            close_old_connections()
            run = claim_next_run()
            if run:
                execute_claimed_run(run)
            if options['once']:
                return
            if not run:
                time.sleep(0.5)
