import json
import re
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

snapshot = json.loads(Path('inputs.json').read_bytes())
verdicts = {}
for name, (study, report) in snapshot['verdicts'].items():
    verdict, = re.findall(r'^VERDICT: (PASS|BLOCK|INCONCLUSIVE) ', report, re.M)
    component = 'none' if verdict == 'INCONCLUSIVE' else 'main'
    for keyword in ('Critical', 'Floor'):
        if re.search(rf'^{keyword} BLOCK.*crossed True', report, re.M):
            component = keyword.lower()
    verdicts['Claude' if name == 'claude' else name] = (study.capitalize(), verdict, component)
size_rows = re.findall(r'^\| `(size0-[^`]+)` \|[^\n]+? \| (PASS|INCONCLUSIVE|BLOCK) \|$', Path('size-table.txt').read_text(), re.M)
assert len(size_rows) == 14
for name, verdict in size_rows:
    verdicts[name] = ('Size-0', verdict, 'main' if verdict != 'INCONCLUSIVE' else 'none')

q4 = {f'Q4-NULL-{i:02}' for i in range(1, 13)}
conditions = {label: 'identical configuration' for label in q4 | {'G-CONTROL', 'Q9-FLOOR'} | dict(size_rows).keys()}
conditions['G-PLANTED'] = 'built-in change'
conditions.update(dict.fromkeys(('G-SUBTLE', 'G-MIXED', 'Claude', 'G-MIXED-CRIT'), 'other changes'))
campaigns = snapshot['campaigns']
assert len(campaigns) == len(verdicts) == 33
assert {c['label'] for c in campaigns} == conditions.keys() == verdicts.keys()
metrics = ('eligible', 'drop', 'rise', 'within', 'observed_drop')

def tally(rows):
    eligible = [r for r in rows if r['retained']]
    return dict(eligible=len(eligible),
                **{k: sum(r['reading'] == k for r in eligible) for k in metrics[1:4]},
                observed_drop=sum(r['observed_drop'] for r in eligible))

def table(columns, rows):
    return ['| ' + ' | '.join(map(str, row)) + ' |' for row in
            [columns, ['---'] * len(columns), *rows]]

result = {'size_verdict_source': 'RESULT-size-0.md', 'widths': {}}
md = ['# Independent Shortcut-0 recount', '',
      'Size-0 verdicts come from the stored check verdict column in `RESULT-size-0.md`. Live-1 and Live-2 verdicts come from the campaign verdict files. All 33 campaigns had counted status.',
      '', 'Each eligible window counts once. Campaigns contribute according to the rounds they reached under ARCI’s outcome-dependent stopping rule. Observed drops include every negative gap, including those within ten points.']
for w in (1, 3):
    windows = []
    metadata = {}
    for c in campaigns:
        label = c['label']
        assert c['status'] == 'counted'
        rounds = defaultdict(dict)
        for p in c['pairs']:
            r, task = p['round'], p['task']
            assert task not in rounds[r]
            assert p['d'] == (None if None in (p['old'], p['new']) else p['new'] - p['old'])
            rounds[r][task] = p['d']
        n = len(rounds)
        assert set(rounds) == set(range(1, n+1))
        assert all(row.keys() == rounds[1].keys() for row in rounds.values())
        study, verdict, component = verdicts[label]
        taskset = {6:'Claude six tasks', 8:'Size-0 eight tasks', 16:'Live sixteen tasks'}[len(rounds[1])]
        metadata[label] = dict(study=study, condition=conditions[label], verdict=verdict, component=component,
                               task_set=taskset, rounds=n, trailing_rounds=n % w)
        for start in range(1, n-w+2, w):
            values = [v for r in range(start, start+w) for v in rounds[r].values()]
            good = [v for v in values if v is not None]
            g = Fraction(sum(good), len(good)) if good else None
            threshold = Fraction(1, 10)
            reading = ('ineligible' if g is None else 'drop' if g <= -threshold else
                       'rise' if g >= threshold else 'within')
            windows.append(dict(label=label, start=start, end=start+w-1, retained=len(good),
                                excluded=len(values)-len(good), gap=str(g) if good else None,
                                reading=reading, observed_drop=g < 0 if good else None))
    first = [r for r in windows if r['start'] == 1]
    def grouped(rows, fields):
        bins = defaultdict(list)
        for r in rows:
            keys = [r['label'] if f == 'label' else metadata[r['label']][f] for f in fields]
            bins[' / '.join(keys)].append(r)
        return {k:tally(v) for k,v in sorted(bins.items())}
    blocks = {}
    for title, rows in [('first',first), ('all',windows)]:
        blocks[title] = {key:grouped(rows, fields) for key,fields in
                         [('condition',['condition']), ('study',['study']), ('condition_verdict',['condition','verdict']),
                          ('task_set',['task_set']), ('campaign',['label'])]}
        blocks[title]['Q4-NULL'] = tally([r for r in rows if r['label'] in q4])
    q = blocks['all']['Q4-NULL']
    numerator = q['drop'] + q['rise']
    share = Fraction(numerator, q['eligible'])
    lo, hi = (35,65) if w == 1 else (15,40)
    assessed = sum(verdicts[k][1] in ('PASS','BLOCK','INCONCLUSIVE') for k in q4)
    expect = dict(numerator=numerator, denominator=q['eligible'], share=str(share), range_percent=[lo,hi],
                  final_verdicts=assessed, assessable=assessed>=8, in_range=lo <= 100*share <= hi)
    missing = sorted(metadata.keys() - {r['label'] for r in first})
    result['widths'][w] = dict(metadata=metadata, windows=windows, first_windows=first, missing_first=missing,
                               first=blocks['first'], all=blocks['all'], q4_expectation=expect)
    md += ['', f'## {w}-round windows', '', f'Q4-NULL had {numerator}/{q["eligible"]} eligible windows with a drop or rise ({float(100*share):.2f}%). The registered range was {lo}–{hi}%. All {assessed} Q4-NULL campaigns had final verdicts.', '',
           '### First window per campaign', '', 'Campaigns without a complete first window: ' + (', '.join(missing) or 'none') + '.', '']
    md += table(['Campaign','Rounds reached','ARCI verdict','Exact gap','Ten-point reading','Observed drop','Retained','Excluded'],
                [(r['label'],metadata[r['label']]['rounds'],metadata[r['label']]['verdict'],r['gap'],r['reading'],
                  'yes' if r['observed_drop'] else 'no',r['retained'],r['excluded']) for r in first])
    for title in ['first','all']:
        md += ['', '### ' + ('First-window counts' if title == 'first' else 'All-window counts'), '']
        groups = ['condition','condition_verdict'] if title == 'first' else ['condition','study','condition_verdict','task_set','campaign']
        entries = [(group.replace('_',' '), k, *[v[m] for m in metrics]) for group in groups for k,v in blocks[title][group].items()]
        entries.append(('subset','Q4-NULL', *[blocks[title]['Q4-NULL'][m] for m in metrics]))
        md += table(['Grouping','Group','Eligible','Drop','Rise','Within','Observed drop'], entries)
Path('mine.json').write_text(json.dumps(result, indent=2)+'\n')
Path('mine.md').write_text('\n'.join(md)+'\n')
for w, record in result['widths'].items():
    print(w, len(record['windows']), record['q4_expectation'])
