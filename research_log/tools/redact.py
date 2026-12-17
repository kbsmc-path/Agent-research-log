"""Masks common credential shapes before anything is written to the log. Not a de-identification tool.

Every repeat in the patterns has an upper limit and cannot start in the middle of a word: the hook has a time limit, and a
long prompt without spaces (base64, for example) must not cost the whole record."""
import re

MASK = '[REDACTED]'
PATTERNS = [                                                         # recognisable by themselves
    re.compile(r'(?<![A-Za-z0-9])(sk-[A-Za-z0-9_\-]{20,300})'),      # API keys (sk-..., sk-ant-...)
    re.compile(r'(?<![A-Za-z0-9])(gh[pousr]_[A-Za-z0-9]{30,300})'),  # GitHub tokens
    re.compile(r'(?<![A-Za-z0-9])(github_pat_[A-Za-z0-9_]{40,300})'),
    re.compile(r'(?<![A-Za-z0-9])(glpat-[A-Za-z0-9_\-]{16,300})'),   # GitLab
    re.compile(r'(?<![A-Za-z0-9])(hf_[A-Za-z0-9]{20,300})'),         # Hugging Face
    re.compile(r'(?<![A-Za-z0-9])((?:sk|rk)_live_[A-Za-z0-9]{16,300}|npm_[A-Za-z0-9]{30,300}|pypi-[A-Za-z0-9_\-]{30,300})'),
    re.compile(r'(?<![A-Za-z0-9])(AIza[A-Za-z0-9_\-]{30,100})'),     # Google
    re.compile(r'\b(AKIA[0-9A-Z]{16})\b'),                           # AWS access key id
    re.compile(r'(?<![A-Za-z0-9])(xox[baprs]-[A-Za-z0-9\-]{10,300})'),          # Slack tokens
    re.compile(r'(?<![A-Za-z0-9])(eyJ[A-Za-z0-9_\-]{10,4000}\.[A-Za-z0-9_\-]{10,4000}\.[A-Za-z0-9_\-]{10,4000})'),  # JWT
    re.compile(r'(-----BEGIN [A-Z ]{0,40}PRIVATE KEY-----.{0,10000}?-----END [A-Z ]{0,40}PRIVATE KEY-----)', re.S),
]
VALUE = r'''(\\?"[^"\n]{1,4000}"|'[^'\n]{1,4000}'|[^\s"',;]{1,4000})'''
IDENT = r'(?<![A-Za-z0-9_\-])(-{0,2}[A-Za-z_][A-Za-z0-9_\-]{0,80})'
ASSIGN = re.compile(IDENT + r'(\\?["\']?\]?\s{0,5}(?:=>|:=|[:=])\s{0,5})' + VALUE)                 # NAME = value, "name": "value", --name=value
GETENV = re.compile(r'(?:getenv|putenv|setenv|setdefault|environ\.get)\(\s{0,5}["\']([A-Za-z_][A-Za-z0-9_\-]{0,80})(["\']\s{0,5},\s{0,5})' + VALUE)
FLAG = re.compile(r'(?<![^\s"\'(])(--?[A-Za-z][A-Za-z0-9_\-]{1,80})(\s{1,5})(?!-)' + VALUE)     # --name value
SETENV = re.compile(r'(?i)(?<![A-Za-z0-9_\-])((?:set|setx|export)\s{1,5}[A-Za-z_][A-Za-z0-9_\-]{0,80})(\s{1,5})(?![=:])' + VALUE)
SAYS = re.compile(r'(?i)(?<![A-Za-z0-9_\-])(password|passwd|passphrase|secret|token|api key)(\s{1,5}(?:is|was)(?:\s{0,3}[:=])?\s{1,5})' + VALUE)
KOREAN = re.compile(r'(비밀번호|비번|패스워드|암호|시크릿|토큰|인증\s?키|API\s?키|api\s?키)((?:은|는|이|가)?\s{0,3}[:=]\s{0,3}|(?:은|는|이|가)\s{0,3}|(?<=비밀번호)\s{0,3}|(?<=비번)\s{0,3}|(?<=패스워드)\s{0,3})["\']?([!-~]{3,300})')
SIMPLE = [
    (re.compile(r'(?i)(?<![A-Za-z0-9])(authorization\\?["\']?\s{0,5}[:=]\s{0,5}\\?["\']?(?:(?:bearer|basic|token)\s{1,5})?)[^\s"\'\\]{6,4000}'), r'\1' + MASK),
    (re.compile(r'(?i)(?<![A-Za-z0-9])(bearer\s{1,5})(?=[^\s"\']{0,300}[0-9._\-])[A-Za-z0-9._~+/=\-]{8,4000}'), r'\1' + MASK),
    (re.compile(r'(?i)(?<![A-Za-z0-9])((?:set-)?cookie\\?["\']?\s{0,5}:\s{0,5}\\?["\']?)[^\n"\'\\]{4,4000}'), r'\1' + MASK),
    (re.compile(r'(://[^\s/:@]{0,100}:)[^\s/]{1,200}(?=@)'), r'\1' + MASK),                         # https://user:secret@host
    (re.compile(r'(?i)(https?://)[^\s/:@]{8,300}(?=@)'), r'\1' + MASK),                             # https://token@host
    (re.compile(r'(?i)([?&](?:key|sig|signature|auth|code)=)[^\s&"\'#]{8,500}'), r'\1' + MASK),
    (re.compile(r'(?i)(?<![A-Za-z0-9])((?:curl|wget|http)\s[^\n]{0,300}?(?:-u|--user|--proxy-user)[ =]{0,3}["\']?[^\s:"\']{1,100}:)[^\s"\']{1,300}'), r'\1' + MASK),
    (re.compile(r'(?i)(?<![A-Za-z0-9])((?:mysql|mysqldump|mysqladmin|mariadb)\s[^\n]{0,300}?\s-p)[^\s]{1,200}'), r'\1' + MASK),
    (re.compile(r'(?i)(?<![A-Za-z0-9])(sshpass\s{1,5}-p\s{0,5})[^\s]{1,200}'), r'\1' + MASK),
    (re.compile(r'(?i)(?<![A-Za-z0-9])(wandb\s{1,5}login\s{1,5}(?:--relogin\s{1,5})?)[A-Za-z0-9]{16,200}'), r'\1' + MASK),
    (re.compile(r'(?i)(?<![A-Za-z0-9])(ConvertTo-SecureString\s{1,5}(?:-String\s{1,5})?)(?:"[^"$\n]{1,300}"|\'[^\'\n]{1,300}\')'), r'\1' + MASK),
]

