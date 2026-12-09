"""Turn the feed text (one value from export/feed.dax) into site/data.json. Used by export.py on the PC and by the GitHub workflow.
Usage: python build.py <feed.txt | GitHub event .json> <out data.json>"""
import json, sys, datetime, os

FIELDS = 'n rank pts oee tgt up upT dig m line shift form shifts oeePct upPct spdPct sboDone sboDue sboPct qboDone qboDue qboPct tagDone tagDue tagPct wk'.split()
EXTRA = 'per f20 rh ls'.split()                               # date-filter windows, last 20 shifts, weekly rank history, latest shift
num = lambda v, d=5: round(float(v), d) if v != '' else None

def week(s):                                              # "shifts,run,OEE % of target" -> [5, 5, 1.151]; '' -> None (no shift that week)
    if not s: return None
    sh, run, r = s.split(',')
    return [int(float(sh)), int(float(run)), num(r)]

def window(x):                                            # "pts,oee,shifts" -> [94.1, 1.08, 12]; '' -> None (not ranked in that window)
    if not x: return None
    p, o, s = x.split(',')
    return [num(p, 1), num(o), int(float(s))]

def parse(text):
    rows = [l for l in text.replace('\r', '').split('\n') if l]
    head, lines, teams = rows[0], [l for l in rows[1:] if not l.startswith('#')], [l for l in rows[1:] if l.startswith('#')]
    start, end, *wins = head.split('|')
    ops = []
    for l in lines:
        f = l.split('|')
        assert len(f) in (len(FIELDS), len(FIELDS) + 1, len(FIELDS) + len(EXTRA)), 'feed line has the wrong number of fields'
        r = dict(zip(FIELDS + EXTRA, f))
        o = {
            'n': r['n'], 'rank': int(float(r['rank'])), 'pts': num(r['pts'], 1), 'oee': num(r['oee']), 'tgt': num(r['tgt']), 'up': num(r['up'], 3), 'upT': num(r['upT'], 3),
            'dig': num(r['dig']), 'm': r['m'], 'line': r['line'], 'shift': r['shift'], 'form': r['form'], 'shifts': int(float(r['shifts'])),
            'oeePct': num(r['oeePct']), 'upPct': num(r['upPct']), 'spdPct': num(r['spdPct']),
            'sbo': [num(r['sboDone'], 0), num(r['sboDue'], 0), num(r['sboPct'])], 'qbo': [num(r['qboDone'], 0), num(r['qboDue'], 0), num(r['qboPct'])],
            'tag': [num(r['tagDone'], 0), num(r['tagDue'], 0), num(r['tagPct'])],
            'wk': (list(map(week, r['wk'].split(';'))) + [None] * 8)[:8],
        }
        if 'per' in r: o['per'] = list(map(window, r['per'].split(';')))
        if 'f20' in r:
            o['f20'] = r['f20']
            o['rh'] = ([int(x) if x else None for x in r['rh'].split(',')] + [None] * 8)[:8]   # oldest week first, last = now
            d, v, *m = r['ls'].split(',')
            o['ls'] = [d, num(v)] + m[:1]                 # [date, OEE % of target, machines run that day]
        ops.append(o)
    e = datetime.date.fromisoformat(end)
    sun = e - datetime.timedelta(days=(e.weekday() + 1) % 7)   # Sunday weeks, like the report
    out = {'weeks': [(sun - datetime.timedelta(days=7 * (7 - i))).isoformat() for i in range(8)], 'asOf': end, 'from': start, 'ops': ops}
    if wins: out['periods'] = [w.split(',') if ',' in w else [w, end] for w in wins]      # [start, end] per window
    if teams:                                             # {kind: [{n, oee, tgt, shifts, pct: [season, window 0..4]}]}
        t = {}
        for l in teams:
            kind, name, oee, tgt, sh, pct, *pva = l[1:].split('|')
            ws = [x.split(',') for x in pct.split(';')]   # per window: "OEE % of target" (older feeds) or "OEE % of target,OEE,OEE target,shifts"
            t.setdefault(kind.lower(), []).append({'n': name, 'oee': num(oee), 'tgt': num(tgt), 'shifts': int(float(sh or 0)),
                                                   'pct': [num(oee) / num(tgt) if oee and tgt else None] + [num(w[0]) for w in ws]})
            if all(len(w) == 4 for w in ws):              # [OEE, OEE target, scored shifts] per window; None where nothing was scored
                t[kind.lower()][-1]['win'] = [[num(w[1]), num(w[2]), int(float(w[3]))] if w[1] and w[2] else None for w in ws]
            if pva:                                       # [actual, planned] tonnes per window, season first; None where nothing ran
                t[kind.lower()][-1]['pva'] = [[num(a, 0), num(p, 0)] if a and p else None for a, p in (x.split(',') if ',' in x else ('', '') for x in pva[0].split(';'))]
        out['teams'] = t
    return out

def check(d):                                             # stop rather than publish a broken league
    ops = d['ops']
    assert len(ops) >= 50, f'only {len(ops)} operators: wrong model or filter?'
    assert [o['rank'] for o in ops] == list(range(1, len(ops) + 1)), 'gap in ranks: a hidden seat is being ranked'
    assert all(o['n'] and o['pts'] is not None and o['oee'] is not None and o['line'] for o in ops), 'operator without name, points, OEE or line'
    assert len({o['n'] for o in ops}) == len(ops), 'duplicate operator'
    assert sum(any(o['wk']) for o in ops) >= len(ops) * .8, 'weekly strip missing for most operators'
    if 'periods' in d:
        n = len(d['periods'])
        assert all(len(o.get('per', [])) == n for o in ops), 'period standings incomplete'
        assert sum(o['per'][1] is not None for o in ops) >= 10, '4-week standings nearly empty'   # month and week may be thin on their first days
    if 'teams' in d:
        assert d['teams'].get('all') and len(d['teams'].get('line', [])) >= 2 and len(d['teams'].get('shift', [])) >= 2, 'line or shift totals missing'
        assert all(o['rh'][-1] == o['rank'] for o in ops if 'rh' in o), 'rank history does not end at the current rank'
    assert d['from'] <= d['asOf'] <= (datetime.date.today() + datetime.timedelta(days=1)).isoformat(), 'dates out of order'

def write(text, out):
    d = parse(text); check(d)
    try: old = json.load(open(out, encoding='utf-8'))
    except (OSError, ValueError): old = {}
    # daily movement arrows: the ranks of the previous shift-data day, carried until the data moves on again
    # only forward: a stale run (older data) must not become "yesterday"
    if old.get('asOf') and old['asOf'] < d['asOf']: d['prevAsOf'], d['prevRanks'] = old['asOf'], {o['n']: o['rank'] for o in old.get('ops', [])}
    elif old.get('prevRanks'): d['prevAsOf'], d['prevRanks'] = old['prevAsOf'], old['prevRanks']
    if {k: v for k, v in old.items() if k != 'generated'} == d:
        return print('standings unchanged'), False        # keep the file (and its "updated" time) so nothing is republished
    d['generated'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')
    json.dump(d, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(len(d['ops']), 'operators, shift data to', d['asOf'], '->', os.path.normpath(out), os.path.getsize(out), 'bytes')
    return True

if __name__ == '__main__':
    src = open(sys.argv[1], encoding='utf-8').read()
    if sys.argv[1].endswith('.json'): src = json.loads(src)['client_payload']['t']   # GitHub repository_dispatch event
    print(len(src), 'characters in the feed')
    write(src, sys.argv[2])
