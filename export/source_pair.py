# -*- coding: utf-8 -*-
"""Any two sources side by side: the quick overview of what linking them gives.

    python3 -m export.source_pair -o build/exports/compare.html -v

One page, two drop-downs over the fifteen sources, and for the chosen
pair of sources:

* **The counts, read from the build, never worked out in the browser.**  The
  linked pairs, the firm ones (agreeing on a field besides the name), and how
  many of each compare a place and a fate and how many differ, are
  ``triangulate_stats.json``'s ``linked_pairs_all_against_all`` entry for the
  pair; for the 27 configured linkages the linkage's own figures are
  ``link_all_stats.json``'s.
* **The places most often named where the two disagree**, which no stats
  file holds per pair of sources: tallied here, at export time, by
  :func:`analysis.triangulate._tally_disputes` itself over the firm pairs, so
  that the reading is the analysis's to the letter.  Each place with the pairs
  naming it that differ and its dispute rate (of the pairs naming it that
  compare a place at all).
* **What the pairs rest on**: which fields besides the name the two records
  share, counted here over every pair (:func:`linkkit.keys.compared_fields`).
* **Example pairs**, the differing ones first, in the shared Compare view
  (:mod:`export.grid`): record above record, every address a link.
* **Links onward**: the linkage's full page where there is one, both sources'
  browsers, and the agreement page.

The pairs are formed exactly as :func:`analysis.triangulate.all_against_all`
forms them: a configured linkage is read from its pair file, any other pair of
sources is linked in memory under ``CROSSREF_CONFIG`` and never written.
Nothing in the analysis packages is changed; they are only called.
"""

from __future__ import annotations

import argparse
import collections
import html
import itertools
import json
import os
from typing import Dict, List, Optional, Sequence, Tuple

from analysis import corpus as corpus_module, link_all, triangulate
from analysis import pairs as pairs_module
from analysis.paths import Paths
from linkkit import keys
from linkkit.linkage import link_records

from export import grid, htmlkit, i18n, manifest, pairbook

#: The short names the paper's figures use, read from there.
try:
    from figures.base import SOURCE_SHORT
except Exception:  # pragma: no cover - the figures need matplotlib
    SOURCE_SHORT = {}

KIND = "source comparison"

#: Example pairs kept per pair of sources, the differing ones first.
EXAMPLES = 40

#: How many disputed places are listed per pair of sources.
TOP_PLACES = 15

#: The record fields shown, in the order the Compare view lines them up.
FIELDS = ("name", "father", "birth_year", "birth_place", "death_place",
          "statement", "link", "record_id")


def source_names() -> List[str]:
    return list(corpus_module.PRINCIPAL_SOURCES) + list(corpus_module.CROSSREF_SOURCES)


def short(name: str) -> str:
    return SOURCE_SHORT.get(name, name)


def _pairs_for(a: str, b: str, corpus, paths, configured) -> Tuple[List, str]:
    """The pairs, as ``(record of a, record of b)``, and how they were formed."""
    if (a, b) in configured or (b, a) in configured:
        left, right = (a, b) if (a, b) in configured else (b, a)
        pairset = pairs_module.load(paths, left, right)
        pairs = [(l, r) for l, r, _row in pairset.resolve(
            corpus.get(left), corpus.get(right))]
        if left != a:
            pairs = [(r, l) for l, r in pairs]
        return pairs, configured.get((left, right))
    result = link_records(corpus.get(a), corpus.get(b), link_all.CROSSREF_CONFIG)
    return [(p.left, p.right) for p in result.links], None


def _places(a: str, b: str, firm: Sequence) -> List[Dict[str, object]]:
    """The places named most often where this pair of sources disagrees."""
    tally = collections.defaultdict(collections.Counter)
    printed = collections.defaultdict(collections.Counter)
    differing = collections.Counter()
    comparable = collections.defaultdict(collections.Counter)
    triangulate._tally_disputes(a, b, firm, tally, printed, differing, comparable)
    scope = triangulate.DISPUTE_SCOPES[0]
    done = triangulate.disputed_places(tally, printed, differing, top=TOP_PLACES,
                                       comparable=comparable)
    return [{"place": row["place"], "pairs": row["pairs"],
             "compared": row.get("pairs_naming_it_that_compare_a_place", 0),
             "rate": row.get("dispute_rate_pct")}
            for row in done[scope]["most_named"]]


