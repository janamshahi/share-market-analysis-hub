from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Disabled: sample market figures and content are not valid market data.'

    def handle(self, *args, **options):
        raise CommandError(
            'Demo-data generation is disabled to prevent invented market data from '
            'appearing on the site. Add sourced records through the admin and only '
            'mark them verified after checking their source.'
        )
