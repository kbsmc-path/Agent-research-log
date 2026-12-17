"""Install the research-log kit into a project.

    python install.py "C:\\path\\to\\project"

Copies the tools to <project>/Research_Log/tools, the skill to <project>/.claude/skills/research-log,
and merges the hooks into <project>/.claude/settings.json (existing settings are kept).
Running it again updates the tools, adds settings that are new in this version, and keeps everything you set yourself."""
import os, sys, json, shutil

KIT = os.path.dirname(os.path.abspath(__file__))
MATCHER = 'Write|Edit|NotebookEdit|Bash|PowerShell|SendMessage'
EVENTS = {'SessionStart': None, 'UserPromptSubmit': None, 'PostToolUse': MATCHER, 'PostToolUseFailure': MATCHER, 'SubagentStop': None, 'Stop': None}

IGNORE = ['events/', 'screens/', 'artifacts/', 'artifacts.jsonl', 'captures.jsonl', 'milestones.jsonl', 'daily_reports/', 'days/', 'data/',
          'index.html', 'flow.html', 'usage*.json', '*.tmp', 'tools/.last_*']



def read_json(path):
    """Content of a JSON file (with or without BOM), None if there is none, ValueError with a clear message if it is broken."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding='utf-8-sig') as f:
            data = json.load(f)
    except ValueError as exc:
        raise ValueError(f'{path} cannot be read as JSON ({exc}). Please fix it and run this again.')
    if not isinstance(data, dict):
        raise ValueError(f'{path} does not contain a JSON object.')
    return data


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        print(__doc__)
        return 1
    proj = os.path.abspath(sys.argv[1])
    log = os.path.join(proj, 'Research_Log')
    cfg, sp = os.path.join(log, 'config.json'), os.path.join(proj, '.claude', 'settings.json')
    try:                                                    # look before touching anything
        have, settings = read_json(cfg), read_json(sp) or {}
    except ValueError as exc:
        print(f'Nothing was installed or changed: {exc}')
        return 1
    for sub in ('tools', 'events', 'screens', 'artifacts', 'daily_reports'):
        os.makedirs(os.path.join(log, sub), exist_ok=True)
    for name in os.listdir(os.path.join(KIT, 'research_log', 'tools')):
        src = os.path.join(KIT, 'research_log', 'tools', name)
        if os.path.isfile(src):                             # not __pycache__
            shutil.copy2(src, os.path.join(log, 'tools', name))
    new_keys = []
    if have is None:
        shutil.copy2(os.path.join(KIT, 'research_log', 'config.example.json'), cfg)
    else:                                                   # older install: add only the keys that are missing
        example = json.load(open(os.path.join(KIT, 'research_log', 'config.example.json'), encoding='utf-8'))
        new_keys = [k for k in example if k not in have and k not in ('title', 'language')]
        if new_keys:
            shutil.copy2(cfg, cfg + '.bak')
            have.update({k: example[k] for k in new_keys})
            json.dump(have, open(cfg, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    skill = os.path.join(proj, '.claude', 'skills', 'research-log')
    os.makedirs(skill, exist_ok=True)
    shutil.copy2(os.path.join(KIT, 'skill', 'research-log', 'SKILL.md'), os.path.join(skill, 'SKILL.md'))
    gi = os.path.join(log, '.gitignore')
    old = open(gi, 'rb').read() if os.path.exists(gi) else b'# raw records can hold sensitive data: never commit them\n'   # bytes: any encoding
    missing = [x for x in IGNORE if x.encode() not in [y.strip() for y in old.splitlines()]]
    if missing:
        open(gi, 'wb').write(old + (b'' if old.endswith(b'\n') else b'\n') + '\n'.join(missing).encode() + b'\n')

    script = os.path.join(log, 'tools', 'log_event.py').replace('\\', '/')
    command = f'python "{script}"'
    hooks = settings.setdefault('hooks', {})
    added = 0
    for ev, matcher in EVENTS.items():
        groups = hooks.setdefault(ev, [])
        mine = [g for g in groups if any('log_event.py' in h.get('command', '') for h in g.get('hooks', []))]
        if mine:
            g = mine[0]
            if matcher and g.get('matcher') == 'Write|Edit':            # set by an older version of this installer
                if len(g['hooks']) > 1:                     # the user's own hook lives in the same group: leave theirs as it is
                    ours = [h for h in g['hooks'] if 'log_event.py' in h.get('command', '')]
                    g['hooks'] = [h for h in g['hooks'] if h not in ours]
                    groups.append({'matcher': matcher, 'hooks': ours})
                else:
                    g['matcher'] = matcher
                added += 1
            continue
        g = {'hooks': [{'type': 'command', 'command': command, 'timeout': 15}]}
        if matcher:
            g = {'matcher': matcher, **g}
        groups.append(g)
        added += 1
    if os.path.exists(sp):
        shutil.copy2(sp, sp + '.bak')
    json.dump(settings, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    added_keys = f" (new settings: {', '.join(new_keys)})" if new_keys else ''
    print(f'Installed into {proj}\n  hooks added or updated: {added} (settings: {sp})\n  config: {cfg}{added_keys}\n'
          + ('NOTE: pictures of these app windows are now saved while the agent works: '
             + ', '.join(a['name'] for a in have['capture_apps']) + '. Set "capture_apps": [] in config.json to turn this off.\n'
             if 'capture_apps' in new_keys else '') +
          'Next: open /hooks once in Claude Code (or restart it) so the hooks load.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
