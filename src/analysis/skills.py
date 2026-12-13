from collections import Counter, defaultdict
import re

from src.analysis.postings import normalize_text
from src.config import TOP_SKILLS

ALIASES = {
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "dl": "Deep Learning",
    "deep learning": "Deep Learning",
    "ai": "AI",
    "artificial intelligence": "AI",
    "gen ai": "Generative AI",
    "genai": "Generative AI",
    "generative ai": "Generative AI",
    "llm": "LLMs",
    "llms": "LLMs",
    "large language model": "LLMs",
    "large language models": "LLMs",
    "nlp": "NLP",
    "natural language processing": "NLP",
    "rag": "RAG",
    "retrieval augmented generation": "RAG",
    "aws": "AWS",
    "amazon web services": "AWS",
    "gcp": "GCP",
    "google cloud": "GCP",
    "azure": "Azure",
    "microsoft azure": "Azure",
    "js": "JavaScript",
    "javascript": "JavaScript",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "powerbi": "Power BI",
    "power bi": "Power BI",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "python": "Python",
    "sql": "SQL",
    "ai ml": "AI",
    "aiml": "AI",
    "ai and ml": "AI",
    "ai native": "AI",
    "excel": "Excel",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "advanced excel": "Excel",
    "ms power bi": "Power BI",
    "microsoft power bi": "Power BI",
    "data analysis": "Data analysis",
    "data analytics": "Data analysis",
}

BRACKETED = re.compile(r"\([^)]*\)")
FILLER_ENDING = re.compile(r"\s+(practices|skills|programming|concepts)$")


def skill_key(raw):
    name = BRACKETED.sub(" ", raw).strip() or raw
    return FILLER_ENDING.sub("", normalize_text(name))


def appears_in(skill, text):
    needle = normalize_text(skill)
    return bool(needle) and f" {needle} " in f" {normalize_text(text)} "


def count_skills(mentions):
    posting_ids = defaultdict(set)
    spellings = defaultdict(Counter)
    for mention in mentions:
        raw = mention["skill"].strip()
        norm = skill_key(raw)
        canonical = ALIASES.get(norm)
        key = normalize_text(canonical) if canonical else norm
        posting_ids[key].add(mention["posting_id"])
        spellings[key][canonical or raw] += 1
    ordered = sorted(posting_ids, key=lambda key: (-len(posting_ids[key]), key))
    return {
        "top": [
            {"name": spellings[key].most_common(1)[0][0], "postings": len(posting_ids[key])}
            for key in ordered[:TOP_SKILLS]
        ],
        "postings_with_skills": len(set().union(*posting_ids.values())) if posting_ids else 0,
    }
