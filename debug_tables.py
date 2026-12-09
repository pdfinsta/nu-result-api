#!/usr/bin/env python3
"""Print every table cell from result.nu.ac.bd response."""

import requests
from bs4 import BeautifulSoup

URL = "https://result.nu.ac.bd/"
headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

s = requests.Session()
s.headers.update(headers)

print("GET", URL)
r0 = s.get(URL, timeout=20)
r0.raise_for_status()
soup0 = BeautifulSoup(r0.text, "html.parser")

csrf = ""
for name in ("csrf_token", "_token", "csrf"):
    el = soup0.find("input", {"name": name})
    if el and el.get("value"):
        csrf = el["value"]
        break

payload = {
    "csrf_token": csrf,
    "exm_code": "1101",          # Degree Pass 1st Year
    "roll": "5062822",
    "reg": "24104053798",
    "exm_year": "2025",
    "code": "",
    "submit": "Search Result",
}

print("POST", payload)
r = s.post(
    URL,
    data=payload,
    timeout=20,
    allow_redirects=True,
    headers={
        "Referer": URL,
        "Origin": "https://result.nu.ac.bd",
        "Content-Type": "application/x-www-form-urlencoded",
    },
)
print("Status:", r.status_code, "Length:", len(r.text))

soup = BeautifulSoup(r.text, "html.parser")
tables = soup.find_all("table")
print("\nTotal tables:", len(tables))

for ti, table in enumerate(tables):
    print("\n" + "=" * 50)
    print(f"TABLE {ti}")
    print("=" * 50)
    for ri, row in enumerate(table.find_all("tr")):
        cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
        if cells:
            print(f"  row[{ri}]: {cells}")

# Also save full HTML for inspection
with open("last_result.html", "w", encoding="utf-8") as f:
    f.write(r.text)
print("\nSaved full HTML → last_result.html")
