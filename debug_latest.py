#!/usr/bin/env python3
"""Debug script – test result.nu.ac.bd connectivity & form submit."""

import requests
from bs4 import BeautifulSoup

URL = "https://result.nu.ac.bd/"
headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
}

print("=" * 50)
print("1) GET", URL)
print("=" * 50)

s = requests.Session()
s.headers.update(headers)

try:
    r = s.get(URL, timeout=20)
    print("Status:", r.status_code)
    print("Final URL:", r.url)
    print("Length:", len(r.text))
except Exception as e:
    print("FAILED:", type(e).__name__, e)
    print("\n>>> result.nu.ac.bd reach করা যাচ্ছে না এই PC থেকে।")
    raise SystemExit(1)

soup = BeautifulSoup(r.text, "html.parser")

# Find all inputs
print("\n--- Form inputs found ---")
for el in soup.find_all(["input", "select"]):
    name = el.get("name")
    if not name:
        continue
    val = el.get("value") or ""
    print(f"  {name:20s} type={el.get('type') or el.name:10s} value={val[:50]}")

# csrf
csrf = ""
for name in ("csrf_token", "_token", "csrf"):
    el = soup.find("input", {"name": name})
    if el and el.get("value"):
        csrf = el["value"]
        break
print("\nCSRF token:", csrf[:40] + "..." if len(csrf) > 40 else csrf or "(EMPTY)")

# dropdown options
print("\n--- Select options (exm_code?) ---")
for sel in soup.find_all("select"):
    print("Select name:", sel.get("name"))
    for opt in sel.find_all("option")[:15]:
        print(f"  value={opt.get('value')!r:15s} text={opt.get_text(strip=True)[:50]}")

payload = {
    "csrf_token": csrf,
    "exm_code": "1101",
    "roll": "5062822",
    "reg": "24104053798",
    "exm_year": "2025",
    "code": "",
    "submit": "Search Result",
}

print("\n" + "=" * 50)
print("2) POST with payload:")
for k, v in payload.items():
    print(f"  {k}: {v}")
print("=" * 50)

try:
    r2 = s.post(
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
    print("Status:", r2.status_code)
    print("Final URL:", r2.url)
    print("Length:", len(r2.text))

    text = BeautifulSoup(r2.text, "html.parser").get_text("\n", strip=True)
    print("\n--- Response text (first 1500 chars) ---")
    print(text[:1500])

    if "MIMMA" in r2.text or "5062822" in r2.text and "Promoted" in r2.text:
        print("\n>>> SUCCESS – result found in response!")
    elif "no result" in r2.text.lower() or "not found" in r2.text.lower():
        print("\n>>> Portal says: No result found")
    else:
        print("\n>>> Unknown response – check text above")

except Exception as e:
    print("POST FAILED:", type(e).__name__, e)
