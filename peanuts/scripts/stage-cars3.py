"""Stage only the compatibility tables from th0mcat's MIT-licensed nxnative PR 4094."""
from pathlib import Path
from collections import Counter
import sys

REFERENCE = '01008D1001512000'
TARGET = '0100744001588000'
TABLES = 'game.tsv shader_map.tsv shader_facts.tsv shader_pairs.tsv pso_pairs.tsv pso_manifest.tsv bf_want.tsv shader_map.tsv.conflicts.tsv'.split()

def stage(source, games):
    data = {name: (source / name).read_bytes() for name in TABLES}
    rows = data['shader_map.tsv'].decode().splitlines()[3:]
    stages = Counter(row.split('\t')[2] for row in rows)
    if stages != {'pixel':602, 'vertex':610, 'compute':4}:
        raise ValueError(f'Unexpected shader inventory: {stages}')
    original = data['game.tsv'].decode()
    for tid in (REFERENCE, TARGET):
        folder = games / tid
        folder.mkdir()
        profile = original.replace(REFERENCE, tid)
        if tid == TARGET:
            profile = profile.replace('name\tCars 3: Driven to Win', 'name\tCars 3: Driven to Win (experimental)')
            # Use a shader archive common to both languages, not a regional audio track.
            profile = profile.replace('assets/sound/esl/zdialog_all.pck', 'assets/shaders/shaders.zip')
        for field in ('title_id', 'program_id'):
            if field + '\t' + tid not in profile:
                raise ValueError(field)
        for name, raw in data.items():
            (folder/name).write_bytes(profile.encode() if name == 'game.tsv' else raw)
        print(tid, stages, 'reference 1.0.0, other builds untested')

if __name__ == '__main__':
    stage(Path(sys.argv[1]), Path('dm/games'))
