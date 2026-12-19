"""Compare two motion-link .inx files entry by entry (same index) and count which decoded fields differ.

Usage: python -I tools/asset-survey/cmp_motion_fields.py <inx_a> <inx_b>
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_models as cm  # noqa: E402,F401
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location('dump_motions_lib', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dump_motions.py'))
src = open(spec.origin, encoding='utf-8').read().split("args = [a for a")[0]
ns = {'__file__': spec.origin}
exec(compile(src, spec.origin, 'exec'), ns)

a_cnt, a = ns['decode'](sys.argv[1], 'char\\tmABCD\\' + os.path.basename(sys.argv[1]))
b_cnt, b = ns['decode'](sys.argv[2], 'char\\tmABCD\\' + os.path.basename(sys.argv[2]))
print(f'motions: A={a_cnt} B={b_cnt}')
diff = collections.Counter()
for x, y in zip(a, b):
    for f in ('state', 'start', 'end', 'items', 'job', 'skills', 'repeat', 'key'):
        if x[f] != y[f]:
            diff[f] += 1
print('entries with differing field (same index): ' + ', '.join(f'{k}={v}' for k, v in sorted(diff.items())))
same_items_set = sum(1 for x, y in zip(a, b) if x['items'] != y['items'] and sorted(bytes.fromhex(x['items'])) == sorted(bytes.fromhex(y['items'])))
print(f'item lists that differ only in order: {same_items_set}')
