"""Adaptateurs Mobile Money derrière une interface commune.

Règles :
- les paramètres sandbox/production sont lus dans l'environnement ;
- sans identifiants, aucun appel n'est tenté (ProviderNotConfigured) ;
- aucun appel réseau n'est implémenté dans ce livrable : même configuré, un adaptateur
  lève NotImplementedError. L'intégration réelle attend les contrats opérateurs.
"""

import os

REQUIRED_SETTINGS = ("BASE_URL", "API_USER", "API_KEY")

# Préfixes de numéros par opérateur. Vide par défaut : un numéro dont l'opérateur est
# inconnu ne peut pas recevoir de reversement, et l'équipe est alertée.
# À compléter uniquement avec des préfixes validés par chaque opérateur.
OPERATOR_PREFIXES: dict[str, str] = {}


class ProviderNotConfigured(Exception):
    pass


class UnknownOperator(Exception):
    pass


class MobileMoneyAdapter:
    operator = ""
    env_prefix = ""

    def __init__(self, env=None):
        self._env = os.environ if env is None else env
        self.environment = self._env.get(f"{self.env_prefix}ENVIRONMENT", "sandbox")
        self._values = {
            key: self._env.get(f"{self.env_prefix}{key}", "") for key in REQUIRED_SETTINGS
        }

    def is_configured(self):
        return all(self._values.values())

    def _ensure_configured(self):
        if not self.is_configured():
            raise ProviderNotConfigured(f"{self.operator} : identifiants absents.")
        raise NotImplementedError(f"{self.operator} : appel réel non activé dans ce livrable.")

    def create_collection(self, *, reference, amount_xof, phone_number):
        self._ensure_configured()

    def get_collection_status(self, *, reference):
        self._ensure_configured()

    def create_payout(self, *, reference, amount_xof, phone_number):
        self._ensure_configured()


class MtnMomoAdapter(MobileMoneyAdapter):
    operator = "MTN MoMo"
    env_prefix = "MTN_MOMO_"


class MoovMoneyAdapter(MobileMoneyAdapter):
    operator = "Moov Money"
    env_prefix = "MOOV_MONEY_"


class CeltiisCashAdapter(MobileMoneyAdapter):
    operator = "Celtiis Cash"
    env_prefix = "CELTIIS_CASH_"


ADAPTERS = {
    "mtn": MtnMomoAdapter,
    "moov": MoovMoneyAdapter,
    "celtiis": CeltiisCashAdapter,
}


def operator_for_phone(phone_number):
    national = phone_number.removeprefix("+229")
    for prefix, operator in OPERATOR_PREFIXES.items():
        if national.startswith(prefix):
            return operator
    raise UnknownOperator("Opérateur du numéro non identifié.")


def adapter_for_operator(operator, env=None):
    try:
        adapter_class = ADAPTERS[operator]
    except KeyError as exc:
        raise UnknownOperator("Opérateur inconnu.") from exc
    return adapter_class(env=env)
