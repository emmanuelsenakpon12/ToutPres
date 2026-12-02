from django.core.management.base import BaseCommand

from marketplace.finance import auto_confirm_due_services


class Command(BaseCommand):
    help = "Confirme les prestations payées échues sans litige ouvert."

    def handle(self, *args, **options):
        count = auto_confirm_due_services()
        self.stdout.write(f"{count} prestation(s) confirmée(s) automatiquement.")
