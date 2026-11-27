#!/bin/sh
# Rebuild the Miletic corpus from nothing but the network and this repository.
#
#   ./pipeline.sh                 fetch if absent, then run every stage
#   ./pipeline.sh --archive       fetch from web.archive.org instead of znaci.org
#   ./pipeline.sh --refetch       re-download even if build/pdf already has the files
#   ./pipeline.sh --book knjiga3  restrict every stage to one volume
#
# Stages 2-6 are pure functions of the files in build/pdf, so the output is
# byte-identical on a re-run.  Stage 1 is the only one that touches the network;
# it verifies each download against the SHA-256 pinned in acquire/books.py and
# records what it actually fetched in build/manifest.json.
#
# Stages 1-5 report their own problems but do not stop the run; the exit status
# is validate's, which is what decides whether the corpus is sound.
#
# Stage 5 reads only volume III, which is the volume the name index is printed
# in, and is skipped when --book restricts the run to one of the other two.

set -eu

# run from code/, so that `python3 -m acquire.miletic.<stage>` resolves
cd "$(dirname "$0")/../.."

DL_ARGS=""
STAGE_ARGS=""
REGISTER_ARGS=""
WANT_REGISTER=1
while [ $# -gt 0 ]; do
    case "$1" in
        --archive)  DL_ARGS="$DL_ARGS -a" ;;
        --refetch)  DL_ARGS="$DL_ARGS -w" ;;
        --book)     [ $# -ge 2 ] || { echo "--book needs a volume id" >&2; exit 64; }
                    shift; DL_ARGS="$DL_ARGS -b $1"; STAGE_ARGS="$STAGE_ARGS -b $1"
                    [ "$1" = knjiga3 ] || WANT_REGISTER=0 ;;
        -v|--verbose) DL_ARGS="$DL_ARGS -v"; STAGE_ARGS="$STAGE_ARGS -v"
                    REGISTER_ARGS="$REGISTER_ARGS -v" ;;
        -h|--help)  awk 'NR>1 && !/^#/{exit} NR>1{sub(/^# ?/,""); print}' "$0"; exit 0 ;;
        *)          echo "unknown option: $1" >&2; exit 64 ;;
    esac
    shift
done

run() {
    echo
    echo "=== $1 ==="
    shift
    # a stage that reports a problem must not stop the run: the later stages
    # still produce their reports, and validate is what decides pass/fail
    "$@" || echo "(stage exited $?)"
}

run "1/6  download        znaci.org -> build/pdf, build/toc" \
    python3 -m acquire.miletic.download $DL_ARGS
run "2/6  extract         pdftotext -layout -> build/text" \
    python3 -m acquire.miletic.extract $STAGE_ARGS
run "3/6  segment_docs    -> build/miletic/<book>/documents/*.txt" \
    python3 -m acquire.miletic.segment_docs $STAGE_ARGS
run "4/6  parse_tables    -> build/exports/persons.csv" \
    python3 -m acquire.miletic.parse_tables $STAGE_ARGS
if [ "$WANT_REGISTER" = 1 ]; then
    run "5/6  register        -> build/miletic/knjiga3/register.csv" \
        python3 -m acquire.miletic.register $REGISTER_ARGS
else
    echo
    echo "=== 5/6  register        skipped (printed in volume III only) ==="
fi

echo
echo "=== 6/6  validate ==="
exec python3 -m acquire.miletic.validate
