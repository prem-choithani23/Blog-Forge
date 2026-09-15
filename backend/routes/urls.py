from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.url import Url
from utils.validate_url import is_valid

url_bp = Blueprint('urls', __name__)



@url_bp.post("/urls")
def create_url():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data.get("url"):
        abort(400, "url field required")



    # handle missing is_active value (default True)
    is_active = True
    if 'is_active' in data:
        is_active = data['is_active']
    if not isinstance(is_active, bool):
        abort(400, "is_active must be a boolean")

    new_url = Url(url=data["url"], is_active=is_active)

    # check validity of data (regex)
    if is_valid(new_url.url):

        # check if url already exists
        existing = Url.query.filter_by(url=data['url']).first()

        if existing:
            abort(409, "URL already exists")

        # save url to db
        db.session.add(new_url)
        db.session.commit()

        # success
        return jsonify({"message": f"URL {new_url.url} added"}), 201

    # Invalid
    abort(400, "URL is invalid")

@url_bp.get("/urls")
def get_all_urls():
    urls = Url.query.all()
    data = []
    for url in urls:
        data.append(url.to_dict())
    return jsonify({"urls": data})


@url_bp.get("/urls/<int:url_id>")
def get_url(url_id: int):
    url = db.session.get(Url, url_id)
    if not url:
        abort(404, "URL not found")
    return jsonify({"url": url.to_dict()})


@url_bp.patch("/urls/<int:url_id>")
def update_url(url_id: int):
    url = db.session.get(Url, url_id)
    if not url:
        abort(404, "URL not found")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        abort(400, "JSON body required")

    allowed_fields = {"url", "is_active"}
    unknown_fields = set(data) - allowed_fields
    if unknown_fields:
        abort(400, f"Unsupported fields: {', '.join(sorted(unknown_fields))}")

    if "url" in data:
        if not isinstance(data["url"], str) or not is_valid(data["url"]):
            abort(400, "URL is invalid")
        existing = Url.query.filter_by(url=data["url"]).first()
        if existing and existing.id != url.id:
            abort(409, "URL already exists")

    if "is_active" in data and not isinstance(data["is_active"], bool):
        abort(400, "is_active must be a boolean")

    for field, value in data.items():
        setattr(url, field, value)
    db.session.commit()
    return jsonify({"url": url.to_dict()})


@url_bp.delete("/urls/<int:url_id>")
def delete_url(url_id: int):
    url = db.session.get(Url, url_id)
    if not url:
        abort(404, "URL not found")

    db.session.delete(url)
    db.session.commit()

    return jsonify({"message": f"URL '{url.url}' deleted"}), 200

@url_bp.delete("/urls")
def delete_all_urls():
    deleted_count = Url.query.delete(synchronize_session=False)
    db.session.commit()

    return jsonify({"message": "All URLs deleted successfully", "deleted_count": deleted_count}), 200
