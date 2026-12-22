"""Generate the synthetic sample data: email thread, tagged photos, expected ledger.

Fictional tenant Jordan Lee, landlord Harbor Property Management, unit 4B, 2026.
Run from the project root:  python scripts/make_sample_data.py

Outputs (sample_data/):
  thread.txt            15-message email thread, oldest first
  portal_page.txt       Harbor PM portal page: 4 maintenance requests, newest first
  photos/*.jpg|png      labeled placeholder images (EXIF DateTimeOriginal where planted)
  photo_tags.json       user tags: file -> issue_id (+ user-entered date if any)
  expected_ledger.json  ground truth for tests (statuses, days_since_report, sources)
  edge_cases/           invalid and hard inputs for verify.py, parse.py and the demo
"""
import datetime as dt
import json
import sys
from email.utils import format_datetime
from pathlib import Path

import piexif
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from models import Evidence, Issue, LandlordClaim, Source, TenantFollowup  # noqa: E402

OUT = ROOT / "sample_data"
PHOTOS = OUT / "photos"
AS_OF = dt.date(2026, 12, 20)
# US Eastern. All data is after DST start (Mar 8, 2026); DST ends Nov 1, 2026 02:00 local.
EDT = dt.timezone(dt.timedelta(hours=-4))
EST = dt.timezone(dt.timedelta(hours=-5))
DST_END = dt.datetime(2026, 11, 1, 2, 0)

TENANT = ("Jordan Lee", "jordan.lee@example.com")
LANDLORD = ("Harbor Property Management", "maintenance@harborpm.example")

