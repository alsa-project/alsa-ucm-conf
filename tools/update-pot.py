#!/usr/bin/env python3
"""Extract literal UCM Comment values into po/alsa-ucm-conf.pot."""

import ast
from collections import defaultdict
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(r'^\s*Comment\s+("(?:\\.|[^"\\])*")\s*(?:#.*)?$')
VALUE_PATTERN = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s+("(?:\\.|[^"\\])*")')
VARIABLE_PATTERN = re.compile(r'\$\{var:([A-Za-z_][A-Za-z0-9_]*)\}')
entries = defaultdict(list)
configs = []
comment_variables = set()

for tree in ("ucm", "ucm2"):
    for path in sorted((ROOT / tree).rglob("*.conf")):
        lines = path.read_text(encoding="utf-8").splitlines()
        configs.append((tree, path, lines))
        for line_number, line in enumerate(lines, 1):
            match = PATTERN.match(line)
            if not match:
                continue
            value = ast.literal_eval(match.group(1))
            entries[value].append(f"{tree}/{path.relative_to(ROOT / tree)}:{line_number}")
            comment_variables.update(VARIABLE_PATTERN.findall(value))

# A comment may be a variable reference such as ${var:Mic1Name}. Include the
# literal definitions of those variables so the expanded API text can also be
# translated when the complete comment template has no catalog entry.
for tree, path, lines in configs:
    for line_number, line in enumerate(lines, 1):
        match = VALUE_PATTERN.match(line)
        if match and match.group(1) in comment_variables:
            value = ast.literal_eval(match.group(2))
            if value:
                entries[value].append(f"{tree}/{path.relative_to(ROOT / tree)}:{line_number}")

def quote(value):
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'

header = '''msgid ""
msgstr ""
"Project-Id-Version: alsa-ucm-conf\\n"
"MIME-Version: 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Content-Transfer-Encoding: 8bit\\n"

'''
out = [header]
for msgid in sorted(entries):
    out.extend(f"#: {ref}\n" for ref in entries[msgid])
    out.append(f"msgid {quote(msgid)}\nmsgstr \"\"\n\n")
(ROOT / "po" / "alsa-ucm-conf.pot").write_text("".join(out).rstrip() + "\n", encoding="utf-8")
