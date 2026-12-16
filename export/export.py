"""Export the league from the model open in Power BI Desktop to site/data.json and site/days.json (the manual route; the flow does this on a schedule).
Usage: python -I export/export.py [--seed] [--port N] [--defs measures.dax]   (Desktop must have the OPL report open)
  --seed  rebuild the whole season in days.json, one window at a time (first run, or when the workflow warns about older changes)
  --port  which Desktop window, when several are open
  --defs  extra DEFINE MEASURE lines, to try measures the open model does not have yet
       python -I export/export.py --flow     only copy feed.dax and days.dax into flow.json (the definition to paste into Power Automate)"""
import argparse, csv, datetime, json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build
DAX = os.path.join(HERE, '..', '..', 'PowerBI', 'tools', 'Invoke-Dax.ps1')
SITE, FLOW = os.path.join(HERE, '..', 'site'), os.path.join(HERE, 'flow.json')
QUERIES = {'Run_standings_query': 'feed.dax', 'Run_days_query': 'days.dax'}
WINDOW = 'VAR WinEnd = Anchor'

read = lambda f: open(f, encoding='utf-8').read()
flat = lambda dax: ' '.join(re.sub(r'(?m)^\s*//.*$', '', dax).split())   # one line for the flow: whole-line comments and indents removed

def run(query, port):
    with tempfile.TemporaryDirectory() as t:              # holds names; gone when done
        q, out = os.path.join(t, 'q.dax'), os.path.join(t, 'out.csv')
        open(q, 'w', encoding='utf-8').write(query)
        cmd = f"$ErrorActionPreference = 'Stop'; & '{DAX}' -Port {port} -Query (Get-Content -Raw -Encoding UTF8 '{q}') -OutFile '{out}'"
        r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, text=True)
        if r.returncode or not os.path.exists(out): sys.exit(f'query failed:\n{r.stderr}')
        csv.field_size_limit(10 ** 7)
        with open(out, encoding='utf-8-sig', newline='') as f: text = list(csv.reader(f))[1][0]
    print(len(json.dumps({'t': text}).encode()), 'bytes as a GitHub dispatch (must stay well under 64 KB)')
    return text

def seed(days, go, out):
    start, _, last = go(days).split('\n')[0].split('|')[:3]
    size = int(re.search(r'VAR WinDays = (\d+)', days)[1])
    assert days.count(WINDOW) == 1
    end, ends = build.iso(last), []
    while end >= build.iso(start): ends.append(end); end -= datetime.timedelta(days=size)
    tmp = out + '.seed'                                   # the old history stays until the new one is complete
    if os.path.exists(tmp): os.remove(tmp)
    for e in reversed(ends): build.write_days(go(days.replace(WINDOW, f'VAR WinEnd = DATE( {e.year}, {e.month}, {e.day} )')), tmp, partial=e != ends[0])
    os.replace(tmp, out)

if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--seed', action='store_true'); a.add_argument('--flow', action='store_true'); a.add_argument('--port', type=int, default=0); a.add_argument('--defs')
    a = a.parse_args()
    if a.flow:
        flow = json.loads(read(FLOW))
        for action, f in QUERIES.items():
            q = flat(read(os.path.join(HERE, f)))
            assert '//' not in q, f + ': a comment after code would cut the one-line query short; put it on its own line'
            flow['actions'][action]['inputs']['parameters']['specification/query'] = q
        json.dump(flow, open(FLOW, 'w', encoding='utf-8'), indent=2)
        sys.exit()
    feed, days = (read(os.path.join(HERE, f)).replace('DEFINE\n', 'DEFINE\n' + (read(a.defs) if a.defs else ''), 1) for f in QUERIES.values())
    go = lambda q: run(q, a.port)
    out = os.path.join(SITE, 'days.json')
    if a.seed: seed(days, go, out)
    else: build.write_days(go(days), out)
    build.write(go(feed), os.path.join(SITE, 'data.json'))