def _record(rec) -> List[object]:
    side = pairbook.side(rec, link_all.CROSSREF_CONFIG)
    out = []
    for key in FIELDS:
        if key == "statement":
            out.append(grid.says(side.statement_parts))
        elif key == "link":
            out.append(grid.link(side.link, ""))
        else:
            out.append(grid.text(getattr(side, key)))
    return out


def build(paths: Optional[Paths] = None, verbose: bool = False,
          only: Sequence[str] = ()) -> Dict[str, object]:
    """Everything the page shows, for every pair of the fifteen sources."""
    paths = paths or Paths()
    with open(os.path.join(paths.root, "analysis", "triangulate_stats.json"),
              encoding="utf8") as handle:
        tri = json.load(handle)["linked_pairs_all_against_all"]
    with open(os.path.join(paths.root, "analysis", "link_all_stats.json"),
              encoding="utf8") as handle:
        linkage_stats = json.load(handle)["linkages"]
    corpus = corpus_module.Corpus(paths, verbose=verbose)
    configured = {(link.left, link.right): link.name for link in link_all.linkages()}
    names = source_names()
    out: Dict[str, Dict[str, object]] = {}
    examples: List[List[object]] = []
    for a, b in itertools.combinations(names, 2):
        key = f"{a}__{b}"
        if only and key not in only:
            continue
        stats = tri.get(key) or tri.get(f"{b}__{a}")
        pairs, linkage = _pairs_for(a, b, corpus, paths, configured)
        firm = [(l, r) for l, r in pairs
                if keys.compared_fields(l, r, link_all.CROSSREF_CONFIG)]
        rests = collections.Counter(
            "+".join(sorted(keys.compared_fields(l, r, link_all.CROSSREF_CONFIG)))
            for l, r in pairs)
        entry: Dict[str, object] = {
            "stats": stats, "linkage": linkage,
            "linkage_stats": ({k: v for k, v in linkage_stats[linkage].items()
                               if isinstance(v, (int, float))}
                              if linkage in linkage_stats else None),
            "places": _places(a, b, firm),
            "rests_on": dict(rests.most_common()),
            "formed_here": len(pairs),
        }
        # The examples: firm pairs whose death places differ first, then the
        # rest, each kept in the order the pairs were formed.
        ranked = sorted(
            range(len(firm)),
            key=lambda i: (0 if link_all.death_comparison([firm[i]])["places_differ"]
                           else 1, i))[:EXAMPLES]
        entry["examples"] = len(ranked)
        for n, i in enumerate(ranked, start=1):
            l, r = firm[i]
            fields = sorted(keys.compared_fields(l, r, link_all.CROSSREF_CONFIG))
            differ = link_all.death_comparison([(l, r)])["places_differ"]
            examples.append([str(n), key, ["F", ",".join(fields)],
                             "d" if differ else "s", short(a), short(b)]
                            + _record(l) + _record(r))
        out[key] = entry
        if verbose:
            print(f"{key}: {len(pairs):,} pairs ({'pair file' if linkage else 'in memory'}), "
                  f"{len(firm):,} firm, {len(entry['places'])} places, "
                  f"{len(ranked)} examples")
    return {"pairs": out, "examples": examples}


