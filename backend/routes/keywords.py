from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.keyword import Keywords

keywords_bp = Blueprint('keywords', __name__)


@keywords_bp.post("/keywords")
def create_keyword():
    data = request.get_json()

    if not data or 'name' not in data or not data['name'] or data['name'].strip():
        abort(400, "name field required")

    existing = Keywords.query.filter_by(name=data['name']).first()
    if existing:
        abort(409, "Keyword already exists")

    keyword = Keywords(name=data['name'])

    db.session.add(keyword)
    db.session.commit()

    return jsonify({"message": f"Keyword '{keyword.name}' created"}), 201


@keywords_bp.get("/keywords")
def get_all_keywords():
    keywords = Keywords.query.all()
    return jsonify({"keywords": [k.to_dict() for k in keywords]})