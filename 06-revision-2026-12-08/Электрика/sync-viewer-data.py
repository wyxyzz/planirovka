from pathlib import Path
import json
import re


ROOT = Path(__file__).resolve().parent.parent
files = {'electrical': ROOT / 'Электрика' / 'electrical-points-v2.json',
         'tile': ROOT / 'Отделка' / 'floor-tile-grid.json'}
data = {key: json.loads(path.read_text(encoding='utf-8')) for key, path in files.items()}
encoded = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
viewer = ROOT / 'plan-76-3d.html'
original = viewer.read_text(encoding='utf-8')
model = json.loads((ROOT / 'plan-76-3d-revised.oas.json').read_text(encoding='utf-8-sig'))
for block, payload in (('revision-overlays', encoded), ('source', json.dumps(model, ensure_ascii=False, separators=(',', ':')))):
    original, replacements = re.subn(r'(<script id="'+block+r'" type="application/json">).*?(</script>)',
                                      lambda match: match[1] + payload + match[2], original, count=1, flags=re.S)
    if replacements != 1:
        raise ValueError(f'В HTML отсутствует блок {block}')
viewer.write_text(original, encoding='utf-8')