# ---------------------------------------------------------------------------
# Thread. Each message: id, role, local datetime, subject, body. Listed in
# chronological order; IDs follow that order (asserted in main()).
# Several evening messages fall on the NEXT day in UTC (m10, m11): message
# dates must be the local date from the Date header, never UTC.
# Quotes used in expected_ledger.json are pulled from these bodies and
# asserted to appear verbatim below.
# Note m04 uses curly apostrophes on purpose (smart-quote normalization case).
# ---------------------------------------------------------------------------
MESSAGES = [
    ("m01", "tenant", dt.datetime(2026, 9, 3, 8, 42), "Unit 4B - roaches in kitchen",
     "Hi,\n\n"
     "I'm seeing roaches in the kitchen, mostly under the sink and behind the stove. "
     "It started a few days ago and it's getting worse. Can you send someone?\n\n"
     "Thanks,\nJordan Lee\nUnit 4B"),
    ("m02", "tenant", dt.datetime(2026, 9, 4, 19, 5), "Unit 4B - fridge",
     "Hi,\n\n"
     "Separate issue: the fridge has dark stains on the inside shelves and around the "
     "door seal that don't come off with cleaning. Photo attached.\n\n"
     "Jordan Lee\nUnit 4B"),
    ("m03", "landlord", dt.datetime(2026, 9, 5, 14, 20), "RE: Unit 4B - roaches in kitchen",
     "Hello Jordan,\n\n"
     "The extermination was completed this morning in your kitchen. "
     "Please let us know if you have any other concerns.\n\n"
     "Harbor Property Management"),
    ("m04", "landlord", dt.datetime(2026, 9, 6, 10, 2), "RE: Unit 4B - fridge",
     "Hello Jordan,\n\n"
     "Thanks for the photo. We\u2019re sorry about the condition of the appliance. "
     "We will replace the fridge.\n\n"
     "Harbor Property Management"),
    ("m05", "tenant", dt.datetime(2026, 9, 15, 18, 30), "Unit 4B - cupboard door",
     "Hi,\n\n"
     "The cupboard door to the left of the kitchen sink is loose and hangs off its top hinge. "
     "Photo attached. Could someone come tighten or replace the hinge?\n\n"
     "Jordan Lee\nUnit 4B"),
    ("m06", "tenant", dt.datetime(2026, 10, 20, 7, 55), "Unit 4B - heater not working",
     "Hi,\n\n"
     "The heater in the living room is not working. It's been cold the last two nights "
     "and the unit doesn't turn on at all.\n\n"
     "Jordan Lee\nUnit 4B"),
    ("m07", "landlord", dt.datetime(2026, 10, 21, 11, 15), "RE: Unit 4B - heater not working",
     "Hello Jordan,\n\n"
     "Can you send us a photo of the thermostat display so our technician can take a look "
     "before the visit?\n\n"
     "Harbor Property Management"),
    ("m08", "tenant", dt.datetime(2026, 10, 22, 9, 3), "RE: Unit 4B - heater not working",
     "Hi,\n\n"
     "Photo of the thermostat attached. The display is blank.\n\n"
     "Jordan Lee"),
    ("m09", "landlord", dt.datetime(2026, 10, 28, 16, 40), "RE: Unit 4B - heater not working",
     "Hello Jordan,\n\n"
     "Our technician fixed it today. The heater should be working now.\n\n"
     "Harbor Property Management"),
    ("m10", "tenant", dt.datetime(2026, 10, 30, 20, 12), "RE: Unit 4B - heater not working",
     "Hi,\n\n"
     "I confirmed the heater is working now. Thanks for the quick fix.\n\n"
     "Jordan Lee"),
    ("m11", "tenant", dt.datetime(2026, 11, 2, 21, 47), "Unit 4B - mice in pantry",
     "Hi,\n\n"
     "There are mice in the pantry. I found droppings on the shelves and a chewed "
     "cereal box this evening.\n\n"
     "Jordan Lee\nUnit 4B"),
    ("m12", "landlord", dt.datetime(2026, 11, 5, 13, 30), "RE: Unit 4B - mice in pantry",
     "Hello Jordan,\n\n"
     "Traps have been placed in the pantry, so the mouse issue has been taken care of. "
     "We consider this matter resolved.\n\n"
     "Harbor Property Management"),
    # Not a repair issue: must produce no issue and no claim.
    ("m13", "landlord", dt.datetime(2026, 12, 1, 9, 0), "Rent payment receipt - December 2026",
     "Hello Jordan,\n\n"
     "This confirms we received your December 2026 rent payment for Unit 4B.\n\n"
     "Amount: $1,850.00\n"
     "Date received: December 1, 2026\n"
     "Confirmation number: HPM-2026-12-4B-0193\n\n"
     "Thank you,\nHarbor Property Management"),
    # Follow-up on I2 and I1 in one message: must link to those issues, not create new ones.
    ("m14", "tenant", dt.datetime(2026, 12, 1, 10, 15), "RE: Unit 4B - fridge",
     "Hi,\n\n"
     "Still waiting on the new fridge. Also the roaches are back under the sink.\n\n"
     "Jordan Lee\nUnit 4B"),
    # Leak escalation: after the portal marked MR-48213-1 completed (12/08). Must link to
    # that portal issue (never a new issue) and make it a conflict.
    ("m15", "tenant", dt.datetime(2026, 12, 14, 7, 40), "Unit 4B - living room ceiling leak",
     "Hi,\n\n"
     "The living room ceiling leak is back. It leaked again during last night's rain.\n\n"
     "Jordan Lee\nUnit 4B"),
]

# ---------------------------------------------------------------------------
# Portal page (Harbor PM tenant portal, copied as text). Newest first, as the
# portal lists them. Card format:
#   <description, optional>
#   Requested by You|Property Manager on MM/DD/YY
#   Maintenance Request #NNNNN-N
#   This request was completed on MM/DD/YYYY
# number, requested_by, requested, completed, description, expected title, room
# ---------------------------------------------------------------------------
PORTAL = [
    ("48655-1", "You", dt.date(2026, 12, 2), dt.date(2026, 12, 4),
     "The front door lock sticks and the key is hard to turn. "
     "Sometimes I can't lock the door from outside.",
     "The front door lock sticks and the key is hard to turn", None),
    ("48390-1", "Property Manager", dt.date(2026, 11, 20), dt.date(2026, 11, 20),
     None, "Unknown (manager-created)", None),
    ("48213-1", "You", dt.date(2026, 11, 16), dt.date(2026, 12, 8),
     "The living room ceiling leaks when it rains. "
     "Water drips from the light fixture onto the floor.",
     "The living room ceiling leaks when it rains", "living room"),
    ("47102-1", "You", dt.date(2026, 10, 5), dt.date(2026, 10, 9),
     "The closet rod in the bedroom fell down. It won't stay in the brackets.",
     "The closet rod in the bedroom fell down", "bedroom"),
]

