"""Single-character Mandarin initials for U+3400..U+9FFF. A dash means no reading.

Generated offline with Windows ICU (Han-Latin; Latin-ASCII; Upper) on isolated
code points. Each row contains the first ASCII letter of 96 readings, in order.
"""

import json
from pathlib import Path

INITIALS = json.loads((Path(__file__).resolve().parents[1]/'shared/pinyin_initials.json').read_text('utf8'))
