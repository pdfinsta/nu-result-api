# NU Result Scraper API

## Local
```bash
pip install -r requirements.txt
python app.py
```

## Render.com
1. Push this folder to GitHub
2. Render → New → Web Service → connect repo
3. Settings:
   - Build: `pip install -r requirements.txt`
   - Start: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 60`
4. Deploy

API: `POST /api/result`
```json
{
  "program": "degree",
  "year_level": "1st",
  "year": "2025",
  "exam_roll": "5062822",
  "registration_no": "24104053798"
}
```
