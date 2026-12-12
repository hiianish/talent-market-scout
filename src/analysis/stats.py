from collections import Counter
from datetime import date
from statistics import median

from src.analysis.postings import is_relevant
from src.config import CONFIDENCE_HIGH_MIN_POSTINGS, CONFIDENCE_MEDIUM_MIN_POSTINGS
from src.schemas.brief import Insight

TOP_N = 5


def parse_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def relevant_postings(postings, variants):
    return [posting for posting in postings if is_relevant(posting, variants)]


def ranked(counter):
    return [{"name": name, "postings": count} for name, count in counter.most_common(TOP_N)]


def compute_stats(postings, variants, today=None):
    today = today or date.today()
    relevant = relevant_postings(postings, variants)
    employers = Counter(posting["company"] for posting in relevant if posting["company"])
    titles = Counter(posting["title"] for posting in relevant if posting["title"])
    ages = []
    for posting in relevant:
        updated = parse_date(posting["updated"])
        if updated:
            ages.append(max(0, (today - updated).days))
    return {
        "unique_postings_fetched": len(postings),
        "relevant_postings": len(relevant),
        "distinct_employers": len(employers),
        "top_employers": ranked(employers),
        "top_titles": ranked(titles),
        "updated_within_7_days": sum(1 for age in ages if age <= 7),
        "updated_within_30_days": sum(1 for age in ages if age <= 30),
        "median_age_days": int(median(ages)) if ages else None,
        "with_salary_text": sum(1 for posting in relevant if posting["salary_text"]),
    }


def confidence_for(posting_count):
    if posting_count >= CONFIDENCE_HIGH_MIN_POSTINGS:
        return "High"
    if posting_count >= CONFIDENCE_MEDIUM_MIN_POSTINGS:
        return "Medium"
    return "Low"


def build_insights(stats):
    relevant = stats["relevant_postings"]
    if not relevant:
        return []
    confidence = confidence_for(relevant)
    insights = [
        Insight(
            statement=(
                f"{relevant} relevant postings were found, from "
                f"{stats['distinct_employers']} distinct employers."
            ),
            confidence=confidence,
            postings_count=relevant,
        )
    ]
    top_employers = stats["top_employers"][:3]
    if top_employers:
        names = ", ".join(f"{item['name']} ({item['postings']})" for item in top_employers)
        insights.append(
            Insight(
                statement=f"Top hiring employers by number of postings: {names}.",
                confidence=confidence,
                postings_count=relevant,
            )
        )
    if stats["median_age_days"] is not None:
        insights.append(
            Insight(
                statement=(
                    f"{stats['updated_within_30_days']} of {relevant} relevant postings were updated "
                    f"in the last 30 days (median {stats['median_age_days']} days ago). "
                    "The date is the last update, not the original posting date."
                ),
                confidence=confidence,
                postings_count=relevant,
            )
        )
    share = round(100 * stats["with_salary_text"] / relevant)
    insights.append(
        Insight(
            statement=(
                f"{stats['with_salary_text']} of {relevant} relevant postings ({share}%) "
                "state pay in the listing."
            ),
            confidence=confidence,
            postings_count=relevant,
        )
    )
    return insights
