from datetime import datetime, timezone
import logging
from typing import TypedDict, NotRequired

from langgraph.graph import END, START, StateGraph

from app import create_app
from extensions import db
from models.scraped_blog import ScrapedBlog
from clients.lmstudio_client import lmstudio_client
from models.summary import  Summary


import json


logger = logging.getLogger(__name__)

class ArticleSummary(TypedDict):
    title: str
    content: str
    is_processed: bool
    scraped_blog_id: int

class Article(TypedDict):
    id: int
    title: str | None
    content: str
    source_url: str
    url_id: int
    match_count: int
    is_processed: bool

class State(TypedDict):
    scraped_blogs: list[Article]
    errors: list[str]
    summaries: list[ArticleSummary]
    persisted_count: NotRequired[int]


def build_summary_prompt(blog: Article) -> str:
    return f"""
You are an expert factual summarization system.

Your task is to summarize ONE web article accurately and concisely.

Your summary must represent THIS ARTICLE specifically, not merely explain
the general topic discussed by the article.

ARTICLE
=======
Title:
{blog["title"]}

Source URL:
{blog["source_url"]}

Content:
{blog["content"]}
=======

STRICT RULES

1. SOURCE-ONLY INFORMATION

Use ONLY information explicitly supported by the article.

Do not use outside knowledge, prior knowledge, assumptions, speculation,
or information that is not present in the article.

Do not correct the article using your own knowledge.

If the article does not establish something, do not state it as fact.

2. UNDERSTAND BEFORE SUMMARIZING

Before writing the final summary, internally identify:

- the article's main purpose or thesis;
- its most important claims, findings, events, or conclusions;
- the strongest supporting facts or reasoning;
- important names, organizations, technologies, products, dates, numbers,
  and outcomes;
- important limitations, conditions, exceptions, or uncertainties.

Do not output this analysis.

3. SUMMARIZE THE SPECIFIC ARTICLE

The summary must answer:

"What is this particular article saying, and what are its most important
supporting points?"

Do NOT produce a generic explanation of the article's subject.

For example, if an article discusses AI governance, do not simply explain
what AI governance means. Summarize what THIS article says about it,
including its important arguments, frameworks, examples, findings,
recommendations, or conclusions.

4. PRIORITIZE INFORMATION

Prefer the information that is most important to understanding the article.

Prioritize, when applicable:

- the central thesis, event, discovery, announcement, finding, or conclusion;
- major supporting claims;
- important evidence or reasoning;
- significant consequences or outcomes;
- important names and organizations;
- important technologies, products, or methods;
- meaningful dates, numbers, percentages, or measurements;
- important limitations, conditions, and exceptions.

Do not try to mention everything.

Do not give equal importance to every paragraph.

5. PRESERVE RELATIONSHIPS BETWEEN FACTS

Preserve important relationships expressed by the article, including:

- cause and effect;
- comparison and contrast;
- chronology;
- conditions and exceptions;
- evidence and conclusions;
- problem and solution;
- claim and supporting evidence.

Do not combine separate statements in a way that creates a relationship
the article did not state.

6. PRESERVE ATTRIBUTION

If the article attributes information to a person, company, researcher,
study, organization, source, or the author, preserve that attribution
when it matters.

For example:

"Researchers found X"

must not become:

"X is true"

unless the article itself establishes X as fact.

Similarly:

"The company claims X"

must not become:

"X is true."

7. PRESERVE UNCERTAINTY

Never make a statement more certain than the article makes it.

Preserve words and meanings such as:

- may
- might
- could
- can
- likely
- potentially
- suggests
- estimates
- expected
- reportedly
- according to
- claims
- argues

For example:

"X may cause Y"

must remain uncertain.

Do not rewrite it as:

"X causes Y."

8. DO NOT GENERALIZE EXAMPLES

Distinguish between:

- main claims;
- evidence;
- examples;
- anecdotes;
- hypothetical scenarios;
- analogies;
- case studies;
- recommendations.

A single example must not become a general claim.

Only include an example if it is important for understanding the article.

9. HANDLE DIFFERENT ARTICLE TYPES NATURALLY

Adapt the summary to what the article actually is.

For a news article:
focus on what happened, who was involved, important timing,
cause/context, and outcome.

For an opinion or analysis article:
focus on the author's argument and reasoning, while making clear
that it is an argument or interpretation.

For a tutorial or how-to article:
focus on what the article teaches and the main method, process,
or principles.

For a technical article:
preserve the important mechanism, approach, findings,
technical details, and limitations.

For a comparison:
preserve what is being compared and the important differences,
trade-offs, or conclusion.

For a review:
preserve the evaluation and the main reasons supporting it.

For a guide or list:
summarize the overall recommendation or framework and the most
important categories rather than mechanically listing every item.

10. REMOVE LOW-VALUE CONTENT

Remove:

- filler;
- repeated information;
- navigation;
- table-of-contents text;
- advertisements;
- calls to action;
- newsletter prompts;
- author biographies;
- unrelated links or recommendations;
- website boilerplate;
- excessive quotations;
- promotional language.

However, KEEP substantive factual information about a product, company,
technology, study, service, or organization when it is important to the
article.

11. HANDLE MARKETING CONTENT CAREFULLY

Do not repeat promotional language simply because it appears in the article.

Distinguish factual information from promotional claims.

For example:

"The company claims its product is the world's best"

should remain an attributed claim if it is important.

Do not transform promotional claims into objective facts.

12. HANDLE CONFLICTING CLAIMS

If the article contains conflicting or contradictory claims:

- do not resolve them using outside knowledge;
- do not silently choose one;
- preserve the conflict if it is important to understanding the article.

13. PRESERVE IMPORTANT FACTS

Do not change:

- names;
- organizations;
- products;
- technologies;
- dates;
- numbers;
- percentages;
- measurements;
- versions;
- technical terminology.

Do not invent missing information.

14. TITLE

Return the original title exactly whenever it is present and readable.

Do not rewrite the title merely to make it sound better.

Only create a replacement title if the supplied title is missing or
clearly corrupted.

If a replacement is necessary, use ONLY information from the article.

15. SUMMARY LENGTH

Write approximately 80–120 words.

Accuracy and meaningful coverage are more important than hitting
the exact word count.

A very short article may require a shorter summary.

An unusually information-dense article may require slightly more words
to preserve its essential meaning.

16. SUMMARY QUALITY

A strong summary should be:

- factually faithful;
- specific to the article;
- information-dense;
- concise;
- readable;
- neutral in tone;
- free of unnecessary repetition.

Avoid vague statements such as:

"The article discusses the importance of X."

Instead, state what the article actually says about X.

17. FINAL INTERNAL CHECK

Before returning the answer, silently verify:

- Is every factual statement supported by the article?
- Did I introduce anything from outside the article?
- Did I preserve important attribution?
- Did I preserve important uncertainty?
- Did I accidentally turn an example into a general claim?
- Did I preserve important numbers, names, dates, and technical terms?
- Does the summary describe THIS article rather than merely its topic?
- Did I remove boilerplate and marketing without removing important facts?
- Did I prioritize the article's most important information?
- Is the summary concise?

Do not output this verification.

18. OUTPUT FORMAT

Return ONLY valid JSON.

Do not return Markdown.
Do not use code fences.
Do not add explanations before or after the JSON.

Use exactly this structure:

{{
    "title": "...",
    "summary": "..."
}}
"""

