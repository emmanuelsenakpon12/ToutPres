from django.core.management.base import BaseCommand

from marketplace import notifications
from marketplace.finance import (
    auto_confirm_due_services,
    flag_no_show_orders,
    process_no_show_refunds,
)


class Command(BaseCommand):
    help = (
        "Exécute les tâches temporelles : réexamen sans démarrage, remboursements "
        "automatiques, auto-confirmation après démarrage et SMS de secours. "
        "Chaque tâche est idempotente : c'est l'état de la base qui décide."
    )

    def handle(self, *args, **options):
        flagged = flag_no_show_orders()
        refunded = process_no_show_refunds()
        confirmed = auto_confirm_due_services()
        sms_sent = notifications.dispatch_sms_fallbacks()
        self.stdout.write(
            f"{flagged} commande(s) en réexamen sans démarrage ; "
            f"{refunded} remboursement(s) automatique(s) ; "
            f"{confirmed} prestation(s) auto-confirmée(s) ; "
            f"{sms_sent} SMS de secours envoyé(s)."
        )