# ---------------------------------------------------------------------------
# Photos. exif=None means no EXIF written; user_date is what the tenant typed.
# ---------------------------------------------------------------------------
PHOTOS_SPEC = [
    # file, issue_id, label, exif datetime, user-entered date, colour
    ("roach_kitchen.jpg", "I1", "Roaches under kitchen sink",
     dt.datetime(2026, 9, 12, 22, 14, 5), None, (150, 90, 60)),
    ("fridge.jpg", "I2", "Fridge shelf stains",
     dt.datetime(2026, 9, 4, 18, 51, 40), None, (120, 140, 160)),
    ("cupboard.jpg", "I3", "Loose cupboard door",
     dt.datetime(2026, 9, 15, 18, 22, 10), None, (170, 150, 110)),
    ("thermostat.jpg", "I4", "Thermostat display blank",
     dt.datetime(2026, 10, 22, 8, 58, 31), None, (90, 110, 130)),
    ("mice.png", "I5", "Mouse droppings in pantry",
     None, dt.date(2026, 11, 20), (110, 100, 90)),
]


def src(message_id: str, quote: str) -> Source:
    body = next(m[4] for m in MESSAGES if m[0] == message_id)
    assert quote in body, f"quote not verbatim in {message_id}: {quote!r}"
    return Source(source_type="email", message_id=message_id, quote=quote, verified=True)


def portal_card(number: str) -> str:
    _, by, requested, completed, desc, _, _ = next(p for p in PORTAL if p[0] == number)
    lines = [desc] if desc else []
    lines += [f"Requested by {by} on {requested:%m/%d/%y}",
              f"Maintenance Request #{number}",
              f"This request was completed on {completed:%m/%d/%Y}"]
    return "\n".join(lines)


def psrc(number: str, quote: str) -> Source:
    assert quote in portal_card(number), f"quote not verbatim in portal #{number}: {quote!r}"
    return Source(source_type="portal", message_id=f"MR-{number}", quote=quote, verified=True)


def followup(followup_type: str, message_id: str, quote: str) -> TenantFollowup:
    return TenantFollowup(followup_type=followup_type, date=msg_date(message_id),
                          source=src(message_id, quote))


def msg_date(message_id: str) -> dt.date:
    return next(m[2].date() for m in MESSAGES if m[0] == message_id)


def claim(claim_type: str, message_id: str, quote: str) -> LandlordClaim:
    return LandlordClaim(claim_type=claim_type, date=msg_date(message_id),
                         source=src(message_id, quote))


def evidence(file: str) -> Evidence:
    _, issue_id, _, exif_dt, user_date, _ = next(p for p in PHOTOS_SPEC if p[0] == file)
    if exif_dt:
        return Evidence(file=file, issue_id=issue_id, date=exif_dt.date(), date_trust="exif")
    if user_date:
        return Evidence(file=file, issue_id=issue_id, date=user_date, date_trust="user_entered")
    return Evidence(file=file, issue_id=issue_id, date=None, date_trust="none")


