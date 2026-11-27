#!/bin/sh
# Rebuild everything in the paper from nothing but the network and this code.
#
#   ./pipeline.sh                 acquire the fifteen sources, then analyze and draw
#   ./pipeline.sh --analyze-only  skip acquisition; use the build already present
#   ./pipeline.sh --acquire-only  fetch and parse the sources, then stop
#   ./pipeline.sh --build DIR     write everything under DIR instead
#   ./pipeline.sh --build=DIR     the same, spelled with an equals sign
#   ./pipeline.sh --reuse         skip derived stages nothing has changed under
#   ./pipeline.sh --force STAGE   recompute that stage anyway; "all" for all
#   ./pipeline.sh --clean         purge every derived artifact first, then run
#   ./pipeline.sh --yes           do not stop to confirm the purge
#   ./pipeline.sh --export        also build the reader's interfaces, opt-in
#   ./pipeline.sh --all           everything: analyze and draw, then the
#                                 orientation check, matchstats, the cross-
#                                 checks, the exports and the test suite (with --analyze-only, no
#                                 acquisition; about half an hour on 16 cores)
#
# The options may be given together and in any order.  A build root containing
# spaces works: every use of it below is quoted.
#
# The exports, and why they are opt-in
# ------------------------------------
# --export builds the browsing layer: one searchable browser per source, the
# person browser over every name in the study, a workbook and a page per
# linkage, the overview, the review tool, the agreement page and an index over
# the lot.  It is the half of this package meant for a reader who does not
# program, and none of it is used by the paper.
#
# It is not the default for two reasons.  It writes two gigabytes, which is
# more than the rest of the build together; and the pages name people who
# were killed, compiled out of fifteen lists whose rights are not this project's.
# Every module in export/ therefore refuses to guess where to put its output --
# most of them require an explicit -o with no default, and say in their help
# why.  A pipeline that produced them from a bare `./pipeline.sh` would undo
# that: it would compile the aggregate the paper deliberately does not
# distribute, unasked, as a side effect of reproducing a figure.  Asking for it
# is one flag, and the asking is the point.
#
# Reuse, and why it is off by default
# -----------------------------------
# Reuse is off by default.  With no flags at all this script recomputes
# everything, exactly as it did before the pipeline package existed, and that is
# what every verification gate in this project assumes.  --reuse opts in.
#
# That default is not caution for its own sake.  A cache fails by saying "reuse"
# where it should have said "recompute", and a stale number looks exactly like a
# fresh one.  This project has already been bitten by that shape of bug through
# an unrelated mechanism: four stale data-quality figures survived several gates
# because the manuscript's number checker matches a printed figure against any
# value anywhere in the build, so a stale figure that happens to coincide with
# some other statistic passes in silence.  Making a second stale-result
# mechanism the default would turn a rare accident into ordinary behavior.
#
# Under --reuse a stage is skipped only when pipeline/cache.py finds its inputs,
# its outputs AND the code digest all unchanged since it was recorded.  The code
# counts: the same bytes through different code give a different answer, and
# here that is the ordinary case rather than the exotic one.
#
# --clean removes every DERIVED artifact and no DOWNLOADED one.  It prints what
# it will remove with a total size and asks before doing it, unless --yes.  The
# downloads are spared not for tidiness but because they are hours of other
# people's bandwidth, they depend on other people's sites still serving the same
# bytes, and part of the corpus is now obtainable only from an archive snapshot.
# `./pipeline.sh --clean --analyze-only` is the full-scale test: everything that
# can be recomputed is thrown away and recomputed, and the numbers must come
# back identical.
#
# Where the output goes
# ---------------------
# Everything is written under the build root, which is resolved by
# analysis/paths.py in this order: the --build option, the JRL_BUILD
# environment variable, or <this directory>/../build.  Nothing is ever written
# inside the code tree; that is what makes "this repository ships no data"
# checkable by looking at the repository.
#
# This script resolves the root in exactly that order itself and then EXPORTS
# it as JRL_BUILD, so that both halves of the run agree about where the build
# is.  That is not a nicety.  The acquisition half passes explicit -o paths and
# the analysis half asks paths.py, so a root hardcoded here would mean that
# under JRL_BUILD the sources are written to one place and read from another:
# the acquisition appears to succeed, the analysis then runs on whatever stale
# build happens to be at ../build, and nothing on either side says so.
#
# What this is not
# ----------------
# It is not the only way to run the package and it is not required by it.  Each
# stage below is a module with its own docstring, its own options and its own
# report, and during development they are run one at a time.  This script
# exists so that a reader who wants the whole thing does not have to assemble
# the command list from thirty docstrings.
#
# Acquisition is the slow and fragile half: it fetches tens of thousands of web
# pages from five institutions, and any of them may be down, may have moved, or
# may rate-limit.  Each acquisition module is resumable and verifies what it
# fetched against a pinned SHA-256 where the source is a fixed file, so a
# failed run is re-run rather than restarted.  For that reason an acquisition
# stage that fails does NOT stop this script: the later sources are independent
# of it and there is no reason to lose them.  The analysis half is the opposite
# -- it is fast, offline and deterministic -- and there `set -e` applies.

