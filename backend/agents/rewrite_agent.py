import json
from typing import TypedDict

from langgraph.constants import START, END
from langgraph.graph import StateGraph

from app import create_app
from clients.lmstudio_client import lmstudio_client
from extensions import db
from models.rewritten_blog import BlogStatus, RewrittenBlog
from models.rewritten_blog_summary import RewrittenBlogSummary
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
    summaries_text = ""
    for i, summary in enumerate(summaries, 1):
        summaries_text += f"""
--- Summary {i} ---
Title: {summary["title"]}
Content: {summary["content"]}
"""

    return f"""You are an expert blog writer for a professional publication.

You will receive {len(summaries)} article summaries on related topics.
Your job is to synthesize them into ONE cohesive, engaging, well-structured blog post.

INPUT SUMMARIES:
{summaries_text}

WRITING INSTRUCTIONS:
1. Write a single unified blog post that naturally covers all the key ideas from the summaries.
2. Do NOT just concatenate the summaries — synthesize them into a flowing narrative.
3. Write an engaging introduction that hooks the reader.
4. Use Markdown formatting: ## for section headings, **bold** for emphasis, bullet points where appropriate.
5. Write a strong conclusion that ties everything together.
6. Tone: professional but conversational. No fluff, no filler.
7. Length: 400-700 words.
8. Do not mention that this post is based on summaries or other articles.

OUTPUT FORMAT:
Return ONLY valid JSON with no Markdown fences, no extra text, nothing else.

{{
    "title": "A compelling, specific blog post title",
    "content": "Full blog post in Markdown format"
}}"""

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
    for summary_id in state["summary_ids"]:
        summary = (
            db.session.query(Summary)
            .filter_by(id=summary_id, is_processed=False)
            .first()
        )
        if summary is not None:
            summaries.append(summary.to_dict())
        else:
            print(
                f"[rewrite] Summary ID {summary_id} was not found or is already processed",
                flush=True,
            )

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
    draft_blog = state["draft_blog"]
    if draft_blog is None:
        raise ValueError("No draft blog was produced")

    summaries = [
        db.session.get(Summary, summary_id)
        for summary_id in draft_blog["source_summary_ids"]
    ]
    if any(summary is None for summary in summaries):
        raise ValueError("One or more source summaries no longer exist")

    blog = RewrittenBlog(
        title=draft_blog["title"],
        content=draft_blog["content"],
        status=BlogStatus.DRAFT,
    )
    db.session.add(blog)
    db.session.flush()
    db.session.add_all(
        RewrittenBlogSummary(
            rewritten_blog_id=blog.id,
            summary_id=summary_id,
        )
        for summary_id in draft_blog["source_summary_ids"]
    )
    db.session.commit()

    print(f"[rewrite] Persisted rewritten blog ID {blog.id}", flush=True)
    return {
        "draft_blog": {
            **draft_blog,
            "id": blog.id,
        }
    }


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
