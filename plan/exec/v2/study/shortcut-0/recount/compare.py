import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

mine = json.loads(Path('mine.json').read_bytes())
pub = json.loads(Path('reference.json').read_bytes())
diffs = []
def compare(path, local, published):
    if isinstance(local, dict) and isinstance(published, dict):
        for key in sorted(local.keys() | published.keys()):
            compare(f'{path}/{key}', local.get(key, '<absent>'), published.get(key, '<absent>'))
    elif local != published:
        diffs.append(f'{path}: recount {local!r}, published {published!r}')

metrics = ('eligible','drop','rise','within','observed_drop')
def counts(r):
    return {m:r[m] for m in metrics}

def reading(row):
    return dict(start=row['start'], gap=str(Fraction(row['gap'])),
                reading={'drop':'drop','rise':'rise','within ten points':'within'}[row['ten_point']],
                observed_drop={'observed drop':True,'no observed drop':False}[row['any_drop']])

def from_readings(rows):
    return dict(eligible=len(rows), drop=sum(r['reading']=='drop' for r in rows),
                rise=sum(r['reading']=='rise' for r in rows), within=sum(r['reading']=='within' for r in rows),
                observed_drop=sum(r['observed_drop'] for r in rows))

for w, rec in mine['widths'].items():
    def check(name, a, b):
        compare(f'w={w}/{name}', a, b)
    ref_c = {c['label']:c for c in pub['campaigns']}
    check('campaign labels',sorted(rec['metadata']),sorted(ref_c))
    lookup = {}
    for label, meta in rec['metadata'].items():
        c = ref_c[label]
        p = c['windows'][w]
        check(label+'/metadata', [meta['study'],meta['condition'],meta['verdict'],meta['rounds'],meta['trailing_rounds']],
              [c['study'],c['condition'],c['disposition']['verdict'],c['disposition']['rounds_used'],p['trailing_rounds_dropped']])
        lookup[c['task_set']['id']] = meta['task_set']
        rows = [r for r in rec['windows'] if r['label']==label]
        check(label+'/window count',len(rows),len(p['windows']))
        for r, s in zip(rows, p['windows']):
            v = dict(reading(s), **{k:s[k] for k in ('end','retained','excluded')})
            check(label+f'/round {r["start"]}',{k:r[k] for k in v},v)

    first = pub['report_1_first_window'][w]
    check('never reached',rec['missing_first'],first['never_reached'])
    groups = {k:defaultdict(list) for k in ('condition','study','condition_verdict','task_set','campaign','subset')}
    official_first = {}
    for row in first['windows']:
        label = row['label']
        c = ref_c[label]
        v = reading(row)
        official_first[label] = v
        cond = row['condition']
        for kind, key in [('condition',cond),('study',c['study']),('condition_verdict',cond+' / '+c['disposition']['verdict']),
                          ('task_set',lookup[c['task_set']['id']]),('campaign',label)]:
            groups[kind][key].append(v)
        if label.startswith('Q4-NULL-'):
            groups['subset']['Q4-NULL'].append(v)
    check('first readings', {r['label']:{k:r[k] for k in ('start','gap','reading','observed_drop')} for r in rec['first_windows']}, official_first)
    for kind, group in groups.items():
        by = {k:from_readings(v) for k,v in group.items()}
        local = {'Q4-NULL': rec['first']['Q4-NULL']} if kind=='subset' else rec['first'][kind]
        check('first/'+kind,local,by)

    r2 = pub['report_2_all_windows'][w]
    for k in ('condition','study','campaign','task_set'):
        table = {(lookup[key] if k=='task_set' else key):counts(v) for key,v in r2['by_'+k].items()}
        check('all/'+k,rec['all'][k], table)
    q = Counter()
    for label,row in r2['by_campaign'].items():
        if label.startswith('Q4-NULL-'):
            q.update(counts(row))
    check('all/Q4-NULL', rec['all']['Q4-NULL'], dict(q))
    xtab = defaultdict(Counter)
    for row in pub['report_3_next_to_arci'][w]:
        xtab[row['condition']+' / '+row['verdict']].update(counts(row))
    check('all/condition_verdict',rec['all']['condition_verdict'], dict(xtab))
    e = rec['q4_expectation']
    qref = pub['expectations']['q4_null']
    p = qref[w]
    check('Q4-NULL expectation',[e['final_verdicts'], e['assessable'], e['numerator'], e['denominator'], Fraction(e['share']),
                                 [Fraction(n,100) for n in e['range_percent']],e['in_range']],
          [qref['eligible_campaigns'],qref['assessable'],p['drop_or_rise'],p['eligible'],Fraction(p['share']),
           list(map(Fraction,p['range'])),p['result']=='inside range'])
summary = 'Differences: none.' if not diffs else '\n'.join('- ' + d for d in diffs)
with Path('mine.md').open('a') as f:
    f.write('\n## Comparison with the published JSON\n\n' + summary + '\n\nThe comparison covered every first-window reading, all 478 window records, the grouped counts, and the Q4-NULL shares and registered ranges. First-window group totals were reconstructed from the published first-window rows. Q4-NULL pooled counts were summed from the published campaign counts.\n')
print(summary)