set -eu

cd "$(dirname "$0")"

DO_ACQUIRE=yes
DO_ANALYZE=yes
B=""
REUSE=no
CLEAN=no
YES=no
EXPORT=no
DOWNSTREAM=no
FORCE=""

while [ $# -gt 0 ]; do
    case "$1" in
        --analyze-only) DO_ACQUIRE=no ;;
        --acquire-only) DO_ANALYZE=no ;;
        --build)        shift; [ $# -gt 0 ] || { echo "--build needs a directory" >&2; exit 64; }; B="$1" ;;
        --build=*)      B="${1#--build=}" ;;
        --reuse)        REUSE=yes ;;
        --clean)        CLEAN=yes ;;
        --yes)          YES=yes ;;
        --export)       EXPORT=yes ;;
        --all)          EXPORT=yes; DOWNSTREAM=yes ;;
        --force)        shift; [ $# -gt 0 ] || { echo "--force needs a stage name, or all" >&2; exit 64; }; FORCE="$FORCE $1" ;;
        --force=*)      FORCE="$FORCE ${1#--force=}" ;;
        -h|--help)      awk 'NR>1 && !/^#/{exit} NR>1{sub(/^# ?/,""); print}' "$0"; exit 0 ;;
        *)              echo "unknown option: $1" >&2; exit 64 ;;
    esac
    shift
done

# The same three-step resolution paths.py performs, done once and exported, so
# that the modules invoked below with an explicit -o and the modules that ask
# paths.py cannot disagree.  See the header.
[ -n "$B" ] || B="${JRL_BUILD:-../build}"
JRL_BUILD="$B"
export JRL_BUILD
echo "build root: $B"

# A source that cannot be fetched must not take the other fourteen with it.
try() {
    echo
    echo "=== $1 ==="
    shift
    "$@" || echo "(stage exited $? -- continuing; re-run this stage alone to finish it)"
}

# The same, for a stage the map in pipeline/stages.py knows by name, so that it
# can be skipped under --reuse and recorded after it runs.  Called as
#   derive <stage-name> <heading> <command...>
# The recording happens whether or not the command succeeded, which sounds wrong
# and is not: the record is a fingerprint of what is now on disk, so a stage
# that half-finished records what it half-wrote, and the next --reuse run sees
# outputs that do not match a complete run and recomputes.  Recording only on
# success would leave the half-written files with no record at all, which is the
# same as saying nothing about them.
derive() {
    name="$1"; heading="$2"; shift 2
    if [ "$REUSE" = yes ] && python3 -m pipeline.cache --is-current "$name"; then
        echo
        echo "=== $heading ==="
        echo "(reused)"
        return 0
    fi
    try "$heading" "$@"
    python3 -m pipeline.cache --record "$name" >/dev/null \
        || echo "(could not record $name for reuse -- it will be recomputed)"
}

# --force drops the reuse records for the named stages before anything runs, so
# that they are recomputed even under --reuse.  Doing it by deleting the record
# rather than by carrying a flag through every branch means there is one notion
# of "may this be reused" and not two.
if [ -n "$FORCE" ]; then
    # Unquoted on purpose: the accumulated names are to be split on spaces.
    # shellcheck disable=SC2086
    for stage in $FORCE; do
        python3 -m pipeline.cache --forget "$stage"
    done
fi

# --clean purges the derived half of the build before the run.  It is a separate
# module with its own allowlist, its own printed plan and its own confirmation;
# this script only decides when to invoke it.
if [ "$CLEAN" = yes ]; then
    echo
    echo "##### 0/2  purge the derived half of the build #####"
    if [ "$YES" = yes ]; then
        python3 -m pipeline.clean --delete --yes
    else
        python3 -m pipeline.clean --delete
    fi
