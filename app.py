#!/usr/bin/env python3
"""NU Result API only — no landing page UI."""

import os
from flask import Flask, request, jsonify
from scraper import NUResultScraper

app = Flask(__name__)


@app.after_request
def add_cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


def _map_exm_code(exm_code: str):
    code = str(exm_code or "").strip()
    degree = {"1101": "1st", "1102": "2nd", "1103": "3rd", "1104": "consolidated"}
    honours = {
        "2201": "1st", "2202": "2nd", "2203": "3rd",
        "2204": "4th", "2205": "consolidated",
    }
    if code in degree:
        return "degree", degree[code]
    if code in honours:
        return "honours", honours[code]
    return None, None


@app.route("/")
def index():
    return jsonify({
        "service": "NU Result API",
        "endpoints": {
            "POST /api/result": "Fetch result",
            "GET /api/options": "Exam list",
        },
    })


@app.route("/api/result", methods=["OPTIONS"])
def api_result_options():
    return ("", 204)


@app.route("/api/result", methods=["POST"])
def api_result():
    data = request.get_json(force=True) or {}

    program = data.get("program")
    year_level = data.get("year_level")
    year = data.get("year") or data.get("exm_year") or ""
    exam_roll = data.get("exam_roll") or data.get("roll") or ""
    registration_no = data.get("registration_no") or data.get("reg") or ""

    if not program or not year_level:
        p, yl = _map_exm_code(data.get("exm_code", ""))
        program = program or p or "honours"
        year_level = year_level or yl or "1st"

    if not registration_no or not year:
        return jsonify({"error": "Invalid input"})

    scraper = NUResultScraper(timeout=20)
    result = scraper.get_result(
        program=program,
        year_level=year_level,
        year=year,
        registration_no=registration_no,
        exam_roll=exam_roll or None,
        try_latest_first=True,
    )
    result.pop("raw_html", None)

    if not result.get("success") or not result.get("data"):
        return jsonify({"notFound": True, "message": result.get("message")})

    d = result["data"]

    info_rows = []
    title = d.get("examination") or "Result"
    if d.get("year"):
        title = f"{title} Result Examination of {d['year']}"
    info_rows.append([title])
    info_rows.append(["Result Sheet"])
    info_rows.append(["Student Basic Info"])

    def add(label, key):
        val = d.get(key)
        if val:
            info_rows.append([label, str(val)])

    add("Name", "student_name")
    add("Father's Name", "father_name")
    add("Mother's Name", "mother_name")
    add("Roll", "exam_roll")
    add("Registration", "registration_no")
    add("Exam Year", "year")
    add("College", "college")
    add("Subject", "subject")
    add("GPA", "gpa")
    add("Result", "result_status")

    tables = [info_rows]

    subjects = d.get("subjects") or []
    grade_rows = []
    for row in subjects:
        if not isinstance(row, (list, tuple)) or not row:
            continue
        grade_rows.append([str(c) for c in row])
    if grade_rows:
        tables.append(grade_rows)

    return jsonify({"tables": tables, "success": True})


@app.route("/api/options", methods=["GET"])
def api_options():
    options = [
        {"value": "2201", "label": "Bachelor Degree Honours 1st Year"},
        {"value": "2202", "label": "Bachelor Degree Honours 2nd Year"},
        {"value": "2203", "label": "Bachelor Degree Honours 3rd Year"},
        {"value": "2204", "label": "Bachelor Degree Honours 4th Year"},
        {"value": "2205", "label": "Bachelor Degree Honours Consolidated Result"},
        {"value": "1101", "label": "Bachelor Degree (Pass) 1st Year"},
        {"value": "1102", "label": "Bachelor Degree (Pass) 2nd Year"},
        {"value": "1103", "label": "Bachelor Degree (Pass) 3rd Year"},
        {"value": "1104", "label": "Degree Pass Consolidated Result"},
    ]
    return jsonify({"options": options})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
