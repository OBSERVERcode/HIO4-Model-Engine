"""Read-only bridge to the locally installed HOI4 skill."""
import json
import os
from pathlib import Path
import subprocess
import tempfile


def _executable():
    configured = os.environ.get('HIO4_HOI4SKILL')
    if configured:
        path = Path(configured).expanduser()
        return path.resolve() if path.is_file() else None
    codex = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    path = codex / 'skills/hoi4-mod-maker/bin/windows-x64/hoi4skill.exe'
    return path if path.is_file() else None


def review_host(host, archetype):
    tool = _executable()
    if tool is None:
        return {'status': 'unavailable'}
    commands = []
    if host.root == host.game:
        commands.append(('equipment-scope-audit', '--game-root', str(host.game),
                         '--equipment', archetype, '--container', 'equipment'))
    else:
        dependencies = tuple(flag for root in host.roots if root not in (host.game, host.root)
                             for flag in ('--mod-path', str(root)))
        commands.append(('mod-knowledge', str(host.root), *dependencies, '--max-items', '3'))
    results = []
    try:
        with tempfile.TemporaryDirectory(prefix='hio4_skill_review_') as directory:
            for command in commands:
                process = subprocess.run([str(tool), *command], cwd=directory, capture_output=True,
                                         timeout=25, check=False, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                report = json.loads(process.stdout.decode('utf-8-sig'))
                if command[0] == 'mod-knowledge':
                    results.append(dict(command=command[0], ok=process.returncode == 0,
                                        kind=report.get('mod_kind', {}).get('kind'),
                                        dependencies=report.get('dependency_names', [])))
                else:
                    results.append(dict(command=command[0], ok=report.get('ok', False),
                                        status=report.get('status'), blockers=report.get('blockers', [])))
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError):
        return {'status': 'failed'}
    return {'status': 'checked', 'reports': results}