fi

if [ "$DO_ACQUIRE" = yes ]; then

    echo "##### 1/2  acquire: the fifteen sources #####"

    # ---- the two principal lists ----------------------------------------
    try "jms      fetch   one HTML page per person" \
        python3 -m acquire.jms fetch
    derive jms.extract "jms      extract -> $B/jms/jms.json" \
        python3 -m acquire.jms extract

    try "mg64     download eight PDFs" \
        python3 -m acquire.mg64 download
    derive mg64.extract "mg64     extract  -> $B/mg64/lines/" \
        python3 -m acquire.mg64 extract
    derive mg64.parse "mg64     parse    -> $B/mg64/mg64.tsv" \
        python3 -m acquire.mg64 parse

    # ---- the eight cross-references --------------------------------------
    # Miletić has five stages of its own and its own driver.  It is a `try` and
    # not a `derive`, deliberately: the map knows those five stages separately,
    # and treating the driver as though it were one of them would let a run in
    # which segmentation succeeded and parsing failed be recorded as a complete
    # success.  To reuse them, run acquire/miletic/pipeline.sh directly, or ask
    # pipeline.cache about them by name.
    try "miletic  download, extract, segment, parse, validate" \
        ./acquire/miletic/pipeline.sh

    try "romano   download" \
        python3 -m acquire.crossref.romano.download -o "$B/crossref/romano/jr.pdf" -v
    derive romano.extract "romano   extract" \
        python3 -m acquire.crossref.romano.extract  -i "$B/crossref/romano/jr.pdf" \
                                                    -o "$B/crossref/romano/jr_persons.txt" -v
    derive romano.parse "romano   parse" \
        python3 -m acquire.crossref.romano.parse    -i "$B/crossref/romano/jr_persons.txt" \
                                                    -o "$B/crossref/romano/jr_parsed.json" -v

    try "cendo    download" \
        python3 -m acquire.crossref.svob.download -o "$B/crossref/svob/cendo.pdf" -v
    derive cendo.extract "cendo    extract" \
        python3 -m acquire.crossref.svob.extract  -i "$B/crossref/svob/cendo.pdf" \
                                                  -o "$B/crossref/svob/cendo.xlsx" \
                                                  -j "$B/crossref/svob/cendo.json" -v

    try "pizzuti  download" \
        python3 -m acquire.crossref.pizzuti.download  -o "$B/crossref/pizzuti/pages" -v
    derive pizzuti.extract "pizzuti  extract" \
        python3 -m acquire.crossref.pizzuti.extract   -d "$B/crossref/pizzuti/pages" \
                                                      -o "$B/crossref/pizzuti/ap.json" -v
    derive pizzuti.translate "pizzuti  translate" \
        python3 -m acquire.crossref.pizzuti.translate -i "$B/crossref/pizzuti/ap.json" \
                                                      -o "$B/crossref/pizzuti/ap_hr.json" -v

    try "auschwitz get_table" \
        python3 -m acquire.crossref.auschwitz.get_table \
            -o "$B/crossref/auschwitz/Auschwitz_Death_Certificates_1942-1943.xlsx" -v

    try "hbl      get_pages" \
        python3 -m acquire.crossref.lexicon.hbl_get_pages \
            -o "$B/crossref/lexicon/hbl/pages" -l "$B/crossref/lexicon/hbl/list.html" -v
    try "zbl      get_pages" \
        python3 -m acquire.crossref.lexicon.zbl_get_pages \
            -o "$B/crossref/lexicon/zbl/pages" -v

    # znaci.org has four stages of its own: fetch the pinned scans, extract a
    # page text from each, cut the pages into entries, then read a person out
    # of every entry.  Each writes under $B/znaci/ through analysis/paths.py,
    # so none of them takes an -o.  They must run in this order -- segment
    # reads what extract wrote and persons reads what segment wrote -- which is
    # why they are four `try` lines rather than one.
    try "znaci    download the pinned scans" \
        python3 -m acquire.znaci.download -v
    derive znaci.extract "znaci    extract  -> $B/znaci/text/" \
        python3 -m acquire.znaci.extract -v
    derive znaci.segment "znaci    segment  -> $B/znaci/entries/" \
        python3 -m acquire.znaci.segment -v
    derive znaci.persons "znaci    persons  -> $B/znaci/persons/" \
        python3 -m acquire.znaci.persons

    # ---- the five local memorial books -------------------------------------
    # One module per book, and each does both halves in one command: it
    # downloads the book's file(s) unless already present, refuses any whose
    # SHA-256 is not the pinned one, and reads the lists into
    # $B/crossref/<id>/<id>.json.  The map knows the halves as two stages
    # (<id>.download, <id>.parse); the command is run as the parse stage,
    # because that is the half with a recordable output -- under --reuse it is
    # skipped only when the downloaded file it reads is unchanged too, and a
    # missing or altered download makes it run again, fetch included.  Each is
    # written into the build through acquire/books.py, which reads JRL_BUILD,
    # so none of them takes an -o.
    derive tulekovic.parse "tulekovic download + parse -> $B/crossref/tulekovic/" \
        python3 -m acquire.booklists.tulekovic -v
    derive lukic.parse "lukic    download + parse -> $B/crossref/lukic/" \
        python3 -m acquire.booklists.lukic -v
    derive dizdarevic.parse "dizdarevic download + parse -> $B/crossref/dizdarevic/" \
        python3 -m acquire.booklists.dizdarevic -v
    derive baic.parse "baic     download + parse -> $B/crossref/baic/" \
        python3 -m acquire.booklists.baic -v
    derive miljkovic.parse "miljkovic download + parse -> $B/crossref/miljkovic/" \
        python3 -m acquire.booklists.miljkovic -v
