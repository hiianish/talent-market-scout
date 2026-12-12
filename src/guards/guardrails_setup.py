from guardrails.settings import settings


def disable_guardrails_telemetry():
    settings.rc.enable_metrics = False
