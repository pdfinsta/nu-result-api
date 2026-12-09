#!/usr/bin/env python3
"""Flask web app for NU Smart Result Scraper."""

from flask import Flask, render_template_string, request, jsonify
from scraper import NUResultScraper

app = Flask(__name__)

@app.after_request
def add_cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp

@app.route("/api/result", methods=["OPTIONS"])
def api_result_options():
    return ("", 204)


HTML_PAGE = r"""
<!DOCTYPE html>
<html lang="bn">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NU Result Checker</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <style>
    body { background: linear-gradient(135deg,#e8f0fe 0%,#f0f4f8 100%); min-height:100vh; }
    .card { border:none; border-radius:1.25rem; box-shadow:0 12px 40px rgba(0,0,0,.08); }
    .btn-search { background:#0d6efd; border:none; }
    .btn-search:hover { background:#0b5ed7; }
    .result-box { background:#fff; border-radius:.75rem; padding:1.5rem; border:1px solid #e9ecef; }
    .info-table th { width: 40%; background:#f8f9fa; font-weight:600; }
    .info-table td, .info-table th { padding:.55rem .75rem; }
    .grades th { background:#f8f9fa; }
  </style>
</head>
<body>
  <div class="container py-4 py-md-5">
    <div class="row justify-content-center">
      <div class="col-lg-7">
        <div class="card p-4 p-md-5">
          <div class="text-center mb-4">
            <h3 class="fw-bold text-primary mb-1">জাতীয় বিশ্ববিদ্যালয়</h3>
            <p class="text-muted mb-0">Result Checker</p>
          </div>

          <form id="resultForm">
            <div class="row g-3">
              <div class="col-md-6">
                <label class="form-label fw-semibold">Examination</label>
                <select name="exam" class="form-select form-select-lg" required>
                  <optgroup label="Honours">
                    <option value="honours|1st">Honours 1st Year</option>
                    <option value="honours|2nd">Honours 2nd Year</option>
                    <option value="honours|3rd">Honours 3rd Year</option>
                    <option value="honours|4th">Honours 4th Year</option>
                    <option value="honours|consolidated">Honours Consolidated</option>
                  </optgroup>
                  <optgroup label="Degree Pass">
                    <option value="degree|1st">Degree Pass 1st Year</option>
                    <option value="degree|2nd">Degree Pass 2nd Year</option>
                    <option value="degree|3rd">Degree Pass 3rd Year</option>
                    <option value="degree|consolidated">Degree Pass Consolidated</option>
                  </optgroup>
                </select>
              </div>
              <div class="col-md-6">
                <label class="form-label fw-semibold">Exam Year</label>
                <input type="text" name="year" class="form-control form-control-lg"
                       placeholder="2025" maxlength="4" required pattern="\d{4}">
              </div>
              <div class="col-md-6">
                <label class="form-label fw-semibold">Exam Roll</label>
                <input type="text" name="exam_roll" class="form-control form-control-lg"
                       placeholder="Exam Roll" inputmode="numeric">
              </div>
              <div class="col-md-6">
                <label class="form-label fw-semibold">Registration No. <span class="text-danger">*</span></label>
                <input type="text" name="registration_no" class="form-control form-control-lg"
                       placeholder="Required" required inputmode="numeric">
              </div>
            </div>

            <div class="d-grid mt-4">
              <button type="submit" class="btn btn-search btn-lg text-white fw-semibold" id="searchBtn">
                <span id="btnText">Search Result</span>
                <span id="btnSpinner" class="spinner-border spinner-border-sm d-none ms-1" role="status"></span>
              </button>
            </div>
          </form>

          <div id="alertBox" class="mt-4 d-none"></div>
          <div id="resultBox" class="mt-4 d-none result-box"></div>
        </div>
      </div>
    </div>
  </div>

  <script>
    const form = document.getElementById('resultForm');
    const alertBox = document.getElementById('alertBox');
    const resultBox = document.getElementById('resultBox');
    const searchBtn = document.getElementById('searchBtn');
    const btnText = document.getElementById('btnText');
    const btnSpinner = document.getElementById('btnSpinner');

    function esc(s) {
      if (s == null || s === undefined || s === '') return '—';
      return String(s)
        .replace(/&/g,'&amp;')
        .replace(/</g,'&lt;')
        .replace(/>/g,'&gt;')
        .replace(/"/g,'&quot;');
    }

    function showAlert(type, msg) {
      alertBox.className = `alert alert-${type} mt-4`;
      alertBox.textContent = msg;
      alertBox.classList.remove('d-none');
    }
    function setLoading(loading) {
      searchBtn.disabled = loading;
      btnText.classList.toggle('d-none', loading);
      btnSpinner.classList.toggle('d-none', !loading);
    }

    function buildGrades(subjects) {
      if (!subjects || !subjects.length) return '';
      const gradeRe = /^(A\+|A\-|A|B\+|B\-|B|C\+|C\-|C|D\+|D|F|Fail|Absent)$/i;
      const rows = [];
      const seen = new Set();
      for (const row of subjects) {
        if (!Array.isArray(row) || row.length < 2) continue;
        const code = String(row[0] || '').trim();
        // Prefer a cell that looks like a letter grade (skip course titles)
        let grade = '';
        for (let i = 1; i < row.length; i++) {
          const cell = String(row[i] || '').trim();
          if (gradeRe.test(cell)) { grade = cell; break; }
        }
        if (!grade) continue;
        if (!/^\d{4,8}$/.test(code)) continue;
        if (seen.has(code)) continue;
        seen.add(code);
        rows.push([code, grade]);
      }
      if (!rows.length) return '';

      let html = `
        <div class="table-responsive mt-3">
          <table class="table table-bordered table-sm grades mb-0">
            <thead><tr><th>Course Code</th><th>Letter Grade</th></tr></thead>
            <tbody>`;
      rows.forEach(([code, grade]) => {
        html += `<tr><td>${esc(code)}</td><td>${esc(grade)}</td></tr>`;
      });
      html += `</tbody></table></div>`;
      return html;
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      alertBox.classList.add('d-none');
      resultBox.classList.add('d-none');
      setLoading(true);

      const fd = new FormData(form);
      const [program, year_level] = (fd.get('exam') || 'honours|1st').split('|');
      const payload = {
        program,
        year_level,
        year: fd.get('year'),
        exam_roll: fd.get('exam_roll') || '',
        registration_no: fd.get('registration_no'),
      };

      try {
        const res = await fetch('/api/result', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();

        if (!data.success) {
          showAlert('warning', data.message || 'No result found');
        } else {
          const d = data.data || {};
          const title = d.examination
            ? `${d.examination} Result Examination of ${d.year || ''}`
            : 'Result Sheet';

          let html = `
            <div class="text-center mb-3">
              <div class="fw-semibold">${esc(title)}</div>
              <div class="text-muted small">Result Sheet</div>
            </div>

            <div class="table-responsive">
              <table class="table table-bordered info-table mb-0">
                <tbody>
                  <tr><th colspan="2" class="text-center">Student Basic Info</th></tr>
                  <tr><th>Name</th><td>${esc(d.student_name)}</td></tr>
                  <tr><th>Father's Name</th><td>${esc(d.father_name)}</td></tr>
                  <tr><th>Mother's Name</th><td>${esc(d.mother_name)}</td></tr>
                  <tr><th>Roll</th><td>${esc(d.exam_roll)}</td></tr>
                  <tr><th>Registration</th><td>${esc(d.registration_no)}</td></tr>
                  <tr><th>Exam Year</th><td>${esc(d.year)}</td></tr>
                  <tr><th>GPA</th><td>${esc(d.gpa)}</td></tr>
                  <tr><th>Result</th><td>${esc(d.result_status)}</td></tr>
                </tbody>
              </table>
            </div>
          `;

          html += buildGrades(d.subjects);

          resultBox.innerHTML = html;
          resultBox.classList.remove('d-none');
        }
      } catch (err) {
        showAlert('danger', 'Server error. Please try again.');
        console.error(err);
      } finally {
        setLoading(false);
      }
    });
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


def _map_exm_code(exm_code: str):
    """Map NU exam code → (program, year_level)."""
    code = str(exm_code or "").strip()
    degree = {
        "1101": "1st", "1102": "2nd", "1103": "3rd", "1104": "consolidated",
    }
    honours = {
        "2201": "1st", "2202": "2nd", "2203": "3rd", "2204": "4th", "2205": "consolidated",
    }
    if code in degree:
        return "degree", degree[code]
    if code in honours:
        return "honours", honours[code]
    return None, None


@app.route("/api/result", methods=["POST"])
def api_result():
    data = request.get_json(force=True) or {}

    # Support both formats:
    # A) {program, year_level, year, exam_roll, registration_no}
    # B) {exm_code, roll, reg, exm_year}  ← bdresult.me frontend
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

    scraper = NUResultScraper()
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

    # Build tables in the format bdresult.me frontend expects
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
    # normalize subjects into list-of-rows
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
    """Exam list for frontend dropdown."""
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
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
