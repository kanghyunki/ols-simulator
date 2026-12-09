"""One day of Port Moresby (POM) flights from the OAG 2026 schedule → public/data/sched_PMIA.json.
   python -I tools/sched/pmia_day.py "D:/26-PNG MP/02_수신자료/02_PNG-OAG DATA/KECC_2026.csv" [YYYY-MM-DD]
   Default day: the busiest of the year."""
import csv, json, sys
from collections import Counter
from pathlib import Path

src = sys.argv[1]
# OAG lists every segment of a multi-stop flight (POM-LAE, POM-MAG, POM-WWK at one time): keep one movement per
# flight and time, the first stop after a departure (earliest arrival) or the last stop before an arrival (latest departure)
mv = {}
for r in csv.DictReader(open(src, encoding='utf-8-sig')):
    if 'POM' not in (r['Dep Airport Code'], r['Arr Airport Code']): continue
    dep = r['Dep Airport Code'] == 'POM'
    k = (r['Time series'], dep, r['Carrier Code'], r['Flight No'], r['Local Dep Time'] if dep else r['Local Arr Time'])
    o = mv.get(k)
    if not o or (r['Local Arr Time'] < o['Local Arr Time'] if dep else r['Local Dep Time'] > o['Local Dep Time']): mv[k] = r
rows = list(mv.values())
day = sys.argv[2] if len(sys.argv) > 2 else Counter(r['Time series'] for r in rows).most_common(1)[0][0]
out = []
for r in rows:
    if r['Time series'] != day: continue
    dep = r['Dep Airport Code'] == 'POM'
    t = r['Local Dep Time'] if dep else r['Local Arr Time']
    out.append([f'{t[:2]}:{t[2:]}', 'D' if dep else 'A', f"{r['Carrier Code']} {r['Flight No']}", r['Specific Aircraft Code'],
                r['Arr Airport Code'] if dep else r['Dep Airport Code'], int(r['Seats (Total)'] or 0)])
out.sort()
days = len({r['Time series'] for r in rows})
dst = Path(__file__).resolve().parents[2] / 'public/data/sched_PMIA.json'
dst.write_text(json.dumps({'day': day, 'year': len(rows), 'perDay': round(len(rows) / days, 1), 'rows': out}, separators=(',', ':')))
print(day, len(out), 'flights →', dst)
