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

@tag_bp.post("/delete-tag")
def delete_tag():
    data = request.get_json()

    # 🔹 Input validation
    if not data or "id" not in data:
        abort(400, "Tag ID is required")

    tag = Tag.query.get(data["id"])

    # 🔹 Idempotent behavior (important for POST)
    if not tag:
        return jsonify({"message": "Tag already deleted"}), 200

    db.session.delete(tag)
    db.session.commit()

    return jsonify({"message": f"Tag '{tag.name}' deleted"}), 200