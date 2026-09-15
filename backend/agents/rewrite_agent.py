import json
from typing import TypedDict

from langgraph.constants import START, END
from langgraph.graph import StateGraph

from app import create_app
from clients.lmstudio_client import lmstudio_client
from extensions import db
from models.summary import Summary


class DraftBlog(TypedDict):
    title: str
    content: str
    source_summary_ids: list[int]
    status: str


class State(TypedDict):
    summary_ids: list[int]
    summaries: list[dict]
    draft_blog: DraftBlog | None
    errors: list[str]


def prepare_rewriting_prompt(summaries: list[dict]) -> str:
    if not summaries:
        raise ValueError("At least one summary is required to rewrite a blog")

    summaries_json = json.dumps(summaries, ensure_ascii=False, indent=2)
    return f"""
You are an expert editorial writer.

You are receiving multiple summaries of related source articles. Synthesize
them into ONE coherent, original blog post. The blog must combine the key
facts and insights across the summaries into a unified narrative rather than
rewriting or listing each summary separately.

SOURCE SUMMARIES
================
{summaries_json}
================

WRITING RULES
1. Use only information supported by the supplied summaries.
2. Preserve important names, organizations, products, dates, numbers, and
   technical terms accurately.
3. Preserve attribution and uncertainty. Do not turn claims, estimates, or
   possibilities into established facts.
4. Resolve repetition by combining overlapping points, but do not invent
   connections or conclusions that the sources do not support.
5. Organize the post with a clear progression: introduction, meaningful
   supporting sections, and a concise conclusion.
6. Write in a professional, readable, neutral tone.
7. Do not mention the summaries, this prompt, or the writing process.
8. Do not include markdown fences, citations, or unsupported opinions.
9. Keep the blog post between 500 and 800 words.

Return ONLY valid JSON with exactly this structure:
{{
  "title": "A clear title for the synthesized blog post",
  "content": "The complete blog post content"
}}
"""


def parse_model_json(content: str | None, finish_reason: str | None) -> dict:
    if not content:
        raise ValueError(
            f"Language model returned an empty response (finish_reason={finish_reason})"
        )

    cleaned = content.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(lines[1:-1]).strip()

    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ValueError(
                "Language model returned invalid JSON without a complete object "
                f"(finish_reason={finish_reason}, preview={cleaned[:200]!r})"
            )
        try:
            result = json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError as error:
            raise ValueError(
                "Language model returned invalid JSON "
                f"(finish_reason={finish_reason}, preview={cleaned[:200]!r})"
            ) from error

    if not isinstance(result, dict) or not isinstance(result.get("title"), str) or not isinstance(result.get("content"), str):
        raise ValueError("Language model JSON must contain string title and content fields")
    return result


def fetch_summaries(state : State) -> dict:
    print(
        f"[rewrite] Fetching summaries for IDs: {state['summary_ids']}",
        flush=True,
    )
    summaries: list[dict] = []
    for id in state["summary_ids"]:
        summary = db.session.get(Summary, id)
        if summary is not None:
            summaries.append(summary.to_dict())
        else:
            print(f"[rewrite] Summary ID {id} was not found", flush=True)

    print(f"[rewrite] Loaded {len(summaries)} summaries", flush=True)
    return {"summaries": summaries}

def rewrite_blog(state : State) -> dict:
    print(
        f"[rewrite] Preparing rewrite prompt from {len(state['summaries'])} summaries",
        flush=True,
    )
    prompt = prepare_rewriting_prompt(state['summaries'])
    print("[rewrite] Sending synthesis request to language model", flush=True)

    response = lmstudio_client.chat.completions.create(
        model="qwen/qwen3-vl-8b",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.3,
        max_tokens=2500,
        response_format={"type": "json_object"},
    )
    print("[rewrite] Language model response received", flush=True)

    choice = response.choices[0]
    result = parse_model_json(
        choice.message.content,
        choice.finish_reason,
    )

    draft_blog: DraftBlog = {
        "title": result["title"],
        "content": result["content"],
        "source_summary_ids": state["summary_ids"],
        "status": "DRAFT",
    }
    print(f"[rewrite] Draft created: {draft_blog['title']}", flush=True)
    return {"draft_blog": draft_blog}

def persist_draft(state : State) -> dict:
    # Persistence is intentionally deferred until the rewritten-blog schema
    # supports links to multiple source summaries.
    print(
        "[rewrite] Draft persistence skipped; schema does not yet support "
        "multiple source summaries",
        flush=True,
    )
    return {"draft_blog": state["draft_blog"]}


graph_builder = StateGraph(State)
graph_builder.add_node("fetch_summaries" , fetch_summaries)
graph_builder.add_node("rewrite_blog" , rewrite_blog)
graph_builder.add_node("persist_draft", persist_draft)

graph_builder.add_edge(START , "fetch_summaries")
graph_builder.add_edge("fetch_summaries" , "rewrite_blog")
graph_builder.add_edge("rewrite_blog" , "persist_draft")
graph_builder.add_edge("persist_draft" , END)

graph = graph_builder.compile()




def run_rewriting(summary_ids: list[int]) -> dict:
    """Rewrite the supplied summaries from the project root."""
    if not summary_ids:
        raise ValueError("At least one summary ID is required")

    app = create_app()
    initial_state: State = {
        "summary_ids": summary_ids,
        "draft_blog": None,
        "summaries": [],
        "errors": [],
    }
    with app.app_context():
        print(f"[rewrite] Starting rewrite for summaries: {summary_ids}", flush=True)
        result = graph.invoke(initial_state)
        print("[rewrite] Rewrite workflow complete", flush=True)
        return result


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        raise SystemExit("Usage: python -m agents.rewrite_agent <summary_id> [<summary_id> ...]")
    run_rewriting([int(summary_id) for summary_id in sys.argv[1:]])