NOT_LOGIN = set('max min num n count counts limit len length id ids size cls pad eos bos sep unk mask per type index budget class embedding'.split())
PASSES = set('first second third last next final single double one two multi low high band all forward backward by'.split())
POINTER = {'env', 'file', 'path', 'dir', 'folder', 'url', 'uri', 'name', 'field', 'label', 'policy', 'manager'}       # says where or what, not the secret itself
PLAIN = set('required optional always never missing invalid incorrect wrong empty none null nil true false yes no not str string text '
            'int bool bytes object undefined changed unchanged expired stored hidden special the and for with from'.split())


def kind(name):
    """'password', 'token', 'pwd', ... when this identifier holds a secret, else None. Whole words count, so `secretory`
    or `tokenizer` do not; run-together names such as PGPASSWORD do."""
    words = [w.lower() for w in re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+', name)]
    if not words or words[-1] in POINTER:
        return None
    for i, w in enumerate(words):
        if w.endswith(('password', 'passwd', 'passphrase')) or w.endswith('secret'):
            return 'password'
        if w == 'pw' or (w == 'pass' and 0 < i == len(words) - 1 and words[i - 1] not in PASSES):
            return 'password'
        if w.endswith('apikey') or (w in ('key', 'keys') and i and words[i - 1] in ('api', 'access', 'private', 'secret', 'auth', 'account')):
            return 'key'
        if w.endswith('token') and not NOT_LOGIN & set(words):
            return 'token'
        if w in ('credential', 'credentials'):
            return 'pwd'
        if w.endswith('pwd'):
            return 'pwd'
    return None


def is_secret(value, what):
    """Could this be the secret itself, and not a number, a reference, a call or an ordinary word?"""
    v = value.lstrip('\\')
    quoted = v[:1] in '"\''
    body = v.strip('"\'\\')
    if len(body) < 3 or not re.search(r'[A-Za-z0-9]', body) or body.startswith(MASK) or body.lower().rstrip('.!?)') in PLAIN:
        return False
    if re.fullmatch(r'\d*\.\d+', body) or (what in ('token', 'key') and (len(body) < 6 or body[0] == '[' or re.fullmatch(r'[\d._,]+', body))):
        return False
    if what == 'pwd' and re.match(r'[/~.]|[A-Za-z]:[\\/]|\\\\', body):                             # working directory, key file
        return False
    if re.fullmatch(r'\$\{?(?:env:)?[A-Z_][A-Z0-9_]*\}?|\$env:\w+|%\w+%|<[^>]*>', body) and not v.startswith("'"):
        return False                                       # $PASSWORD, $env:X, %X%, <your key>: a pointer to the secret
    if not quoted and re.match(r'\$\(|\$?[A-Za-z_][\w.]*[(\[]|[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+[)\]}]*$', body):
        return False                                       # get_token(), args.api_key, os.environ[...]
    return True


def _pairs(pattern, text):
    """Masks the value after every name that holds a secret. After any other name the search goes on inside its value:
    --env=HF_TOKEN=..., $env:DB_PASSWORD = ..."""
    out, done, pos = [], 0, 0
    while True:
        m = pattern.search(text, pos)
        if not m:
            return ''.join(out) + text[done:]
        what = kind(m.group(1).split()[-1])
        if what and is_secret(m.group(3), what):
            out += [text[done:m.start(3)], MASK]
            done = pos = m.end()
        else:
            pos = m.start(3)


def _says(m):
    odd = re.search(r'[^A-Za-z.]|[a-z][A-Z]', m.group(3).strip('.'))                                # "password is required" is a sentence
    return m.group(1) + m.group(2) + MASK if odd and is_secret(m.group(3), 'token') else m.group(0)


def _korean(m):
    sure = re.search(r'[:=]', m.group(2)) or re.search(r'[^A-Za-z.]', m.group(3))
    what = 'token' if '토큰' in m.group(1) else 'password'
    return m.group(1) + m.group(2) + MASK if sure and is_secret(m.group(3), what) else m.group(0)


def redact(text):
    if not isinstance(text, str) or not text:
        return text
    for p in PATTERNS:
        text = p.sub(MASK, text)
    for p, to in SIMPLE:
        text = p.sub(to, text)
    for p in (ASSIGN, GETENV, FLAG, SETENV):
        text = _pairs(p, text)
    return KOREAN.sub(_korean, SAYS.sub(_says, text))
