from django.core.management.base import BaseCommand, CommandError

from news.services.nepse import NepseFeedError, refresh_market_data


class Command(BaseCommand):
    help = 'Fetch and store the latest official NEPSE market summary and chart point.'

    def handle(self, *args, **options):
        try:
            summary = refresh_market_data()
        except NepseFeedError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(
            self.style.SUCCESS(
                f'Updated NEPSE index to {summary.nepse_index} '
                f'from {summary.source} at {summary.date:%Y-%m-%d %H:%M:%S %Z}.'
            )
        )
