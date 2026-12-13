from langchain_core.messages import ToolMessage
from langchain_core.tools import ToolException
from pydantic import ValidationError

from src.analysis.postings import is_recent, is_relevant, merge_postings
from src.config import MAX_REQUESTS_PER_ROUND, MAX_REQUESTS_PER_RUN
from src.tools.jooble_client import JoobleError
from src.tools.jooble_tool import search_jobs

LIMIT_REPLY = "The request limit is reached. Stop calling tools and reply with one short sentence."


def count_relevant(postings, variants):
    return sum(1 for posting in postings if is_relevant(posting, variants))


def execute_tools_node(state):
    last_message = state["messages"][-1]
    variants = state.get("variants_used", [])
    known = list(state.get("postings", []))
    requests_used = state.get("requests_used", 0)
    round_requests = state.get("round_requests", 0)
    api_blocked = state.get("api_blocked", False)
    skipped_ids = set(state.get("skipped_ids", []))
    max_age = state["plan"].max_age_days
    replies, collected, notes = [], [], []

    for call in last_message.tool_calls:
        if (
            api_blocked
            or round_requests >= MAX_REQUESTS_PER_ROUND
            or requests_used >= MAX_REQUESTS_PER_RUN
        ):
            replies.append(ToolMessage(content=LIMIT_REPLY, tool_call_id=call["id"]))
            continue
        round_requests += 1
        if call["name"] != search_jobs.name:
            replies.append(
                ToolMessage(
                    content="Unknown tool. Only search_jobs is available.",
                    tool_call_id=call["id"],
                )
            )
            continue
        try:
            outcome = search_jobs.invoke(call["args"])
        except (ValidationError, ToolException) as error:
            replies.append(
                ToolMessage(
                    content=f"Invalid arguments: {str(error)[:300]}. Fix them or stop.",
                    tool_call_id=call["id"],
                )
            )
            continue
        except JoobleError as error:
            requests_used += error.attempts
            api_blocked = api_blocked or error.fatal
            notes.append(f"Jooble call failed: {error}")
            replies.append(
                ToolMessage(
                    content=f"The jobs API call failed: {error}. Do not repeat it.",
                    tool_call_id=call["id"],
                )
            )
            continue
        requests_used += outcome["requests"]
        returned = outcome["postings"]
        fresh, old = [], []
        for posting in returned:
            (fresh if is_recent(posting, max_age) else old).append(posting)
        skipped_ids.update(posting["id"] for posting in old)
        before = len(known)
        known = merge_postings(known, fresh)
        collected.extend(fresh)
        full_page = len(returned) >= outcome["page_size"]
        replies.append(
            ToolMessage(
                content=(
                    f"Page {outcome['page']} of '{call['args'].get('keywords')}' in "
                    f"'{call['args'].get('location')}': {len(returned)} postings returned, "
                    f"{len(old)} older than {max_age} days left out, "
                    f"{len(known) - before} new after removing duplicates, "
                    f"page full: {'yes' if full_page else 'no'}. "
                    f"Totals so far: {len(known)} unique, {count_relevant(known, variants)} relevant. "
                    f"Tool calls left this round: {max(0, MAX_REQUESTS_PER_ROUND - round_requests)}."
                ),
                tool_call_id=call["id"],
            )
        )

    return {
        "messages": replies,
        "postings": collected,
        "requests_used": requests_used,
        "round_requests": round_requests,
        "api_blocked": api_blocked,
        "skipped_old": len(skipped_ids),
        "skipped_ids": sorted(skipped_ids),
        "relevant_count": count_relevant(known, variants),
        "run_notes": notes,
    }
