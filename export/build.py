"""Turn the feed text (one value from export/feed.dax) into site/data.json. Used by export.py on the PC and by the GitHub workflow.
Usage: python build.py <feed.txt | GitHub event .json> <out data.json>"""
import json, sys, datetime, os

FIELDS = 'n rank pts oee tgt up upT dig m line shift form shifts oeePct upPct spdPct sboDone sboDue sboPct qboDone qboDue qboPct tagDone tagDue tagPct wk'.split()
num = lambda v, d=5: round(float(v), d) if v != '' else None

def week(s):                                              # "shifts,run,OEE % of target" -> [5, 5, 1.151]; '' -> None (no shift that week)
    if not s: return None
    sh, run, r = s.split(',')
    return [int(float(sh)), int(float(run)), num(r)]

def parse(text):
    head, *lines = [l for l in text.replace('\r', '').split('\n') if l]
    start, end = head.split('|')
    ops = []
    for l in lines:
        r = dict(zip(FIELDS, l.split('|')))
        assert len(r) == len(FIELDS), 'feed line has the wrong number of fields'
        ops.append({
            'n': r['n'], 'rank': int(float(r['rank'])), 'pts': num(r['pts'], 1), 'oee': num(r['oee']), 'tgt': num(r['tgt']), 'up': num(r['up'], 3), 'upT': num(r['upT'], 3),
            'dig': num(r['dig']), 'm': r['m'], 'line': r['line'], 'shift': r['shift'], 'form': r['form'], 'shifts': int(float(r['shifts'])),
            'oeePct': num(r['oeePct']), 'upPct': num(r['upPct']), 'spdPct': num(r['spdPct']),
            'sbo': [num(r['sboDone'], 0), num(r['sboDue'], 0), num(r['sboPct'])], 'qbo': [num(r['qboDone'], 0), num(r['qboDue'], 0), num(r['qboPct'])],
            'tag': [num(r['tagDone'], 0), num(r['tagDue'], 0), num(r['tagPct'])],
            'wk': (list(map(week, r['wk'].split(';'))) + [None] * 8)[:8],
        })
    e = datetime.date.fromisoformat(end)
    sun = e - datetime.timedelta(days=(e.weekday() + 1) % 7)   # Sunday weeks, like the report
    return {'weeks': [(sun - datetime.timedelta(days=7 * (7 - i))).isoformat() for i in range(8)], 'asOf': end, 'from': start, 'ops': ops}

def check(d):                                             # stop rather than publish a broken league
    ops = d['ops']
    assert len(ops) >= 50, f'only {len(ops)} operators: wrong model or filter?'
    assert [o['rank'] for o in ops] == list(range(1, len(ops) + 1)), 'gap in ranks: a hidden seat is being ranked'
    assert all(o['n'] and o['pts'] is not None and o['oee'] is not None and o['line'] for o in ops), 'operator without name, points, OEE or line'
    assert len({o['n'] for o in ops}) == len(ops), 'duplicate operator'
    assert sum(any(o['wk']) for o in ops) >= len(ops) * .8, 'weekly strip missing for most operators'
    assert d['from'] <= d['asOf'] <= (datetime.date.today() + datetime.timedelta(days=1)).isoformat(), 'dates out of order'

def write(text, out):
    d = parse(text); check(d)
    try: old = json.load(open(out, encoding='utf-8'))
    except (OSError, ValueError): old = {}
    if {k: v for k, v in old.items() if k != 'generated'} == d:
        return print('standings unchanged'), False        # keep the file (and its "updated" time) so nothing is republished
    d['generated'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')
    json.dump(d, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(len(d['ops']), 'operators, shift data to', d['asOf'], '->', os.path.normpath(out), os.path.getsize(out), 'bytes')
    return True

if __name__ == '__main__':
    src = open(sys.argv[1], encoding='utf-8').read()
    if sys.argv[1].endswith('.json'): src = json.loads(src)['client_payload']['t']   # GitHub repository_dispatch event
    write(src, sys.argv[2])
