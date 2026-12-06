# Digonto (দিগন্ত) – bilingual writings website

## Run in VS Code
1. Open this folder in VS Code (File > Open Folder).
2. Terminal > New Terminal, then:
   - Windows:  `python -m venv .venv` then `.venv\Scripts\activate`
   - Mac/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
3. `pip install -r requirements.txt`
4. `python app.py`  and open http://127.0.0.1:5000
5. First visit shows **Set up your site** – create the owner account (that is you).

## Files
- `app.py` – all server code (database, login, owner pages, themes, translations)
- `templates/` – the HTML pages     - `static/style.css` – design
- `instance/` – created automatically: database `digonto.db` and `secret.key` (never share or upload these)

## Going online later
Use HTTPS, set the environment variable `DIGONTO_SECURE_COOKIES=1`, run with a production server
(e.g. `pip install gunicorn` then `gunicorn app:app`), and back up the `instance/` folder regularly.
# Digonto
# Digonto
