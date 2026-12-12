from langchain_openai import ChatOpenAI

from src.config import get_settings


def get_chat_model(model_name=None):
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is missing. Copy .env.example to .env and fill it in.")
    return ChatOpenAI(model=model_name or settings.primary_model, api_key=settings.openai_api_key)
