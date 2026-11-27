# OurAirports airports.csv + runways.csv -> src/data/airports-jpcn.js (Japan / China OLS registry entries)
#   python -I tools/jpcn/gen_jpcn.py <dir with airports.csv, runways.csv> [--fetch]
#   --fetch: one Overpass query (aeroway=runway geometry + aerodrome ele) for airports without threshold coordinates -> <dir>/osm_rwy.json
# Scope: scheduled_service=yes, a paved (or unknown-surface) open runway >= 1200 m. Data: OurAirports (public domain).
import sys, csv, json, math, pathlib, urllib.request, urllib.parse
SRC = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(__file__).resolve().parents[2] / 'src' / 'data' / 'airports-jpcn.js'
FT = 0.3048; SOFT = ('GRS', 'GRASS', 'GVL', 'GRAVEL', 'DIRT', 'TURF', 'SAND', 'WATER', 'SNOW', 'ICE')
CTRY = {'JP': 'Japan', 'CN': 'China'}

def f(v):
    try: return float(v)
    except (TypeError, ValueError): return None

def dest(lat, lon, brg, d):   # flat-earth offset, same projection scale as the engine (initAp)
    kx, ky = 111320 * math.cos(math.radians(lat)), 110574
    return [round(lat + d * math.cos(math.radians(brg)) / ky, 7), round(lon + d * math.sin(math.radians(brg)) / kx, 7)]

