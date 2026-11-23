"""Run in a dedicated worker using the same model files and DB as the web service."""
import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from forecasting.services.job_queue import process_one


class Command(BaseCommand):
    help = 'Process durable initial forecast tasks; existing predictions are preserved.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true', help='Drain at most --limit tasks, then exit.')
        parser.add_argument('--limit', type=int, default=100)

    def handle(self, *args, **options):
        if options['limit'] < 1:
            raise ValueError('--limit must be positive')
        completed = 0
        while True:
            close_old_connections()
            done = process_one()
            if done:
                completed += 1
            if options['once'] and (not done or completed >= options['limit']):
                break
            if not done:
                time.sleep(2)
        self.stdout.write(f'Processed {completed} tasks. Inspect task status for success/failure.')
