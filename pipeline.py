"""Fixed-order pipeline (not agentic): parse -> portal -> extract -> verify -> photos -> rules."""
from pathlib import Path

from extract import extract_issues
from llm import LLM
from models import Ledger
from parse import parse_thread
from portal import parse_portal, portal_issues
from rules import RulesConfig, apply_rules, load_config
from verify import attach_evidence, earliest_record, load_photos, verify_issues


def run_pipeline(thread_text: str, portal_text: str | None = None,
                 photo_tags: Path | None = None, photo_dir: Path | None = None,
                 llm: LLM | None = None, config: RulesConfig | None = None) -> Ledger:
    cfg = config or load_config()
    messages = parse_thread(thread_text)
    requests = parse_portal(portal_text) if portal_text and portal_text.strip() else []
    extracted = extract_issues(messages, llm, portal=portal_issues(requests))
    verified = verify_issues(extracted.issues, messages, requests)

    warnings: list[str] = []
    issues = verified.issues
    if photo_tags:
        evidence, photo_warnings = load_photos(photo_tags, photo_dir or Path(photo_tags).parent,
                                               earliest_record(messages, requests), cfg.as_of_date)
        issues, attach_warnings = attach_evidence(issues, evidence)
        warnings += photo_warnings + attach_warnings

    dates = {m.id: m.date for m in messages} | {r.id: r.requested_on for r in requests}
    return Ledger(
        as_of_date=cfg.as_of_date,
        record_dates=dates,
        issues=apply_rules(issues, dates, cfg),
        rejected=extracted.rejected + verified.rejected,
        checks=verified.checks,
        warnings=warnings,
        provider=extracted.provider,
    )


SAMPLE = Path(__file__).resolve().parent / "sample_data"


def run_sample(**kwargs) -> Ledger:
    return run_pipeline(
        (SAMPLE / "thread.txt").read_text(encoding="utf-8"),
        (SAMPLE / "portal_page.txt").read_text(encoding="utf-8"),
        SAMPLE / "photo_tags.json", SAMPLE / "photos", **kwargs,
    )
