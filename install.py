"""Install the research-log kit into a project.

    python install.py "C:\\path\\to\\project"

Copies the tools to <project>/Research_Log/tools, the skill to <project>/.claude/skills/research-log,
and merges the hooks into <project>/.claude/settings.json (existing settings are kept).
Running it again updates the tools and does not duplicate hooks or overwrite config.json."""
import os, sys, json, shutil

KIT = os.path.dirname(os.path.abspath(__file__))
EVENTS = {'SessionStart': None, 'UserPromptSubmit': None, 'PostToolUse': 'Write|Edit', 'SubagentStop': None, 'Stop': None}


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        print(__doc__)
        return 1
    proj = os.path.abspath(sys.argv[1])
    log = os.path.join(proj, 'Research_Log')
    for sub in ('tools', 'events', 'screens', 'artifacts', 'daily_reports'):
        os.makedirs(os.path.join(log, sub), exist_ok=True)
    for name in os.listdir(os.path.join(KIT, 'research_log', 'tools')):
        shutil.copy2(os.path.join(KIT, 'research_log', 'tools', name), os.path.join(log, 'tools', name))
    cfg = os.path.join(log, 'config.json')
    if not os.path.exists(cfg):
        shutil.copy2(os.path.join(KIT, 'research_log', 'config.example.json'), cfg)
    skill = os.path.join(proj, '.claude', 'skills', 'research-log')
    os.makedirs(skill, exist_ok=True)
    shutil.copy2(os.path.join(KIT, 'skill', 'research-log', 'SKILL.md'), os.path.join(skill, 'SKILL.md'))
    gi = os.path.join(log, '.gitignore')
    if not os.path.exists(gi):
        open(gi, 'w', encoding='utf-8').write('# raw records can hold sensitive data: never commit them\n'
                                                'events/\nscreens/\nartifacts/\nartifacts.jsonl\ndaily_reports/\nindex.html\ntools/.last_capture\n')

    sp = os.path.join(proj, '.claude', 'settings.json')
    settings = json.load(open(sp, encoding='utf-8')) if os.path.exists(sp) else {}
    script = os.path.join(log, 'tools', 'log_event.py').replace('\\', '/')
    command = f'python "{script}"'
    hooks = settings.setdefault('hooks', {})
    added = 0
    for ev, matcher in EVENTS.items():
        groups = hooks.setdefault(ev, [])
        if any('log_event.py' in h.get('command', '') for g in groups for h in g.get('hooks', [])):
            continue
        g = {'hooks': [{'type': 'command', 'command': command, 'timeout': 15}]}
        if matcher:
            g = {'matcher': matcher, **g}
        groups.append(g)
        added += 1
    if os.path.exists(sp):
        shutil.copy2(sp, sp + '.bak')
    json.dump(settings, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print(f'Installed into {proj}\n  hooks added: {added} (settings: {sp})\n  config: {cfg}\n'
          'Next: open /hooks once in Claude Code (or restart it) so the hooks load.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
