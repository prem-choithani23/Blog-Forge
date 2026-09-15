from flask import Blueprint, abort, jsonify, request

from extensions import db
from models.scraped_blog import ScrapedBlog
from models.summary import Summary

summary_bp = Blueprint("summaries", __name__)


def _summary_payload(data: dict, summary: Summary | None = None) -> None:
    allowed_fields = {"title", "content", "scraped_blog_id"}
    unknown_fields = set(data) - allowed_fields
    if unknown_fields:
        abort(400, f"Unsupported fields: {', '.join(sorted(unknown_fields))}")

    if "scraped_blog_id" in data and data["scraped_blog_id"] is not None:
        scraped_blog = db.session.get(ScrapedBlog, data["scraped_blog_id"])
        if not scraped_blog:
            abort(404, "Scraped blog not found")
        existing = Summary.query.filter_by(scraped_blog_id=data["scraped_blog_id"]).first()
        if existing and existing.id != (summary.id if summary else None):
            abort(409, "A summary already exists for this scraped blog")



@summary_bp.get("/summary/top-blogs")
def fetch_top_blogs():
    blogs = (
        ScrapedBlog.query
        .filter_by(is_processed=False)
        .order_by(ScrapedBlog.match_score.desc(), ScrapedBlog.id.desc())
        .limit(10)
        .all()
    )
    return jsonify({"blogs": [blog.to_dict() for blog in blogs]})

@summary_bp.post("/summaries")
def create_summary():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        abort(400, "JSON body required")
    _summary_payload(data)

    summary = Summary(**data)
    db.session.add(summary)
    db.session.commit()
    return jsonify({"summary": summary.to_dict()}), 201


@summary_bp.get("/summaries")
def get_all_summaries():
    return jsonify({"summaries": [summary.to_dict() for summary in Summary.query.all()]})


@summary_bp.get("/summaries/<int:summary_id>")
def get_summary(summary_id: int):
    summary = db.session.get(Summary, summary_id)
    if not summary:
        abort(404, "Summary not found")
    return jsonify({"summary": summary.to_dict()})


@summary_bp.patch("/summaries/<int:summary_id>")
def update_summary(summary_id: int):
    summary = db.session.get(Summary, summary_id)
    if not summary:
        abort(404, "Summary not found")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        abort(400, "JSON body required")
    _summary_payload(data, summary)
    for field, value in data.items():
        setattr(summary, field, value)
    db.session.commit()
    return jsonify({"summary": summary.to_dict()})


@summary_bp.delete("/summaries/<int:summary_id>")
def delete_summary(summary_id: int):
    summary = db.session.get(Summary, summary_id)
    if not summary:
        abort(404, "Summary not found")
    db.session.delete(summary)
    db.session.commit()
    return jsonify({"message": "Summary deleted"})


@summary_bp.delete("/summaries")
def delete_all_summaries():
    deleted_count = Summary.query.delete(synchronize_session=False)
    db.session.commit()
    return jsonify({"message": "All summaries deleted", "deleted_count": deleted_count})
