# figsrc — how the paper's map is made

The map is drawn by a script released with the code, as the paper's data
availability statement says. What stays OUTSIDE the code, on purpose:
`cases.tsv`, the table of differing pairs, which names people (the paper's "Why
the code and not the data": no file of named dead is distributed), and the
GeoNames dumps. In the authors' tree both sit in `paper2/figsrc/`, and the
scripts find them there; anyone else passes `--cases` and `--geonames`.

The pipeline-built figures (`pipeline`, `age_heaping`, `sensitivity`,
`sources`, `tiers`, `contradictions`, `verifiability`, `verdicts`, `survival`,
all under `img/`) come from the released `figures/` package and are not covered
here; rebuild them with

    cd ../.. && env PYTHONPATH=. python3 -m figures.make_all \
        --only pipeline age_heaping sensitivity sources tiers contradictions \
        verifiability verdicts survival --img ../paper2/img   # from code/

## `img/death_place_map.png` — death places in disagreeing pairs

**To redraw it, one command, no network and nothing in `/tmp`:**

    python3 render_map.py        # needs geopandas, matplotlib

The map is drawn at 6.4 in for the 5.67 in text block (fonts print at 6 pt or
more), with a marker-size key and the note below the panels. Gazetteer
homonyms -- Novo selo and Bistrica in North Macedonia and Greece, Orahovica in
Macedonia, Trst (Trieste) in Bosnia, Graz in Slavonia, Petrova gora in Zagorje
-- are not drawn as real places: `geocode_places.py` pins those it can
(`manual`), treats names borne by many villages and whole lands as not
geolocatable (`AMBIGUOUS`), and prints any place outside a sanity box round the
region for a human to judge. The note calls the omitted entries names that
could not be pinned without a guess, not "places outside panel (a)".

The label counts and the "of N pairs" line are READ FROM `located.json`, never
typed into `render_map.py`, so a redrawn map cannot print an old build's
counts. Label positions are hand-placed -- LOOK at the output after every
redraw.

Both of its inputs are checked in beside it — `located.json` (the frozen
geocoding) and `ne_50m_admin_0_countries.zip` (Natural Earth 1:50m admin-0,
public domain) — and that command reproduces the shipped
`../img/death_place_map.png` **byte for byte**.

Every path defaults relative to the script and can be overridden
(`--located`, `--basemap`, `--out`; `--cases`, `--geonames`, `--out`), and a
missing input fails with a message naming what to do.

**Regenerating `located.json`** (only needed when the underlying build
changes — the checked-in copy is what the figure actually uses):

1. **The cases table** comes from the released pipeline itself:

       cd ../.. && env PYTHONPATH=. python3 -m export.casebook --table ../paper2/figsrc/cases.tsv

2. **The GeoNames dumps are deliberately NOT checked in** (4.6 MB, and needed
   only here). Fetch them into `paper2/figsrc/geonames/` (or anywhere, with `--geonames`):

       for c in HR BA RS SI ME MK; do
         curl -O "https://download.geonames.org/export/dump/$c.zip"; done

3. `python3 geocode_places.py` writes `located.json`. Folding matches
   `namenorm`'s spirit (đ→dj, diacritics stripped); a small `manual` dict pins
   the camps outside the gazetteers' countries (Auschwitz, Mauthausen, ...).
   The round trip reproduces the checked-in `located.json` for a given build
   and GeoNames fetch; GeoNames itself changes, so a later fetch may differ.

> **The map stays PNG, and must.** Every other figure in the paper is vector
> EPS (`code/figures/base.py`, `FORMAT`). This one is not, because
> `render_map.py` draws overlapping markers at `alpha=0.55` and **PostScript
> renders transparency opaque** — converting it would flatten the overlaps
> that are the figure's content. At 2167x2370 it is 333 dpi at text width,
> above Taylor & Francis's 300 for color, so nothing is owed here.

Note: none of this directory is part of the code digest.
