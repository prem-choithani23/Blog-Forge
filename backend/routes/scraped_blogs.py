from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.scraped_blog import ScrapedBlog
from models.url import Url

scraped_blog_bp = Blueprint('scraped_blogs', __name__)


@scraped_blog_bp.post("/scraped-blogs")
def create_scraped_blog():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "id" in data:
        abort(400, "JSON body without id required")
    if not isinstance(data.get("source_url"), str) or not data["source_url"].strip():
        abort(400, "source_url required")

    source_url = data["source_url"].strip()
    if not isinstance(data.get("is_processed", False), bool):
        abort(400, "is_processed must be a boolean")
    if isinstance(data.get("match_score", 0), bool) or not isinstance(data.get("match_score", 0), int):
        abort(400, "match_score must be an integer")

    existing = ScrapedBlog.query.filter_by(source_url=source_url).first()
    if existing:
        abort(409, "Blog already exists")

    if data.get('url_id') is not None:
        url = db.session.get(Url, data['url_id'])
        if not url:
            abort(404, "URL not found")

    blog = ScrapedBlog(
        title=data.get("title"),
        content=data.get("content"),
        source_url=source_url,
        is_processed=data.get("is_processed", False),
        match_score=data.get("match_score", 0),
        url_id=data.get("url_id")
    )

    db.session.add(blog)
    db.session.commit()

    return jsonify({"blog": blog.to_dict()}), 201


@scraped_blog_bp.get("/scraped-blogs")
def get_all_scraped_blogs():
    blogs = ScrapedBlog.query.all()
    return jsonify({"blogs": [b.to_dict() for b in blogs]})


@scraped_blog_bp.get("/scraped-blogs/<int:blog_id>")
def get_scraped_blog(blog_id: int):
    blog = db.session.get(ScrapedBlog, blog_id)
    if not blog:
        abort(404, "Scraped blog not found")
    return jsonify({"blog": blog.to_dict()})


@scraped_blog_bp.patch("/scraped-blogs/<int:blog_id>")
def update_scraped_blog(blog_id: int):
    blog = db.session.get(ScrapedBlog, blog_id)
    if not blog:
        abort(404, "Scraped blog not found")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        abort(400, "JSON body required")

    allowed_fields = {"title", "content", "source_url", "is_processed", "match_score", "url_id"}
    unknown_fields = set(data) - allowed_fields
    if unknown_fields:
        abort(400, f"Unsupported fields: {', '.join(sorted(unknown_fields))}")

    if "source_url" in data:
        if not isinstance(data["source_url"], str) or not data["source_url"].strip():
            abort(400, "source_url must be a non-empty string")
        existing = ScrapedBlog.query.filter_by(source_url=data["source_url"]).first()
        if existing and existing.id != blog.id:
            abort(409, "Blog already exists")

    if "url_id" in data and data["url_id"] is not None:
        if not db.session.get(Url, data["url_id"]):
            abort(404, "URL not found")

    if "is_processed" in data and not isinstance(data["is_processed"], bool):
        abort(400, "is_processed must be a boolean")
    if "match_score" in data and (
        isinstance(data["match_score"], bool) or not isinstance(data["match_score"], int)
    ):
        abort(400, "match_score must be an integer")

    for field, value in data.items():
        setattr(blog, field, value)
    db.session.commit()
    return jsonify({"blog": blog.to_dict()})


@scraped_blog_bp.delete("/scraped-blogs/<int:blog_id>")
def delete_scraped_blog(blog_id: int):
    blog = db.session.get(ScrapedBlog, blog_id)
    if not blog:
        abort(404, "Scraped blog not found")

    db.session.delete(blog)
    db.session.commit()

    return (jsonify({"message": f"Blog '{blog.source_url}' deleted"}), 200)


@scraped_blog_bp.delete("/scraped-blogs")
def delete_all_scraped_blogs():
    deleted_count = ScrapedBlog.query.delete(synchronize_session=False)
    db.session.commit()

    return jsonify({"message": "All Scraped Blogs deleted successfully", "deleted_count": deleted_count}), 200
