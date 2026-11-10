from flask import Flask, jsonify, request
from backend.database import (
    filter_works,
    get_full_work_details,
    get_all_genres,
    get_all_statuses,
    get_all_types
)


app = Flask(__name__)


@app.route("/api/works", methods=["GET"])
def search_works():
    title = request.args.get("title")
    genre = request.args.get("genre")
    work_type = request.args.get("type")
    status = request.args.get("status")

    works = filter_works(
        title=title,
        genre=genre,
        work_type=work_type,
        status=status
    )

    return jsonify({
        "count": len(works),
        "results": works
    })


@app.route("/api/works/<int:work_id>", methods=["GET"])
def work_details(work_id):
    result = get_full_work_details(work_id=work_id)
    if result is None:
        return jsonify({
            "error": "Work not found"
        }), 404
    return jsonify(result)


@app.route("/api/genres", methods=["GET"])
def all_genres():
    return jsonify(get_all_genres())


@app.route("/api/types", methods=["GET"])
def all_types():
    return jsonify(get_all_types())


@app.route("/api/statuses", methods=["GET"])
def all_statuses():
    return jsonify(get_all_statuses())


