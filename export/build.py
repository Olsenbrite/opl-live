"""Turn the feed text (one value from export/feed.dax) into site/data.json, and the daily text (export/days.dax) into site/days.json.
Used by export.py on the PC and by the GitHub workflow.
Usage: python build.py <feed.txt | GitHub event .json> <out data.json | out days.json>"""
import json, sys, datetime, os

FIELDS = 'n rank pts oee tgt up upT dig m line shift form shifts oeePct upPct spdPct sboDone sboDue sboPct qboDone qboDue qboPct tagDone tagDue tagPct wk'.split()
EXTRA = 'per f20 rh ls'.split()                               # date-filter windows, last 20 shifts, weekly rank history, latest shift
NEW = 'kzDone kzDue kzPct amDone amDue amPct'.split()         # Kaizen and AM (the 50/10/10/10/10/10 scoring); older feeds end before these
RPM = 'rpm rated'.split()                                      # average speed run and rated speed, RPM
CLIT = ['clit']                                                # CLIT tasks done of tasks due (am = its months passed); older feeds end before it
num = lambda v, d=5: round(float(v), d) if v != '' else None

def week(s):                                              # "shifts,run,OEE % of target" -> [5, 5, 1.151]; '' -> None (no shift that week)
    if not s: return None
    sh, run, r = s.split(',')
    return [int(float(sh)), int(float(run)), num(r)]

def window(x):                                            # "pts,OEE % of target,shifts,OEE" -> [94.1, 1.08, 12, 0.79]; '' -> None (not ranked in that window); older feeds end before the OEE
    if not x: return None
    p, o, s, *a = x.split(',')
    return [num(p, 1), num(o), int(float(s))] + [num(v) for v in a]

