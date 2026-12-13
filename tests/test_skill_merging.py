from src.analysis.skills import count_skills


def names(*skills):
    mentions = [{"posting_id": "1", "skill": skill} for skill in skills]
    return [item["name"] for item in count_skills(mentions)["top"]]


def test_ai_variants_are_one_skill():
    assert names("AI", "AI/ML", "AI-native", "AI-native practices") == ["AI"]


def test_brackets_and_filler_words_do_not_split_a_skill():
    assert names("Amazon Web Services (AWS)", "AWS") == ["AWS"]
    assert names("Python programming", "Python") == ["Python"]


def test_different_skills_stay_separate():
    assert sorted(names("Machine Learning", "Generative AI", "AI")) == [
        "AI",
        "Generative AI",
        "Machine Learning",
    ]
