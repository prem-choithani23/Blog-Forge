from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.keyword import Keywords

keywords_bp = Blueprint('keywords', __name__)


@keywords_bp.post("/keywords")
def create_keyword():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "id" in data:
        abort(400, "JSON body without id required")
    if "name" not in data or not isinstance(data["name"], str) or not data["name"].strip():
        abort(400, "name field required")

    name = data["name"].strip()

    existing = Keywords.query.filter_by(name=name).first()
    if existing:
        abort(409, "Keyword already exists")

    keyword = Keywords(name=name)

    db.session.add(keyword)
    db.session.commit()

    return jsonify({"keyword": keyword.to_dict()}), 201


@keywords_bp.get("/keywords")
def get_all_keywords():
    keywords = Keywords.query.all()
    return jsonify({"keywords": [k.to_dict() for k in keywords]})


@keywords_bp.get("/keywords/<int:keyword_id>")
def get_keyword(keyword_id: int):
    keyword = db.session.get(Keywords, keyword_id)
    if not keyword:
        abort(404, "Keyword not found")
    return jsonify({"keyword": keyword.to_dict()})


@keywords_bp.patch("/keywords/<int:keyword_id>")
def update_keyword(keyword_id: int):
    keyword = db.session.get(Keywords, keyword_id)
    if not keyword:
        abort(404, "Keyword not found")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        abort(400, "JSON body required")
    if set(data) - {"name"}:
        abort(400, "Only the name field can be updated")
    if not isinstance(data["name"], str) or not data["name"].strip():
        abort(400, "name field required")

    name = data["name"].strip()
    existing = Keywords.query.filter_by(name=name).first()
    if existing and existing.id != keyword.id:
        abort(409, "Keyword already exists")

    keyword.name = name
    db.session.commit()
    return jsonify({"keyword": keyword.to_dict()})


@keywords_bp.delete("/keywords/<int:keyword_id>")
def delete_keyword(keyword_id: int):
    keyword = db.session.get(Keywords, keyword_id)
    if not keyword:
        abort(404, "Keyword not found")

    db.session.delete(keyword)
    db.session.commit()

    return jsonify({"message": "Keyword deleted successfully"}), 200


@keywords_bp.delete("/keywords")
def delete_all_keywords():
    deleted_count = Keywords.query.delete(synchronize_session=False)
    db.session.commit()

    return jsonify({"message": "All keywords deleted successfully", "deleted_count": deleted_count}), 200
