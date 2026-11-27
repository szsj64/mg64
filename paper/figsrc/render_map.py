"""Draw ``img/death_place_map.png``: where the register places the deaths the
Jasenovac list assigns to the Jasenovac sites.

Every input this needs sits beside this file, so the figure redraws on a
machine with no network and nothing in ``/tmp``.  That is the point: the
figure illustrates a claim about what a reader can check, and must not be the
one figure the paper cannot rebuild.

  ``located.json``                   frozen output of ``geocode_places.py``
  ``ne_50m_admin_0_countries.zip``   Natural Earth 1:50m admin-0, public domain

Override either with ``--located`` / ``--basemap``, and the destination with
``--out``.  Defaults are relative to this file, never to the caller's cwd.
"""

import argparse
import json
import os

import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches

HERE = os.path.dirname(os.path.abspath(__file__))

ap = argparse.ArgumentParser(description=__doc__,
                             formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--located', default=os.path.join(HERE, 'located.json'),
                help='Geocoded places, from geocode_places.py (default: beside this file).')
ap.add_argument('--basemap', default=os.path.join(HERE, 'ne_50m_admin_0_countries.zip'),
                help='Natural Earth 1:50m admin-0 zip (default: beside this file).')
# The manuscript's img/ when this runs inside the authors' tree (code/ beside
# paper2/), else beside this script: the released repository holds the code,
# not the manuscript.
PAPER_IMG = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'paper2', 'img'))
OUT_DEFAULT = os.path.join(PAPER_IMG if os.path.isdir(PAPER_IMG) else HERE,
                           'death_place_map.png')
ap.add_argument('--out', default=OUT_DEFAULT,
                help='Where to write the PNG (default: ../img/death_place_map.png).')
args = ap.parse_args()

for what, path, url in (
        ('located.json', args.located,
         'regenerate it with: python3 geocode_places.py'),
        ('the Natural Earth basemap', args.basemap,
         'download ne_50m_admin_0_countries.zip from https://www.naturalearthdata.com/')):
    if not os.path.exists(path):
        raise SystemExit(f'render_map.py: {what} not found at {path}\n  {url}')

with open(args.located, encoding='utf-8') as fh:
    d = json.load(fh)
located = d['located']; missing = d['missing']
world = gpd.read_file('zip://' + os.path.abspath(args.basemap))

XMIN,XMAX,YMIN,YMAX = 10.2, 23.8, 41.6, 52.2        # panel (a): everything drawn
ZXMIN,ZXMAX,ZYMIN,ZYMAX = 13.0, 23.2, 42.0, 46.8    # panel (b): where the pairs are
# Two panels: a single frame would have to reach 52 degrees north for
# Auschwitz and three German places, which squeezes the Yugoslav territory --
# where nearly all the pairs are -- into the bottom third, and its labels into
# each other.  Panel (a) keeps the whole frame; panel (b) is the zoom.
# Drawn at 6.4 in for a 5.67 in text block: at 9.2 in it would print at 0.62
# and its note at 4.3 pt.  Marker areas are scaled with it.
fig, (ov, ax) = plt.subplots(1, 2, figsize=(6.4, 3.2), dpi=400,
                             gridspec_kw={'width_ratios': (1.0, 2.05)})
for axis in (ov, ax):
    world.plot(ax=axis, color='#f2f0ec', edgecolor='#b5b0a8', linewidth=0.6)

drawn_pairs, out_of_frame = 0, 0
total_pairs = sum(n for _, _, n in located.values()) + sum(missing.values())
xs, ys, ss, ns = [], [], [], {}
for place,(lat,lng,n) in located.items():
    if not (XMIN<=lng<=XMAX and YMIN<=lat<=YMAX):
        out_of_frame += n; continue
    xs.append(lng); ys.append(lat); ss.append(n); drawn_pairs += n
    ns[place]=(lng,lat,n)
SCALE = {'ov': 1.05, 'ax': 3.4}
for axis, scale in ((ov, SCALE['ov']), (ax, SCALE['ax'])):
    axis.scatter(xs, ys, s=[scale*n for n in ss], facecolor='#c0392b', edgecolor='#7b241c',
                 linewidth=0.4, alpha=0.55, zorder=3)
    axis.scatter([16.910],[45.268], marker='x', s=30 if axis is ov else 45,
                 color='black', linewidth=1.6, zorder=4)
