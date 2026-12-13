from guardrails.settings import settings


def disable_guardrails_telemetry(guard=None):
    settings.rc.enable_metrics = False
    if guard is not None:
        guard.configure(allow_metrics_collection=False)
