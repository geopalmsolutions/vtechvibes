"""Check public source without private firmware, packages or device access."""
import ast
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_DIRS = {'research', 'backups', '.venv', '__pycache__', '.codex', '.agents', 'build', 'dist'}
PRIVATE_SUFFIXES = {'.kpa', '.bin', '.elf', '.o', '.obj', '.dll', '.exe', '.zip', '.7z', '.pem', '.key', '.pyc'}


def source_files():
    result = subprocess.run(
        ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
        cwd=ROOT, check=True, capture_output=True)
    names = sorted(set(name.decode('utf-8') for name in result.stdout.split(b'\0') if name))
    if not names:
        raise ValueError('No Git-visible source files')
    files = []
    for name in names:
        path = Path(name)
        if (any(part.lower() in PRIVATE_DIRS for part in path.parts)
                or path.suffix.lower() in PRIVATE_SUFFIXES
                or (path.name.startswith('.env') and path.name != '.env.example')):
            raise ValueError('Private/generated file is visible to Git: ' + name)
        absolute = ROOT / path
        if absolute.is_symlink() or not absolute.resolve().is_relative_to(ROOT):
            raise ValueError('Source file escapes the checkout: ' + name)
        if not absolute.is_file():
            raise ValueError('Git-visible source file is missing: ' + name)
        files.append(absolute)
    return files


def check_c():
    if importlib.metadata.version('ziglang') != '0.13.0':
        raise ValueError('Install the pinned compiler: python -m pip install ziglang==0.13.0')
    with tempfile.TemporaryDirectory(prefix='vtechvibes-source-check-') as temporary:
        temp = Path(temporary)
        (temp / 'api_signatures.h').write_text(
            '#include <stdint.h>\n'
            'static const struct { uint32_t slot, words[4]; } '
            'api_signatures[] = {{0, {0, 0, 0, 0}}};\n', encoding='utf-8')
        (temp / 'trace_token.h').write_text(
            'static const uint8_t trace_token[64] = {0};\n', encoding='utf-8')
        environment = dict(os.environ)
        environment['ZIG_GLOBAL_CACHE_DIR'] = str(temp / 'global-cache')
        environment['ZIG_LOCAL_CACHE_DIR'] = str(temp / 'local-cache')
        normal = sorted(path for path in (ROOT / 'game').glob('*.c') if path.name != 'input_trace.c')
        profiles = (
            ('Brick Breaker', [], [ROOT / 'game/watch.c', ROOT / 'game/game.c']),
            ('Vibes', ['-DVIBES'], normal),
            ('Vibes recorder', ['-DVIBES', '-DINPUT_TRACE'], normal + [ROOT / 'game/input_trace.c']),
        )
        for name, defines, sources in profiles:
            subprocess.run([
                sys.executable, '-m', 'ziglang', 'cc', '-target', 'arm-freestanding-eabi',
                '-mcpu=arm926ej_s', '-marm', '-mfloat-abi=soft', '-ffreestanding',
                '-fno-builtin', '-Wall', '-Wextra', '-Werror', '-c',
                '-I', str(temp), *defines, *(str(path) for path in sources),
            ], cwd=temp, env=environment, check=True)
            print('PASS: ARM C compile - ' + name, flush=True)


def main():
    files = source_files()
    counts = {'python': 0, 'json': 0}
    for path in files:
        if path.suffix == '.py':
            ast.parse(path.read_bytes(), filename=str(path.relative_to(ROOT)))
            counts['python'] += 1
        elif path.suffix == '.json':
            json.loads(path.read_text(encoding='utf-8'))
            counts['json'] += 1
    print(f'PASS: public boundary ({len(files)} files), Python/JSON syntax {counts}', flush=True)
    check_c()
    print('Source checks passed. No package built; no hardware or game-rule qualification.')


if __name__ == '__main__':
    main()
