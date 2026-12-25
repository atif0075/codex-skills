#!/usr/bin/env python3
"""Offline hazard scan for Bash scripts (a fallback when shellcheck is unavailable).

Usage: python3 bash_hazards.py SCRIPT [SCRIPT ...]
Prints one line per finding as file:line: CODE message, and exits 1 if any were found,
2 on usage errors, 0 when clean. Heuristic only: it never replaces shellcheck.
"""
import re
import sys

RISKY_CMDS = {"rm", "mv", "cp", "cd", "chmod", "chown", "mkdir", "touch", "ln",
              "rsync", "tar", "cat", "source", ".", "test", "["}
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def unquoted_expansions(line):
    """Return True if the line has a $var or ${...} outside quotes (ignoring $( and $(( and $? $# $$)."""
    in_single = in_double = False
    i = 0
    while i < len(line):
        c = line[i]
        if c == "\\" and not in_single:
            i += 2
            continue
        if c == "'" and not in_double:
            in_single = not in_single
        elif c == '"' and not in_single:
            in_double = not in_double
        elif c == "#" and not in_single and not in_double and (i == 0 or line[i - 1].isspace()):
            return False
        elif c == "$" and not in_single and not in_double and i + 1 < len(line):
            nxt = line[i + 1]
            if nxt.isalpha() or nxt == "_" or nxt == "{" or nxt == "@" or nxt == "*":
                return True
        i += 1
    return False


def scan(path):
    findings = []
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        return [(0, "E000", f"cannot read: {exc}")]
    if b"\r\n" in raw:
        findings.append((1, "H001", "CRLF line endings; Bash will fail with $'\\r' errors"))
    lines = raw.decode("utf-8", errors="replace").splitlines()

    if not lines or not lines[0].startswith("#!"):
        findings.append((1, "H002", "missing shebang; use #!/usr/bin/env bash"))
    elif "sh" in lines[0] and "bash" not in lines[0] and any("[[" in l for l in lines):
        findings.append((1, "H003", "#!/bin/sh script uses [[ ]], a Bash-only construct"))

    text = "\n".join(lines)
    has_errexit = re.search(r"^\s*set\s+-[A-Za-z]*e", text, re.M) or "set -o errexit" in text
    has_pipefail = "pipefail" in text
    if not has_errexit:
        findings.append((1, "H004", "no `set -e` (or -Eeuo pipefail); failures will be ignored"))
    if not has_pipefail:
        findings.append((1, "H005", "no `set -o pipefail`; failures on the left of a pipe are ignored"))

    heredoc_end = None
    for n, line in enumerate(lines, 1):
        if heredoc_end is not None:
            if line.strip() == heredoc_end:
                heredoc_end = None
            continue
        m = HEREDOC.search(line)
        if m:
            heredoc_end = m.group(2)
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if re.search(r"\bfor\s+\w+\s+in\s+\$\((ls|find)\b", stripped) or re.search(r"\bfor\s+\w+\s+in\s+`(ls|find)\b", stripped):
            findings.append((n, "H010", "looping over $(ls/find) splits on spaces; use a glob or find -print0"))
        if re.search(r"\blocal\s+\w+=\$\(", stripped) or re.search(r"\b(export|readonly|declare)\s+\w+=\$\(", stripped):
            findings.append((n, "H011", "declaration masks the command's exit status; declare first, assign on the next line"))
        if "`" in stripped and not stripped.startswith("echo '"):
            findings.append((n, "H012", "backticks; use $(...)"))
        if re.search(r"\bread\b(?![^;|&]*-[a-zA-Z]*r)", stripped) and re.match(r"^(while\s+)?(IFS=\S*\s+)?read\b", stripped):
            findings.append((n, "H013", "read without -r mangles backslashes"))
        if re.search(r"\becho\s+-e\b", stripped):
            findings.append((n, "H014", "echo -e is not portable; use printf"))
        if re.search(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*\b", stripped) and "$" in stripped and ":?" not in stripped:
            findings.append((n, "H015", "recursive rm on a variable path without ${var:?} guard"))
        if re.search(r"\(\(\s*\w+\s*(\+\+|--)\s*\)\)", stripped) and has_errexit:
            findings.append((n, "H016", "((x++)) returns status 1 when x was 0 and exits under set -e; use x=$((x+1))"))
        if re.match(r"^cd\s", stripped) and not has_errexit and "||" not in stripped:
            findings.append((n, "H017", "cd without `|| exit` while errexit is off"))

        first = re.split(r"[\s;|&]+", stripped, maxsplit=1)[0]
        if first in RISKY_CMDS and unquoted_expansions(stripped):
            findings.append((n, "H020", f"unquoted expansion in `{first}` arguments; quote it"))
    return findings


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    total = 0
    for path in argv[1:]:
        for line_no, code, msg in scan(path):
            print(f"{path}:{line_no}: {code} {msg}")
            total += 1
    print(f"{total} finding(s) in {len(argv) - 1} file(s)", file=sys.stderr)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