def _columns() -> List[grid.Column]:
    cols = [grid.Column("number", "row", ' data-i18n="sp_col_example"', "example"),
            grid.Column("fpair", attr="fpair"),
            grid.Column("rests", "match", ' data-i18n="sp_col_rests"',
                        "fields both state besides the name"),
            grid.Column("fdiff", attr="fdiff"),
            grid.Column("aname", attr="aname"), grid.Column("bname", attr="bname")]
    groups = {"name": "a", "father": "a", "birth_year": "a", "birth_place": "a",
              "death_place": "a", "statement": "statements", "link": "refs",
              "record_id": "ids"}
    for side in ("a", "b"):
        for key in FIELDS:
            group = groups[key]
            if group == "a":
                group = side
            cols.append(grid.Column(
                f"{side}.{key}", group,
                f' data-paircol="{key}" data-source="{1 if side == "a" else 2}"',
                f"{i18n.PAIR_COLUMN_HEADINGS[i18n.DEFAULT].get(key, key)} "
                f"({1 if side == 'a' else 2})"))
    return cols


def render(data: Dict[str, object]) -> str:
    """The page."""
    columns = _columns()
    index = {col.id: c for c, col in enumerate(columns)}
    encoded = grid.encode(columns, [("examples", data["examples"])])
    encoded.update({
        "page": "compare", "name": "compare", "number": index["number"],
        "compare": [[index[f"a.{k}"], index[f"b.{k}"], "text", "", 1 if k == "death_place" else 0]
                    for k in ("name", "father", "birth_year", "birth_place", "death_place")],
        "cview": {"fields": [["pair_columns", k, index[f"a.{k}"], index[f"b.{k}"]]
                             for k in FIELDS],
                  "meta": [index["rests"]], "extra": [],
                  "sides": [["col", index["aname"]], ["col", index["bname"]]]},
        "groups": [["match", "grid_group_match", ""],
                   ["a", "sp_group_first", ""], ["b", "sp_group_second", ""],
                   ["statements", "grid_group_statements", ""],
                   ["refs", "grid_group_refs", ""], ["ids", "grid_group_ids", ""]],
        "view": "compare",
    })
    names = source_names()
    options = "".join(f'<option value="{n}">{html.escape(short(n))}</option>'
                      for n in names)
    sp = {"pairs": data["pairs"], "names": names,
          "short": {n: short(n) for n in names},
          "titles": {n: i18n.source_title(n) for n in names}}
    picks = f"""<div class="sp-picks">
<div class="ctl"><label for="sp-a" data-i18n="sp_source_1">{html.escape(i18n.t("sp_source_1"))}</label><select id="sp-a">{options}</select></div>
<button type="button" class="jrl-btn" id="sp-swap" data-i18n-title="sp_swap" title="{html.escape(i18n.t("sp_swap"), quote=True)}">&#8646;</button>
<div class="ctl"><label for="sp-b" data-i18n="sp_source_2">{html.escape(i18n.t("sp_source_2"))}</label><select id="sp-b">{options}</select></div>
<select class="rowfilter" id="f-fpair" data-attr="data-fpair" data-keep hidden aria-hidden="true"><option value=""></option>{''.join(f'<option value="{a}__{b}"></option>' for a, b in itertools.combinations(names, 2))}</select>
<div class="ctl"><label for="f-fdiff" data-i18n="sp_examples_label">{html.escape(i18n.t("sp_examples_label"))}</label>
<select class="rowfilter" id="f-fdiff" data-attr="data-fdiff"><option value="" data-i18n="sp_examples_all">{html.escape(i18n.t("sp_examples_all"))}</option><option value="d" data-i18n="sp_examples_differ">{html.escape(i18n.t("sp_examples_differ"))}</option><option value="s" data-i18n="sp_examples_same">{html.escape(i18n.t("sp_examples_same"))}</option></select></div>
</div>
<div id="sp-cards" class="sp-cards" aria-live="polite"></div>
<div id="sp-links" class="sp-links"></div>"""
    controls = picks + "\n" + grid.toolbar()
    places = (f'<section class="card" id="sp-places-card"><h2 data-i18n="sp_places_heading">'
              f'{html.escape(i18n.t("sp_places_heading"))}</h2>'
              f'<p class="quiet sp-pad" data-i18n="sp_places_note">{html.escape(i18n.t("sp_places_note"))}</p>'
              f'<div class="sp-two"><div id="sp-places"></div><div id="sp-rests"></div></div></section>')
    sections = places + grid.section("examples", "sp_examples_heading", "sp_examples_none",
                                     len(data["examples"]), columns)
    about = f"""<details class="terms">
{htmlkit.terms_summary()}
{htmlkit.terms_blocks(lambda code: i18n.t("terms_heading_page", code), lambda code: i18n.TERMS[code])}
{htmlkit.about_blocks()}
{htmlkit.sources_html()}
</details>"""
    title = f'<span data-i18n="sp_title">{html.escape(i18n.t("sp_title"))}</span>'
    sub = (f'<span data-i18n="sp_subtitle">{html.escape(i18n.t("sp_subtitle"))}</span> &middot; '
           f'<a href="index.html" data-i18n="grid_home">{html.escape(i18n.t("grid_home"))}</a>')
    extra = ("<script>var SP = " + json.dumps(sp, ensure_ascii=False).replace("<", "\\u003c")
             + ";</script>\n<script>" + SCRIPT + "</script>")
    return grid.page(title_key="sp_title", title_html=title, sub_html=sub, about=about,
                     controls_html=controls, sections_html=sections, data=encoded,
                     extra_script=extra, extra_style=STYLE)


