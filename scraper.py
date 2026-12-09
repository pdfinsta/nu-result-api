#!/usr/bin/env python3
"""
National University (NU) Bangladesh Smart Result Scraper

Flow:
  1. Try https://result.nu.ac.bd/  (Latest portal)
  2. If not found / unreachable → archive:
       Honours → https://results.nu.ac.bd/honours
       Degree  → https://results.nu.ac.bd/degree
"""

from __future__ import annotations

import re
import requests
from bs4 import BeautifulSoup
from typing import Optional, Dict, Any, List


class NUResultScraper:
    LATEST_URL = "https://result.nu.ac.bd/"
    HONOURS_URL = "https://results.nu.ac.bd/honours"
    DEGREE_URL = "https://results.nu.ac.bd/degree"

    HONOURS_CODES = {
        "1st": "2201", "1": "2201",
        "2nd": "2202", "2": "2202",
        "3rd": "2203", "3": "2203",
        "4th": "2204", "4": "2204",
        "consolidated": "2205", "cons": "2205",
    }
    DEGREE_CODES = {
        "1st": "1101", "1": "1101",
        "2nd": "1102", "2": "1102",
        "3rd": "1103", "3": "1103",
        "consolidated": "1104", "cons": "1104",
    }

    HONOURS_NAMES = {
        "2201": "Bachelor Degree Honours 1st Year",
        "2202": "Bachelor Degree Honours 2nd Year",
        "2203": "Bachelor Degree Honours 3rd Year",
        "2204": "Bachelor Degree Honours 4th Year",
        "2205": "Bachelor Degree Honours Consolidated Result",
    }
    DEGREE_NAMES = {
        "1101": "Bachelor Degree Pass 1st Year",
        "1102": "Bachelor Degree Pass 2nd Year",
        "1103": "Bachelor Degree Pass 3rd Year",
        "1104": "Degree Pass Consolidated Result",
    }

    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,bn;q=0.8",
        })

    def get_result(
        self,
        program: str,
        year_level: str,
        year: str | int,
        registration_no: str,
        exam_roll: Optional[str] = None,
        try_latest_first: bool = True,
    ) -> Dict[str, Any]:
        registration_no = str(registration_no).strip()
        year = str(year).strip()
        exam_roll = str(exam_roll).strip() if exam_roll else ""
        program = (program or "honours").strip().lower()
        year_level = str(year_level).strip().lower()

        if not registration_no or not year:
            return self._fail("Registration number and year are required.")

        errors: List[str] = []

        if try_latest_first:
            latest = self._try_latest_portal(
                program, year_level, year, registration_no, exam_roll
            )
            if latest and latest.get("success"):
                return latest
            if latest and latest.get("message"):
                errors.append(f"Latest: {latest['message']}")

        if program in ("honours", "h", "hon"):
            programs_to_try = ["honours"]
        elif program in ("degree", "d", "pass", "degree pass"):
            programs_to_try = ["degree"]
        else:
            programs_to_try = ["honours", "degree"]

        for prog in programs_to_try:
            res = self._try_archive(prog, year_level, year, registration_no, exam_roll)
            if res and res.get("success"):
                return res
            if res and res.get("message"):
                errors.append(f"{prog}: {res['message']}")

        return self._fail(
            "No result found. " + (" | ".join(errors) if errors else "Check details.")
        )

    # ------------------------------------------------------------------
    # Latest portal (result.nu.ac.bd)
    # ------------------------------------------------------------------
    def _try_latest_portal(
        self, program, year_level, year, registration_no, exam_roll
    ) -> Optional[Dict[str, Any]]:
        if program in ("degree", "d", "pass"):
            codes = self.DEGREE_CODES
            names = self.DEGREE_NAMES
        else:
            codes = self.HONOURS_CODES
            names = self.HONOURS_NAMES

        exm_code = codes.get(year_level)
        if not exm_code:
            return self._fail(f"Invalid year_level: {year_level}")

        exam_name = names.get(exm_code, exm_code)

        try:
            r0 = self.session.get(self.LATEST_URL, timeout=min(10, self.timeout))
            r0.raise_for_status()
            soup0 = BeautifulSoup(r0.text, "html.parser")

            csrf = ""
            for name in ("csrf_token", "_token", "csrf"):
                el = soup0.find("input", {"name": name})
                if el and el.get("value"):
                    csrf = el["value"]
                    break
            if not csrf:
                meta = soup0.find("meta", {"name": "csrf-token"})
                if meta:
                    csrf = meta.get("content") or ""

            payload = {
                "csrf_token": csrf,
                "exm_code": exm_code,
                "roll": exam_roll or "",
                "reg": registration_no,
                "exm_year": year,
                "code": "",
                "submit": "Search Result",
            }

            r = self.session.post(
                self.LATEST_URL,
                data=payload,
                timeout=self.timeout,
                allow_redirects=True,
                headers={
                    "Referer": self.LATEST_URL,
                    "Origin": "https://result.nu.ac.bd",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            if r.status_code != 200:
                return self._fail(f"Latest portal HTTP {r.status_code}")

            html = r.text
            low = html.lower()

            if "no result" in low or "not found" in low:
                return self._fail("No result on latest portal")

            if any(k in html for k in (
                "Student Basic Info", "Result Sheet", "Letter Grade",
                "Name of Student", "ONLINE RESULT", "Promoted", "GPA",
            )):
                parsed = self._parse_latest_portal_html(
                    html, exam_name, year, registration_no, exam_roll
                )
                if parsed:
                    parsed["source"] = self.LATEST_URL
                    parsed["debug_tables"] = self._extract_raw_tables(html)
                    return {
                        "success": True,
                        "message": "Result found (Latest portal)",
                        "data": parsed,
                        "raw_html": html,
                    }

            return self._fail("No result on latest portal")
        except requests.exceptions.RequestException as e:
            return self._fail(f"Latest portal unreachable ({type(e).__name__})")
        except Exception as e:
            return self._fail(f"Latest portal error: {e}")


    def _extract_raw_tables(self, html: str) -> list:
        """Return raw table rows for debugging column layout."""
        soup = BeautifulSoup(html, "html.parser")
        tables = []
        for ti, table in enumerate(soup.find_all("table")):
            rows = []
            for row in table.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
                if cells:
                    rows.append(cells)
            if rows:
                tables.append({"table_index": ti, "rows": rows[:30]})
        return tables



    @staticmethod
    def _filter_grade_rows(subjects: List[List[str]]) -> List[List[str]]:
        """Keep only [course_code, letter_grade] pairs."""
        grade_re = re.compile(
            r"^(A\+|A\-|A|B\+|B\-|B|C\+|C\-|C|D\+|D|F|Fail|Absent)$",
            re.I,
        )
        out: List[List[str]] = [["Course Code", "Letter Grade"]]
        seen = set()
        for row in subjects or []:
            if not row or len(row) < 2:
                continue
            code = str(row[0]).strip()
            grade = str(row[1]).strip()
            if not re.fullmatch(r"\d{5,7}", code):
                continue
            if not grade_re.match(grade):
                continue
            if code in seen:
                continue
            seen.add(code)
            out.append([code, grade])
        return out if len(out) > 1 else []

    def _parse_latest_portal_html(
        self, html, examination, year, registration_no, exam_roll
    ) -> Optional[Dict[str, Any]]:
        """Parse result.nu.ac.bd result sheet (clean 2-col tables only)."""
        soup = BeautifulSoup(html, "html.parser")

        # ---- Student basic info from 2-column label/value rows ----
        info: Dict[str, str] = {}
        for table in soup.find_all("table"):
            for row in table.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
                if len(cells) == 2:
                    key = cells[0].strip().lower()
                    val = cells[1].strip()
                    if key and val and key not in info:
                        # skip garbage keys
                        if len(key) > 40 or len(val) > 120:
                            continue
                        info[key] = val

        def pick(*keys: str) -> Optional[str]:
            for k in keys:
                if k.lower() in info:
                    return info[k.lower()]
            return None

        student_name = pick("name", "name of student")
        father_name = pick("father's name", "fathers name")
        mother_name = pick("mother's name", "mothers name")
        roll = pick("roll", "examination roll") or exam_roll
        reg = pick("registration", "registration no", "registration no.") or registration_no
        gpa = pick("gpa", "cgpa")
        result_status = pick("result")
        if result_status and not re.search(
            r"^(Promoted|Failed|Passed|Absent|Withheld|Not Promoted)$",
            result_status, re.I,
        ):
            m = re.search(
                r"\b(Promoted|Failed|Passed|Absent|Withheld|Not Promoted)\b",
                soup.get_text(" ", strip=True), re.I,
            )
            result_status = m.group(1).title() if m else None
        elif result_status:
            result_status = result_status.title()

        # ---- Grades: only clean 2-column rows [digits, letter-grade] ----
        grade_re = re.compile(
            r"^(A\+|A\-|A|B\+|B\-|B|C\+|C\-|C|D\+|D|F|Fail|Absent)$",
            re.I,
        )
        subjects: List[List[str]] = [["Course Code", "Letter Grade"]]
        seen = set()

        for table in soup.find_all("table"):
            for row in table.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
                # STRICT: exactly 2 cells
                if len(cells) != 2:
                    continue
                code = cells[0].strip()
                grade = cells[1].strip()
                if not re.fullmatch(r"\d{5,7}", code):
                    continue
                if not grade_re.match(grade):
                    continue
                if code in seen:
                    continue
                seen.add(code)
                subjects.append([code, grade])

        # Fallback: parse from flat text like "111501 B- 112501 C+ ..."
        if len(subjects) <= 1:
            flat = soup.get_text(" ", strip=True)
            pairs = re.findall(
                r"\b(\d{5,7})\s+([A-F][+-]?)",
                flat, re.I,
            )
            seen = set()
            subjects = [["Course Code", "Letter Grade"]]
            for code, grade in pairs:
                if code not in seen:
                    seen.add(code)
                    subjects.append([code, grade.upper() if len(grade) == 1 else grade])

        if len(subjects) == 1:
            subjects = []

        if not any([student_name, gpa, result_status, subjects]):
            return None

        return {
            "examination": examination,
            "year": year,
            "registration_no": reg or registration_no,
            "exam_roll": roll or exam_roll or None,
            "student_name": student_name,
            "father_name": father_name,
            "mother_name": mother_name,
            "college": None,
            "subject": None,
            "student_type": None,
            "session": None,
            "gpa": gpa,
            "result_status": result_status,
            "subjects": self._filter_grade_rows(subjects),
            "source": self.LATEST_URL,
        }


    # ------------------------------------------------------------------
    # Archive portals
    # ------------------------------------------------------------------
    def _try_archive(
        self, program, year_level, year, registration_no, exam_roll
    ) -> Dict[str, Any]:
        if program == "honours":
            url = self.HONOURS_URL
            codes = self.HONOURS_CODES
            names = self.HONOURS_NAMES
        else:
            url = self.DEGREE_URL
            codes = self.DEGREE_CODES
            names = self.DEGREE_NAMES

        exam_code = codes.get(year_level)
        if not exam_code:
            return self._fail(f"Invalid year_level for {program}: {year_level}")

        try:
            token, captcha = self._get_token_and_captcha(url)
        except Exception as e:
            return self._fail(f"Prepare {program} failed: {e}")

        payload = {
            "_token": token,
            "examination_name": exam_code,
            "year": year,
            "examination_roll": exam_roll,
            "registration_no": registration_no,
            "captcha": str(captcha),
        }
        try:
            r = self.session.post(
                url, data=payload, timeout=self.timeout,
                allow_redirects=True, headers={"Referer": url},
            )
            r.raise_for_status()
        except Exception as e:
            return self._fail(f"{program} request failed: {e}")

        html = r.text
        if "No result found for the provided details" in html:
            return self._fail("No result found for the provided details")

        exam_name = names.get(exam_code, exam_code)
        parsed = self._parse_result_html(html, exam_name, year, registration_no, exam_roll)
        if parsed:
            parsed["source"] = url
            return {
                "success": True,
                "message": f"Result found ({program.title()} archive)",
                "data": parsed,
                "raw_html": html,
            }

        if "ONLINE RESULT" in html or "Name of Student" in html:
            return {
                "success": True,
                "message": f"Result page received ({program})",
                "data": {
                    "examination": exam_name,
                    "year": year,
                    "registration_no": registration_no,
                    "exam_roll": exam_roll or None,
                    "raw_text": BeautifulSoup(html, "html.parser").get_text("\n", strip=True)[:3000],
                    "source": url,
                },
                "raw_html": html,
            }
        return self._fail("Unexpected response from archive")

    def _get_token_and_captcha(self, url: str):
        r = self.session.get(url, timeout=self.timeout)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        token_el = soup.find("input", {"name": "_token"})
        if not token_el or not token_el.get("value"):
            raise RuntimeError("CSRF token not found")
        match = re.search(r"(\d+)\s*\+\s*(\d+)\s*=", soup.get_text())
        if not match:
            raise RuntimeError("Captcha not found")
        return token_el["value"], int(match.group(1)) + int(match.group(2))

    def _parse_result_html(
        self, html, examination, year, registration_no, exam_roll
    ) -> Optional[Dict[str, Any]]:
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text("\n", strip=True)

        def after_label(label, pattern=r"(.+?)(?:\n|$)"):
            m = re.search(re.escape(label) + r"\s*\n?\s*" + pattern, text, re.I)
            return m.group(1).strip() if m else None

        student_name = after_label("Name of Student", r"([A-Za-z0-9 .'\-]+)")
        father_name = after_label("Father's Name", r"([A-Za-z0-9 .'\-]+)")
        mother_name = after_label("Mother's Name", r"([A-Za-z0-9 .'\-]+)")

        college = None
        m = re.search(r"College\s*\n\s*(\([0-9]+\)\s*[A-Za-z0-9 .,&\-']+)", text, re.I)
        if m:
            college = m.group(1).strip()
        else:
            m = re.search(r"College\s*\n\s*([A-Za-z][A-Za-z0-9 .,&\-']{4,80})", text, re.I)
            if m:
                cand = m.group(1).strip()
                if "wise" not in cand.lower() and "result" not in cand.lower():
                    college = cand

        parsed_roll = after_label("Examination Roll", r"([0-9]+)")
        if parsed_roll:
            exam_roll = parsed_roll

        subject = after_label("Subject", r"([0-9]+\s*[—\-–]\s*[A-Za-z0-9 .,&\-]+)")
        student_type = after_label("Student Type", r"(Regular|Irregular|Improvement|Private)")
        session = after_label("Session", r"([0-9]{4}\s*[-–]\s*[0-9]{2,4}|—|-)")

        result_status = None
        sm = re.search(
            r"\b(Promoted|Failed|Passed|Absent|Withheld|Not Promoted)\b",
            text, re.I,
        )
        if sm:
            result_status = sm.group(1).title()

        gpa = None
        gm = re.search(r"(?:GPA|CGPA)\s*[:\-]?\s*([0-9]+\.[0-9]+)", text, re.I)
        if gm:
            gpa = gm.group(1)

        subjects = []
        seen = set()
        for table in soup.find_all("table"):
            for row in table.find_all("tr"):
                cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
                if not cells:
                    continue
                # header row
                if cells[0].lower().startswith("course"):
                    if not subjects:
                        subjects.append(cells[:4])
                    continue
                if cells[0].isdigit() and cells[0] not in seen:
                    seen.add(cells[0])
                    subjects.append(cells[:4])

        if not any([student_name, college, subjects, result_status]):
            return None

        return {
            "examination": examination,
            "year": year,
            "registration_no": registration_no,
            "exam_roll": exam_roll or None,
            "student_name": student_name,
            "father_name": father_name,
            "mother_name": mother_name,
            "college": college,
            "subject": subject,
            "student_type": student_type,
            "session": session,
            "gpa": gpa,
            "result_status": result_status,
            "subjects": subjects[:40],
            "source": None,
        }

    @staticmethod
    def _fail(msg: str) -> Dict[str, Any]:
        return {"success": False, "message": msg, "data": None, "raw_html": None}


if __name__ == "__main__":
    import argparse
    import json

    p = argparse.ArgumentParser(description="NU Smart Result Scraper")
    p.add_argument("--program", default="honours", help="honours / degree")
    p.add_argument("--level", required=True, help="1st / 2nd / 3rd / 4th / consolidated")
    p.add_argument("--year", required=True)
    p.add_argument("--reg", required=True)
    p.add_argument("--roll", default="")
    p.add_argument("--no-latest", action="store_true")
    args = p.parse_args()

    scraper = NUResultScraper()
    result = scraper.get_result(
        program=args.program,
        year_level=args.level,
        year=args.year,
        registration_no=args.reg,
        exam_roll=args.roll or None,
        try_latest_first=not args.no_latest,
    )
    result.pop("raw_html", None)
    print(json.dumps(result, indent=2, ensure_ascii=False))
