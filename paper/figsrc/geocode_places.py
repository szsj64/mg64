"""Geocode the register's death places against the GeoNames gazetteers.

Reads the cases table exported by the released pipeline and writes
``located.json``, the frozen input of ``render_map.py``.  A copy of that
output is checked in beside this file, so the map redraws without ever
running this script; re-run it only when the underlying build changes.

The GeoNames country dumps are NOT checked in (4.6 MB, and only needed
here).  Fetch them once into a directory and point ``--geonames`` at it:

    for c in HR BA RS SI ME MK; do
      curl -O "https://download.geonames.org/export/dump/$c.zip"; done

Every path defaults relative to this file, never to the caller's cwd.
"""

import argparse
import csv
import io
import json
import os
import re
import unicodedata
import zipfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
COUNTRIES = ('HR', 'BA', 'RS', 'SI', 'ME', 'MK')

ap = argparse.ArgumentParser(description=__doc__,
                             formatter_class=argparse.RawDescriptionHelpFormatter)
# The table of differing pairs names people, so it is never kept in the
# released code (the paper's "Why the code and not the data"): in the authors' tree it lives in
# paper2/figsrc/, and anyone else writes it where they like and passes --cases.
LOCAL = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'paper2', 'figsrc'))
BASE = LOCAL if os.path.isdir(LOCAL) else HERE
ap.add_argument('--cases', default=os.path.join(BASE, 'cases.tsv'),
                help='Cases table: code$ python3 -m export.casebook --table cases.tsv')
ap.add_argument('--geonames', default=os.path.join(BASE, 'geonames'),
                help='Directory holding the GeoNames per-country zips.')
ap.add_argument('--out', default=os.path.join(HERE, 'located.json'),
                help='Where to write the geocoded places (default: beside this file).')
args = ap.parse_args()

if not os.path.exists(args.cases):
    raise SystemExit(
        f'geocode_places.py: cases table not found at {args.cases}\n'
        f'  produce it with: cd ../../code && env PYTHONPATH=. python3 -m '
        f'export.casebook --table {args.cases}')
_absent = [c for c in COUNTRIES
           if not os.path.exists(os.path.join(args.geonames, c + '.zip'))]
if _absent:
    raise SystemExit(
        f'geocode_places.py: missing GeoNames dumps in {args.geonames}: '
        f'{", ".join(_absent)}\n'
        f'  fetch them from https://download.geonames.org/export/dump/<CC>.zip')

def fold(s):
    s = s.lower().replace('đ','dj').replace('ž','z').replace('š','s').replace('č','c').replace('ć','c')
    s = unicodedata.normalize('NFKD', s)
    return ''.join(ch for ch in s if not unicodedata.combining(ch)).strip()

index = {}
for c in COUNTRIES:
    z = zipfile.ZipFile(os.path.join(args.geonames, c + '.zip'))
    with z.open(f'{c}.txt') as f:
        for line in io.TextIOWrapper(f, encoding='utf-8'):
            p = line.rstrip('\n').split('\t')
            name, ascii_, alts, lat, lng, fclass, pop = p[1], p[2], p[3], p[4], p[5], p[6], int(p[14] or 0)
            if fclass not in ('P','A','S','T'): continue
            rank = (fclass=='P', pop)
            for n in {name, ascii_} | (set(alts.split(',')) if alts else set()):
                if not n: continue
                k = fold(n)
                if k not in index or rank > index[k][0]:
                    index[k] = (rank, float(lat), float(lng))