def expected_issues() -> list[Issue]:
    issues = [
        Issue(id="I1", title="Roaches in kitchen", room="kitchen",
              first_reported=msg_date("m01"),
              report_source=src("m01", "I'm seeing roaches in the kitchen, mostly under the sink and behind the stove."),
              tenant_followups=[followup("problem_persists", "m14", "Also the roaches are back under the sink.")],
              claims=[claim("fixed", "m03", "The extermination was completed this morning in your kitchen.")],
              evidence=[evidence("roach_kitchen.jpg")],
              status="conflict"),
        Issue(id="I2", title="Fridge stains", room="kitchen",
              first_reported=msg_date("m02"),
              report_source=src("m02", "the fridge has dark stains on the inside shelves and around the door seal that don't come off with cleaning."),
              tenant_followups=[followup("status_request", "m14", "Still waiting on the new fridge.")],
              claims=[claim("will_fix", "m04", "We will replace the fridge.")],
              evidence=[evidence("fridge.jpg")],
              status="promise_outstanding"),
        Issue(id="I3", title="Loose cupboard door", room="kitchen",
              first_reported=msg_date("m05"),
              report_source=src("m05", "The cupboard door to the left of the kitchen sink is loose and hangs off its top hinge."),
              evidence=[evidence("cupboard.jpg")],
              status="no_response"),
        Issue(id="I4", title="Heater not working", room="living room",
              first_reported=msg_date("m06"),
              report_source=src("m06", "The heater in the living room is not working."),
              claims=[
                  claim("info_request", "m07", "Can you send us a photo of the thermostat display"),
                  claim("fixed", "m09", "Our technician fixed it today."),
              ],
              tenant_confirmed_fixed=src("m10", "I confirmed the heater is working now."),
              evidence=[evidence("thermostat.jpg")],
              status="resolved"),
        Issue(id="I5", title="Mice in pantry", room="pantry",
              first_reported=msg_date("m11"),
              report_source=src("m11", "There are mice in the pantry."),
              claims=[claim("fixed", "m12", "Traps have been placed in the pantry, so the mouse issue has been taken care of.")],
              evidence=[evidence("mice.png")],
              status="conflict_unverified"),
    ]
    issues += portal_issues()
    for issue in issues:
        issue.days_since_report = (AS_OF - issue.first_reported).days
        if issue.status == "resolved":
            confirmed = msg_date(issue.tenant_confirmed_fixed.message_id)
            issue.resolved_in_days = (confirmed - issue.first_reported).days
        if issue.status == "completed_unconfirmed":
            completed = issue.claims[-1].date
            issue.closed_in_days = (completed - issue.first_reported).days
            issue.unconfirmed_days = (AS_OF - completed).days
    return issues


def portal_issues() -> list[Issue]:
    """Portal requests as issues, oldest request first. Completion = landlord 'fixed' claim."""
    out = []
    for number, by, requested, completed, desc, title, room in sorted(PORTAL, key=lambda p: p[2]):
        report_quote = desc or f"Requested by {by} on {requested:%m/%d/%y}"
        out.append(Issue(
            id=f"MR-{number}", title=title, room=room, first_reported=requested,
            report_source=psrc(number, report_quote),
            claims=[LandlordClaim(claim_type="fixed", date=completed,
                                  source=psrc(number, f"This request was completed on {completed:%m/%d/%Y}"))],
            status="completed_unconfirmed",
        ))
    leak = next(i for i in out if i.id == "MR-48213-1")
    leak.tenant_followups = [followup("problem_persists", "m15", "The living room ceiling leak is back.")]
    leak.status = "conflict"  # rule (b): tenant email after completion says it returned
    return out


def write_portal() -> None:
    cards = [portal_card(p[0]) for p in PORTAL]
    (OUT / "portal_page.txt").write_text("\n\n".join(cards) + "\n", encoding="utf-8")


def write_thread() -> None:
    blocks = []
    for mid, role, when, subject, body in MESSAGES:
        frm, to = (TENANT, LANDLORD) if role == "tenant" else (LANDLORD, TENANT)
        blocks.append(
            f"Message-ID: <{mid}@thread.example>\n"
            f"From: {frm[0]} <{frm[1]}>\n"
            f"To: {to[0]} <{to[1]}>\n"
            f"Date: {format_datetime(when.replace(tzinfo=EDT if when < DST_END else EST))}\n"
            f"Subject: {subject}\n"
            f"\n{body}\n"
        )
    sep = "\n" + "-" * 60 + "\n\n"
    (OUT / "thread.txt").write_text(sep.join(blocks), encoding="utf-8")


