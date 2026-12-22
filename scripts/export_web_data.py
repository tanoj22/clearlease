"""Write ledger_data.js for index.html: the sample ledger (mock run), plus the combined
packet and follow-up email, so the page works opened straight from disk.

    python scripts/export_web_data.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from draft import followup_email  # noqa: E402
from export import PACKET_FILE, combined_packet  # noqa: E402
from pipeline import run_sample  # noqa: E402


def main() -> None:
    ledger = run_sample()
    data = {
        "ledger": ledger.model_dump(mode="json"),
        "packet_md": combined_packet(ledger),
        "email_txt": followup_email(ledger, PACKET_FILE),
    }
    out = ROOT / "ledger_data.js"
    out.write_text("window.LEDGER_DATA = " + json.dumps(data, indent=1, ensure_ascii=False) + ";\n",
                   encoding="utf-8")
    print(f"wrote {out.name}: {len(ledger.issues)} issues, {len(ledger.rejected)} rejected")


if __name__ == "__main__":
    main()
