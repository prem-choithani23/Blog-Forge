from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.tag import Tag

tag_bp = Blueprint('tags', __name__)


@tag_bp.post("/tags")
def create_tag():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "id" in data:
        abort(400, "JSON body without id required")
    if "name" not in data or not isinstance(data["name"], str) or not data["name"].strip():
        abort(400, "name field required")

    name = data["name"].strip()

    existing = Tag.query.filter_by(name=name).first()
    if existing:
        abort(409, "Tag already exists")

    tag = Tag(name=name)

    db.session.add(tag)
    db.session.commit()

    return jsonify({"tag": tag.to_dict()}), 201


@tag_bp.get("/tags")
def get_all_tags():
    tags = Tag.query.all()
    return jsonify({"tags": [t.to_dict() for t in tags]})


@tag_bp.get("/tags/<int:tag_id>")
def get_tag(tag_id: int):
    tag = db.session.get(Tag, tag_id)
    if not tag:
        abort(404, "Tag not found")
    return jsonify({"tag": tag.to_dict()})


@tag_bp.patch("/tags/<int:tag_id>")
def update_tag(tag_id: int):
    tag = db.session.get(Tag, tag_id)
    if not tag:
        abort(404, "Tag not found")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        abort(400, "JSON body required")
    if set(data) - {"name"}:
        abort(400, "Only the name field can be updated")
    if not isinstance(data["name"], str) or not data["name"].strip():
        abort(400, "name field required")

    name = data["name"].strip()
    existing = Tag.query.filter_by(name=name).first()
    if existing and existing.id != tag.id:
        abort(409, "Tag already exists")

    tag.name = name
    db.session.commit()
    return jsonify({"tag": tag.to_dict()})


@tag_bp.delete("/tags/<int:tag_id>")
def delete_tag(tag_id: int):
    tag = db.session.get(Tag, tag_id)
    if not tag:
        abort(404, "Tag not found")

    db.session.delete(tag)
    db.session.commit()

    return jsonify({"message": f"Tag '{tag.name}' deleted"}), 200

@tag_bp.delete("/tags")
def delete_all_tags():
    deleted_count = Tag.query.delete(synchronize_session=False)
    db.session.commit()

    return jsonify({"message": "All tags deleted successfully", "deleted_count": deleted_count}), 200