def parse(text):
    rows = [l for l in text.replace('\r', '').split('\n') if l]
    head, lines, teams = rows[0], [l for l in rows[1:] if not l.startswith('#')], [l for l in rows[1:] if l.startswith('#')]
    start, end, *wins = head.split('|')
    ops = []
    for l in lines:
        f = l.split('|')
        assert len(f) in (len(FIELDS), len(FIELDS) + 1, len(FIELDS + EXTRA), len(FIELDS + EXTRA + NEW), len(FIELDS + EXTRA + NEW + RPM), len(FIELDS + EXTRA + NEW + RPM + CLIT)), 'feed line has the wrong number of fields'
        r = dict(zip(FIELDS + EXTRA + NEW + RPM + CLIT, f))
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
            o['ls'] = [d, num(v)] + m[:1] + [num(x) for x in m[1:3]]   # [date, OEE % of target, machines run that day, OEE, OEE target]
        for k in ('kz', 'am'):
            if k + 'Done' in r: o[k] = [num(r[k + 'Done'], 0), num(r[k + 'Due'], 0), num(r[k + 'Pct'])]   # due and pct None = not due this season
        if 'rpm' in r: o['rpm'], o['rated'] = num(r['rpm'], 1), num(r['rated'], 1)
        if 'clit' in r: o['clit'] = num(r['clit'], 3)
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
            if len(pva) > 1: t[kind.lower()][-1]['mc'] = int(pva[1])   # machines on the line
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
    if old.get('from') != d['from']: old = {**old, 'asOf': None, 'prevRanks': None}   # another season: its ranks are not comparable
    if old.get('asOf') and old['asOf'] < d['asOf']: d['prevAsOf'], d['prevRanks'] = old['asOf'], {o['n']: o['rank'] for o in old.get('ops', [])}
    elif old.get('prevRanks'): d['prevAsOf'], d['prevRanks'] = old['prevAsOf'], old['prevRanks']
    if {k: v for k, v in old.items() if k != 'generated'} == d:
        return print('standings unchanged'), False        # keep the file (and its "updated" time) so nothing is republished
    d['generated'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')
    json.dump(d, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(len(d['ops']), 'operators, shift data to', d['asOf'], '->', os.path.normpath(out), os.path.getsize(out), 'bytes')
    return True

# ---- daily history (site/days.json) ----
METRICS = 'sbo qbo tag kz am'.split()
MIN_SHIFTS = 4                                            # the 4 in the model's [Rank Value]
RULE = ('Ranked with shifts >= min(minShifts, days in the range on which anybody has a scored shift = days of teams.all.ALL in the range). '
        'A day entry is [day, rows, score, OEE, target, uptime, speed, speed rows, RPM run, shifts]; rows count machine rows (two machines in one shift = 2) and the averages are per row; '
        'shifts = distinct shifts that day, sent only when it differs from rows (older entries: rows). c = CLIT tasks [done, due] per month. Rank by points rounded to 1 decimal, then by oee.')
iso = datetime.date.fromisoformat

def parse_days(text):
    """Feed text -> (from, window start, window end, due, {name: [hits, season rows, days, CLIT {month: [done, due]} or None]}, teams, {name: {'line|shift': the same}}); day indexes count from the season start."""
    rows = [l for l in text.replace('\r', '').split('\n') if l]
    start, w0, w1, due, *by = rows[0].split('|')          # by = what the scores are multiplied by; feeds before 17 Dec 2026 sent them divided by 10
    n, off, y, m = (iso(w1) - iso(w0)).days + 1, (iso(w0) - iso(start)).days, int(start[:4]), int(start[5:7]) - 1
    mon = lambda i: f'{y + (m + i) // 12}-{(m + i) % 12 + 1:02}'
    months = lambda masks: {k: [mon(i) for i in range(int(v).bit_length()) if int(v) >> i & 1] for k, v in zip(METRICS, masks.split(','), strict=True)}
    def days(s):
        e = s.split(';')
        assert len(e) == n, 'daily feed line has the wrong number of days'
        return [(off + i, x.split(',')) for i, x in enumerate(e) if x]
    ops, seats, teams = {}, {}, {'line': {}, 'shift': {}, 'all': {}}
    for l in rows[1:]:
        if l.startswith('#'):
            kind, name, s = l[1:].split('|')
            teams[kind.lower()][name] = [[i, int(r), int(o) / 1e4, int(t) / 1e4, int(a), int(p)] for i, (r, o, t, a, p) in days(s)]
            continue
        seat, l = (l[1:].split('|')[1:3], '|'.join([l[1:].split('|')[0]] + l.split('|')[3:])) if l[0] == '@' else (None, l)   # one seat of somebody on several lines or shifts
        name, hits, total, usual, s, *cl = l.split('|')         # cl: CLIT done/due per month; older feeds end before it
        usual, _, rated = usual.partition(',')            # older feeds: no rated RPM
        out = []
        for i, f in days(s):
            assert len(f) in (4, 7, 8, 9), 'daily feed entry has the wrong number of fields'
            o, u, sp, sc, t, r, sr, *rpm = f if len(f) > 4 else f + [usual, 1, 1 if f[2] else 0] + ([round(int(f[2] or 0) * int(rated) / 1000)] if rated else [])   # short form: one machine on the usual target and rating
            rpm, sh = rpm[:1], rpm[1:]                    # sh: distinct shifts that day (feeds from 23 Dec 2026)
            e = [i, int(r), int(sc) / int(by[0]) if by else int(sc) * 10, int(o) / 1e4, int(t) / 1e4, int(u) / 100, int(sp or 0) / 1000, int(sr)] + [int(x or 0) for x in rpm]
            if sh and int(sh[0]) != int(r): e += [0] * (9 - len(e)) + [int(sh[0])]   # kept only when not one shift per row; the app reads a missing one as rows
            out.append(e)
        clit = {mon(i): [int(x) for x in v.split('/')] for i, v in enumerate(cl[0].split(',')) if v} if cl and cl[0] else None
        (seats.setdefault(name, {}) if seat else ops)['|'.join(seat) if seat else name] = [months(hits), int(total), out, clit]
    return start, w0, w1, months(due), ops, teams, seats

def merge_days(old, text):
    """The feed's window replaces everything from its first day on; earlier days stay. A new season start drops the days before it."""
    start, w0, w1, due, ops, teams, seats = parse_days(text)
    assert len(ops) >= 50 and teams['all'].get('ALL'), f'only {len(ops)} operators or no plant total: wrong model or filter?'
    assert start <= w1 <= (datetime.date.today() + datetime.timedelta(days=1)).isoformat(), 'dates out of order'
    first = (iso(w0) - iso(start)).days
    if first > 0: assert old.get('to', '') >= (iso(w0) - datetime.timedelta(days=1)).isoformat(), 'days missing before the window: run export.py --seed'
    shift = (iso(old['from']) - iso(start)).days if old else 0
    keep = lambda rows: [[r[0] + shift] + r[1:] for r in rows if 0 <= r[0] + shift < first]
    new = lambda rows: [r for r in rows if r[0] >= 0]     # a window that opens before the season start
    oldOps, oldTeams = old.get('ops', {}), old.get('teams', {})
    one = lambda was, h, days, c: {'d': keep(was.get('d', [])) + new(days), 'h': h, **({'c': c} if c else {})}   # c: CLIT [done, due] per month, from the feed alone like h
    # operators come from the feed (everybody with a scored shift this season), so renamed or removed people go
    d = {'from': start, 'to': w1, 'minShifts': MIN_SHIFTS, 'rule': RULE, 'due': due,
         'ops': {n: one(oldOps.get(n, {}), h, days, c) for n, (h, _, days, c) in ops.items()},
         'teams': {k: {n: rows for n in sorted({*oldTeams.get(k, {}), *t}) if (rows := keep(oldTeams.get(k, {}).get(n, [])) + new(t.get(n, [])))} for k, t in teams.items()}}
    for n, S in seats.items():                            # 's' = the same history per 'line|shift' seat, for the app's line and shift filters
        was = oldOps.get(n, {}).get('s', {})
        d['ops'][n]['s'] = {k: one(was.get(k, {}), h, days, c) for k, (h, _, days, c) in S.items()}
    # the season's row count per operator comes with every feed: a difference means a change older than the window
    off = sum(sum(r[1] for r in d['ops'][n]['d']) != total for n, (_, total, *_) in ops.items())
    off += sum(sum(r[1] for r in d['ops'][n]['s'][k]['d']) != total for n, S in seats.items() for k, (_, total, *_) in S.items())
    return d, off

def write_days(text, out, partial=False):
    try: old = json.load(open(out, encoding='utf-8'))
    except FileNotFoundError: old = {}                    # a damaged file must stop the run: the history is only here
    d, off = merge_days(old, text)
    if off and not partial: print(f'::warning::{off} operators differ from the model before this window (late correction or renamed operator): run export.py --seed')
    if old == d: return print('daily data unchanged')
    with open(out + '.tmp', 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(out + '.tmp', out)
    print(len(d['ops']), 'operators,', d['from'], 'to', d['to'], '->', os.path.normpath(out), os.path.getsize(out), 'bytes')

if __name__ == '__main__':
    src = open(sys.argv[1], encoding='utf-8').read()
    if sys.argv[1].endswith('.json'): src = json.loads(src)['client_payload']['t']   # GitHub repository_dispatch event
    print(len(src), 'characters in the feed')
    (write_days if sys.argv[2].endswith('days.json') else write)(src, sys.argv[2])
