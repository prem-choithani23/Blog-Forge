from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.rewritten_blog import RewrittenBlog, BlogStatus
from models.scraped_blog import ScrapedBlog

rewritten_blog_bp = Blueprint('rewritten_blogs', __name__)


@rewritten_blog_bp.post("/rewritten-blogs")
def create_rewritten_blog():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "id" in data:
        abort(400, "JSON body without id required")
    if "source_scraped_blog_id" not in data or not data["source_scraped_blog_id"]:
        abort(400, "source_scraped_blog_id required")

    # Validate that the referenced scraped blog actually exists
    scraped_blog = db.session.get(ScrapedBlog, data['source_scraped_blog_id'])
    if not scraped_blog:
        abort(404, "Source Scraped Blog not found")

    # Enforce the unique constraint on source_scraped_blog_id
    existing = RewrittenBlog.query.filter_by(source_scraped_blog_id=data['source_scraped_blog_id']).first()
    if existing:
        abort(409, "A rewritten blog already exists for this source scraped blog")

    # Validate status enum value if provided, default to DRAFT
    status_str = data.get("status", "DRAFT")
    try:
        status_enum = BlogStatus[status_str.upper()]
    except (AttributeError, KeyError):
        abort(400, f"Invalid status. Must be one of: {[s.name for s in BlogStatus]}")

    blog = RewrittenBlog(
        title=data.get("title"),
        content=data.get("content"),
        source_scraped_blog_id=data["source_scraped_blog_id"],
        status=status_enum
    )

    db.session.add(blog)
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

    allowed_fields = {"title", "content", "source_scraped_blog_id", "status"}
    unknown_fields = set(data) - allowed_fields
    if unknown_fields:
        abort(400, f"Unsupported fields: {', '.join(sorted(unknown_fields))}")

    if "source_scraped_blog_id" in data:
        source_id = data["source_scraped_blog_id"]
        if source_id is None or not db.session.get(ScrapedBlog, source_id):
            abort(404, "Source scraped blog not found")
        existing = RewrittenBlog.query.filter_by(source_scraped_blog_id=source_id).first()
        if existing and existing.id != blog.id:
            abort(409, "A rewritten blog already exists for this source scraped blog")

    if "status" in data:
        try:
            data["status"] = BlogStatus[data["status"].upper()]
        except (AttributeError, KeyError):
            abort(400, f"Invalid status. Must be one of: {[status.name for status in BlogStatus]}")

    for field, value in data.items():
        setattr(blog, field, value)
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