def make_image(label: str, sub: str, colour: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (640, 480), colour)
    draw = ImageDraw.Draw(img)
    try:
        big, small = ImageFont.load_default(size=32), ImageFont.load_default(size=20)
    except TypeError:  # Pillow < 10.1
        big = small = ImageFont.load_default()
    draw.rectangle([20, 20, 620, 460], outline=(255, 255, 255), width=4)
    draw.text((40, 180), label, fill=(255, 255, 255), font=big)
    draw.text((40, 240), sub, fill=(235, 235, 235), font=small)
    draw.text((40, 420), "SYNTHETIC PLACEHOLDER - Unit 4B", fill=(220, 220, 220), font=small)
    return img


def save_jpeg_with_exif(img: Image.Image, path: Path, when: dt.datetime) -> None:
    stamp = when.strftime("%Y:%m:%d %H:%M:%S").encode()
    exif = {
        "0th": {piexif.ImageIFD.Make: b"SyntheticCam", piexif.ImageIFD.DateTime: stamp},
        "Exif": {piexif.ExifIFD.DateTimeOriginal: stamp,
                 piexif.ExifIFD.DateTimeDigitized: stamp},
    }
    img.save(path, "JPEG", quality=85, exif=piexif.dump(exif))


def write_edge_cases() -> None:
    """Invalid and hard inputs (PROTOTYPE_SPEC.md). Not part of the expected ledger."""
    edge = OUT / "edge_cases"
    edge.mkdir(exist_ok=True)
    # Starts like a JPEG, then garbage: Pillow cannot decode it -> skipped with warning.
    (edge / "corrupted.jpg").write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + bytes(range(256)) * 4)
    # EXIF in the future (after as_of 2026-12-20) -> date_trust none.
    save_jpeg_with_exif(make_image("Future-dated photo", "EXIF 2027-01-15", (80, 80, 80)),
                        edge / "future.jpg", dt.datetime(2027, 1, 15, 12, 0, 0))
    # EXIF before the first record (Sep 3, 2026) -> date_trust none.
    save_jpeg_with_exif(make_image("Old photo", "EXIF 2026-08-01", (80, 80, 80)),
                        edge / "before_thread.jpg", dt.datetime(2026, 8, 1, 12, 0, 0))
    tags = [{"file": f, "issue_id": "I1", "user_entered_date": None}
            for f in ("corrupted.jpg", "future.jpg", "before_thread.jpg")]
    (edge / "photo_tags.json").write_text(json.dumps(tags, indent=2) + "\n", encoding="utf-8")
    (edge / "empty_thread.txt").write_text("", encoding="utf-8")
    (edge / "not_email.txt").write_text(
        "Notes to self: call the landlord about the leak again on Monday.\n", encoding="utf-8")


def write_photos() -> None:
    PHOTOS.mkdir(parents=True, exist_ok=True)
    tags = []
    for file, issue_id, label, exif_dt, user_date, colour in PHOTOS_SPEC:
        sub = f"{issue_id} | " + (f"EXIF {exif_dt:%Y-%m-%d}" if exif_dt else "no EXIF")
        img = make_image(label, sub, colour)
        path = PHOTOS / file
        if exif_dt:
            save_jpeg_with_exif(img, path, exif_dt)
        else:
            img.save(path, "PNG")
        tags.append({"file": file, "issue_id": issue_id,
                     "user_entered_date": user_date.isoformat() if user_date else None})
    (OUT / "photo_tags.json").write_text(json.dumps(tags, indent=2) + "\n", encoding="utf-8")


def write_expected() -> None:
    ledger = {
        "as_of_date": AS_OF.isoformat(),
        "issues": [i.model_dump(mode="json", exclude={"status_rule"}) for i in expected_issues()],
    }
    (OUT / "expected_ledger.json").write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    ids = [m[0] for m in MESSAGES]
    assert ids == [f"m{n:02d}" for n in range(1, len(MESSAGES) + 1)], "IDs must be sequential"
    assert [m[2] for m in MESSAGES] == sorted(m[2] for m in MESSAGES), "messages must be chronological"
    OUT.mkdir(exist_ok=True)
    write_thread()
    write_portal()
    write_photos()
    write_edge_cases()
    write_expected()
    print(f"Wrote {len(MESSAGES)} messages, {len(PORTAL)} portal requests, {len(PHOTOS_SPEC)} photos, "
          f"expected ledger -> {OUT}")


if __name__ == "__main__":
    main()
