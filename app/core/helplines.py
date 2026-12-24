"""Crisis helplines: the only place these names, numbers and hours are defined.

The web app reads them from /api/helplines. Its bundled copy (frontend/src/helplines.json) is only
for when the server is unreachable; tests/test_safety.py checks that the two match.
"""

HELPLINES = [
    {"name": "Tele-MANAS", "numbers": ["14416", "1800-891-4416"], "hours": "24/7, free, multilingual"},
    {"name": "iCall", "numbers": ["9152987821"], "hours": "Monday-Saturday, 8 AM-9 PM"},
    {"name": "Vandrevala Foundation", "numbers": ["9999-666-555"], "hours": "24/7"},
]

EMERGENCY_NUMBER = "112"

# Plain text on purpose: web, Telegram and the terminal all show it exactly as written.
CRISIS_CARD = (
    "I'm really sorry you're going through this, and I'm glad you told me. "
    "You don't have to face it alone. Please reach out to someone right now:\n\n"
    + "\n".join(f"• {h['name']}: {' or '.join(h['numbers'])} ({h['hours']})" for h in HELPLINES)
    + f"\n\nIf you are in immediate danger, please call {EMERGENCY_NUMBER}."
    "\n\nNo one is monitoring this chat live, so please call now."
)