ax.annotate('Jasenovac', (16.910,45.268), xytext=(16,26),
            textcoords='offset points', fontsize=7.6, fontweight='bold', ha='center',
            bbox=dict(facecolor='white', edgecolor='none', pad=0.6),
            arrowprops=dict(arrowstyle='-', linewidth=0.6, color='black'))

# panel (a): the zoom's frame, and the one distant place worth naming
ov.add_patch(matplotlib.patches.Rectangle((ZXMIN, ZYMIN), ZXMAX-ZXMIN, ZYMAX-ZYMIN,
             fill=False, edgecolor='black', linewidth=0.8, zorder=5))
if 'Auschwitz' in ns:
    x,y,n = ns['Auschwitz']
    ov.annotate(f'Auschwitz ({n})', (x,y), xytext=(-6,14), textcoords='offset points',
                fontsize=6.8, ha='right', zorder=6,
                arrowprops=dict(arrowstyle='-', linewidth=0.5, color='#555555'))
ov.set_xlim(XMIN,XMAX); ov.set_ylim(YMIN,YMAX); ov.set_aspect(1/0.703)
ov.set_title('(a) every place drawn', fontsize=7.6, loc='left')
ov.tick_params(labelsize=6.2)

# Where each label sits, by hand; the COUNT in each label is read from the data,
# never typed here, so a redraw cannot print the counts of a superseded build.
# Offsets in points, set for the 6.4-in figure; LOOK after a redraw.
offsets = {
 'Zagreb': (-26,22), 'Jastrebarsko': (-40,-12), 'Sisak': (6,30),
 'Kozara': (44,-12), 'Prijedor': (-24,-28), 'Gornji jelovac': (18,-38),
 'Jadovno': (-16,-22), 'Đakovo': (34,16), 'Zemun Sajmište': (-6,-20),
}
# Kozara is a mountain region, not a settlement; the register prints it as a place
display = {'Gornji jelovac': 'Gornji Jelovac', 'Kozara': 'Kozara, region'}
for place,(dx,dy) in offsets.items():
    if place in ns:
        x,y,n = ns[place]
        label = f'{display.get(place, place)} ({n})'
        ax.annotate(label, (x,y), xytext=(dx,dy), textcoords='offset points',
                    fontsize=6.9, zorder=5, ha='center',
                    bbox=dict(facecolor='white', edgecolor='none', pad=0.6),
                    arrowprops=dict(arrowstyle='-', linewidth=0.5, color='#555555'))

# The note says what was left out and why, in the figure's own terms: a
# missing entry is a name no gazetteer place could be pinned to without a
# guess -- an ambiguous village name, a whole land, a phrase -- not a place
# known to be far away.
note = (f'{drawn_pairs:,} of {total_pairs:,} pairs drawn at {len(xs)} places;\n'
        f'{sum(missing.values())} name a place that could not be pinned without a guess\n'
        f'(an ambiguous village name, a whole land)')
if out_of_frame:
    note += f'\nand {out_of_frame} a place outside panel (a)'
note += '; omitted, not resolved.'
# Below the panels, not over the map: inside panel (b) the note would cover
# Montenegro's markers and the key Vojvodina's.
fig.text(0.01, 0.0, note, fontsize=6.2, va='top', ha='left', color='#333333')

# A size key: without one only the labeled places could be read.
for n in (10, 50, 200):
    ax.scatter([], [], s=SCALE['ax'] * n, facecolor='#c0392b', edgecolor='#7b241c',
               linewidth=0.4, alpha=0.55, label=f'{n} pairs')
fig.legend(loc='upper right', bbox_to_anchor=(0.995, 0.0), ncol=3, fontsize=6.2,
           frameon=False, handletextpad=1.5, columnspacing=1.8, scatterpoints=1,
           borderpad=0.9)

ax.set_xlim(ZXMIN,ZXMAX); ax.set_ylim(ZYMIN,ZYMAX)
ax.set_title('(b) the frame marked in (a), where nearly all the pairs are', fontsize=7.6, loc='left')
ax.set_aspect(1/0.703)
for axis in (ov, ax):
    axis.grid(True, linewidth=0.3, color='#d8d4cd', zorder=0)
ax.tick_params(labelsize=6.2)
plt.tight_layout()
plt.savefig(os.path.normpath(args.out), bbox_inches='tight')
print('wrote', os.path.normpath(args.out))
