from langchain_openai import ChatOpenAI

from src.config import LLM_ATTEMPTS, get_settings


def get_chat_model(model_name=None):
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is missing. Copy .env.example to .env and fill it in.")
    return ChatOpenAI(model=model_name or settings.primary_model, api_key=settings.openai_api_key)


def get_guard_model():
    return get_chat_model(get_settings().guard_model)


class ResilientModel:
    def __init__(self, primary, fallback=None):
        self.primary = primary
        self.fallback = fallback

    def _compose(self, build):
        runnable = build(self.primary).with_retry(stop_after_attempt=LLM_ATTEMPTS)
        if self.fallback is None:
            return runnable
        backup = build(self.fallback).with_retry(stop_after_attempt=LLM_ATTEMPTS)
        return runnable.with_fallbacks([backup])

    def with_structured_output(self, schema, **kwargs):
        return self._compose(lambda model: model.with_structured_output(schema, **kwargs))

    def bind_tools(self, tools):
        return self._compose(lambda model: model.bind_tools(tools))


def get_resilient_model():
    settings = get_settings()
    return ResilientModel(get_chat_model(), get_chat_model(settings.fallback_model))