fi

if [ "$DO_ANALYZE" = yes ]; then

    echo
    echo "##### 2/2  analyze and draw #####"

    # run_all runs the sixteen analyses in dependency order -- link_all first,
    # because it writes the pair files the rest read.  Do not replace it with a
    # loop over the directory: see its docstring for what that costs.
    #
    # This is the one stage where reuse is worth having: it is twenty minutes,
    # and it is what a person editing a figure or a table is waiting on.  It is
    # also the one where being wrong is worst, which is why it is skipped only
    # when the code digest, every input and every output are unchanged -- and
    # why the digest check below runs regardless, on whatever is on disk.
    #
    # Written out rather than run through `derive`, because `derive` swallows a
    # failure so that one unreachable website cannot cost the other fourteen.  That
    # is right for acquisition and wrong here: this half is offline and
    # deterministic, so a failure is a bug, and `set -e` must stop the run.
    echo
    echo "=== the sixteen analyses ==="
    if [ "$REUSE" = yes ] && python3 -m pipeline.cache --is-current analyze; then
        echo "(reused)"
    else
        python3 -m analysis.run_all -v
        python3 -m pipeline.cache --record analyze >/dev/null
    fi

    # Every stats file must carry the digest of the code now on disk.  This is
    # the check that catches a number left over from an earlier version of a
    # loader, which is otherwise indistinguishable from a fresh one.
    echo
    echo "=== digest check ==="
    python3 -m analysis.run_all --digest-check

    echo
    echo "=== the fifteen figures ==="
    # Into the paper's img/ only for the default build.  A run into another
    # build root would otherwise redraw the paper's figures from that build's
    # numbers, so anywhere else they are drawn beside their sidecars in the
    # build.
    if [ "$B" = "../build" ]; then
        python3 -m figures.make_all
    else
        python3 -m figures.make_all --img "$B/reports/figures"
    fi
fi

if [ "$DOWNSTREAM" = yes ]; then
    # The two checks that read the published build rather than feeding the
    # paper directly.  The orientation check re-runs the study with the
    # principal list on the left of every cross-reference linkage, in a
    # scratch build beside this one (orientation/scratch_build.py: its inputs
    # are symlinks to this build's, its analysis/ its own), and writes
    # ../orientation/.  matchstats writes the death-place relations of every
    # linkage under both orientations to ../matchstats/.
    R_BUILD="${B%/}_reversed"
    echo
    echo "##### the orientation check -> $R_BUILD, ../orientation #####"
    python3 -m orientation.scratch_build "$B" "$R_BUILD"
    python3 -m orientation.reversed_run link_all --build "$R_BUILD"
    python3 -m orientation.reversed_run run_all  --build "$R_BUILD"
    python3 -m orientation.compare "$B" "$R_BUILD"
    echo
    echo "##### matchstats -> ../matchstats #####"
    python3 -m matchstats.compute --published "$B" --reversed "$R_BUILD"
    python3 -m matchstats.report
    echo
    echo "##### cross-checks (other methods, same pairs) -> ../crosschecks #####"
    python3 -m crosschecks.run --build "$B"
    python3 -m crosschecks.report
