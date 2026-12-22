window.LEDGER_DATA = {
 "ledger": {
  "as_of_date": "2026-12-20",
  "record_dates": {
   "m01": "2026-09-03",
   "m02": "2026-09-04",
   "m03": "2026-09-05",
   "m04": "2026-09-06",
   "m05": "2026-09-15",
   "m06": "2026-10-20",
   "m07": "2026-10-21",
   "m08": "2026-10-22",
   "m09": "2026-10-28",
   "m10": "2026-10-30",
   "m11": "2026-11-02",
   "m12": "2026-11-05",
   "m13": "2026-12-01",
   "m14": "2026-12-01",
   "m15": "2026-12-14",
   "MR-47102-1": "2026-10-05",
   "MR-48213-1": "2026-11-16",
   "MR-48390-1": "2026-11-20",
   "MR-48655-1": "2026-12-02"
  },
  "issues": [
   {
    "id": "I1",
    "title": "Roaches in kitchen",
    "room": "kitchen",
    "first_reported": "2026-09-03",
    "report_source": {
     "source_type": "email",
     "message_id": "m01",
     "quote": "I'm seeing roaches in the kitchen, mostly under the sink and behind the stove.",
     "verified": true
    },
    "tenant_followups": [
     {
      "followup_type": "problem_persists",
      "date": "2026-12-01",
      "source": {
       "source_type": "email",
       "message_id": "m14",
       "quote": "Also the roaches are back under the sink.",
       "verified": true
      }
     }
    ],
    "claims": [
     {
      "claim_type": "fixed",
      "date": "2026-09-05",
      "source": {
       "source_type": "email",
       "message_id": "m03",
       "quote": "The extermination was completed this morning in your kitchen.",
       "verified": true
      }
     }
    ],
    "tenant_confirmed_fixed": null,
    "evidence": [
     {
      "file": "roach_kitchen.jpg",
      "issue_id": "I1",
      "date": "2026-09-12",
      "date_trust": "exif",
      "date_note": null
     }
    ],
    "status": "conflict",
    "days_since_report": 108,
    "resolved_in_days": null,
    "closed_in_days": null,
    "unconfirmed_days": null,
    "status_rule": "Conflict: m03 claims fixed on 2026-09-05; later evidence: roach_kitchen.jpg (EXIF 2026-09-12), m14 on 2026-12-01 reports the problem persists."
   },
   {
    "id": "I2",
    "title": "Fridge stains",
    "room": "kitchen",
    "first_reported": "2026-09-04",
    "report_source": {
     "source_type": "email",
     "message_id": "m02",
     "quote": "the fridge has dark stains on the inside shelves and around the door seal that don't come off with cleaning.",
     "verified": true
    },
    "tenant_followups": [
     {
      "followup_type": "status_request",
      "date": "2026-12-01",
      "source": {
       "source_type": "email",
       "message_id": "m14",
       "quote": "Still waiting on the new fridge.",
       "verified": true
      }
     }
    ],
    "claims": [
     {
      "claim_type": "will_fix",
      "date": "2026-09-06",
      "source": {
       "source_type": "email",
       "message_id": "m04",
       "quote": "We will replace the fridge.",
       "verified": true
      }
     }
    ],
    "tenant_confirmed_fixed": null,
    "evidence": [
     {
      "file": "fridge.jpg",
      "issue_id": "I2",
      "date": "2026-09-04",
      "date_trust": "exif",
      "date_note": null
     }
    ],
    "status": "promise_outstanding",
    "days_since_report": 107,
    "resolved_in_days": null,
    "closed_in_days": null,
    "unconfirmed_days": null,
    "status_rule": "Promise outstanding: m04 promised a fix on 2026-09-06; no later landlord claim; 105 days old (> 30)."
   },
   {
    "id": "I3",
    "title": "Loose cupboard door",
    "room": "kitchen",
    "first_reported": "2026-09-15",
    "report_source": {
     "source_type": "email",
     "message_id": "m05",
     "quote": "The cupboard door to the left of the kitchen sink is loose and hangs off its top hinge.",
     "verified": true
    },
    "tenant_followups": [],
    "claims": [],
    "tenant_confirmed_fixed": null,
    "evidence": [
     {
      "file": "cupboard.jpg",
      "issue_id": "I3",
      "date": "2026-09-15",
      "date_trust": "exif",
      "date_note": null
     }
    ],
    "status": "no_response",
    "days_since_report": 96,
    "resolved_in_days": null,
    "closed_in_days": null,
    "unconfirmed_days": null,
    "status_rule": "No response: no verified landlord claim since m05 reported it on 2026-09-15."
   },
   {
    "id": "I4",
    "title": "Heater not working",
    "room": "living room",
    "first_reported": "2026-10-20",
    "report_source": {
     "source_type": "email",
     "message_id": "m06",
     "quote": "The heater in the living room is not working.",
     "verified": true
    },
    "tenant_followups": [],
    "claims": [
     {
      "claim_type": "info_request",
      "date": "2026-10-21",
      "source": {
       "source_type": "email",
       "message_id": "m07",
       "quote": "Can you send us a photo of the thermostat display",
       "verified": true
      }
     },
     {
      "claim_type": "fixed",
      "date": "2026-10-28",
      "source": {
       "source_type": "email",
       "message_id": "m09",
       "quote": "Our technician fixed it today.",
       "verified": true
      }
     }
    ],
    "tenant_confirmed_fixed": {
     "source_type": "email",
     "message_id": "m10",
     "quote": "I confirmed the heater is working now.",
     "verified": true
    },
    "evidence": [
     {
      "file": "thermostat.jpg",
      "issue_id": "I4",
      "date": "2026-10-22",
      "date_trust": "exif",
      "date_note": null
     }
    ],
    "status": "resolved",
    "days_since_report": 61,
    "resolved_in_days": 10,
    "closed_in_days": null,
    "unconfirmed_days": null,
    "status_rule": "Resolved: m10 on 2026-10-30 confirms the fix."
   },
   {
    "id": "I5",
    "title": "Mice in pantry",
    "room": "pantry",
    "first_reported": "2026-11-02",
    "report_source": {
     "source_type": "email",
     "message_id": "m11",
     "quote": "There are mice in the pantry.",
     "verified": true
    },
    "tenant_followups": [],
    "claims": [
     {
      "claim_type": "fixed",
      "date": "2026-11-05",
      "source": {
       "source_type": "email",
       "message_id": "m12",
       "quote": "Traps have been placed in the pantry, so the mouse issue has been taken care of.",
       "verified": true
      }
     }
    ],
    "tenant_confirmed_fixed": null,
    "evidence": [
     {
      "file": "mice.png",
      "issue_id": "I5",
      "date": "2026-11-20",
      "date_trust": "user_entered",
      "date_note": null
     }
    ],
    "status": "conflict_unverified",
    "days_since_report": 48,
    "resolved_in_days": null,
    "closed_in_days": null,
    "unconfirmed_days": null,
    "status_rule": "Conflict (unverified): m12 claims fixed on 2026-11-05; later photo mice.png (user-entered 2026-11-20) has no camera-verified date."
   },
   {
    "id": "MR-47102-1",
    "title": "The closet rod in the bedroom fell down",
    "room": "bedroom",
    "first_reported": "2026-10-05",
    "report_source": {
     "source_type": "portal",
     "message_id": "MR-47102-1",
     "quote": "The closet rod in the bedroom fell down. It won't stay in the brackets.",
     "verified": true
    },
    "tenant_followups": [],
    "claims": [
     {
      "claim_type": "fixed",
      "date": "2026-10-09",
      "source": {
       "source_type": "portal",
       "message_id": "MR-47102-1",
       "quote": "This request was completed on 10/09/2026",
       "verified": true
      }
     }
    ],
    "tenant_confirmed_fixed": null,
    "evidence": [],
    "status": "completed_unconfirmed",
    "days_since_report": 76,
    "resolved_in_days": null,
    "closed_in_days": 4,
    "unconfirmed_days": 72,
    "status_rule": "Completed, unconfirmed: MR-47102-1 marked completed on 2026-10-09; no tenant confirmation and no later evidence."
   },
   {
    "id": "MR-48213-1",
    "title": "The living room ceiling leaks when it rains",
    "room": "living room",
    "first_reported": "2026-11-16",
    "report_source": {
     "source_type": "portal",
     "message_id": "MR-48213-1",
     "quote": "The living room ceiling leaks when it rains. Water drips from the light fixture onto the floor.",
     "verified": true
    },
    "tenant_followups": [
     {
      "followup_type": "problem_persists",
      "date": "2026-12-14",
      "source": {
       "source_type": "email",
       "message_id": "m15",
       "quote": "The living room ceiling leak is back.",
       "verified": true
      }
     }
    ],
    "claims": [
     {
      "claim_type": "fixed",
      "date": "2026-12-08",
      "source": {
       "source_type": "portal",
       "message_id": "MR-48213-1",
       "quote": "This request was completed on 12/08/2026",
       "verified": true
      }
     }
    ],
    "tenant_confirmed_fixed": null,
    "evidence": [],
    "status": "conflict",
    "days_since_report": 34,
    "resolved_in_days": null,
    "closed_in_days": null,
    "unconfirmed_days": null,
    "status_rule": "Conflict: MR-48213-1 marked completed on 2026-12-08; later evidence: m15 on 2026-12-14 reports the problem persists."
   },
   {
    "id": "MR-48390-1",
    "title": "Unknown (manager-created)",
    "room": null,
    "first_reported": "2026-11-20",
    "report_source": {
     "source_type": "portal",
     "message_id": "MR-48390-1",
     "quote": "Requested by Property Manager on 11/20/26",
     "verified": true
    },
    "tenant_followups": [],
    "claims": [
     {
      "claim_type": "fixed",
      "date": "2026-11-20",
      "source": {
       "source_type": "portal",
       "message_id": "MR-48390-1",
       "quote": "This request was completed on 11/20/2026",
       "verified": true
      }
     }
    ],
    "tenant_confirmed_fixed": null,
    "evidence": [],
    "status": "completed_unconfirmed",
    "days_since_report": 30,
    "resolved_in_days": null,
    "closed_in_days": 0,
    "unconfirmed_days": 30,
    "status_rule": "Completed, unconfirmed: MR-48390-1 marked completed on 2026-11-20; no tenant confirmation and no later evidence."
   },
   {
    "id": "MR-48655-1",
    "title": "The front door lock sticks and the key is hard to turn",
    "room": null,
    "first_reported": "2026-12-02",
    "report_source": {
     "source_type": "portal",
     "message_id": "MR-48655-1",
     "quote": "The front door lock sticks and the key is hard to turn. Sometimes I can't lock the door from outside.",
     "verified": true
    },
    "tenant_followups": [],
    "claims": [
     {
      "claim_type": "fixed",
      "date": "2026-12-04",
      "source": {
       "source_type": "portal",
       "message_id": "MR-48655-1",
       "quote": "This request was completed on 12/04/2026",
       "verified": true
      }
     }
    ],
    "tenant_confirmed_fixed": null,
    "evidence": [],
    "status": "completed_unconfirmed",
    "days_since_report": 18,
    "resolved_in_days": null,
    "closed_in_days": 2,
    "unconfirmed_days": 16,
    "status_rule": "Completed, unconfirmed: MR-48655-1 marked completed on 2026-12-04; no tenant confirmation and no later evidence."
   }
  ],
  "rejected": [
   {
    "issue_id": "I3",
    "field": "claims[0]",
    "message_id": "m13",
    "quote": "Our maintenance team repaired the cupboard door hinge on November 28.",
    "reason": "quote not found"
   }
  ],
  "checks": [
   {
    "issue_id": "I1",
    "field": "report",
    "source_type": "email",
    "message_id": "m01",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I1",
    "field": "claims[0]",
    "source_type": "email",
    "message_id": "m03",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I1",
    "field": "tenant_followups[0]",
    "source_type": "email",
    "message_id": "m14",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I2",
    "field": "report",
    "source_type": "email",
    "message_id": "m02",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I2",
    "field": "claims[0]",
    "source_type": "email",
    "message_id": "m04",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I2",
    "field": "tenant_followups[0]",
    "source_type": "email",
    "message_id": "m14",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I3",
    "field": "report",
    "source_type": "email",
    "message_id": "m05",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I4",
    "field": "report",
    "source_type": "email",
    "message_id": "m06",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I4",
    "field": "claims[0]",
    "source_type": "email",
    "message_id": "m07",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I4",
    "field": "claims[1]",
    "source_type": "email",
    "message_id": "m09",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I4",
    "field": "tenant_confirmed_fixed",
    "source_type": "email",
    "message_id": "m10",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I5",
    "field": "report",
    "source_type": "email",
    "message_id": "m11",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "I5",
    "field": "claims[0]",
    "source_type": "email",
    "message_id": "m12",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-47102-1",
    "field": "report",
    "source_type": "portal",
    "message_id": "MR-47102-1",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-47102-1",
    "field": "claims[0]",
    "source_type": "portal",
    "message_id": "MR-47102-1",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-48213-1",
    "field": "report",
    "source_type": "portal",
    "message_id": "MR-48213-1",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-48213-1",
    "field": "claims[0]",
    "source_type": "portal",
    "message_id": "MR-48213-1",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-48213-1",
    "field": "tenant_followups[0]",
    "source_type": "email",
    "message_id": "m15",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-48390-1",
    "field": "report",
    "source_type": "portal",
    "message_id": "MR-48390-1",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-48390-1",
    "field": "claims[0]",
    "source_type": "portal",
    "message_id": "MR-48390-1",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-48655-1",
    "field": "report",
    "source_type": "portal",
    "message_id": "MR-48655-1",
    "method": "exact",
    "score": 100.0
   },
   {
    "issue_id": "MR-48655-1",
    "field": "claims[0]",
    "source_type": "portal",
    "message_id": "MR-48655-1",
    "method": "exact",
    "score": 100.0
   }
  ],
  "warnings": [],
  "provider": "mock"
 },
 "packet_md": "# Dispute packet: Unit 4B\n\nAs of 2026-12-20. 8 unresolved issues. Every quote below was checked word for word against the email or portal page it cites.\n\n| Issue | Title | Status | Days since report | Sources |\n|---|---|---|---|---|\n| I1 | Roaches in kitchen | conflict | 108 | email |\n| I2 | Fridge stains | promise_outstanding | 107 | email |\n| I3 | Loose cupboard door | no_response | 96 | email |\n| I5 | Mice in pantry | conflict_unverified | 48 | email |\n| MR-47102-1 | The closet rod in the bedroom fell down | completed_unconfirmed | 76 | portal |\n| MR-48213-1 | The living room ceiling leaks when it rains | conflict | 34 | email+portal |\n| MR-48390-1 | Unknown (manager-created) | completed_unconfirmed | 30 | portal |\n| MR-48655-1 | The front door lock sticks and the key is hard to turn | completed_unconfirmed | 18 | portal |\n\n## Tenant to-do\n\n- [ ] I5 (Mice in pantry): your photo has no camera date. Take a new photo with the phone camera (EXIF date) to make this a verified conflict.\n- [ ] MR-47102-1 (The closet rod in the bedroom fell down): marked completed 72 days ago. Check the repair yourself; if it holds, record a confirmation, if not, report it.\n- [ ] MR-48390-1 (Unknown (manager-created)): marked completed 30 days ago. Check the repair yourself; if it holds, record a confirmation, if not, report it.\n- [ ] MR-48655-1 (The front door lock sticks and the key is hard to turn): marked completed 16 days ago. Check the repair yourself; if it holds, record a confirmation, if not, report it.\n\n---\n\n## I1: Roaches in kitchen\n\n- Status: **conflict**\n- Why: Conflict: m03 claims fixed on 2026-09-05; later evidence: roach_kitchen.jpg (EXIF 2026-09-12), m14 on 2026-12-01 reports the problem persists.\n- Room: kitchen\n- First reported: 2026-09-03 (108 days since report, as of 2026-12-20)\n\n### Timeline\n\n- **2026-09-03** · Tenant reported · email `m01` · \"I'm seeing roaches in the kitchen, mostly under the sink and behind the stove.\"\n- **2026-09-05** · Landlord: fixed · email `m03` · \"The extermination was completed this morning in your kitchen.\"\n- **2026-09-12** · Photo taken · photo `roach_kitchen.jpg` · camera date (EXIF)\n- **2026-12-01** · Tenant: problem persists · email `m14` · \"Also the roaches are back under the sink.\"\n\n### Evidence\n\n| File | Date | Trust | Note |\n|---|---|---|---|\n| `roach_kitchen.jpg` | 2026-09-12 | camera date (EXIF) |  |\n\n---\n\n## I2: Fridge stains\n\n- Status: **promise_outstanding**\n- Why: Promise outstanding: m04 promised a fix on 2026-09-06; no later landlord claim; 105 days old (> 30).\n- Room: kitchen\n- First reported: 2026-09-04 (107 days since report, as of 2026-12-20)\n\n### Timeline\n\n- **2026-09-04** · Tenant reported · email `m02` · \"the fridge has dark stains on the inside shelves and around the door seal that don't come off with cleaning.\"\n- **2026-09-04** · Photo taken · photo `fridge.jpg` · camera date (EXIF)\n- **2026-09-06** · Landlord: will fix · email `m04` · \"We will replace the fridge.\"\n- **2026-12-01** · Tenant: asked for an update · email `m14` · \"Still waiting on the new fridge.\"\n\n### Evidence\n\n| File | Date | Trust | Note |\n|---|---|---|---|\n| `fridge.jpg` | 2026-09-04 | camera date (EXIF) |  |\n\n---\n\n## I3: Loose cupboard door\n\n- Status: **no_response**\n- Why: No response: no verified landlord claim since m05 reported it on 2026-09-15.\n- Room: kitchen\n- First reported: 2026-09-15 (96 days since report, as of 2026-12-20)\n\n### Timeline\n\n- **2026-09-15** · Tenant reported · email `m05` · \"The cupboard door to the left of the kitchen sink is loose and hangs off its top hinge.\"\n- **2026-09-15** · Photo taken · photo `cupboard.jpg` · camera date (EXIF)\n\n### Evidence\n\n| File | Date | Trust | Note |\n|---|---|---|---|\n| `cupboard.jpg` | 2026-09-15 | camera date (EXIF) |  |\n\n---\n\n## I5: Mice in pantry\n\n- Status: **conflict_unverified**\n- Why: Conflict (unverified): m12 claims fixed on 2026-11-05; later photo mice.png (user-entered 2026-11-20) has no camera-verified date.\n- Room: pantry\n- First reported: 2026-11-02 (48 days since report, as of 2026-12-20)\n\n### Timeline\n\n- **2026-11-02** · Tenant reported · email `m11` · \"There are mice in the pantry.\"\n- **2026-11-05** · Landlord: fixed · email `m12` · \"Traps have been placed in the pantry, so the mouse issue has been taken care of.\"\n- **2026-11-20** · Photo taken · photo `mice.png` · user-entered date (not verified)\n\n### Evidence\n\n| File | Date | Trust | Note |\n|---|---|---|---|\n| `mice.png` | 2026-11-20 | user-entered date (not verified) |  |\n\n---\n\n## MR-47102-1: The closet rod in the bedroom fell down\n\n- Status: **completed_unconfirmed**\n- Why: Completed, unconfirmed: MR-47102-1 marked completed on 2026-10-09; no tenant confirmation and no later evidence.\n- Room: bedroom\n- First reported: 2026-10-05 (76 days since report; marked completed 4 days after report; unconfirmed for 72 days, as of 2026-12-20)\n\n### Timeline\n\n- **2026-10-05** · Tenant reported · portal `MR-47102-1` · \"The closet rod in the bedroom fell down. It won't stay in the brackets.\"\n- **2026-10-09** · Portal marked completed · portal `MR-47102-1` · \"This request was completed on 10/09/2026\"\n\n### Evidence\n\nNo photos tagged to this issue.\n\n---\n\n## MR-48213-1: The living room ceiling leaks when it rains\n\n- Status: **conflict**\n- Why: Conflict: MR-48213-1 marked completed on 2026-12-08; later evidence: m15 on 2026-12-14 reports the problem persists.\n- Room: living room\n- First reported: 2026-11-16 (34 days since report, as of 2026-12-20)\n\n### Timeline\n\n- **2026-11-16** · Tenant reported · portal `MR-48213-1` · \"The living room ceiling leaks when it rains. Water drips from the light fixture onto the floor.\"\n- **2026-12-08** · Portal marked completed · portal `MR-48213-1` · \"This request was completed on 12/08/2026\"\n- **2026-12-14** · Tenant: problem persists · email `m15` · \"The living room ceiling leak is back.\"\n\n### Evidence\n\nNo photos tagged to this issue.\n\n---\n\n## MR-48390-1: Unknown (manager-created)\n\n- Status: **completed_unconfirmed**\n- Why: Completed, unconfirmed: MR-48390-1 marked completed on 2026-11-20; no tenant confirmation and no later evidence.\n- Room: not stated\n- First reported: 2026-11-20 (30 days since report; marked completed 0 days after report; unconfirmed for 30 days, as of 2026-12-20)\n\n### Timeline\n\n- **2026-11-20** · Property manager created request · portal `MR-48390-1` · \"Requested by Property Manager on 11/20/26\"\n- **2026-11-20** · Portal marked completed · portal `MR-48390-1` · \"This request was completed on 11/20/2026\"\n\n### Evidence\n\nNo photos tagged to this issue.\n\n---\n\n## MR-48655-1: The front door lock sticks and the key is hard to turn\n\n- Status: **completed_unconfirmed**\n- Why: Completed, unconfirmed: MR-48655-1 marked completed on 2026-12-04; no tenant confirmation and no later evidence.\n- Room: not stated\n- First reported: 2026-12-02 (18 days since report; marked completed 2 days after report; unconfirmed for 16 days, as of 2026-12-20)\n\n### Timeline\n\n- **2026-12-02** · Tenant reported · portal `MR-48655-1` · \"The front door lock sticks and the key is hard to turn. Sometimes I can't lock the door from outside.\"\n- **2026-12-04** · Portal marked completed · portal `MR-48655-1` · \"This request was completed on 12/04/2026\"\n\n### Evidence\n\nNo photos tagged to this issue.\n\n---\n\n## Excluded facts\n\nThese facts were extracted but failed verification, so they are not used above. Their text is not reproduced.\n\n| Issue | Field | Cited source | Reason |\n|---|---|---|---|\n| I3 | claims[0] | `m13` | quote not found |\n",
 "email_txt": "To: Harbor Property Management\nSubject: Unit 4B - follow-up on 4 open repair issues\n\nHello,\n\nAs of 2026-12-20, these repair issues in Unit 4B still need a response from you:\n\n- Roaches in kitchen (I1, first reported 2026-09-03): this was reported as fixed on 2026-09-05 (email m03), but the problem continued afterwards (roach_kitchen.jpg taken 2026-09-12; my email m14 on 2026-12-01). Please arrange a repair.\n- Fridge stains (I2, first reported 2026-09-04): on 2026-09-06 you wrote \"We will replace the fridge.\" (email m04). I have not had an update since. Please confirm a date.\n- Loose cupboard door (I3, first reported 2026-09-15): I reported this in email m05 and have not had a reply. Please let me know when it will be repaired.\n- The living room ceiling leaks when it rains (MR-48213-1, first reported 2026-11-16): this was reported as fixed on 2026-12-08 (portal request MR-48213-1), but the problem continued afterwards (my email m15 on 2026-12-14). Please arrange a repair.\n\nThe attached dispute_packet.md has the dated timeline for each issue, with the exact wording and ID of every email and portal entry it relies on.\n\nThank you,\nJordan Lee\nUnit 4B\n\n[DRAFT - review before sending. Not sent automatically.]\n"
};
