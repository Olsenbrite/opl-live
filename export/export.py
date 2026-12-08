"""Export the league standings from the model open in Power BI Desktop to site/data.json.
Usage: python -I export/export.py   (Desktop must have the OPL report open)"""
import csv, json, subprocess, sys, tempfile, os, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
DAX = os.path.join(HERE, '..', '..', 'PowerBI', 'tools', 'Invoke-Dax.ps1')

def query(name):
    out = os.path.join(tempfile.gettempdir(), f'opl-{name}.csv')
    cmd = f"& '{DAX}' -Query (Get-Content -Raw '{os.path.join(HERE, name + '.dax')}') -OutFile '{out}'"
    subprocess.run(['powershell', '-NoProfile', '-Command', cmd], check=True, capture_output=True)
    rows = list(csv.DictReader(open(out, encoding='utf-8-sig')))
    os.remove(out)                                        # holds names; don't leave it in temp
    return [{k.split('[')[-1].rstrip(']'): v for k, v in r.items()} for r in rows]

num = lambda v, d=None: round(float(v), d) if v not in ('', None) else None
day = lambda s: datetime.datetime.strptime(s[:10], '%Y-%m-%d').strftime('%Y-%m-%d')   # meta.dax returns ISO text, so the PC's date format cannot swap day and month

def build(rows, meta, weeks):
    wk = {}
    for w in weeks:                                       # per operator: {week index 0..7: [shifts, shifts run, OEE % of target]}
        wk.setdefault(w['OPERATOR NAME'], {})[int(float(w['i']))] = [int(float(w['sh'])), int(float(w['run'] or 0)), num(w['r'], 5)]
    ops = [{
        'n': r['OPERATOR NAME'], 'rank': int(float(r['rank'])), 'pts': num(r['pts'], 1),
        'oee': num(r['oee'], 5), 'tgt': num(r['oeeTarget'], 5), 'up': num(r['uptime'], 3), 'upT': num(r['uptimeTarget'], 3), 'dig': num(r['digital'], 5),   # 5 dp: the app rounds once, like the report
        'm': r['machines'], 'line': r['lines'], 'shift': r['shifts'], 'form': r['form'], 'shifts': int(float(r['scoredShifts'])),
        'oeePct': num(r['oeePct'], 5), 'upPct': num(r['uptimePct'], 5), 'spdPct': num(r['speedPct'], 5),
        'sbo': [num(r['sboDone'], 0), num(r['sboDue'], 0), num(r['sboPct'], 5)],
        'qbo': [num(r['qboDone'], 0), num(r['qboDue'], 0), num(r['qboPct'], 5)],
        'tag': [num(r['tagDone'], 0), num(r['tagDue'], 0), num(r['tagPct'], 5)],
        'wk': [wk.get(r['OPERATOR NAME'], {}).get(i) for i in range(8)],   # oldest first; None = no shift that week
    } for r in rows]
    m = meta[0]
    end = datetime.datetime.strptime(day(m['to']), '%Y-%m-%d')
    sun = end - datetime.timedelta(days=(end.weekday() + 1) % 7)   # Sunday weeks, like the report
    return {'weeks': [(sun - datetime.timedelta(days=7 * (7 - i))).strftime('%Y-%m-%d') for i in range(8)], 'asOf': day(m['to']), 'from': day(m['from']), 
            'generated': datetime.datetime.now().astimezone().isoformat(timespec='minutes'), 'ops': ops}

def check(d):
    ops = d['ops']
    assert len(ops) >= 50, f'only {len(ops)} operators: wrong model open?'
    assert all(o['n'] and o['pts'] is not None and o['line'] for o in ops), 'operator without name, points or line'
    assert len({o['n'] for o in ops}) == len(ops), 'duplicate operator'
    assert [o['rank'] for o in ops] == list(range(1, len(ops) + 1)), 'gap in ranks: a hidden seat is being ranked'
    assert d['from'] <= d['asOf'] <= datetime.date.today().isoformat(), 'dates out of order'
    assert sum(any(o['wk']) for o in ops) >= len(ops) * .8, 'weekly strip missing for most operators'

if __name__ == '__main__':
    d = build(query('standings'), query('meta'), query('weeks'))
    check(d)
    out = os.path.join(HERE, '..', 'site', 'data.json')
    json.dump(d, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(len(d['ops']), 'operators, shift data to', d['asOf'], '->', os.path.normpath(out), os.path.getsize(out), 'bytes')