fi

if [ "$EXPORT" = yes ]; then

    E="$B/exports"
    echo
    echo "##### the reader's interfaces -> $E #####"
    echo "(asked for with --export; see the header for why it is not the default)"
    mkdir -p "$E"

    # `try` and not `derive`: none of these is a stage the map in
    # pipeline/stages.py knows, on purpose -- they are outside the build the
    # paper is checked against -- so there is no reuse record to keep, and one
    # exporter failing must not cost the others.
    try "sources  one browser per source" \
        python3 -m export.source_browser  -d "$E/sources" -v
    try "people   the person browser" \
        python3 -m export.person_browser  -d "$E/people" -v
    # Before the pair workbooks and pages, which read it: the principal
    # linkage's birth-year and Fellegi--Sunter sidecar (export.variants.load
    # refuses a stale one).  Without it a --export build writes its pages
    # without the variant columns.
    try "variants the principal linkage's sidecar" \
        python3 -m export.variants        --linkage jms__mg64 -v
    try "pairs    one workbook per linkage" \
        python3 -m export.pair_workbook   -d "$E/pairs" -v
    try "pairs    the same rows as pages" \
        python3 -m export.pair_page       -d "$E/pairs_html" -v
    try "cases    the worklist workbook" \
        python3 -m export.workbook        -o "$E/cases.xlsx" -v
    try "cases    the overview page" \
        python3 -m export.overview        -o "$E/overview.html" -v
    try "cases    the review tool" \
        python3 -m export.review_tool     -o "$E/review.html" -v
    # The other linkages (twenty-six), one review page each, into their own folder.
    # Separate from review.html on purpose: that file is the principal
    # linkage and is the one to send someone who asked for "the cases", and
    # the others are larger and answer a different question.
    try "cases    a review page per linkage" \
        python3 -m export.review_tool     -o "$E/review_linkages" --linkage ALL -v
    try "checked  the pairs an independent source can check" \
        python3 -m export.checked         -o "$E/checked/checked.xlsx" -v
    try "compare  any two sources side by side" \
        python3 -m export.source_pair     -o "$E/compare.html" -v
    try "sources  do they agree with each other" \
        python3 -m export.agreement_page  -o "$E/agreement.html" -v

    # Last, and only after everything above has written its exports.json
    # sidecar: this is the page that opens the rest, and it is also the check
    # that they came from one build rather than several.
    try "index    one page over the folder" \
        python3 -m export.index_page      -d "$E" -v

    echo
    echo "Open $E/index.html.  It warns if the folder mixes builds."
fi

if [ "$DOWNSTREAM" = yes ]; then
    echo
    echo "##### the test suite #####"
    python3 -m pytest -q tests
fi

echo
echo "Done.  Reports and stats: $B/analysis/   Figures: ../paper2/img/"
if [ "$EXPORT" = yes ]; then
    echo "Exports: $E/   (index.html opens them)"
else
    echo "The exports are not built here unless --export is given, because they"
    echo "are for a reader rather than for the paper.  Either add --export, or"
    echo "run them one at a time -- see the README:"
    echo "    python3 -m export.source_browser -d sources/ -v   # one per source"
    echo "    python3 -m export.person_browser -d people/  -v   # look a person up"
    echo "    python3 -m export.pair_workbook  -d pairs/   -v   # one per linkage"
    echo "    python3 -m export.pair_page      -d pairs/   -v   # ... as pages"
    echo "    python3 -m export.workbook    -o cases.xlsx -v    # + cases.html beside it"
    echo "    python3 -m export.overview    -o overview.html -v"
    echo "    python3 -m export.review_tool -o review.html -v"
    echo "    python3 -m export.source_pair -o compare.html -v"
    echo "    python3 -m export.agreement_page -o agreement.html -v"
    echo "    python3 -m export.postgres    -o pgload/ -v       # three tables + a loader"
    echo "    python3 -m export.index_page  -d .    -v          # the page that opens them"
fi
echo "The page exporters also write a scans/ folder beside themselves, holding"
echo "the cited pages of whichever scans this build downloaded.  Send it with"
echo "the file: the links written into the file point into it."
