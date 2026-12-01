import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from orchestrator.workspace_runs import claim_next_run, execute_claimed_run


class Command(BaseCommand):
    help = 'Process queued Workspace Supervisor runs independently of WebSocket clients.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true', help='Process at most one queued run.')

    def handle(self, *args, **options):
        stopping = False

        def stop_after_current_run(*_args):
            nonlocal stopping
            stopping = True

        previous = signal.signal(signal.SIGTERM, stop_after_current_run)
        try:
            while not stopping:
                close_old_connections()
                if stopping:
                    break
                run = claim_next_run()
                if run:
                    execute_claimed_run(run)
                if options['once']:
                    break
                if not run and not stopping:
                    time.sleep(0.5)
        finally:
            signal.signal(signal.SIGTERM, previous)
            close_old_connections()
