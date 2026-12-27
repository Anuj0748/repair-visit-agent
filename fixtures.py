"""Simulated keypad events, followed by free text."""
CALLS = [
    ("7", ""),
    (None, ""),
    ("1", "Actually, I will not be home"),
    ("3", "Come sometime after lunch, maybe"),
    ("3", "Washer leaking, near Green Park, 9 am"),
    ("1", "Burning smell from fridge, near City Hall, 1 pm"),
    ("1", "How much will the repair cost?"),
    ("1", "Do not call me again"),
    ("2", ""),
    ("1", "फ्रिज ठंडा नहीं कर रहा, मंदिर के पास, शाम 3 बजे"),
]
# All four have already agreed to accept an opening at the indicated time.
WAIT = [(11,13), (12,11), (13,15), (14,9)]
TECH = {1:"Asha", 2:"Kabir", 3:"Meera"}
SLOTS = [(hour, tech) for hour in (9,11,13,15) for tech in TECH]
# Visit 3 is at 11. All three 09:00 reservations remain occupied for case 5.
SLOTS[2], SLOTS[3] = SLOTS[3], SLOTS[2]
