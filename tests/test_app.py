"""Headless UI tests with Streamlit's AppTest (no browser)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def button(at, label):
    return next(b for b in at.button if b.label.startswith(label))


@pytest.fixture
def at(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    app = AppTest.from_file(APP, default_timeout=30)
    app.run()
    return app


def test_mock_banner_and_empty_start(at):
    assert not at.exception
    assert any("Mock LLM: recorded responses." in i.value for i in at.info)


def test_sample_builds_ledger(at):
    button(at, "Load sample data").click().run()  # builds without a second click
    assert not at.exception and not at.error
    table = at.dataframe[0].value
    assert list(table["ID"]) == ["I1", "I2", "I3", "I4", "I5", "MR-47102-1", "MR-48213-1", "MR-48390-1", "MR-48655-1"]
    assert table["Status"][0] == "🔴 conflict"
    md = "\n".join(m.value for m in at.markdown)
    assert "I1: Roaches in kitchen" in md and "`m03`" in md  # first issue's packet shown


def test_verification_shows_rejected_quote(at):
    button(at, "Load sample data").click().run()
    button(at, "Build ledger").click().run()
    rejected = at.dataframe[1].value
    assert list(rejected["Result"]) == ["rejected: quote not found"]
    assert list(rejected["Issue"]) == ["I3"]


def test_edge_photos_warn_not_crash(at):
    button(at, "Load sample data").click().run()
    button(at, "Add edge-case photos").click().run()
    button(at, "Build ledger").click().run()
    assert not at.exception
    warnings = " ".join(w.value for w in at.warning)
    assert "corrupted.jpg: not a readable image, skipped" in warnings
    assert "future.jpg" in warnings and "before_thread.jpg" in warnings


@pytest.mark.parametrize("thread,message", [
    ("", "The thread is empty"),
    ("Notes to self: call the landlord.", "No email messages found"),
])
def test_bad_thread_shows_clear_error(at, thread, message):
    at.text_area(key="thread_text").set_value(thread).run()
    button(at, "Build ledger").click().run()
    assert not at.exception
    assert message in at.error[0].value


def test_unrecorded_thread_in_mock_mode_is_clear(at):
    button(at, "Load sample data").click().run()
    at.text_area(key="thread_text").set_value(at.text_area(key="thread_text").value + "\n").run()
    at.text_area(key="portal_text").set_value("").run()  # different input -> no recording
    button(at, "Build ledger").click().run()
    assert not at.exception
    assert "no recorded response" in at.error[0].value


def test_open_leak_packet(at):
    button(at, "Load sample data").click().run()
    button(at, "Build ledger").click().run()
    at.selectbox[0].set_value("MR-48213-1").run()
    md = "\n".join(m.value for m in at.markdown)
    assert "MR-48213-1: The living room ceiling leaks when it rains" in md
    assert '`m15` · "The living room ceiling leak is back."' in md
