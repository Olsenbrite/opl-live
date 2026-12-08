"""Export the league standings from the model open in Power BI Desktop to site/data.json (the manual route; the flow does this on a schedule).
Usage: python -I export/export.py   (Desktop must have the OPL report open)"""
import csv, subprocess, sys, tempfile, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build
DAX = os.path.join(HERE, '..', '..', 'PowerBI', 'tools', 'Invoke-Dax.ps1')

if __name__ == '__main__':
    out = os.path.join(tempfile.gettempdir(), 'opl-feed.csv')
    cmd = f"& '{DAX}' -Query (Get-Content -Raw '{os.path.join(HERE, 'feed.dax')}') -OutFile '{out}'"
    subprocess.run(['powershell', '-NoProfile', '-Command', cmd], check=True, capture_output=True)
    text = next(csv.reader(open(out, encoding='utf-8-sig', newline='')), None) and list(csv.reader(open(out, encoding='utf-8-sig', newline='')))[1][0]
    os.remove(out)                                        # holds names; don't leave it in temp
    print(len(text), 'characters in the feed (the GitHub dispatch must stay well under 64 KB)')
    build.write(text, os.path.join(HERE, '..', 'site', 'data.json'))
