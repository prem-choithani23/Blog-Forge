from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.tag import Tag

tag_bp = Blueprint('tags', __name__)


@tag_bp.post("/tags")
def create_tag():
    data = request.get_json()

    if not data or 'name' not in data or not data['name']:
        abort(400, "name field required")

    existing = Tag.query.filter_by(name=data['name']).first()
    if existing:
        abort(409, "Tag already exists")

    tag = Tag(name=data['name'])

    db.session.add(tag)
    db.session.commit()

    return jsonify({"message": f"Tag '{tag.name}' created"}), 201


@tag_bp.get("/tags")
def get_all_tags():
    tags = Tag.query.all()
    return jsonify({"tags": [t.to_dict() for t in tags]})