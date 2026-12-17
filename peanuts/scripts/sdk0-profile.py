"""Generate a provisional Peanuts profile from a local, unpacked dump.

Run with the builder's Python environment. Keep input and output outside
the checkout. The output is local build data, never a file to commit.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def select_version(updates, requested):
    available = dict(updates)
    if requested is None:
        return max(available, default=0)
    if requested != 0 and requested not in available:
        raise ValueError(f'Update v{requested} is missing')
    return requested


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dump', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--title-id', type=lambda s: int(s, 16))
    parser.add_argument('--version', type=int, help='0 for base, otherwise numeric update ID. Default: latest present')
    args = parser.parse_args()
    dump, output = args.dump.resolve(), args.output.resolve()
    if not dump.is_dir() or dump.is_relative_to(ROOT) or output.is_relative_to(ROOT):
        parser.error('Use a dump directory and an output path outside the repository')
    if output.is_relative_to(dump) or dump.is_relative_to(output):
        parser.error('Use separate input and output directories')
    sys.path.insert(0, str(ROOT / 'scripts'))
    import build_ipa_from_nsp as builder
    sys.path.insert(0, str(ROOT / 'dm/games'))
    import profile_guess
    import nacp
    builder.pg, builder.nacp = profile_guess, nacp
    app, family = builder.scan_dump(dump, args.title_id)
    tid = f'{app:016X}'
    try:
        version = select_version(family['updates'], args.version)
    except ValueError as error:
        parser.error(str(error))
    family['updates'] = [(v, p) for v, p in family['updates'] if v == version]
    target = output / f'{tid}-v{version}'
    if target.exists():
        parser.error(f'Output already exists: {target}')
    output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    facts = builder.survey(dump, app, family, ROOT, sys.executable, env)
    if facts['version'] != f'v{version}':
        raise RuntimeError('Survey returned a different version')
    facts['survey'] = f'{tid}_survey/survey.md'
    versions = dict(family['updates'])
    romfs, exefs = [builder.pack_dump.version_part(dump, versions, version, k) for k in ('romfs','exefs')]
    with tempfile.TemporaryDirectory(dir=output) as work:
        profile = Path(work) / 'profiles' / tid
        builder.write_profile(profile, app, facts)
        env.update(DM_GAMES_DIR=str(profile.parent), DM_GAME=tid, DM_GAMES_FIRST='1')
        tables = [profile / (n + '.tsv') for n in ('shader_map','shader_facts','shader_pairs','pso_pairs')]
        subprocess.run([sys.executable, ROOT / 'dm/gfx/tools/shader_split.py', romfs,
                        exefs / 'main', Path(work) / 'pkg', *tables], env=env, check=True)
        with tables[0].open(encoding='utf-8') as rows:
            next(rows, None)
            if not any(line.strip() and not line.startswith('#') for line in rows):
                raise RuntimeError('No shader records found')
        profile.parent.rename(target)
    print(f'Provisional profile: {target / tid}. Android testing still required.')


if __name__ == '__main__':
    main()