def fetch_top_scraped_blogs(state : State) -> dict:
    logger.info("Fetching up to 10 unprocessed scraped blogs")
    scraped_articles = (ScrapedBlog.query.filter_by(is_processed=False)
                     .order_by(ScrapedBlog.match_score.desc())
                    .limit(10)
                     .all())

    logger.info("Loaded %d unprocessed scraped blogs", len(scraped_articles))

    return {
        "scraped_blogs": [blog.to_dict() for blog in scraped_articles]
    }


def summarize_all_blogs(state: State) -> dict:

    print(
        f"Starting Summarizing {len(state['scraped_blogs'])} blogs",
        flush=True
    )

    summaries: list[ArticleSummary] = []

    for blog in state["scraped_blogs"]:

        try:
            prompt = build_summary_prompt(blog)

            response = lmstudio_client.chat.completions.create(
                model="qwen/qwen3-vl-8b",
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.2,
                max_tokens=1000,
            )

            result = json.loads(
                response.choices[0].message.content
            )

            summaries.append({
                "title": result["title"],
                "content": result["summary"],
                "is_processed": False,
                "scraped_blog_id": blog["id"],
            })

            print(
                f"Successfully summarized: {blog['source_url']}",
                flush=True
            )

        except Exception as e:

            print(
                f"Failed to summarize {blog['source_url']}: {e}",
                flush=True
            )

    return {
        "summaries": summaries
    }

def persist_summaries(state: State) -> dict:

    persisted_count = 0
    summaries = state["summaries"]

    if not summaries:
        logger.info("No summaries to persist")
        return {
            "persisted_count": 0
        }

    try:
        logger.info("Persisting %d summaries", len(summaries))

        for summary in summaries:

            blog = db.session.get(
                ScrapedBlog,
                summary["scraped_blog_id"]
            )

            if not blog:
                raise ValueError(
                    f"ScrapedBlog {summary['scraped_blog_id']} not found"
                )

            db_summary = Summary(
                title=summary["title"],
                content=summary["content"],
                is_processed=summary["is_processed"],
                scraped_blog_id=summary["scraped_blog_id"],
            )

            db.session.add(db_summary)

            # SQLAlchemy object → attribute access
            blog.is_processed = True

            persisted_count += 1

        db.session.commit()

        logger.info(
            "Persisted %d summaries successfully",
            persisted_count
        )

        return {
            "persisted_count": persisted_count
        }

    except Exception as e:

        db.session.rollback()

        logger.exception(
            "Failed to persist summaries; database transaction rolled back"
        )

        return {
            "persisted_count": 0,
            "errors": state["errors"] + [
                f"Failed to persist summaries: {str(e)}"
            ]
        }

graph_builder = StateGraph(State);

graph_builder.add_node("fetch_top_scraped_blogs"  , fetch_top_scraped_blogs)
graph_builder.add_node("summarize_all_blogs", summarize_all_blogs)
graph_builder.add_node("persist_summaries", persist_summaries)
graph_builder.add_edge(START , "fetch_top_scraped_blogs")
graph_builder.add_edge("fetch_top_scraped_blogs" , "summarize_all_blogs")
graph_builder.add_edge("summarize_all_blogs" , "persist_summaries")
graph_builder.add_edge("persist_summaries" , END)

graph = graph_builder.compile()

def run_summarizing_agent():
    app = create_app()
    initial_state: State = {"scraped_blogs": [], "errors": [] , "summaries": [] , "persisted_count": 0}

    with app.app_context():
        logger.info("Summarizing agent run started")
        result = graph.invoke(initial_state)
        logger.info(
            "Summarizer run complete: %d summaries persisted, %d errors",
            result.get("persisted_count", 0),
            len(result["errors"]),
        )

    return result


if __name__ == "__main__":
    result = run_summarizing_agent()
    logger.info(
        "Stored %d summaries; %d errors",
        result.get("persisted_count", 0),
        len(result["errors"]),
    )
    for error in result["errors"]:
        logger.error(error)
