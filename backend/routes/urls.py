from flask import jsonify, Blueprint, request, abort
from extensions import db
from models.url import Url
from utils.validate_url import is_valid

url_bp = Blueprint('urls', __name__)



@url_bp.post("/urls")
def create_url():
    data = request.get_json()

    if 'id' in data:
        data['id'] = 0

    # handle if data is blank
    if not data or 'url' not in data or data['url'] is None or data['url'] == '':
        abort(400, "url field required")



    # handle missing is_active value (default True)
    is_active = True
    if 'is_active' in data:
        is_active = data['is_active']

    new_url = Url(url = request.json['url'] , is_active = is_active)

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
    abort(400 , jsonify({"message": f"URL is invalid"}))

@url_bp.get("/urls")
def get_all_urls():
    urls = Url.query.all()
    data = []
    for url in urls:
        data.append(url.to_dict())
    return jsonify({"urls": data})


@url_bp.post("/delete-url")
def delete_url():
    data = request.get_json()

    # 🔹 Validate input
    if not data or "id" not in data:
        abort(400, "URL ID is required")

    url = Url.query.get(data["id"])

    # 🔹 Idempotent behavior (important since using POST)
    if not url:
        return jsonify({"message": "URL already deleted"}), 200

    db.session.delete(url)
    db.session.commit()

    return jsonify({"message": f"URL '{url.url}' deleted"}), 200