from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.rewritten_blog import RewrittenBlog, BlogStatus
from models.rewritten_blog_summary import RewrittenBlogSummary
from models.summary import Summary

rewritten_blog_bp = Blueprint('rewritten_blogs', __name__)


def _get_summaries(summary_ids, required=True):
    if summary_ids is None and not required:
        return None
    if not isinstance(summary_ids, list) or not summary_ids:
        abort(400, "summary_ids must be a non-empty list")
    if any(isinstance(summary_id, bool) or not isinstance(summary_id, int) for summary_id in summary_ids):
        abort(400, "summary_ids must contain only integers")
    if len(set(summary_ids)) != len(summary_ids):
        abort(400, "summary_ids must not contain duplicates")

    summaries = Summary.query.filter(Summary.id.in_(summary_ids)).all()
    found_ids = {summary.id for summary in summaries}
    missing_ids = [summary_id for summary_id in summary_ids if summary_id not in found_ids]
    if missing_ids:
        abort(404, f"Summary IDs not found: {missing_ids}")
    return summaries


def _replace_summary_links(blog, summary_ids):
    RewrittenBlogSummary.query.filter_by(
        rewritten_blog_id=blog.id,
    ).delete(synchronize_session=False)
    db.session.flush()
    blog.summary_links = [
        RewrittenBlogSummary(summary_id=summary_id)
        for summary_id in summary_ids
    ]


@rewritten_blog_bp.post("/rewritten-blogs")
def create_rewritten_blog():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "id" in data:
        abort(400, "JSON body without id required")
    summaries = _get_summaries(data.get("summary_ids"))

    # Validate status enum value if provided, default to DRAFT
    status_str = data.get("status", "DRAFT")
    try:
        status_enum = BlogStatus[status_str.upper()]
    except (AttributeError, KeyError):
        abort(400, f"Invalid status. Must be one of: {[s.name for s in BlogStatus]}")

    blog = RewrittenBlog(
        title=data.get("title"),
        content=data.get("content"),
        # Kept for compatibility with the existing schema; summaries are the
        # authoritative source relationship.
        source_scraped_blog_id=summaries[0].scraped_blog_id,
        status=status_enum
    )
    if blog.source_scraped_blog_id is None:
        abort(400, "The selected summaries must reference scraped blogs")

    db.session.add(blog)
    db.session.flush()
    _replace_summary_links(blog, data["summary_ids"])
    db.session.commit()

    return jsonify({"rewritten_blog": blog.to_dict()}), 201


@rewritten_blog_bp.get("/rewritten-blogs")
def get_all_rewritten_blogs():
    blogs = RewrittenBlog.query.all()
    return jsonify({"rewritten_blogs": [b.to_dict() for b in blogs]})


@rewritten_blog_bp.get("/rewritten-blogs/<int:blog_id>")
def get_rewritten_blog(blog_id: int):
    blog = db.session.get(RewrittenBlog, blog_id)
    if not blog:
        abort(404, "Rewritten blog not found")
    return jsonify({"rewritten_blog": blog.to_dict()})


@rewritten_blog_bp.patch("/rewritten-blogs/<int:blog_id>")
def update_rewritten_blog(blog_id: int):
    blog = db.session.get(RewrittenBlog, blog_id)
    if not blog:
        abort(404, "Rewritten blog not found")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        abort(400, "JSON body required")

    allowed_fields = {"title", "content", "summary_ids", "status"}
    unknown_fields = set(data) - allowed_fields
    if unknown_fields:
        abort(400, f"Unsupported fields: {', '.join(sorted(unknown_fields))}")

    summaries = _get_summaries(data.get("summary_ids"), required=False)

    if "status" in data:
        try:
            data["status"] = BlogStatus[data["status"].upper()]
        except (AttributeError, KeyError):
            abort(400, f"Invalid status. Must be one of: {[status.name for status in BlogStatus]}")

    for field, value in data.items():
        if field == "summary_ids":
            continue
        setattr(blog, field, value)
    if summaries is not None:
        if summaries[0].scraped_blog_id is None:
            abort(400, "The selected summaries must reference scraped blogs")
        blog.source_scraped_blog_id = summaries[0].scraped_blog_id
        _replace_summary_links(blog, data["summary_ids"])
    db.session.commit()
    return jsonify({"rewritten_blog": blog.to_dict()})


@rewritten_blog_bp.delete("/rewritten-blogs/<int:blog_id>")
def delete_rewritten_blog(blog_id: int):
    blog = db.session.get(RewrittenBlog, blog_id)
    if not blog:
        abort(404, "Rewritten blog not found")

    db.session.delete(blog)
    db.session.commit()

    return jsonify({"message": f"Rewritten blog ID {blog_id} deleted"}), 200


@rewritten_blog_bp.delete("/rewritten-blogs")
def delete_all_rewritten_blogs():
    deleted_count = RewrittenBlog.query.delete(synchronize_session=False)
    db.session.commit()

    return jsonify({"message": "All Rewritten Blogs deleted successfully", "deleted_count": deleted_count}), 200