manual = {
    'auschwitz': (50.0343, 19.2098), 'zemun sajmiste': (44.8150, 20.4400),
    'mathausen': (48.2436, 14.5150), 'mauthausen': (48.2436, 14.5150),
    'buchenwald': (51.0217, 11.2494), 'buhenvald': (51.0217, 11.2494),
    'dachau': (48.2699, 11.4683), 'danica koprivnica': (46.1728, 16.8270),
    'slavonija': (45.45, 17.75), 'lika': (44.6, 15.4), 'igman': (43.75, 18.27),
    'igmanu': (43.75, 18.27), 'stara gardiska': (45.1550, 17.2450),
    'loborgrad': (46.1060, 16.0640), 'sutjesci': (43.32, 18.69),
    # the Kozara mountain (GeoNames "Kozara", HLLS, Bosnia), the region of the
    # 1942 offensive and of Lukic's Kozara children -- NOT the Croatian village
    # of that name near Topusko, which the populated-place ranking picks
    # and which would put 106 pairs 60 km too far west
    'kozara': (45.0317, 16.9475),
    # Pinned: the populated-place ranking picks a homonym for each of these.
    'negotin': (44.2265, 22.5307),        # Serbian Negotin, not Negotino (MK)
    'orahovica': (45.5403, 17.8847),      # the Slavonian town, not one in MK
    'trst': (45.6495, 13.7768),           # Trieste, not a Bosnian village
    'ljubija': (44.9333, 16.6167),        # the mine near Prijedor
    'korenica': (44.7447, 15.7083),       # Korenica in Lika
    'kladusa': (45.1847, 15.8053),        # Velika Kladusa
    'velika kladusa': (45.1847, 15.8053),
    'grac': (47.0707, 15.4395),           # Graz
    'sutjeska': (43.33, 18.69),           # the battle, as 'sutjesci' above
    'lopara': (44.6353, 18.8456),         # Lopare, near Tuzla
    'lopare': (44.6353, 18.8456),
    'trsic': (44.5039, 19.2689),          # Trsic near Loznica, Serbia
    'petrova gora': (45.30, 15.80),       # the Kordun mountain, not a Zagorje village
}
NONPLACE = {'ubijen od ustasa','kod kuce','otjeran od kuce','oteran od kuce',
            'ubijen od strane ust','nemacki logor'}
COUNTRY = {'norveska','nemacka'}

def candidates(place):
    k = fold(place)
    yield k
    k2 = k
    for a,b in [('n.','nova '),('sl.','slavonska '),('bos.','bosanska '),
                ('bos ','bosanska '),('st.','stara '),('v.','velika ')]:
        k2 = k2.replace(a,b)
    k2 = re.sub(r'^(kod|na|u) ','',k2).strip()
    yield k2
    if len(k2)>4:
        yield k2[:-1]          # genitive: travnika -> travnik
        yield k2[:-1]+'a'      # locative -a stems
    w = k2.split()
    if len(w)==2: yield ' '.join(w[::-1])

# Names the pipeline itself declines to place (linkkit.campplace): a bare
# "Gradiška" may be Stara, Nova or Bosanska Gradiška, so it is counted among the entries that could not be geolocated rather than drawn
# at whichever town the gazetteer happens to rank first (it picked Bosanska
# Gradiška, across the Sava from the camp).
AMBIGUOUS = {'gradiska', 'kod gradiske',
             # names borne by many villages across the region; the gazetteer
             # picks ones in North Macedonia and Greece
             'novo selo', 'bistrica', 'trnovo',
             # a whole land, not a point (Donja Gradina is itself in Bosnia)
             'bosna', 'u bosni'}

def lookup(place):
    k = fold(place)
    if k in NONPLACE or k in COUNTRY or k.strip(' .') in AMBIGUOUS: return None
    for cand in candidates(place):
        if cand in manual: return manual[cand]
        if cand in index: return index[cand][1:]
    return None

with open(args.cases, encoding='utf-8-sig') as fh:
    rows = list(csv.DictReader(fh, delimiter='\t'))
c = Counter(r['register_says'].split(': ',1)[1] for r in rows)
located, missing = {}, Counter()
for place,n in c.items():
    pt = lookup(place)
    if pt: located[place] = (pt[0],pt[1],n)
    else: missing[place]=n
# A sanity box round the region the register covers, with the camps abroad
# it names pinned above: anything outside it is printed for a human to judge
# (Novo selo had gone to 41.4N, North Macedonia, unremarked).
PINNED = set(manual.values())
for place, (lat, lng, n) in sorted(located.items()):
    if (lat, lng) not in PINNED and not (42.0 <= lat <= 47.0 and 13.3 <= lng <= 23.1):
        print('CHECK outside the region:', place, lat, lng, n)
print('distinct',len(c),'located',len(located),'pairs located',sum(v[2] for v in located.values()),
      'missing',len(missing),'pairs missing',sum(missing.values()))
for p,n in missing.most_common(10): print(n,p)
with open(args.out, 'w', encoding='utf-8') as fh:
    json.dump({'located': located, 'missing': dict(missing)}, fh, ensure_ascii=False)
print('wrote', args.out)