def brg(A, B): return math.degrees(math.atan2((B[1] - A[1]) * math.cos(math.radians(A[0])), B[0] - A[0])) % 360
def adiff(a, b): return abs((a - b + 180) % 360 - 180)
def axdiff(a, b): return min(adiff(a, b), adiff(a, b + 180))   # runway axis, direction-free
TILES = {}
def dem(lat, lon, z=12):   # AWS Terrain Tiles terrarium z12 (same source the engine loads online); cached in <dir>/tiles, fetched only with --dem
    from PIL import Image
    n = 2 ** z; x = (lon + 180) / 360 * n; y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    t = SRC / 'tiles' / f'{z}_{int(x)}_{int(y)}.png'
    if not t.exists():
        if '--dem' not in sys.argv: return None
        t.parent.mkdir(exist_ok=True)
        req = urllib.request.Request(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{int(x)}/{int(y)}.png', headers={'User-Agent': 'OLS-Simulator/1.0'})
        with urllib.request.urlopen(req, timeout=60) as r: t.write_bytes(r.read())
    if t not in TILES: TILES[t] = Image.open(t).convert('RGB')
    R, G, B = TILES[t].getpixel((min(255, int((x % 1) * 256)), min(255, int((y % 1) * 256))))
    return round(R * 256 + G + B / 256 - 32768, 1)

def hdg(ident):
    try: return int(''.join(c for c in ident if c.isdigit())) * 10
    except ValueError: return None

def osm_ends(r, a, ways):
    """OSM runway way(s) within ~5 km of the ARP for this runway -> (llA, llB) or None.
    Ways tagged with the same ref are merged (OSM often splits a runway); otherwise the single way closest in bearing."""
    h = hdg(r['le_ident']); refs = {f"{r['le_ident']}/{r['he_ident']}", f"{r['he_ident']}/{r['le_ident']}"}; arp = [f(a['latitude_deg']), f(a['longitude_deg'])]
    near = [w for w in ways if len(w.get('geometry') or []) > 1 and min(math.dist([g['lat'], g['lon']], arp) for g in w['geometry']) < 0.05]
    pick = [w for w in near if w.get('tags', {}).get('ref', '').replace(' ', '') in refs]
    if not pick and h is not None:
        sc = lambda w: axdiff(brg(*[[g['lat'], g['lon']] for g in (w['geometry'][0], w['geometry'][-1])]), h)
        c = [w for w in near if not w.get('tags', {}).get('ref') and sc(w) < 25]   # untagged only: a tagged way belongs to another runway
        pick = sorted(c, key=sc)[:1]
    if not pick: return None
    P = [[g['lat'], g['lon']] for w in pick for g in w['geometry']]; k = math.cos(math.radians(P[0][0]))
    u = math.radians(h if h is not None else brg(P[0], P[-1])); t = lambda p: p[0] * math.cos(u) + p[1] * k * math.sin(u)
    A, B = min(P, key=t), max(P, key=t)   # extreme points along the runway direction, A = le end
    return [round(A[0], 7), round(A[1], 7)], [round(B[0], 7), round(B[1], 7)]

def runway(r, a, ways=()):
    """-> (entry, source) for one runway row; source 'oa' | 'osm' | 'est'."""
    L = round(f(r['length_ft']) * FT); ea = f(r['le_elevation_ft']); eb = f(r['he_elevation_ft'])
    la, oa, lb, ob = (f(r[k]) for k in ('le_latitude_deg', 'le_longitude_deg', 'he_latitude_deg', 'he_longitude_deg'))
    dist = lambda A, B: math.hypot((B[1] - A[1]) * 111320 * math.cos(math.radians(A[0])), (B[0] - A[0]) * 110574)
    coarse = any(len((r[k].split('.') + [''])[1]) < 4 for k in ('le_latitude_deg', 'le_longitude_deg', 'he_latitude_deg', 'he_longitude_deg'))
    o = osm_ends(r, a, ways)
    if None not in (la, oa, lb, ob):
        A, B, est = [la, oa], [lb, ob], 'oa'
        # coarse (<4 decimals) or >15 % off the published length: take the OSM geometry when it is closer to that length
        if o and (coarse or abs(dist(A, B) - L) > 0.15 * L) and abs(dist(*o) - L) < abs(dist(A, B) - L): (A, B), est = o, 'osm'
    elif o: (A, B), est = o, 'osm'
    else:   # no threshold coordinates: centre the runway on the ARP along its true heading (or the designator x10 deg)
        h = f(r['le_heading_degT'])
        if h is None: h = hdg(r['le_ident'])
        if h is None: return None, 'est'
        A = dest(f(a['latitude_deg']), f(a['longitude_deg']), h + 180, L / 2); B = dest(f(a['latitude_deg']), f(a['longitude_deg']), h, L / 2)
        est = 'est'
    e = lambda x: None if x is None else round(x * FT, 1)
    m = round(dist(A, B))
    flag = f"{r['le_ident']}/{r['he_ident']} 좌표 간 {m}m ≠ OurAirports {L}m" if est != 'est' and abs(m - L) > 0.15 * L else None
    return {'id': f"{r['le_ident']}/{r['he_ident']}", 'nameA': r['le_ident'], 'nameB': r['he_ident'], 'len': L,
            'llA': A, 'llB': B, 'eA': e(ea), 'eB': e(eb), 'cwyA': 60, 'cwyB': 60, '_w': round(f(r['width_ft']) * FT) if f(r['width_ft']) else None,
            '_m': m if est == 'osm' else L, '_src': est, '_flag': flag, '_sfc': r['surface'] or '미상'}, est

def build(src):
    A = {r['ident']: r for r in csv.DictReader(open(src / 'airports.csv', encoding='utf-8')) if r['iso_country'] in CTRY}
    icao = lambda a: next((c for c in (a['icao_code'], a['gps_code'], a['ident']) if len(c) == 4 and c.isalpha() and c[0] in 'RZ'), None)
    R = {}
    for r in csv.DictReader(open(src / 'runways.csv', encoding='utf-8')):
        if r['airport_ident'] in A: R.setdefault(r['airport_ident'], []).append(r)
    oj = src / 'osm_rwy.json'; els = json.load(open(oj, encoding='utf-8'))['elements'] if oj.exists() else []
    ways = [e for e in els if e['type'] == 'way' and e.get('tags', {}).get('aeroway') == 'runway' and not e.get('tags', {}).get('construction')]
    aero = [e for e in els if e.get('tags', {}).get('aeroway') == 'aerodrome']
    out = {}
    for ident, a in sorted(A.items()):
        key = icao(a)   # newer airports carry ident CN-xxxx / IATA, the ICAO sits in icao_code
        if a['scheduled_service'] != 'yes' or not a['type'].endswith('_airport') or not key or key in out: continue
        rows = [r for r in R.get(ident, []) if r['closed'] != '1' and f(r['length_ft']) and f(r['length_ft']) * FT >= 1200
                and not r['surface'].upper().startswith(SOFT) and r['le_ident'] and r['he_ident']]
        rw = [x for x in (runway(r, a, ways) for r in rows) if x[0]]
        if not rw: continue
        rw.sort(key=lambda x: -x[0]['len']); srcs = {x[1] for x in rw}
        if 'est' in srcs and len(srcs) > 1: rw = [x for x in rw if x[1] != 'est']   # keep the located ones, list the rest as background
        if srcs == {'est'}: bg, rw = [x[0]['id'] for x in rw[1:]], rw[:1]   # ARP-centred runways would stack: keep the longest only
        else: bg = [r['le_ident'] + '/' + r['he_ident'] for r in rows if r['le_ident'] + '/' + r['he_ident'] not in {x[0]['id'] for x in rw}]
        rws = [x[0] for x in rw]; srcs = {x[1] for x in rw}; est = 'est' in srcs; flags = [r['_flag'] for r in rws if r['_flag']]
        Lmax = max(r['_m'] for r in rws); code = 4 if Lmax >= 1800 else 3
        Eosm = None
        if not f(a['elevation_ft']):   # OurAirports has no elevation: OSM aerodrome ele (m) near the ARP
            for e in aero:
                b = e.get('bounds'); c = {'lat': (b['minlat'] + b['maxlat']) / 2, 'lon': (b['minlon'] + b['maxlon']) / 2} if b else e; ele = f(e.get('tags', {}).get('ele', '').replace('m', '').strip())
                if ele is not None and math.dist([c['lat'], c['lon']], [f(a['latitude_deg']), f(a['longitude_deg'])]) < 0.03: Eosm = ele; break
        thr = [x for r in rws for x in (r['eA'], r['eB']) if x is not None]
        Emiss = eDem = False
        if f(a['elevation_ft']) is not None: E, Esrc = round(f(a['elevation_ft']) * FT, 1), 'OurAirports'
        elif Eosm is not None: E, Esrc = Eosm, 'OSM aerodrome ele'
        elif thr: E, Esrc = max(thr), '시단 표고 최댓값으로 <b>가정</b>'
        else:   # no elevation anywhere: sample the terrain tile at each threshold, AD elevation = highest threshold
            # Annex 14 AD elevation = highest point of the landing area: 11 points along each centreline, ends -> thresholds
            pts = {r['id']: [dem(r['llA'][0] + (r['llB'][0] - r['llA'][0]) * k / 10, r['llA'][1] + (r['llB'][1] - r['llA'][1]) * k / 10) for k in range(11)] for r in rws}
            if all(None not in v for v in pts.values()):
                for r in rws: r['eA'], r['eB'] = pts[r['id']][0], pts[r['id']][-1]
                E, eDem = max(max(v) for v in pts.values()), True
                Esrc = 'AWS Terrain Tiles z12 활주로 중심선 11점 최댓값으로 <b>가정</b>(지표면 값, 수 m 오차 — AIP 값으로 교체 권장)'
                slope = [f"{r['id']} {round((max(pts[r['id']]) - min(pts[r['id']])) / r['_m'] * 100, 2)}%" for r in rws if max(pts[r['id']]) - min(pts[r['id']]) > 0.01 * r['_m']]
                if slope: Esrc += f' — <b>중심선 경사 1% 초과({", ".join(slope)}, Annex 14 3.1.13)</b>: 타일이 공항 조성(절·성토) 전 지형일 수 있어 표고·OLS 높이가 크게 틀릴 수 있음'
                if min(min(v) for v in pts.values()) <= 0: Esrc += ' — <b>0m 이하 화소 포함</b>(바다·매립지 가능성, 표고가 낮게 잡혔을 수 있음)'
            else: E, Esrc, Emiss = 0.0, '<b>표고 미상 → 0m 가정, 지형과 크게 어긋남 — AIP 값으로 교체 필수</b>', True
        eEst = any(r['eA'] is None or r['eB'] is None for r in rws)
        for r in rws: r['eA'] = E if r['eA'] is None else r['eA']; r['eB'] = E if r['eB'] is None else r['eB']
        est = est or Emiss or eDem; cty = CTRY[a['iso_country']]
        wd = ', '.join(f"{r['id']} {r['len']}" + (f"×{r['_w']}" if r['_w'] else '') + f"m({r['_sfc']})" for r in rws)
        SRC_KO = {'oa': 'OurAirports runways.csv 끝점', 'osm': 'OSM 활주로 도형 끝점(Overpass)', 'est': '<b>ARP 중심 추정</b>(좌표 없음 — 진방위 또는 번호×10°로 ±L/2, 수백 m 어긋날 수 있음)'}
        note = '· 시단 좌표: ' + ', '.join(f"{r['id']} {SRC_KO[r['_src']]}" for r in rws) + f' — 이설시단 미반영, AIP 공식 좌표 아님({cty} AIP AD 2 로 교체 권장).<br>'
        note += f'· <b>길이 불일치 확인 필요</b>: {", ".join(flags)} (좌표가 이설시단·과주로를 포함하거나 OurAirports 길이가 옛 값일 수 있음 — OLS는 좌표 끝점 기준으로 계산).<br>' if flags else ''
        out[key] = {'name': a['municipality'] or a['name'], 'sub': f"{key} · {a['name']} · {cty}" + (' (est.)' if est else ''),
            'region': 'NEA', 'E': E, 'code': code,
            'osm': {'origin': [round(f(a['latitude_deg']), 7), round(f(a['longitude_deg']), 7)], 'bld': []}, 'dem': None,
            'rwys': [{k: v for k, v in r.items() if not k.startswith('_')} for r in rws], 'bgRwy': bg, 'ext': None,
            'fitAll': 13000 if code == 4 else 9000, 'fitRwy': Lmax + 800,
            'assume': note + f'· 활주로 {wd}: OurAirports. 표고: AD {E}m({Esrc}), 시단 표고 '
                + ('지형 타일 표고(<b>가정</b>)' if eDem else '일부 AD 표고로 <b>가정</b>' if eEst else 'OurAirports le/he_elevation')
                + (f'. 다른 활주로 {", ".join(bg)}는 위치 미상이라 OLS 미계산' if bg else '') + ' · CWY 60m <b>가정</b>.<br>'
                + f'· 비행장 참조코드 code {code}: Annex 14 Tab.1-1, ARFL 대신 최장 활주로 {Lmax}m로 <b>가정</b>. OLS 제원은 Tab.4-1({"정밀 진입" if code == 4 else "비정밀"} 가정). '
                + '절차 자료 없음 → code 4 = 정밀, code 3 = 비정밀로 봄. 2개 이상 활주로는 최장 활주로 code 일괄 적용.<br>'
                + '· 지형: 온라인 AWS Terrain Tiles(z12, ~30m, 공항 열 때 불러옴). 건물: <b>미수록</b>(OSM 건물 추출 생략 — 건물 장애물 검토 불가).'}
    return out

if __name__ == '__main__':
    if '--fetch' in sys.argv:
        A = {r['ident']: r for r in csv.DictReader(open(SRC / 'airports.csv', encoding='utf-8')) if r['iso_country'] in CTRY and r['scheduled_service'] == 'yes'}
        miss = {r['airport_ident'] for r in csv.DictReader(open(SRC / 'runways.csv', encoding='utf-8')) if r['airport_ident'] in A and not r['le_latitude_deg']}
        miss |= {k for k, a in A.items() if not a['elevation_ft']}
        pts = [(f(A[k]['latitude_deg']), f(A[k]['longitude_deg'])) for k in sorted(miss)]
        q = '[out:json][timeout:300];(' + ''.join(f'way(around:5000,{la},{lo})[aeroway=runway];nwr(around:3000,{la},{lo})[aeroway=aerodrome];' for la, lo in pts) + ');out geom;'
        req = urllib.request.Request('https://overpass-api.de/api/interpreter', data=urllib.parse.urlencode({'data': q}).encode(), headers={'User-Agent': 'OLS-Simulator/1.0'})
        with urllib.request.urlopen(req, timeout=400) as r: (SRC / 'osm_rwy.json').write_bytes(r.read())
        print(len(pts), 'airports queried')
    d = build(SRC)
    assert d and all(len(a['rwys']) and a['code'] in (3, 4) for a in d.values())
    for k, a in d.items():   # le end first: A->B bearing within 45 deg of the designator; elevations filled
        for r in a['rwys']:
            h = hdg(r['nameA']); assert h is None or adiff(brg(r['llA'], r['llB']), h) < 45, (k, r['id'])
            assert r['eA'] is not None and r['eB'] is not None, k
    from collections import Counter
    print(Counter(a['sub'].split(' · ')[-1] for a in d.values()))
    js = ('// Generated by tools/jpcn/gen_jpcn.py from OurAirports (public domain). Do not edit by hand — rerun the script.\n'
          'export const JPCN_AIRPORTS=' + json.dumps(d, ensure_ascii=False, indent=0).replace('\n', '') + ';\n')
    OUT.write_text(js.replace('},"', '},\n"'), encoding='utf-8'); print(OUT, len(js))
