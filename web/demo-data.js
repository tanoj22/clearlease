window.CLEARLEASE_SEED = {
 "company": {
  "id": "harbor",
  "name": "Harbor Property Management",
  "manager_name": "Harbor PM",
  "emergency_phone": "(555) 010-4477"
 },
 "unit": {
  "id": "4B",
  "address": "Unit 4B, 22 Harbor St",
  "tenant_name": "Jordan Lee"
 },
 "units": [
  {
   "id": "2A",
   "address": "Unit 2A, 22 Harbor St",
   "tenant_name": "Sam Rivera"
  },
  {
   "id": "4B",
   "address": "Unit 4B, 22 Harbor St",
   "tenant_name": "Jordan Lee"
  },
  {
   "id": "5C",
   "address": "Unit 5C, 22 Harbor St",
   "tenant_name": "Alex Kim"
  }
 ],
 "users": [
  {
   "email": "tenant@clearlease.demo",
   "name": "Jordan Lee",
   "role": "tenant",
   "unit_id": "4B"
  },
  {
   "email": "manager@clearlease.demo",
   "name": "Harbor PM",
   "role": "manager",
   "unit_id": null
  }
 ],
 "requests": [
  {
   "id": "MR-46810-1",
   "unit_id": "4B",
   "title": "Roaches in kitchen",
   "description": "I'm seeing roaches in the kitchen, mostly under the sink and behind the stove.",
   "room": "kitchen",
   "category": "pests",
   "urgency": "urgent",
   "status": "completed",
   "created_at": "2026-09-03",
   "linked_request_id": null
  },
  {
   "id": "MR-46825-1",
   "unit_id": "4B",
   "title": "Fridge stains",
   "description": "The fridge has dark stains on the inside shelves and around the door seal that don't come off with cleaning.",
   "room": "kitchen",
   "category": "appliance",
   "urgency": "routine",
   "status": "in_progress",
   "created_at": "2026-09-04",
   "linked_request_id": null
  },
  {
   "id": "MR-46990-1",
   "unit_id": "4B",
   "title": "Loose cupboard door",
   "description": "The cupboard door to the left of the kitchen sink is loose and hangs off its top hinge.",
   "room": "kitchen",
   "category": "carpentry",
   "urgency": "routine",
   "status": "submitted",
   "created_at": "2026-09-15",
   "linked_request_id": null
  },
  {
   "id": "MR-47102-1",
   "unit_id": "4B",
   "title": "Closet rod fell down",
   "description": "The closet rod in the bedroom fell down.",
   "room": "bedroom",
   "category": "carpentry",
   "urgency": "routine",
   "status": "awaiting_confirmation",
   "created_at": "2026-10-05",
   "linked_request_id": null
  },
  {
   "id": "MR-47350-1",
   "unit_id": "4B",
   "title": "Heater not working",
   "description": "The heater in the living room is not working.",
   "room": "living room",
   "category": "heating",
   "urgency": "emergency",
   "status": "completed",
   "created_at": "2026-10-20",
   "linked_request_id": null
  },
  {
   "id": "MR-47410-1",
   "unit_id": "2A",
   "title": "Bathroom tap drips",
   "description": "The bathroom tap drips all night even when it's turned off hard.",
   "room": "bathroom",
   "category": "plumbing",
   "urgency": "routine",
   "status": "completed",
   "created_at": "2026-10-24",
   "linked_request_id": null
  },
  {
   "id": "MR-47700-1",
   "unit_id": "4B",
   "title": "Mice in pantry",
   "description": "There are mice in the pantry.",
   "room": "pantry",
   "category": "pests",
   "urgency": "urgent",
   "status": "disputed",
   "created_at": "2026-11-02",
   "linked_request_id": null
  },
  {
   "id": "MR-48213-1",
   "unit_id": "4B",
   "title": "Ceiling leaks when it rains",
   "description": "The living room ceiling leaks when it rains. Water drips from the light fixture onto the floor.",
   "room": "living room",
   "category": "water leak",
   "urgency": "urgent",
   "status": "disputed",
   "created_at": "2026-11-16",
   "linked_request_id": null
  },
  {
   "id": "MR-48390-1",
   "unit_id": "5C",
   "title": "Window won't latch",
   "description": "The bedroom window won't latch closed, so it rattles and lets cold air in.",
   "room": "bedroom",
   "category": "carpentry",
   "urgency": "urgent",
   "status": "partially_completed",
   "created_at": "2026-11-20",
   "linked_request_id": null
  },
  {
   "id": "MR-48420-1",
   "unit_id": "2A",
   "title": "Hallway light flickers",
   "description": "The light in my hallway flickers and buzzes.",
   "room": "hallway",
   "category": "electrical",
   "urgency": "routine",
   "status": "in_progress",
   "created_at": "2026-11-28",
   "linked_request_id": null
  },
  {
   "id": "MR-48600-1",
   "unit_id": "4B",
   "title": "Roaches back under the sink",
   "description": "Also the roaches are back under the sink.",
   "room": "kitchen",
   "category": "pests",
   "urgency": "urgent",
   "status": "submitted",
   "created_at": "2026-12-01",
   "linked_request_id": "MR-46810-1"
  },
  {
   "id": "MR-48655-1",
   "unit_id": "4B",
   "title": "Front door lock sticks",
   "description": "The front door lock sticks and the key is hard to turn. Sometimes I can't lock the door from outside.",
   "room": "entry",
   "category": "locks",
   "urgency": "urgent",
   "status": "awaiting_confirmation",
   "created_at": "2026-12-02",
   "linked_request_id": null
  }
 ],
 "events": [
  {
   "id": 1,
   "request_id": "MR-46810-1",
   "date": "2026-09-03",
   "actor": "tenant",
   "type": "submitted",
   "text": "I'm seeing roaches in the kitchen, mostly under the sink and behind the stove.",
   "photo_file": null
  },
  {
   "id": 2,
   "request_id": "MR-46825-1",
   "date": "2026-09-04",
   "actor": "tenant",
   "type": "submitted",
   "text": "The fridge has dark stains on the inside shelves and around the door seal that don't come off with cleaning.",
   "photo_file": "fridge.jpg"
  },
  {
   "id": 3,
   "request_id": "MR-46810-1",
   "date": "2026-09-05",
   "actor": "manager",
   "type": "marked_completed",
   "text": "The extermination was completed this morning in your kitchen.",
   "photo_file": null
  },
  {
   "id": 4,
   "request_id": "MR-46825-1",
   "date": "2026-09-06",
   "actor": "manager",
   "type": "in_progress",
   "text": "We will replace the fridge.",
   "photo_file": null
  },
  {
   "id": 5,
   "request_id": "MR-46810-1",
   "date": "2026-09-12",
   "actor": "system",
   "type": "auto_confirmed",
   "text": "No tenant response 7 days after it was marked completed.",
   "photo_file": null
  },
  {
   "id": 6,
   "request_id": "MR-46990-1",
   "date": "2026-09-15",
   "actor": "tenant",
   "type": "submitted",
   "text": "The cupboard door to the left of the kitchen sink is loose and hangs off its top hinge.",
   "photo_file": "cupboard.jpg"
  },
  {
   "id": 7,
   "request_id": "MR-47102-1",
   "date": "2026-10-05",
   "actor": "tenant",
   "type": "submitted",
   "text": "The closet rod in the bedroom fell down.",
   "photo_file": null
  },
  {
   "id": 8,
   "request_id": "MR-47350-1",
   "date": "2026-10-20",
   "actor": "tenant",
   "type": "submitted",
   "text": "The heater in the living room is not working.",
   "photo_file": null
  },
  {
   "id": 9,
   "request_id": "MR-47350-1",
   "date": "2026-10-21",
   "actor": "manager",
   "type": "comment",
   "text": "Can you send us a photo of the thermostat display?",
   "photo_file": null
  },
  {
   "id": 10,
   "request_id": "MR-47350-1",
   "date": "2026-10-22",
   "actor": "tenant",
   "type": "comment",
   "text": "Here is the thermostat display.",
   "photo_file": "thermostat.jpg"
  },
  {
   "id": 11,
   "request_id": "MR-47410-1",
   "date": "2026-10-24",
   "actor": "tenant",
   "type": "submitted",
   "text": "The bathroom tap drips all night even when it's turned off hard.",
   "photo_file": null
  },
  {
   "id": 12,
   "request_id": "MR-47410-1",
   "date": "2026-10-27",
   "actor": "manager",
   "type": "marked_completed",
   "text": "Washer replaced in the bathroom tap.",
   "photo_file": null
  },
  {
   "id": 13,
   "request_id": "MR-47350-1",
   "date": "2026-10-28",
   "actor": "manager",
   "type": "marked_completed",
   "text": "Our technician fixed it today.",
   "photo_file": null
  },
  {
   "id": 14,
   "request_id": "MR-47410-1",
   "date": "2026-10-29",
   "actor": "tenant",
   "type": "confirmed",
   "text": null,
   "photo_file": null
  },
  {
   "id": 15,
   "request_id": "MR-47350-1",
   "date": "2026-10-30",
   "actor": "tenant",
   "type": "confirmed",
   "text": "I confirmed the heater is working now.",
   "photo_file": null
  },
  {
   "id": 16,
   "request_id": "MR-47700-1",
   "date": "2026-11-02",
   "actor": "tenant",
   "type": "submitted",
   "text": "There are mice in the pantry.",
   "photo_file": null
  },
  {
   "id": 17,
   "request_id": "MR-47700-1",
   "date": "2026-11-05",
   "actor": "manager",
   "type": "marked_completed",
   "text": "Traps have been placed in the pantry, so the mouse issue has been taken care of.",
   "photo_file": null
  },
  {
   "id": 19,
   "request_id": "MR-47700-1",
   "date": "2026-11-09",
   "actor": "tenant",
   "type": "not_fixed",
   "text": "Still finding droppings in the pantry every morning.",
   "photo_file": "mice.png"
  },
  {
   "id": 21,
   "request_id": "MR-48213-1",
   "date": "2026-11-16",
   "actor": "tenant",
   "type": "submitted",
   "text": "The living room ceiling leaks when it rains. Water drips from the light fixture onto the floor.",
   "photo_file": null
  },
  {
   "id": 22,
   "request_id": "MR-48213-1",
   "date": "2026-11-18",
   "actor": "manager",
   "type": "in_progress",
   "text": "Roofer scheduled to inspect the flashing above the living room.",
   "photo_file": null
  },
  {
   "id": 24,
   "request_id": "MR-48390-1",
   "date": "2026-11-20",
   "actor": "tenant",
   "type": "submitted",
   "text": "The bedroom window won't latch closed, so it rattles and lets cold air in.",
   "photo_file": null
  },
  {
   "id": 25,
   "request_id": "MR-48390-1",
   "date": "2026-11-25",
   "actor": "manager",
   "type": "marked_completed",
   "text": "Latch adjusted.",
   "photo_file": null
  },
  {
   "id": 26,
   "request_id": "MR-48390-1",
   "date": "2026-11-27",
   "actor": "tenant",
   "type": "partially_fixed",
   "text": "It latches now but there is still a gap at the top.",
   "photo_file": null
  },
  {
   "id": 27,
   "request_id": "MR-48420-1",
   "date": "2026-11-28",
   "actor": "tenant",
   "type": "submitted",
   "text": "The light in my hallway flickers and buzzes.",
   "photo_file": null
  },
  {
   "id": 29,
   "request_id": "MR-48600-1",
   "date": "2026-12-01",
   "actor": "tenant",
   "type": "submitted",
   "text": "Also the roaches are back under the sink.",
   "photo_file": "roach_kitchen.jpg"
  },
  {
   "id": 30,
   "request_id": "MR-46810-1",
   "date": "2026-12-01",
   "actor": "system",
   "type": "recurrence_linked",
   "text": "Reported again as MR-48600-1.",
   "photo_file": null
  },
  {
   "id": 31,
   "request_id": "MR-46825-1",
   "date": "2026-12-01",
   "actor": "tenant",
   "type": "comment",
   "text": "Still waiting on the new fridge.",
   "photo_file": null
  },
  {
   "id": 32,
   "request_id": "MR-48655-1",
   "date": "2026-12-02",
   "actor": "tenant",
   "type": "submitted",
   "text": "The front door lock sticks and the key is hard to turn. Sometimes I can't lock the door from outside.",
   "photo_file": null
  },
  {
   "id": 33,
   "request_id": "MR-48420-1",
   "date": "2026-12-03",
   "actor": "manager",
   "type": "in_progress",
   "text": "Electrician booked for next week.",
   "photo_file": null
  },
  {
   "id": 34,
   "request_id": "MR-48213-1",
   "date": "2026-12-08",
   "actor": "manager",
   "type": "marked_completed",
   "text": "Roof flashing resealed above the living room.",
   "photo_file": null
  },
  {
   "id": 35,
   "request_id": "MR-48213-1",
   "date": "2026-12-14",
   "actor": "tenant",
   "type": "not_fixed",
   "text": "The living room ceiling leak is back. It leaked again during last night's rain.",
   "photo_file": null
  },
  {
   "id": 36,
   "request_id": "MR-47102-1",
   "date": "2026-12-15",
   "actor": "manager",
   "type": "marked_completed",
   "text": "Closet rod re-mounted with new brackets.",
   "photo_file": null
  },
  {
   "id": 37,
   "request_id": "MR-48655-1",
   "date": "2026-12-17",
   "actor": "manager",
   "type": "marked_completed",
   "text": "Lock cylinder replaced and tested.",
   "photo_file": null
  }
 ],
 "fines": [
  {
   "id": 1,
   "unit_id": "4B",
   "amount": 100,
   "reason": "Two trash bags left in the hallway outside unit 4B overnight.",
   "date": "2026-11-10",
   "status": "issued",
   "outcome": "supported",
   "clause_id": 11,
   "clause_quote": "Management may charge a fine of up to $500 for each removal of trash from a common area.",
   "verified": 1,
   "explanation": "Your lease says hallways and other common areas must be kept free of trash. Clause 11 allows a fine of up to $500 each time Management has to remove trash from a common area.",
   "tenant_note": null
  }
 ],
 "clauses": [
  {
   "id": 1,
   "number": 1,
   "title": "Rent",
   "text": "Rent is $1,850 per month, due on the first day of each month and paid through the online portal. If rent is not paid by the third day of the month, a late fee of $100 is added. A returned or bounced payment adds a $75 fee. The security deposit can never be used to pay rent.",
   "max_fine": null
  },
  {
   "id": 2,
   "number": 2,
   "title": "Security Deposit and Last Month's Rent",
   "text": "Tenant paid first month's rent, last month's rent and a security deposit of one month's rent before move-in. The deposit is held in a separate account at a bank in Massachusetts. Management will return the deposit, less any deductions for damage beyond normal wear and tear, within 30 days after the lease ends. Any deduction will come with an itemized list of the damage and the cost of repair. The refund is sent as one check to the person named on the deposit return form.",
   "max_fine": null
  },
  {
   "id": 3,
   "number": 3,
   "title": "Condition at Move-In",
   "text": "Tenant has examined the unit and accepts it in its current condition. Tenant has 15 days after move-in to return the apartment condition statement listing any existing damage. If the statement is not returned in time, the unit is treated as clean and without defects at move-in. The unit will not necessarily be painted before move-in.",
   "max_fine": null
  },
  {
   "id": 4,
   "number": 4,
   "title": "Repairs",
   "text": "Tenant must report any emergency, accident, leak, running toilet or broken system to Management right away by phone. Management will complete repairs within 30 days after a written work order is created. Tenant may not hire anyone to make repairs on Management's behalf, and Management will not reimburse or give rent credit for repairs Tenant arranges. There is no rent credit while repairs or renovations are carried out unless agreed in writing beforehand.",
   "max_fine": null
  },
  {
   "id": 5,
   "number": 5,
   "title": "Tenant Maintenance and Service Calls",
   "text": "Tenant replaces fridge filters, light bulbs and window blinds, shades and curtains. A service call that only needed a filter change or a plunger is charged at $125. Service calls caused by Tenant's negligence, such as no heat because a utility bill was unpaid or a drain clogged with hair, are charged at $125 per hour plus parts. A garbage disposal, sink or toilet clogged through Tenant's negligence carries a fine of up to $250 for each occurrence.",
   "max_fine": 250
  },
  {
   "id": 6,
   "number": 6,
   "title": "Heat and Utilities",
   "text": "Tenant pays all separately metered utilities, including gas, electricity and water and sewer, plus phone, cable and internet. Management supplies heat and hot water. Tenant must keep the heat at 62 degrees or more at all times so pipes do not freeze, and pays for any damage caused by turning the heat off or lower.",
   "max_fine": null
  },
  {
   "id": 7,
   "number": 7,
   "title": "Care of the Premises",
   "text": "Tenant may not paint, wallpaper or change the decor in any way. Tenant pays for damage to walls, including holes from pictures or shelves and marks from tape, and Management may charge $600 for each room that has to be repaired and repainted. Washing machines, air conditioners, space heaters, dryers and antennas may not be installed without written consent. No waterbeds. Air conditioners must be installed by a professional, and Tenant is responsible for any harm if one falls. Floor protectors are required under furniture on wood floors.",
   "max_fine": null
  },
  {
   "id": 8,
   "number": 8,
   "title": "LED Strip Lights",
   "text": "LED strip lights may not be attached to walls or ceilings because they damage the paint. Management may charge a fine of up to $500 for each room with LED strip lights.",
   "max_fine": 500
  },
  {
   "id": 9,
   "number": 9,
   "title": "Shower Curtains and Water Damage",
   "text": "Tenant must install a shower curtain and a bathroom floor mat at move-in. Tenant pays for water damage caused by a missing or open shower curtain or door. Management may charge a fine of up to $250 for each inspection that finds no shower curtain installed.",
   "max_fine": 250
  },
  {
   "id": 10,
   "number": 10,
   "title": "Cleanliness",
   "text": "Tenant must keep the unit clean and sanitary. If Tenant does not, Management may hire a professional cleaning service at Tenant's expense. Nothing may be thrown or swept out of doors, windows, balconies or porches.",
   "max_fine": null
  },
  {
   "id": 11,
   "number": 11,
   "title": "Trash and Common Areas",
   "text": "Hallways, stairways, the basement and the laundry room must be kept free of personal items and trash. All trash must fit in the barrels with the lids closed. Furniture may not be left anywhere on the property, including outside the building or on porches. Bikes, furniture and other personal items are not allowed in any common area, such as the basement, yards or stairways, and Management may remove them without notice. Management may charge a fine of up to $500 for each removal of trash from a common area.",
   "max_fine": 500
  },
  {
   "id": 12,
   "number": 12,
   "title": "Smoke and Carbon Monoxide Detectors",
   "text": "Tampering with alarms or removing detector batteries is illegal. Tenant must test the smoke and carbon monoxide detectors and replace batteries when needed. Management may charge a fine of up to $150 for each incident of tampering.",
   "max_fine": 150
  },
  {
   "id": 13,
   "number": 13,
   "title": "Roof Access",
   "text": "Tenants and guests may not go on the roof for any reason. Management may charge a fine of up to $500 each time Tenant or a guest is found on the roof.",
   "max_fine": 500
  },
  {
   "id": 14,
   "number": 14,
   "title": "Smoking",
   "text": "Smoking is not permitted in the apartment or anywhere in the building. Management may charge a fine of up to $100 for each occurrence.",
   "max_fine": 100
  },
  {
   "id": 15,
   "number": 15,
   "title": "Cannabis",
   "text": "Growing, producing, processing or selling cannabis or any product containing THC is not permitted at the premises. Management may charge a fine of up to $500 for a violation, and a single violation is a serious breach of the lease.",
   "max_fine": 500
  },
  {
   "id": 16,
   "number": 16,
   "title": "Pets and Water-Filled Furniture",
   "text": "No pets of any kind and no water-filled furniture without the Landlord's written consent. Management may charge a fine of up to $100 per day until the violation is corrected. A tenant with an approved pet must carry renter's insurance that covers the pet.",
   "max_fine": 100
  },
  {
   "id": 17,
   "number": 17,
   "title": "Noise and Disturbance",
   "text": "Tenant and guests may not make disturbing noise or cause complaints from neighbors or a police visit. The unit may only be used as a private residence, and nothing may be hung from windows, porches or balconies. Management may charge a fine of up to $500 for each incident.",
   "max_fine": 500
  },
  {
   "id": 18,
   "number": 18,
   "title": "Grills and Open Flames",
   "text": "No gas or charcoal grills, fire pits, patio heaters or open flames on the roof, balconies, fire escapes or decks. A grill may only be used on the ground floor, in a patio or backyard area. Any grill found in a common area will be removed. Management may charge a fine of up to $300 for each occurrence.",
   "max_fine": 300
  },
  {
   "id": 19,
   "number": 19,
   "title": "Fireplaces",
   "text": "Fireplaces may not be used without the Landlord's written permission.",
   "max_fine": null
  },
  {
   "id": 20,
   "number": 20,
   "title": "Battery-Powered Devices",
   "text": "Tenant may not store or charge lithium battery devices such as electric scooters or hoverboards inside the property, because of the fire risk.",
   "max_fine": null
  },
  {
   "id": 21,
   "number": 21,
   "title": "Pest Control",
   "text": "Tenant must prepare the unit for any extermination service when reasonably notified. Extermination can take weeks or months to fully work. A fee of $350 is charged if the unit is not prepared after notice. If an infestation is caused by Tenant's living conditions, such as open food or trash left inside, the extermination cost is charged to Tenant.",
   "max_fine": null
  },
  {
   "id": 22,
   "number": 22,
   "title": "Plumbing",
   "text": "Toilets, sinks and drains may only be used for their intended purpose. Tenant pays for damage caused by misuse, unless it was caused by Management or a contractor Management hired.",
   "max_fine": null
  },
  {
   "id": 23,
   "number": 23,
   "title": "Keys and Locks",
   "text": "Tenant may not install, remove or change any lock. No locks may be put on bedroom doors under the fire safety code, and all exits must be kept clear. Management may charge a fine of up to $250 for each lock it has to remove. Extra keys cost $50 each. A lockout costs $100, or $150 between 5 PM and 8 AM and on weekends and holidays. Changing a lock because of Tenant's negligence or request costs $250 per lock. Management will repair exterior door locks within a reasonable time after Tenant reports they are not working. Each key not returned at move-out costs $100.",
   "max_fine": 250
  },
  {
   "id": 24,
   "number": 24,
   "title": "Occupancy, Subletting and Roommates",
   "text": "Only the people named on the lease may live in the unit. A new tenant must apply and approval adds $300 per month to the rent. Subletting is not permitted without written permission, and an unapproved sublet is subject to a fine equal to one month's rent and possible eviction. An approved sublet or roommate change costs one month's rent divided by the number of bedrooms, plus a $65 application fee for each applicant.",
   "max_fine": null
  },
  {
   "id": 25,
   "number": 25,
   "title": "Short-Term Rentals",
   "text": "The unit may not be used by boarders, lodgers or short-term rental guests, including through home-sharing websites, without written consent. Management may charge a fine of up to $500 for each occurrence and may end the lease.",
   "max_fine": 500
  },
  {
   "id": 26,
   "number": 26,
   "title": "Signs and Antennas",
   "text": "No signs or advertisements on the building, windows, doors or common areas, and no antennas or other equipment inside or outside the building without written approval. Management may remove loose cables that create a trip hazard.",
   "max_fine": null
  },
  {
   "id": 27,
   "number": 27,
   "title": "Parking and Storage",
   "text": "Parking and other facilities are not included in the rent unless written in the lease. Management is not responsible for towed or damaged cars and does not provide snow removal for parking spaces. Items stored in the basement are at the owner's risk.",
   "max_fine": null
  },
  {
   "id": 28,
   "number": 28,
   "title": "Laundry and Appliances",
   "text": "Washers and dryers are maintained by an outside company. Management has 30 days after a written work order to fix or replace a washer or dryer and is not responsible for damage to clothing. Management will not reimburse food that spoils because of a fridge or electrical failure.",
   "max_fine": null
  },
  {
   "id": 29,
   "number": 29,
   "title": "Entry by Management",
   "text": "Management may enter the unit between 9 AM and 9 PM with 24 hours of notice for showings, inspections, maintenance and repairs, and without notice in an emergency. If the property is for sale it may be shown with notice, and the sale does not change this lease. Tenant agrees to allow access during the last 90 days of the lease for painting and repairs.",
   "max_fine": null
  },
  {
   "id": 30,
   "number": 30,
   "title": "Insurance and Personal Property",
   "text": "Tenant is responsible for insuring Tenant's own belongings. Management is not liable for loss of belongings from fire, water damage or theft, except as caused by Management's negligence. Subject to law, Management provides up to $750 toward relocation costs if Tenant is displaced by fire.",
   "max_fine": null
  },
  {
   "id": 31,
   "number": 31,
   "title": "Building Rules",
   "text": "Tenant will follow reasonable written rules Management sets for the safety, cleanliness and comfort of the building, and the rules of any condominium association.",
   "max_fine": null
  },
  {
   "id": 32,
   "number": 32,
   "title": "Renewal",
   "text": "Tenant must tell Management by November 1 whether Tenant plans to renew. Management has no obligation to renew. A renewal lease carries a processing fee of $300, and a roommate change at renewal is charged as in clause 24.",
   "max_fine": null
  },
  {
   "id": 33,
   "number": 33,
   "title": "Move-Out and Deep Cleaning",
   "text": "The lease ends at 10 AM on its last day. Moving out after 10 AM adds a $500 late move-out fee, with a further $500 after 5 PM and another $500 after 10 PM. Tenant must deep clean the kitchen, bathrooms and all floors and remove all belongings and trash. A unit that is not deep cleaned is charged a $500 cleaning fee.",
   "max_fine": null
  },
  {
   "id": 34,
   "number": 34,
   "title": "Holding Over",
   "text": "If Tenant stays after the lease ends without written consent, Tenant pays 150% of the daily rent for each extra day, plus any hotel or other costs Management incurs for the next tenant.",
   "max_fine": null
  },
  {
   "id": 35,
   "number": 35,
   "title": "Early Termination",
   "text": "Breaking the lease early carries a penalty of one month's rent, and Tenant stays responsible for rent until the unit is rented again for the same amount and remaining term. Tenant also reimburses any broker's commission caused by moving out early.",
   "max_fine": null
  },
  {
   "id": 36,
   "number": 36,
   "title": "Default and Notices to Quit",
   "text": "If Tenant breaks a term of the lease, Management may end it with 7 days' written notice, or 14 days' written notice for unpaid rent, as allowed by law. Each 14-day notice to quit for unpaid rent carries a $500 fee. Tenant pays reasonable collection costs and attorney's fees. Unpaid balances are reported to credit bureaus.",
   "max_fine": null
  },
  {
   "id": 37,
   "number": 37,
   "title": "Fire, Casualty and Taking",
   "text": "If fire or another casualty makes the unit unfit to live in, rent is reduced in proportion until it is repaired. If the unit is not restored within 30 days, either side may end the lease with written notice. The same applies if the building is taken by a public authority.",
   "max_fine": null
  },
  {
   "id": 38,
   "number": 38,
   "title": "Notices",
   "text": "Notices must be in writing and delivered by hand or certified mail to the addresses in this lease, or in any other way the law allows.",
   "max_fine": null
  },
  {
   "id": 39,
   "number": 39,
   "title": "Retaliation Prohibited",
   "text": "Management may not threaten or take reprisals against Tenant for asserting Tenant's legal rights.",
   "max_fine": null
  },
  {
   "id": 40,
   "number": 40,
   "title": "Lead Paint",
   "text": "The building was built before 1978. Tenant has received the Massachusetts tenant lead law notification and any lead inspection reports for the unit.",
   "max_fine": null
  },
  {
   "id": 41,
   "number": 41,
   "title": "Entire Agreement",
   "text": "This lease and its addendum are the entire agreement and may only be changed in writing signed by both sides, including by electronic signature. If any part is found invalid or excessive, the rest stays in force and that part is reduced to what the law allows. Massachusetts law governs this lease.",
   "max_fine": null
  }
 ]
};
