"""Self-check of the feed parsing and the daily merge: python -I export/test_build.py"""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build, export

# --- standings: the old feed (live flow) and the new one with Kaizen and AM
old = 'A B|1|90.04|0.7|0.6|10|12|1|RCK 1|LINE 1|X|WWWWW|20|1.16|0.8|0.9|3|2|1|1|2|0.5|0|2|0|5,5,1.1;;1,0,|90,1.1,5;|WDL|,2,1|2026-01-09,1.1,RCK 1'
head = '2026-01-02|2026-01-09|2026-01-01,2026-01-09|2025-12-13,2026-01-09'
feed = lambda l: build.parse('\n'.join([head, l, '#ALL|ALL|0.6|0.5|20|1.2,0.6,0.5,20;1.2,0.6,0.5,20|10,12;10,12;10,12']))
o = feed(old)['ops'][0]
assert o['sbo'] == [3, 2, 1] and 'kz' not in o and o['per'] == [[90, 1.1, 5], None]
assert feed(old.replace('90,1.1,5;', '90.1,1.1,5,0.79;'))['ops'][0]['per'] == [[90.1, 1.1, 5, .79], None]
n = feed(old + '|4|1|1|0||')['ops'][0]
assert n['kz'] == [4, 1, 1] and n['am'] == [0, None, None]       # CLIT not due
assert {k: v for k, v in n.items() if k not in ('kz', 'am')} == o

r = feed((old + '|4|1|1|0|||237.5|250').replace('1.1,RCK 1|', '1.1,RCK 1,0.8,0.73|'))['ops'][0]
assert r['rpm'] == 237.5 and r['rated'] == 250 and r['ls'] == ['2026-01-09', 1.1, 'RCK 1', .8, .73]
assert 'clit' not in r and feed(old + '|4|1|1|0|||237.5|250|0.8125')['ops'][0]['clit'] == .812   # CLIT tasks done of due, from the newest feed
assert build.parse('\n'.join([head, old, '#LINE|L|0.6|0.5|20|1.2,0.6,0.5,20;1.2,0.6,0.5,20|10,12;10,12;10,12|7']))['teams']['line'][0]['mc'] == 7

# --- days: window of 3 days, 50 filler operators so the size check passes
def text(start, w0, w1, a, due='1,1,1,0,1', all_='', rows=1):
    return '\n'.join([f'{start}|{w0}|{w1}|{due}', f'A|1,0,1,0,0|{rows}|7000|{a}', *(f'f{i}|0,0,0,0,0|0|7000|;;' for i in range(50)), f'#ALL|ALL|{all_ or "1,7000,7000,10,12;;"}'])
