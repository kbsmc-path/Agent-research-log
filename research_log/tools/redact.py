"""Masks common credential shapes before anything is written to the log. Not a de-identification tool."""
import re

PATTERNS = [
    re.compile(r'\b(sk-[A-Za-z0-9_\-]{20,})'),                       # API keys (sk-..., sk-ant-...)
    re.compile(r'\b(gh[pousr]_[A-Za-z0-9]{30,})'),                   # GitHub tokens
    re.compile(r'\b(github_pat_[A-Za-z0-9_]{40,})'),
    re.compile(r'\b(AKIA[0-9A-Z]{16})\b'),                           # AWS access key id
    re.compile(r'\b(xox[baprs]-[A-Za-z0-9\-]{10,})'),                # Slack tokens
    re.compile(r'\b(eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})'),  # JWT
    re.compile(r'(-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----)', re.S),
]
ASSIGN = re.compile(r'(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|authorization)\b(\s*[:=]\s*)(["\']?)([^\s"\']{6,})')


def redact(text):
    if not isinstance(text, str) or not text:
        return text
    for p in PATTERNS:
        text = p.sub('[REDACTED]', text)
    return ASSIGN.sub(lambda m: f'{m.group(1)}{m.group(2)}{m.group(3)}[REDACTED]', text)
