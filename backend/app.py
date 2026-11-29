from flask import Flask, jsonify, request
from backend.database import (
    create_discovery_job,
    filter_works,
    get_discovery_job,
    get_full_work_details,
    get_all_genres,
    get_all_statuses,
    get_all_types,
    get_work_by_id,
    get_work_sources,
    init_database,
    PAGE_LIMIT
)


app = Flask(__name__)
init_database()


@app.route("/api/discovery-jobs", methods=["POST"])
def submit_discovery_job():
    payload = request.get_json(silent=True)
    title = payload.get("title") if isinstance(payload, dict) else None

    if not isinstance(title, str) or not title.strip():
        return jsonify({"error": "A non-empty title is required"}), 400

    if len(title.strip()) > 200:
        return jsonify({"error": "Title must be 200 characters or fewer"}), 400

    init_database()
    job_id = create_discovery_job(title)
    return jsonify({"job_id": job_id, "status": "pending"}), 202


@app.route("/api/discovery-jobs/<string:job_id>", methods=["GET"])
def discovery_job_status(job_id):
    init_database()
    job = get_discovery_job(job_id)
    if job is None:
        return jsonify({"error": "Discovery request not found"}), 404

    return jsonify({
        "job_id": job["job_id"],
        "title": job["search_title"],
        "status": job["status"],
        "results": job["results"],
        "error": job["last_error"],
        "created_at": job["created_at"],
        "completed_at": job["completed_at"],
    })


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