d, off = build.merge_days({}, text('2026-01-01', '2026-01-01', '2026-01-03', '7100,1050,900,10;;3000,400,,12,14000,2,0', rows=3))
assert d['ops']['A'] == {'d': [[0, 1, 100, .71, .7, 10.5, .9, 1], [2, 2, 120, .3, 1.4, 4, 0, 0]], 'h': {'sbo': ['2026-01'], 'qbo': [], 'tag': ['2026-01'], 'kz': [], 'am': []}}
assert d['due']['kz'] == [] and d['due']['am'] == ['2026-01'] and d['teams']['all']['ALL'] == [[0, 1, .7, .7, 10, 12]] and off == 0
p = build.parse_days(text('2026-01-01', '2026-01-01', '2026-01-03', '7100,1050,900,10;;3000,400,800,12,14000,2,1,200').replace('|7000|7100', '|7000,250|7100'))[4]['A'][2]
assert [x[8] for x in p] == [225, 200]                            # RPM run: share of the usual rating, or sent with the day
p = build.parse_days(text('2026-01-01', '2026-01-01', '2026-01-03', '7100,1050,900,10000;;3000,400,800,12142,14000,2,1,200', due='1,1,1,0,1|100'))[4]['A'][2]
assert [x[2] for x in p] == [100, 121.42]                         # the header says what the scores are multiplied by; without it they were divided by 10
# somebody with two seats: the same days once more per seat, under ops[name].s; later windows merge the same way
seat = lambda t: t.replace('\nf0|', '\n@A|LINE 1|X|1,0,0,0,0|2|7000|7100,1050,900,10;;\n@A|LINE 2|X|0,0,1,0,0|1|7000|;;3000,400,,3\nf0|')
q, off = build.merge_days({}, seat(text('2026-01-01', '2026-01-01', '2026-01-03', '7100,1050,900,10;;3000,400,,12,14000,2,0', rows=3)))
assert off == 1 and q['ops']['A']['s']['LINE 2|X'] == {'d': [[2, 1, 30, .3, .7, 4, 0, 0]], 'h': {'sbo': [], 'qbo': [], 'tag': ['2026-01'], 'kz': [], 'am': []}} and len(q['ops']['A']['d']) == 2
# the next window overwrites its days (day 2 corrected away), keeps the earlier ones, appends
e, off = build.merge_days(d, text('2026-01-01', '2026-01-02', '2026-01-04', '6900,1000,900,9;;7200,1000,900,10', rows=3))
assert [r[0] for r in e['ops']['A']['d']] == [0, 1, 3] and e['to'] == '2026-01-04' and off == 0
assert build.merge_days(e, text('2026-01-01', '2026-01-02', '2026-01-04', '6900,1000,900,9;;7200,1000,900,10', rows=3))[0] == e   # same feed again: no change
assert build.merge_days(e, text('2026-01-01', '2026-01-02', '2026-01-04', ';;', rows=9))[1] == 1        # change older than the window is noticed
# a hole before the window stops the run
try: build.merge_days(e, text('2026-01-01', '2026-01-06', '2026-01-08', ';;')); raise SystemExit('hole not noticed')
except AssertionError: pass
# new season: the days before its start go, the rest is renumbered; months count from the new start
s, _ = build.merge_days(e, text('2026-01-04', '2026-01-05', '2026-01-07', '7000,1000,900,10;;', rows=2))
assert s['from'] == '2026-01-04' and [r[0] for r in s['ops']['A']['d']] == [0, 1]
assert build.parse_days(text('2025-11-01', '2026-01-01', '2026-01-03', ';;', due='5,0,0,0,0'))[3]['sbo'] == ['2025-11', '2026-01']
# feeds from 23 Dec 2026: distinct shifts as the 9th field of a long day entry (kept only when not one per row) and CLIT done/due per month after the days
p = build.parse_days(text('2026-01-01', '2026-01-01', '2026-01-03', '7100,1050,900,10;3000,400,800,12,14000,2,1,200,1;3000,400,800,12,14000,2,1,200,2', due='1,1,1,0,7|100').replace(';3000,400,800,12,14000,2,1,200,2\n', ';3000,400,800,12,14000,2,1,200,2|13/16,,7/10\n', 1))[4]['A']
assert [len(x) for x in p[2]] == [8, 10, 9] and p[2][1][8:] == [200, 1] and p[3] == {'2026-01': [13, 16], '2026-03': [7, 10]}
n, _ = build.merge_days({}, text('2026-01-01', '2026-01-01', '2026-01-03', '7100,1050,900,10;3000,400,,12,14000,2,0,,1;', rows=3).replace(';\nf0|', ';|8/10\nf0|', 1))
assert n['ops']['A']['d'][1] == [1, 2, 120, .3, 1.4, 4, 0, 0, 0, 1] and n['ops']['A']['c'] == {'2026-01': [8, 10]} and 'c' not in n['ops']['f0'] and 'c' not in d['ops']['A']
q, _ = build.merge_days({}, seat(text('2026-01-01', '2026-01-01', '2026-01-03', ';;', rows=0)).replace('|;;3000,400,,3\n', '|;;3000,400,,3|,7/10\n'))
assert q['ops']['A']['s']['LINE 2|X']['c'] == {'2026-02': [7, 10]} and 'c' not in q['ops']['A']['s']['LINE 1|X']
assert build.merge_days(n, text('2026-01-01', '2026-01-02', '2026-01-04', '3000,400,,12,14000,2,0,,1;;', rows=3))[0]['ops']['A']['d'][1][9] == 1   # the next window carries it the same way

# a damaged history file stops the run instead of being replaced
with tempfile.TemporaryDirectory() as t:
    f = os.path.join(t, 'days.json'); open(f, 'w').write('{')
    try: build.write_days(text('2026-01-01', '2026-01-01', '2026-01-03', ';;'), f); raise SystemExit('damaged file replaced')
    except ValueError: assert open(f).read() == '{'

# --- flow.json carries the same queries as the .dax files (export.py --flow writes them)
flow = json.loads(export.read(export.FLOW))['actions']
for action, f in export.QUERIES.items(): assert flow[action]['inputs']['parameters']['specification/query'] == export.flat(export.read(os.path.join(HERE, f))), f'{f} changed: run export.py --flow'
print('ok')
