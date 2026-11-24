from flask import Flask, jsonify, request
from backend.database import (
    filter_works,
    get_full_work_details,
    get_all_genres,
    get_all_statuses,
    get_all_types,
    get_work_by_id,
    get_work_sources,
    PAGE_LIMIT
)


app = Flask(__name__)


@app.route("/api/works", methods=["GET"])
def search_works():
    title = request.args.get("title")
    genre = request.args.get("genre")
    work_type = request.args.get("type")
    status = request.args.get("status")

    try:
        page_num = int(request.args.get("page_num", 1))
        limit = int(request.args.get("limit", PAGE_LIMIT))
    except ValueError:
        return jsonify({
            "error": "Page number and limit must be integers"
        }), 400

    if page_num < 1 or not 1 <= limit <= 100:
        return jsonify({
            "error": "Invalid page number or limit"
        }), 400

    works = filter_works(
        title=title,
        genre=genre,
        work_type=work_type,
        status=status,
        page=page_num,
        limit=limit
    )

    return jsonify(works)


@app.route("/api/works/<int:work_id>", methods=["GET"])
def work_details(work_id):
    result = get_full_work_details(work_id=work_id)
    if result is None:
        return jsonify({
            "error": "Work not found"
        }), 404
    result["sources"] = [dict(source) for source in result["sources"]]
    return jsonify(result)


@app.route("/api/works/<int:work_id>/sources", methods=["GET"])
def work_sources(work_id):
    if get_work_by_id(work_id) is None:
        return jsonify({
            "error": "Work not found"
        }), 404

    sources = get_work_sources(work_id)
    return jsonify([dict(source) for source in sources])


@app.route("/api/genres", methods=["GET"])
def all_genres():
    return jsonify(get_all_genres())


@app.route("/api/types", methods=["GET"])
def all_types():
    return jsonify(get_all_types())


@app.route("/api/statuses", methods=["GET"])
def all_statuses():
    return jsonify(get_all_statuses())


