"""Build demo/: a static, self-contained ClearLease front end with an in-browser demo backend.

Used for the live artifact and any static host. No server needed: web/demo-api.js answers /api/... calls.
Run: python scripts/build_demo.py
"""
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB, OUT = ROOT / "web", ROOT / "demo"


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "photos").mkdir(parents=True)
    for name in ["app.css", "app.js", "demo-api.js", "demo-data.js"]:
        shutil.copy(WEB / name, OUT / name)
    for photo in (ROOT / "sample_data" / "photos").iterdir():
        shutil.copy(photo, OUT / "photos" / photo.name)
    html = (WEB / "index.html").read_text(encoding="utf-8")
    html = re.sub(r'<link rel="preconnect".*?>\n<link rel="stylesheet" href="https://fonts[^>]*>\n', "", html)
    html = html.replace('href="/static/app.css"', 'href="app.css"')
    html = html.replace('<title>ClearLease</title>', '<title>ClearLease</title>')
    html = html.replace('<script src="/static/app.js"></script>',
                        '<script src="demo-data.js"></script>\n<script src="demo-api.js"></script>\n<script src="app.js"></script>')
    html = html.replace("Demo mode: no API key set, so AI responses are simulated. Live AI runs on Groq.", "Live demo: runs in your browser. AI responses are simulated. Your changes stay in this tab only.")
    (OUT / "index.html").write_text(html, encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
