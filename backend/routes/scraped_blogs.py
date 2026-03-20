from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.scraped_blog import ScrapedBlog
from models.url import Url

scraped_blog_bp = Blueprint('scraped_blogs', __name__)


@scraped_blog_bp.post("/scraped-blogs")
def create_scraped_blog():
    data = request.get_json()

    if not data or 'source_url' not in data or not data['source_url']:
        abort(400, "source_url required")

    existing = ScrapedBlog.query.filter_by(source_url=data['source_url']).first()
    if existing:
        abort(409, "Blog already exists")

    if data.get('url_id'):
        url = Url.query.get(data['url_id'])
        if not url:
            abort(404, "URL not found")

    blog = ScrapedBlog(
        title=data.get("title"),
        content=data.get("content"),
        source_url=data["source_url"],
        matched=data.get("matched", False),
        url_id=data.get("url_id")
    )

    db.session.add(blog)
    db.session.commit()

    return jsonify({"message": f"Blog '{blog.source_url}' added"}), 201


@scraped_blog_bp.get("/scraped-blogs")
def get_all_scraped_blogs():
    blogs = ScrapedBlog.query.all()
    return jsonify({"blogs": [b.to_dict() for b in blogs]})


@scraped_blog_bp.post("/delete-scraped-blog")
def delete_scraped_blog():
    data = request.get_json()

    # 🔹 Validate input
    if not data or "id" not in data:
        abort(400, "Blog ID is required")

    blog = ScrapedBlog.query.get(data["id"])

    # 🔹 Idempotent behavior (important for POST delete)
    if not blog:
        return jsonify({"message": "Blog already deleted"}), 200

    # 🔹 Optional: handle relationship constraint insight
    # If ScrapedBlog has FK dependencies, this prevents silent DB errors

    db.session.delete(blog)
    db.session.commit()

    return jsonify({"message": f"Blog '{blog.source_url}' deleted"}), 200