STYLE = """
.sp-picks { display: flex; flex-wrap: wrap; gap: 10px 14px; align-items: flex-end;
       padding: 8px 12px; border: 1px solid var(--agreeline); border-radius: 8px;
       background: var(--agree); }
.sp-picks select { font-size: 14px; font-weight: 600; min-width: 12em; }
#sp-swap { font-size: 16px; padding: 3px 10px; }
.sp-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
       gap: 8px; }
.sp-card { background: var(--card); border: 1px solid var(--rule); border-radius: 8px;
       padding: 8px 12px; }
.sp-card .k { font-size: 10.5px; text-transform: uppercase; letter-spacing: .5px;
       color: var(--quiet); font-weight: 650; }
.sp-card .v { font-size: 22px; font-weight: 700; color: var(--ink);
       font-variant-numeric: tabular-nums; }
.sp-card .s { font-size: 12px; color: var(--quiet); }
.sp-links { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 13px; }
.sp-links .quiet { font-size: 13px; }
.sp-pad { margin: 0 14px 8px; }
.sp-two { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 14px;
       padding: 0 14px 8px; }
@media (max-width: 900px) { .sp-two { grid-template-columns: 1fr; } }
table.sp { border-collapse: collapse; font-size: 13px; width: 100%; }
table.sp th, table.sp td { border-bottom: 1px solid var(--rule); padding: 4px 8px;
       text-align: left; }
table.sp th { font-size: 10.5px; text-transform: uppercase; letter-spacing: .4px;
       color: var(--quiet); background: var(--head); }
table.sp td.n { text-align: right; font-variant-numeric: tabular-nums; }
.bar-in { display: inline-block; height: 8px; border-radius: 4px;
       background: var(--differline); vertical-align: middle; }
"""

#: The page's own script: the two drop-downs, the cards, the places, the
#: links.  Every number is the build's; this only chooses which to show.
SCRIPT = r"""
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var A = $("sp-a"), B = $("sp-b");
  var esc = function (s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  };
  var lang = function () { return document.documentElement.getAttribute("lang") || "en"; };
  var ui = function (k) {
    var b = I18N[lang()] || I18N.en;
    return (b.ui[k] !== undefined ? b.ui[k] : I18N.en.ui[k]) || k;
  };
  var num = function (n) { return n === null || n === undefined ? "—" : Number(n).toLocaleString(lang()); };
  // The stats files round a share to one decimal; every share is printed
  // with that one decimal, so that 5.0% does not stand beside 4.6% as "5%".
  var pct = function (n) {
    return n === null || n === undefined ? "—"
      : Number(n).toLocaleString(lang(), { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%";
  };
  var key = function () {
    var a = A.value, b = B.value;
    if (SP.names.indexOf(a) > SP.names.indexOf(b)) { var t = a; a = b; b = t; }
    return a + "__" + b;
  };
  var params = function () {
    try { return new URLSearchParams(location.search); } catch (e) { return null; }
  };
  var card = function (k, v, s) {
    return '<div class="sp-card"><div class="k">' + esc(ui(k)) + '</div><div class="v">'
         + v + '</div>' + (s ? '<div class="s">' + s + "</div>" : "") + "</div>";
  };
  var fieldNames = function (raw) {
    var b = I18N[lang()] || I18N.en;
    if (!raw) { return ui("sp_name_only"); }
    return raw.split("+").map(function (f) { return b.fields[f] || f.replace(/_/g, " "); }).join(", ");
  };
  var draw = function () {
    var cards = $("sp-cards"), links = $("sp-links");
    var places = $("sp-places"), rests = $("sp-rests");
    if (A.value === B.value) {
      cards.innerHTML = '<p class="quiet">' + esc(ui("sp_same_source")) + "</p>";
      links.innerHTML = ""; places.innerHTML = ""; rests.innerHTML = "";
      $("f-fpair").value = "-none-";
      window.GRID && window.GRID.run();
      return;
    }
    var k = key(), e = SP.pairs[k];
    $("f-fpair").value = k;
    // The example pairs are stored once per pair of sources, in the order of
    // the drop-downs' list; their column groups and headings are named after
    // the two sources rather than "source 1" and "source 2", which would be
    // the wrong way round whenever the reader picks them the other way.
    var sides = k.split("__");
    if (window.GRID) {
      window.GRID.data.groups.forEach(function (g) {
        if (g[0] === "a" || g[0] === "b") {
          g[1] = "grid_group_record"; g[2] = SP.short[sides[g[0] === "a" ? 0 : 1]];
        }
      });
      var heads = document.querySelectorAll("table.grid thead th[data-paircol]");
      for (var h = 0; h < heads.length; h++) {
        var was = heads[h].getAttribute("data-source");
        var side = heads[h].getAttribute("data-side") || was;
        heads[h].setAttribute("data-side", side);
        heads[h].setAttribute("data-source", SP.short[sides[side === "1" ? 0 : 1]]);
      }
      window.GRID.relabel();
    }
    try {
      var u = new URL(location.href);
      u.searchParams.set("a", A.value); u.searchParams.set("b", B.value);
      history.replaceState(history.state, "", u.href);
    } catch (err) { /* the address stays as it was */ }
    if (!e) { cards.innerHTML = '<p class="quiet">' + esc(ui("sp_not_built")) + "</p>"; return; }
    var s = e.stats || {}, f = s.firm || {}, l = e.linkage_stats;
    var out = card("sp_card_pairs", num(s.pairs), esc(ui(e.linkage ? "sp_formed_linkage" : "sp_formed_here")))
      + card("sp_card_firm", num(f.pairs), esc(ui("sp_card_firm_note")))
      + card("sp_card_places_differ", num(f.places_differ),
             esc(ui("sp_card_of").replace("{n}", num(f.places_comparable)).replace("{pct}", pct(f.places_differ_pct))))
      + card("sp_card_fates_differ", num(f.fates_differ),
             esc(ui("sp_card_of").replace("{n}", num(f.fates_comparable)).replace("{pct}", pct(f.fates_differ_pct))))
      + card("sp_card_all_places_differ", num(s.places_differ),
             esc(ui("sp_card_of").replace("{n}", num(s.places_comparable)).replace("{pct}", pct(s.places_differ_pct))));
    if (l) {
      // The linkage's own left and right, put in the order of the two
      // drop-downs: "romano__jms" has romano on the left, and the page may
      // show the Jasenovac list as source 1.
      var leftIsA = e.linkage.split("__")[0] === A.value;
      var first = leftIsA ? l.distinct_left_linked : l.distinct_right_linked;
      var second = leftIsA ? l.distinct_right_linked : l.distinct_left_linked;
      out += card("sp_card_distinct", num(first) + " / " + num(second),
                  esc(ui("sp_card_distinct_note")))
           + card("sp_card_via", num(l.links_via_alternative), esc(ui("sp_card_via_note")))
           + card("sp_card_part", num(l.links_via_name_part), "");
    }
    cards.innerHTML = out;
    var a = A.value, b = B.value;
    var ln = [];
    if (e.linkage) {
      ln.push('<a href="pairs_html/' + esc(e.linkage) + '.html">' + esc(ui("sp_link_full")) + "</a>");
    } else {
      ln.push('<span class="quiet">' + esc(ui("sp_no_full_page")) + "</span>");
    }
    ln.push('<a href="sources/' + esc(a) + '.html">' + esc(ui("sp_link_source").replace("{source}", SP.short[a])) + "</a>");
    ln.push('<a href="sources/' + esc(b) + '.html">' + esc(ui("sp_link_source").replace("{source}", SP.short[b])) + "</a>");
    ln.push('<a href="agreement.html">' + esc(ui("sp_link_agreement")) + "</a>");
    links.innerHTML = ln.join("");
    var rows = (e.places || []).map(function (p) {
      var w = Math.max(2, Math.round((p.rate || 0) * 0.8));
      return "<tr><td>" + esc(p.place) + '</td><td class="n">' + num(p.pairs) + '</td><td class="n">'
           + num(p.compared) + '</td><td class="n">' + pct(p.rate) + ' <span class="bar-in" style="width:' + w + 'px"></span></td></tr>';
    }).join("");
    places.innerHTML = rows ? '<table class="sp"><thead><tr><th>' + esc(ui("sp_th_place")) + "</th><th>"
      + esc(ui("sp_th_differ")) + "</th><th>" + esc(ui("sp_th_compared")) + "</th><th>"
      + esc(ui("sp_th_rate")) + "</th></tr></thead><tbody>" + rows + "</tbody></table>"
      : '<p class="quiet">' + esc(ui("sp_no_places")) + "</p>";
    var r = Object.keys(e.rests_on || {}).map(function (fk) {
      return "<tr><td>" + esc(fieldNames(fk)) + '</td><td class="n">' + num(e.rests_on[fk]) + "</td></tr>";
    }).join("");
    rests.innerHTML = '<table class="sp"><thead><tr><th>' + esc(ui("sp_th_rests")) + "</th><th>"
      + esc(ui("sp_th_pairs")) + "</th></tr></thead><tbody>" + r + "</tbody></table>";
  };
  var p = params();
  var pa = p && p.get("a"), pb = p && p.get("b");
  A.value = SP.names.indexOf(pa) !== -1 ? pa : "jms";
  B.value = SP.names.indexOf(pb) !== -1 ? pb : "mg64";
  A.addEventListener("change", draw);
  B.addEventListener("change", draw);
  $("sp-swap").addEventListener("click", function () {
    var t = A.value; A.value = B.value; B.value = t; draw();
  });
  var langBox = $("lang");
  if (langBox) { langBox.addEventListener("change", function () { window.setTimeout(draw, 60); }); }
  window.SP_DRAW = draw;
  draw();
})();
"""


def write(path: str, data: Dict[str, object], verbose: bool = False) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    text = render(data)
    with open(path, "w", encoding="utf8") as handle:
        handle.write(text)
    if verbose:
        print(f"wrote {path}: {len(data['pairs'])} pairs of sources, "
              f"{len(data['examples']):,} example pairs, {len(text) / 1e6:.1f} MB")
    manifest.record(
        path, kind=KIND, title=os.path.basename(path), rows=len(data["pairs"]),
        note="Any two of the fifteen sources side by side: the linked pairs, "
             "where their death places differ, the places most often named "
             "there, and example pairs record above record.")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").strip().splitlines()[0])
    ap.add_argument("--build", default=None, metavar="DIR")
    ap.add_argument("-o", "--out", required=True, metavar="FILE",
                    help="Where to write the page.  Required: it names people "
                         "who were killed and goes where its author chooses.")
    ap.add_argument("--pair", nargs="+", default=(), metavar="A__B",
                    help="Only these pairs of sources (for a quick look).")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    data = build(Paths(args.build), verbose=args.verbose, only=tuple(args.pair))
    write(args.out, data, verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
