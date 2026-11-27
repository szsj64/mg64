# mg64 — reference manual

The full reference for the code behind the paper *Linking the Jasenovac list,
the 1964 Yugoslav register, and some further data sources*. The short
introduction is the repository's [README](../README.md).

This repository contains **the pipeline and not its output**. It acquires fifteen
public sources, loads them into one record schema, links any configured pair of
them, and writes sixteen audit reports plus fifteen figures, thirteen of which the paper prints.
Running it produces the case workbook; no compiled register of named dead
people is hosted here. The reasoning is in the paper's *Responsible use* section, and it is not a formality — an aggregation is a different
artifact from its parts, and the permissions question belongs with the
institutions that publish the sources.

### One qualification to that, stated rather than glossed over

"The pipeline and not its output" is true of the build. It is **not** literally
true of every byte in the repository, and the exception should be read here
rather than discovered.

Real names of real victims appear in this repository in four kinds of place.
The test fixtures and comments otherwise use invented names; what remains is
what could not be invented without losing the point.

* **The people the paper itself names.** Where the paper discusses a person by
  name -- the Ražokrak family, Jakob Atijas, Mirko Breyer, Tina Morpurgo, Josip
  Stern and the others in its case table -- a test or comment
  that checks the code's handling of that case uses the same name, so that the
  code can be checked against the paper and the paper against the source.
* **Entries quoted in tests that reproduce a reported fault.** A test that
  must match a line as the source prints it quotes that line, such as the
  register's "Babić (Marijan) Milan" behind a viewer link that found nothing
  (`tests/test_pdfview.py`).
* **Fragments of printed entries used as parser examples.** A single given name
  or an initial and a given name (`M. Santo`, whose given name was being filed
  as the initial `M.`; `linkkit/tables_names.py`, `tests/test_names.py`), quoted
  because the parser's behavior on exactly that string is what is being fixed.
* **The Romano parser's corrections** (`acquire/crossref/romano/parse.py`).
  More than a hundred corrections are keyed by the printed name -- an occupation,
  a death place, a death year or the manner of death that the source's
  free-text entry states but its layout hides from a general rule. These are
  the one machine-readable list of names in the repository. They cannot be
  replaced with invented names, because each must match the printed text it
  corrects.

Three things bound this, and they are why it was judged acceptable rather than
merely convenient.

* **Every such name is already published**, by the institution cited beside it
  or in the paper. Nothing here discloses a name that was not already a matter
  of public record.
* **They are examples and corrections, not a register.** The Romano corrections
  hold only the field each one fixes, as the source prints it; nothing else
  about a person is collected anywhere, and no file in this repository can be
  loaded as data about people. That is the distinction the *Responsible use*
  argument turns on, and it is preserved.
* **Nothing is said about any of them that its source does not say.** A comment
  reports what a source states and what the code does with it. None asserts
  that a source is mistaken about a person; the restriction below is not
  suspended in prose.

## The one restriction that governs the whole design

**The pipeline reports that two sources say different things. It never records
that either of them is mistaken.**

This is enforced in the code, not asserted in a comment. There is no field in
the record schema in which a source can be marked right or wrong; the analysis
that examines differences (`analysis/adjudicate.py`) asks only how securely the
person is identified; and the export layer's vocabulary is a closed literal
list containing no term of correctness (`export/casebook.py`, `VERDICTS` and
`NEUTRAL_PHRASES`). Anyone extending this package is asked to keep that
property. It is the reason the work can exist at all.

## Quick start

```bash
pip install -r requirements.txt      # plus poppler-utils for `pdftotext`
./pipeline.sh                        # acquire everything, then analyze and draw
```

Acquisition fetches tens of thousands of pages from the sites that publish the
fifteen sources, and from a web archive, and takes hours. If you already have
a build:

```bash
./pipeline.sh --analyze-only
```

Everything is written under the **build root**, never inside this repository.
It is resolved by `analysis/paths.py` in this order: the `--build` option, the
`JRL_BUILD` environment variable, or `../build` relative to this directory.

### The reader's interfaces

```bash
./pipeline.sh --analyze-only --export   # ... and build the browsing layer too
```

`--export` adds one searchable browser per source, the person browser over every
name in the study, a workbook and a page per linkage, the overview, the review
tool, a review page for each of the other linkages (`review_linkages/`), the
agreement page, and an `index.html` over the lot. It is the half of
this package meant for somebody who does not program, and the paper uses none of
it.

**It is opt-in and not the default**, for two reasons. It writes two gigabytes,
more than the rest of the build together. And the pages name people
who were killed, compiled out of fifteen sources whose rights are not this project's,
which is why almost every module in `export/` refuses to guess an output path.
Producing that aggregate unasked, as a side effect of reproducing a figure,
would undo the decision the whole release rests on. Asking for it is one flag,
and the asking is the point.

### Everything at once, and the three checks beside the paper

```bash
./pipeline.sh --analyze-only --all      # about half an hour on 16 cores
```

`--all` is `--export` plus three checks that read the published build, plus the
test suite:

* **the orientation check** -- the whole study re-run with the principal list on
  the left of every cross-reference linkage, in a scratch build beside the
  real one (`<build>_reversed`, made by `python3 -m orientation.scratch_build`:
  its inputs are symlinks to the real build's, its `analysis/` its own). The
  comparison is written to `../orientation/`. Orientation is a named setting,
  `JRL_ORIENTATION=published|reversed` (`analysis.link_all.orientation`),
  recorded in every stats file's provenance; an analysis refuses a build linked
  the other way round, and a reversed linkage is never written into the real
  build;
* **matchstats** -- the death-place relations of every linkage under both
  orientations, `python3 -m matchstats.compute` and `.report`, written to
  `../matchstats/`;
* **the cross-checks** -- four other methods asked what they make of the
  published principal linkage, `python3 -m crosschecks.run` and `.report`,
  written to `../crosschecks/` (none forms, removes or changes a published
  pair, and none is in the paper): the Fellegi--Sunter cross-check with the
  name's frequency as prior odds (A1), family linkage (A2), one-to-one
  assignment (A3), and the OCR differences learned from Miletić's own name
  index (A4). A fifth, (A5), draws a stratified sample of the principal pairs
  for hand labeling and scores the labels, `python3 -m crosschecks.sample` and
  `.sample_score`; `--all` does not run it.

Two more settings, neither of which changes a result:

* `JRL_WORKERS` -- how many processes form independent linkages, sensitivity
  variants and Fellegi--Sunter fits at once (default 4; `1` runs serially, in
  one process). `analysis/parallel.py`: results are assembled in the order the
  jobs were given, so a parallel build equals a serial one, byte for byte;
* `SOURCE_DATE_EPOCH` -- the creation date stamped into the workbooks (default
  1980-01-01, the zip format's "no date"), so that two builds from the same
  rows write the same bytes.

`tools/equivalence.py` compares a build with a saved snapshot of an earlier one
-- every statistic, every pair, the figures, every export file -- and is how
a refactoring is shown to change no result.

### Reusing what has already been computed, and throwing it away

```bash
./pipeline.sh --reuse                  # skip stages nothing has changed under
./pipeline.sh --reuse --force analyze  # ... except that one
./pipeline.sh --clean --analyze-only   # purge, then recompute from the downloads
python3 -m pipeline.stages --sizes     # the map: what is derived, what it costs
python3 -m pipeline.cache  --status    # what could be reused, and why the rest not
python3 -m pipeline.clean              # what a purge would remove; removes nothing
```

**Reuse is off by default.** With no flags the pipeline recomputes everything,
which is what every verification gate in this project assumes. `--reuse` opts
in. The reason for that default is worth stating, because it is a decision and
not an oversight: a cache fails by saying "reuse" where it should have said
"recompute", and a stale number is indistinguishable from a fresh one. This
project has already been bitten by that shape of bug through an unrelated
mechanism — four stale figures survived several gates because the manuscript's
number checker matches a printed figure against any value anywhere in the build,
so a stale one that coincides with some other statistic passes in silence.
Making a second stale-result mechanism the default would turn a rare accident
into ordinary behavior.

Under `--reuse` a stage is skipped only when its **inputs, its outputs and the
code digest** are all unchanged since it was recorded. The code counts: the same
bytes through different code give a different answer. The digest is the coarse
one from `analysis.runner.code_digest`, so a comment added anywhere in
`sources/` invalidates everything downstream of it — the safe direction, and
deliberate.

`--clean` removes every **derived** artifact and no **downloaded** one, from an
explicit allowlist of what each stage writes, printing the list and a total size
and asking before it acts. Three things it will not touch, each of which a
plausible implementation destroys: the downloaded scans, which are hours of
other people's bandwidth and partly obtainable now only from an archive
snapshot; files in the build that no stage claims, such as those the
manuscript's number checker leaves in `build/reports/`; and symbolic links,
which on a working machine stand in for stages run in another repository, so
that removing the link would leave the build dead and no re-download would
bring it back. Nothing reached *through* a link is touched either: a path with
a link in any component below the build root (`crossref/` a link, the parsed
file behind it a plain file) is somebody else's file, and is left alone. And a
derived artifact whose download is not complete on disk is spared, because
nothing here could compute it again: on the machine this was written on that
is `jms/jms.json` and `crossref/pizzuti/ap.json`.

`pipeline/` sits **outside** the hashed packages, so editing how the build is
driven never changes the digest and never invalidates a published number. That
is also why the caching is here rather than in `analysis/runner.py`: there,
every edit to the scheduler would have cost a twenty-minute re-run of the thing
being scheduled.

## Layout

Twelve directories. The first five are the pipeline itself and the dependency
runs strictly downward; `figures/` sits outside the chain and reads nothing but
what `analysis/` writes; `pipeline/` sits above the chain and only decides what
is run and what is kept; `orientation/`, `matchstats/` and `crosschecks/` read
finished builds and write beside them (see `--all` above); `tools/` compares one build with
another; `tests/` sits outside the digest, and most of it reads no build at all
— the few modules that do skip when there is none.

| directory   | what is in it | how many |
|-------------|---------------|----------|
| `acquire/`  | fetch and cache each source once; nothing here is re-run by an analysis | 15 sources, 46 registered rosters |
| `sources/`  | one loader per source, each emitting the same record | 15 sources, 7 modules |
| `linkkit/`  | the comparison, written once and used everywhere | 30 modules |
| `analysis/` | the linkages and the audits of them; every number in the paper | 16 analyses |
| `export/`   | the artifacts for a historian rather than for a machine | 11 + an index over them |
| `figures/`  | the figures, drawn from the stats files only | 14 + driver + shared helpers |
| `pipeline/` | the map of the build, the reuse record, and the purge | 50 stages, 3 modules |
| `orientation/` | the study re-run the other way round, and the comparison | 3 modules |
| `matchstats/` | death-place relations of every linkage, both orientations | 2 modules |
| `crosschecks/` | other methods over the published pairs, outside the paper | 5 checks, 10 modules |
| `tools/`    | the equivalence check between two builds | 1 module |
| `tests/`    | the worked examples in the comments, made executable | 2,178 cases |

The tenth source is the largest of them and the only one assembled here out of
scans rather than received as data, so its acquisition is set out at length
before the layout is picked up again. `acquire/znaci/`
registers forty-six name rosters published on znaci.org — brigade rolls
and district memorial books, roughly 145,000 person entries by the reference
extraction's count, in 123 files — and
can fetch them, verify every SHA-256 against its pin, and lift the text layer
off all 18,793 pages into `build/znaci/text/`, each page traceable back to the
part of the scan it came from. Forty-four of the forty-six are then cut into
143,590 individual entries by a segmenter shared between them, the differences between
the books being expressed as data — a page range, a running head, the words on
this page that are headings rather than surnames, whether the printer set his
surnames in capitals or in title case, whether he hung his continuations or
indented his first lines, whether the compiler numbered his
entries or marked the deaths he could not name — rather than as forty-six
near-copies of one script.

The yields and agreement rates in the account below were measured when each
field was built, over the 143,590 segmented entries and against an
independent earlier extraction of the same scans, which is not
part of this repository; the current output's yields are these, over the
143,378 rows the stage writes to `build/znaci/persons/*.csv` (212 entries are
dropped as double captures of one person):

| field | rows stating it | % of 143,378 |
|-------|----------------:|-------------:|
| surname and given name | 140,466 | 98.0 |
| year of birth | 123,956 | 86.5 |
| place of birth | 119,181 | 83.1 |
| municipality | 66,871 | 46.6 |
| nationality | 53,847 | 37.6 |
| rank | 78,633 | 54.8 |
| fate | 64,192 | 44.8 |
| year of death | 72,861 | 50.8 |
| place of death | 18,030 | 12.6 |
| unit | 10,313 | 7.2 |

A fourth stage then reads ten fields out of each entry, one field at a time so
that each can be measured on its own. The printed name comes first, being the
field the linkage blocks on and the field whose errors are silent. It comes out,
surname and given name both, on 140,466 of the 143,378 rows. The cut itself is
`linkkit.tables.split_name`, used unchanged — the same function that reads
Miletić's rosters turns out to read all forty-four of these books, which is a
finding about how a name was printed in this literature rather than a
convenience. Only four things are declared per book, one of them keyed on the
script the registry already records rather than on a list of files; the other
three each name the one book they describe, because each is true of exactly one
of the forty-four. The fourth was found by testing rather than by writing:
roster 144 closes the surname with a comma and then runs the biography on in
the same sentence, so the shared rule read 15 complete names out of its 1,454
entries and the declaration reads 1,423. No
OCR error is corrected, deliberately: a repair keyed on one misreading of one
scan goes on firing after a re-scan, silently, and in the direction of
asserting names that are not on the page. Rows the stage is unsure of are kept
and flagged rather than dropped or guessed at, and the flags are worth
something — measured against an independent parse of the same scans, rows
carrying no flag agree 92.4% of the time and rows carrying one agree far less.

The year of birth is read next, being the strongest of the fields the
linkage counts as corroboration: two people of the same name in the same
district are common, two of the same name born in the same year are not. It
comes out 123,956 times, or 86.5%, and 92.8% of the years that can be compared
agree with the independent parse — 99.6% once the comparison is put on a key
that can carry it, which is explained below. More than half of them (56%) are not labeled by the
book at all but read off the shape of the entry — a life printed as a span, or
a pair of bare years in ascending order with nothing said about either — and
those rows say so, in the same flag vocabulary the Miletić parse uses for a
field it inferred rather than read, so that a linkage can be run on the stated
years alone and the difference measured. What makes reading an unlabeled year
safe is the refusal to read a labeled one: these books also print the year a
man joined and the year he died, and an entry that says which is which is
believed.

The place of birth is read third, and it is not looked for. Every one of these
books that prints one prints it immediately after the birth year, so the field
is read off the position the year has already settled rather than searched for,
which is what lets one rule serve three quite different typographies — a comma
list, a prepositional clause, and the bare Slovene column — and what bounds the
failure exactly: a book that states no year states no place. It comes out
119,181 times, or 83.1%, and 86.5% of the places that can be compared agree with
the independent parse, or 93.1% on the stricter key. Two columns are written rather than one, following a
convention the schema already carries: the place as the book printed it, in the
book's own alphabet and in whatever case its sentence put it in, and beside it
the same place made comparable. Making it comparable means transliterating it,
which merges nothing, and putting it back into the nominative where the book's
own grammar says the value is oblique, which is a statement about the word that
the book did not make and is therefore flagged — on 22,017 rows. The pair is
worth 10,435 agreements over reading the printed form alone, and the printed
column is kept beside it so that a later correction to the un-inflecting has
something to be checked against.

The municipality is read fourth, out of exactly the material the place cut
away, and it is the first field that could invent a fact rather than merely
miss one. These books name the settlement and then, in one of four
constructions, the larger unit it belongs to. Three of the four are safe
because the book has named the relation — a preposition, a bracket, a dash.
The fourth is the next cell of the comma list, which is where the field mostly
is and which holds a municipality only in books that print one; in the others
it holds whatever the book prints next, which may be a nationality, an
occupation, a patronymic, or a clause of prose. So the cell is believed only if
every word in it is set the way a place name is set — a rule about typography,
which survives a re-scan, rather than a list of the wrong values that happen to
have been seen. That guard costs the column 8,476 values and buys back only 88
agreements, and it lifts agreement from 93.7% to 97.3%: what it removed was
almost all wrong. The field comes out 66,871 times, or 46.6%, far less often
than the others because most of these books simply do not print it.

The nationality is read fifth, and it is the one field read off no position at
all. Every field before it is read from the position the field before it
settled, because a year or a place is any word of the right shape and a rule
looking in the wrong part of the entry would find one. A nationality is not:
the linkage already carries a closed vocabulary of some forty forms of it, so a
rule looking in the wrong place finds nothing rather than inventing a value,
and that is what licenses scanning the whole entry here and nowhere else. It is
also why this field survives where the chain breaks — one roster states a
nationality for 98.1% of its entries while stating a birth year for 95.8%. The
term is taken where it stands as a cell of its own, or last in a cell the
compositor did not close, but never in the middle of a phrase: the widest rule,
every word of the entry, takes 125 more values and among them reads a
description of an army as a statement about a man. The field comes out 53,847
times, or 37.6%, and 99.7% of the values that can be compared agree with the
independent parse, among the highest of the stage — which is what a closed vocabulary
buys. One column is written rather than two, unlike the fields above, because
the only conversion applied is a change of alphabet onto that closed list,
which asserts nothing there would be anything to check.

The rank is read sixth, on the same license and by the same scan. It is the
field these books state most freely — 78,633 times, or 54.8% — because a
brigade roll is organized by what each man did in the formation, and the
vocabulary that names it is small: twenty-odd heads, of which `borac`, plain
"fighter", is seven in ten. Three things had to be decided, and each was
measured with the rule on and off rather than argued. Where the rank stops: a
command head governs what it commands, so `komandir voda` and `zamjenik
komandira čete` are read whole, while a plain head takes nothing behind it,
because `borac 2. čete 3. bataljona` is a man followed by his unit and the unit
is not part of what he was called — reading the complement after command heads
only is worth 2,413 agreements. Which head wins when an entry states two: every
man in these rolls was a fighter, so `borac` is taken only where nothing more
particular is said, and a page that calls someone a fighter and a nurse is read
as naming the nurse. And whether to keep the qualifier the page prints:
`politički komesar` and `vodni delegat` are written out in full even though the
independent parse is itself of two minds about them, which costs 1.05 points of
agreement but keeps 603 further agreements and 2,304 further values. On the
strict key 94.4% of the comparable values agree. This column has no field in
`linkkit.schema` — Miletić's camp registers record no military rank — so the
vocabulary lives in the roster stage, outside the hashed packages, and
`sources/znaci.py` carries the value in `extra["rank"]`, as it carries the
serial number.

The fate is read seventh, on the same license a third time, because
these books state a fate as a verb out of a closed list — `poginuo`, `umro`,
`ubijen`, `streljan`, `zaklan`, `nestao`. It comes out 64,192 times, or 44.8%,
and 99.7% of the comparable values agree. Two decisions shaped it. The verb
forms are written out rather than stemmed: a bare `ubi-` stem gains 341
agreements over `ubij-`, and would win under the rule that judges a rule on
absolute agreements, except that it gains them by matching `ubica`, a murderer,
and `Ubićko`, a place — and issuing a man a death out of a place name is an
assertion about a person, which no agreement count outweighs. And inflection is
normalized where qualification is preserved: `poginula` and `poginuo` are one
fate in two genders, so they are recorded as one, whereas `vodni delegat` and
`delegat` are two ranks and are kept apart. That is not an inconsistency
between the two fields but the same rule applied to two different things;
keeping the feminine participles separate was measured and costs 964
agreements. One column again, and for a third reason: `linkkit.schema` does
have a `fate` field and the linkage does want a died/survived/unknown reading,
but `linkkit.fate.classify` already makes that reading, is tested where it
lives, and reads every lemma written here — including `nestao`, which it
correctly calls unknown rather than a death. Writing a second column would
freeze one function's output into a file it could later disagree with.

The one allowance any of the three scanned fields makes for the state of the
scans is made here. These are photographs of print, and a compositor who
letterspaced a word — or a recognizer that read a wide space inside one —
leaves the verb in two pieces: `стрељ али`, `pogi nuo`, `pod legao`. A token
that matches nothing may therefore be joined to the next one and tried again.
The tolerance is not new to the codebase; `linkkit.scnorm` already accepts
`ro đen` for the birth verb, and this is the same allowance for the same
reason. What makes it admissible is that it is structural rather than a list of
corrections: nothing in the code knows that `стрељ` is a damaged word, only that
a word break may fall inside a verb, and what the break leaves must still
complete one of the enumerated forms. A repair keyed on particular misreadings
would go on firing after a better scan; this one simply stops finding anything
to join. Two guards keep it from inventing. The joined string must still be an
enumerated form, so `ubi` + `jen` is read and `ubi` + `ca` is not, and the
murderer stays a murderer. And a fragment shorter than three letters is never
joined, because `u`, `je` and `na` are words far more often than they are half
a verb, and gluing `u` to `bio` would issue a man a death out of a preposition.
It reaches 1,185 entries the unbroken rule cannot, and on that extra reach —
the only honest way to score a fallback — it agrees with the independent parse
69 times out of 69 on the fate and 97 out of 97 on the year of death read off
it, against 91.2% for the ordinary arm. Ten readings changed rather than
appeared; all ten were read in full, all ten are in one book whose segmentation
runs several biographies into a single row, and in each the join recovers the
verb belonging to the entry's own name where the old reading had fallen through
to the next person's.

Two fields were measured and then refused, and the refusals are as much a
result as the readings. The occupation has no closed vocabulary —
`linkkit.tables.looks_like_occupation` is a documented catch-all that passes
every lower-case cell — so scanning for it takes 70.2% of entries at 62.0%
agreement, which is the direction that invents. Nor can it be read from a
position: asked where the trade actually stands, this corpus answers cells one
through seven with no dominant index. No vocabulary and no position is the
exact converse of the license that lets the other three be scanned, so nothing
is written, at a stated cost — the independent parse records an occupation for
37.7% of its entries. The unit was refused here too, on evidence that was later
re-examined and did not survive; what happened is set out below, because the
mistake is more useful than the field.

The year of death is read eighth, and it goes back on the chain,
because a year has no vocabulary to be asked — `1942` looks exactly like `1942`
whatever it means. So it is not searched for. It is read off one of three
positions something else has already settled: the second year of a printed life
span, the second year of an unlabeled pair the birth reader has already
identified as a life, or the first year standing after the verb that says the
person died. It comes out 72,861 times, or 50.8% (48.4% when it was measured), and 99.7% of the comparable
values agree. This gate is the clearest demonstration in the pipeline of why
the chain is worth keeping. The obvious alternative is to scan — take the last
war year in the entry that is not the birth year — and measured over the whole
corpus that rule looks far better: 78.3% of entries at 97.1% agreement, against
48.4% at 99.7%. It is a trap. A fallback has to be scored on the entries it
alone reaches, and ablated that way the scan agrees 78.1%, because the year a
man *joined* the movement is a war year too and `u NOB od 1942` is read as a
death. Looking the other way was measured as well: letting the verb take the
nearest year before it as well as after reaches 4,406 more entries and buys 70
more agreements, at 97.9% instead of 99.7%. Neither is written. The window is
the war, 1941 to 1945, and its cost is published rather than hidden: the
independent parse records 2,323 death years outside it, 3.0% of those it
states, a tail of survivors dying afterward that these combat and camp rolls
do not print. Rows dated from the bare pair are flagged `death_year_inferred`,
on the same principle as the birth year — a statement about provenance and not
about quality, since those rows in fact agree 100.0% against 99.5% for the rows
the book itself dated.

The place of death is read ninth, off that year, and its rule is the
narrowest of the ten on purpose. This is the field the project's central
question rests on — whether two lists put the same person in the same place —
so a wrong value here is not a blemish on a percentage but this pipeline putting
a named person somewhere their book never put them. Exactly one construction is
read: the cell standing behind a death year the span or the pair has already
settled. It comes out 18,030 times, or 12.6%, and 95.8% of the comparable values
agree, with 1.8% of the comparisons naming a place different from the
independent parse's; the rest of the disagreement is an abbreviation that parse
expanded, `Jas. Polje` against `Jasenovo Polje`, or an inflection
`scnorm.place_to_nominative` did not undo. One roster carries 16,543 of those
values, so the column is a property of the books that set a death place as the
last cell of a life line rather than of the corpus as a whole, and it is
reported that way. Four wider rules were built, measured and refused, and
together they are the clearest statement of where this parser draws its line.
The fate verb's clause, scanned for a preposition and guarded so that a value is
read only where every place-shaped phrase in the clause folds to one place,
reaches nearly twice as far; the guard is genuinely effective, taking the arm
from 67.0% to 75.2% and collapsing different-place errors from 3,399 to 996, and
the arm still agrees only 75.1% on the entries it alone reaches. Tightening it
to the preposition immediately after the verb — the obvious repair — is worse
at 64.7%, because what stands there is `u borbi`, `u napadu`, `u logoru` rather
than a place. Letting the verb-read death year anchor a place gives 49.5%,
because that year stands mid-sentence and what follows it is the rest of the
sentence. And reading past a preposition standing behind the death year reaches
458 more entries at 53.3%, of which 17.6% name a different place; dropping it
costs 130 agreements and avoids 43 assertions about where a person died, which
is the asymmetry rule deciding against the absolute-agreement rule it outranks.
Unlike the birth place this value is not un-inflected, because the construction
that would have put it in the locative is the one construction refused.

The unit is read tenth and last, and it is in this pipeline only because a
refusal was re-examined and did not survive. It is worth setting out plainly,
because the reasoning is more useful than the field. The unit was first measured
alongside the fate and set aside, on the finding that the independent parse's
units are bare Roman numerals and names like `Pristapske jedinice` that stand
nowhere in the entries — they are the roster's own section headings, carried
down onto the men printed beneath them — and that only 30.0% of that gold is a
cell of ours. The conclusion drawn was that the unit is a fact about the page's
structure and therefore the segmenter's field. But that measured the wrong
thing. The independent parse normalizes: where the book prints `I bataljon` it
records `I`, so asking whether `I` is a cell of ours could only ever answer no.
Asked instead whether the gold is recoverable from a cell, the corpus splits,
and both halves are real — one roster answers 98.6% and three answer between 0%
and 1%. The original conclusion holds for the books where the unit really is
only a heading, and there nothing is invented; it fails for the largest, where
refusing to read the unit was refusing to read what the book says. What is read
now is the narrow thing: a cell that is a unit and nothing else — an ordinal, a
word from a closed set of unit nouns, and the end of the cell. It comes out
10,313 times, or 7.2%, and 99.9% of the comparable values agree, the highest
figure in the stage; all six disagreements were read in full and none is this
rule inventing anything — four are entries where the book prints `2 bataljon`
and the independent parse recorded a bare `bataljon`, dropping the number. Three
guards keep it honest, and two of them exist because the unguarded rule was
measured and did fabricate. A Roman numeral must be upper case, because lower
case `i` is the commonest word in the language and `u NOB, i brigadi od 1943`
means "and in the brigade", which read as a numeral conjures a first brigade out
of a conjunction. The ordinal must be a separate token, because `Ibataljona` is
a damaged `bataljona`. And the cell must be the unit and stop there, because
`1 divizije gdje dočekuje kraj rata` names a division inside a sentence and a
sentence is not a field. As with the death place, one roster carries 10,303 of
the 10,313, and the column is reported as a property of the books that print the
battalion as a field of its own. The value written is the book's own words,
`I bataljon` and not `I`: stripping the noun to match the independent parse
would be an editorial act, and it is the `vodni delegat` decision a second time.

Each of those agreement figures is quoted twice, and the pair is the honest
report. Comparing this stage against an independent parse of the same scans
means finding, for a row here, the row over there that is the same person, and
the only handle both parses share is the name. But a name is not an identifier
in books like these: the same surname and given name recur through a single
brigade's roll many times over, and a sample of the disagreements showed that
most of them were two different men rather than two readings of one. So every
field is scored twice — once against every record on the other side, keyed on
the folded name, and once against only those names that occur exactly once
there, with the year of birth added to the handle wherever the year is not the
thing being scored. On that key the year, the place, the municipality, the
nationality, the rank, the fate, the year of death, the place of death and the
unit agree 99.6%, 93.1%, 97.3%, 99.7%, 94.4%, 99.7%, 99.7%, 95.8% and 99.9%;
the name itself cannot be
scored this way, being the handle rather than the thing held. The second reading is not a better parse; the code is
identical. It is the same output measured with an instrument that is not
saturated, and the gap between the two figures is a property of the books.

`sources/znaci.py` reads the result as the tenth source: 136,746 records out of
the 42 rosters that pass the selection rule. Of the 142,527 entries those
rosters hold, 2,880 name nobody and 2,901 more are names in fragments
(`sources.znaci.name_in_fragments`), and neither becomes a record. Which rosters a run reads is data rather than a
constant of the code — a default list, an override, and an `all` switch, all
three recorded in the run's provenance — and the default is a rule about a
book's schema rather than a yield target: a roster is read where at least a
tenth of its entries state something a link could be corroborated by. The rule
is recomputed over the build by `tests/test_znaci_source.py` and the run fails
if the typed list has drifted away from it.

What the source then does in a linkage is worth stating plainly. Against the
1964 register the rosters link 54,826 pairs over 14,170 distinct roster
records; against the Jasenovac Memorial Site list, 6,496 pairs over 4,419 list
records and 2,122 roster records (`jms__znaci`; the counts are
`analysis/link_all`'s, as of digest `ba8c6cce34ee9c2a`). Most of those pairs
rest on the name alone -- 46,097 of the 54,826 and 6,128 of the 6,496 -- and a
name alone never makes a pair checkable. These are lists of people who fought,
most of whom died in combat, and the module docstring explains at length why a
match against such a roll is not the same evidence as a match against a
register of civilians killed outside combat -- and why four of the reference
extraction's holdings, the three Miletić volumes among them, are deliberately
absent from the registry.

### `sources/` — one schema

Every loader emits the same record: name, surname, father's name, birth year,
birth place, birth municipality, death year, death place, fate, sex,
nationality, circumstances, and a per-source `extra` dictionary carrying
whatever else the source states — including the printed text the record was
read from, where such text exists. That uniformity is what makes a single
comparison library and a single set of analyses possible.

Three values are **composed** rather than read, and each says so rather than
hiding it. `sources/crossref.py` sets the Auschwitz `death_place` to the
constant `Auschwitz` (the certificate names no place; the register it belongs
to *is* the place). `sources/miletic.py` reconstructs the nominative of a
father's name printed in an oblique case, keeping the printed form beside it,
and sets a roster record's `death_place` to the camp named in the *document's*
title — one editorial heading, repeated for every person on the list, and so
not independent testimony about any of them. Where the title names no camp the
heading of the volume chapter is used instead, and where either names **more
than one** camp the field is left empty: 26 documents and 1,235 records, 25 of
them naming two camps and one naming three. The parser used
to keep whichever of them `linkkit/tables.CAMPS` listed first, which stated
of a named person, on the strength of a regular-expression ordering, that she
died at a particular place. Every name is kept in `extra["camps_named"]`, so
the document's own statement — a complex of camps — survives whole.
Volume III's `prilog-010` is the case that settles it: its title reads
*Jasenovac - Stara Gradiška* and its closing sentence exempts one man of the
42 from what the title asserts of the rest.

One value is **carried but labeled**. Twenty-one of the Miletić documents state
where a person last lived, 2,157 records in all, and `sources/miletic.py` puts
it in `extra` under `origin_place` — never in `birth_place`, because the columns
that produce it (*Odakle*, *Iz mjesta*, *Zadnji boravak*) ask where someone came
from and none of them asks where someone was born; merging the two would
manufacture agreement between a source stating a residence and a source stating
a birthplace. Beside it, `origin_place_source` says which of three routes the
value took. `column` means a captioned column stated it of this person (617
records). `prose` means the document sets its rows as sentences and this one
said *iz* and then a place (618 records: 189 in five documents that set the sentence as a row of its own,
54 of them in the trade column of volume I's Br. 103, and 429 in ten documents
that set it inside the name cell, chiefly volume II's Br. 277 and volume III's
Br. 248);
that is also person-level, but the preposition governs the genitive, so the
value is stored as printed — it reads *Zagreba* and the place is Zagreb — and
`origin_place_nom` is deliberately left empty rather than filled with a form
nothing on the page supports. `heading` means it was inherited from the locality
heading in force over the list (922, all in volume III's Prilog 12), which is one
string repeated for everyone printed under it and stands to the person exactly as
`death_place` stands to the document title. The label is set from a parser flag
and not by comparing the value with the heading, because a residence column may
of course print the very locality the heading names.

A heading fills the field only where the document demonstrably sections its list
by locality, and two facts about the document decide it. No test on the heading
*string* can: `looks_like_place` passes `KATOLICI II GRUPA`, and `cell_type`
rejects it but also rejects the real `BASTAJSKI BRĐANI` and `GORNJA VRIJESKA`.

The first is whether the table has a residence column of its own. Where it has
one, the question has already been answered row by row and the section headings
are grouping the list by something else — by religion and arrival batch in volume
I's Br. 48, whose `KATOLICI II GRUPA` had been recorded as a place 45 people came
from. That fires in exactly two documents and drops 52 values, every one a
religion heading, a family name, or OCR debris.

The second is whether the document has any locality heading at all. A line
standing alone in capitals is a heading to this parser, and a letterhead, an
addressee, a caption and a signature block are all lines standing alone in
capitals: Br. 188 gave 565 people a residence called `SPISAK`, the word printed
over the table, and Br. 224 gave 25 people `BANJA LUKA`, which is the dateline of
the police authority that wrote the letter and not where any of the 25 lived.
826 of the 1,253 values this route produced were of that kind. So the document
must show sections — more than one heading with rows of its own, none of them one
of the compositor's words for a document (`POPIS`, `SPISAK`, `OVLAŠĆENJE`). One
document in the corpus does: Prilog 12, whose 922 records stand under 35 distinct heading strings.
The cost is stated rather than hidden: a list divided into exactly one locality
would be refused, since nothing on the page distinguishes it from a caption.

All three are named in the parse-validation report, because a composed value
cannot appear in the source text and counting it as untraceable would report a
documented decision as a defect. The first two are excluded from the audit
entirely (`CONSTRUCTED` in `analysis/validate_parse.py`); the third is excluded
only from the check against the printed line (`PAGE_TEXT`), which is the
narrower exclusion and the right one, since the value is still a field a reader
can query against the document it came from.

**A repeat mark is not a value.** These lists set a word once and ditto it down
the column, and the scan renders the mark as `»j`, `>J`, `5»`, `i»`, `' „` and
about a dozen further one-offs that occur three or four times each — too rare
for `tables.ditto_vocabulary` to learn as repeat marks. A column is typed by
majority vote, so all of that debris was landing in whatever field the column
had been voted. The damage does not stop at the row: the resolver makes every
value it stores the thing the dittos below it inherit, so one mangled mark
fabricates a value for every row under it until the next heading. The fate
column has been guarded against this from the start; the nationality column had
not been, and every nationality in the corpus comes from one document (volume
III's Prilog 12, the Daruvar municipality's list of its own dead). Of its 439
values, **168 were scanning debris** and 23 more were two columns the scan had
run together (`Srbin ubijen`). `tables.read_nationality` now checks the cell
against the vocabulary `cell_type` votes the column with — one pattern for both
jobs, since two vocabularies for one field drift apart — and cuts a joined cell
in half, offering the remainder to the fate column if it is a fate word. A cell
the vocabulary refuses is **withdrawn, not resolved**: `5»` is almost certainly
the repeat mark for `Srbin`, but reading it that way would be the parser
guessing an ethnicity for a named person from a scanning artifact. Refusing it
is also what makes the genuine marks work, since the real word stays in force
and the dittos beneath inherit it: 18 values were withdrawn, 173 corrected, and
3 deaths with their dates recovered from the joined cells. What is left is 433
values in nine distinct forms, every one of them a nationality.

**A repeat mark can also stand for the column's caption.** Volume II's Br. 356,
a roster from which 3,162 records are parsed, prints `grupa IX.` in its first row and then, for
three thousand rows, a mark where the caption stood and the unit beside it:
`„ IX.`, `» V.`, `,, II.` The mark repeats the *label*, not the value, so it is
not a ditto in `ocr.is_ditto`'s sense — the value next to it is the row's own.
Where the scan resolved the two into separate cells `listparse._to_typed`
already dropped the mark; where it ran them into one cell the whole of it was
stored, and 239 records carried a work group of `„ E` or `» V` or `' „ IX`.
`tables.read_work_group` reads the caption as a *position*: whatever stands
before the unit is the label, and a mark or the debris one decays into occupies
that position just as the word does, so a re-scan that mangles the mark
differently still parses. The same column holds a second thing with no caption
at all — for about one row in ten the roster states what became of the man
(`V. (Likvidiran 5.XI.44.)`, `III. — Otpušten 30.IV.44`, `Otpušten` alone where
he had no unit) — and **310 records were storing that as the name of a labor
unit** while their `fate` stayed empty. The remainder of a split cell is
admitted as a fate only where `linkkit.fate`'s own vocabulary, the one every
analysis reads that field with, recognizes it; the column also holds trades
(`(Krojač)`), places (`St. Gradiška`), a dagger and a date, and debris, and none
of those is a fate. Result: the column goes from **478 distinct values to 34**,
every one a unit the roster prints, with 134 cells withdrawn and 614 corrected,
and the corpus fate count rises from 608 to 908 (913 in the current build)
with none of the previously read fates lost. Deliberately still unread, because each would mean guessing: the
dagger-and-date form (`IX.b. + 25.VII.1944`), and the outcomes whose spelling
`linkkit.fate` does not carry (`Odpušten`, `U bjekstvu`, `Spašen`, `Likv.`).

**A list set as prose dittoes with a word.** Volume II's Br. 277, a partisan
staff's report of 16 September 1943 on who from Srem was in which camp, sets one
numbered sentence per person rather than a table, so there is no column for a
repeat mark to stand in. Where the compositor would have set a mark he writes
*isto* — **the same** — and it stands for the whole sentence above:
`160. Jakovljević Petar, iz Jamene, oteran 8. 9. 1942. u Jasenovac.` and then
`161. Đukić Mitar, isto.` **Eighty-six of the document's 262 entries** are
written that way, and every one was exported with no residence, the word itself
filed as the father's name and refused there.
`listparse._SAME_AS_ABOVE` matches on where the word stands — last in the cell,
after the punctuation that closes the name — rather than on how the scan
rendered it, which is what declines volume III's Br. 188's debris cell `m H iStO`
while keeping the entry where the comma was scanned as a full stop. What is
inherited is the entry *directly* above, so the carry is reset on every row
including the ones that name no place; the word can then never reach past a
silent entry to one further up, and where the row above said nothing the record
is left without a residence and flagged, exactly as an unresolved surname ditto
is. Only the residence is read back, because the residence is the only half of
these sentences the parse reads when they are stated in full — where the person
was believed to be stays in `row_raw`, for the reasons `listparse._build_person`
gives. Result: **origin_place rose from 1,394 to 1,480** (2,157 in the current
build), all 86 resolved and none of them a value the page does not print beside
a name in the run; the inherited values are genitives like the stated ones, so
`origin_place_nom` is withheld from them too and stayed at 997 (1,539 now).

**How much of the printing did any of this recover?** Everything above is a
precision claim: the value in the record is really on the page it names. None of
it can see a row the segmenter never noticed, because such a row leaves nothing
behind to be wrong about. The one witness outside the parse is the *Registar
ličnih imena* printed at the end of volume III — the editor's own hand-made index
to all three books — which `acquire/miletic/register.py` recovers to **23,737
entries**, each a name and the printed pages it occurs on.
`analysis/validate_parse.register_recall` asks, for every one of them, whether a
record was parsed out of the page the index cites. 11,797 entries cite a page
that holds a roster record at all; the other 11,940 point into the editor's prose
or into the documents themselves, which the roster parser never claimed, and are
out of scope rather than missed. Of the 11,797, **8,591 were found on the cited
page and 162 elsewhere in the same document — a recall of 74.2%**. The index is
itself an OCR reading of a dense three-column layout, so the 1,288 entries whose
surname is on the cited page but whose given name disagrees are reported as their
own layer rather than averaged away: counting every one of them as a recovery
gives an upper bound of **85.11%**. Both bounds are printed and neither is
offered as the answer, because separating them needs the page images.

### `analysis/` — one command

```bash
python3 -m analysis.run_all -v              # the sixteen, in dependency order
python3 -m analysis.run_all --digest-check  # are they all from the same code?
python3 -m analysis.run_all --only verifiability adjudicate
```

Do not run the analyses by hand and do not replace `ORDER` with a directory
glob. Every output carries a `code_digest` — a SHA-256 over every file of
`analysis`, `linkkit` and `sources` plus `acquire/books.py`, and not only the
`.py` ones, because a data file that decides a number is as much part of the
code as a module is (see `analysis/runner.py` for the version of this that got
it wrong, and for why the rest of `acquire` is out of scope) — and the whole
value of that digest is that a set of outputs sharing one is known to have come
from one version of the code. Changing a loader and re-running "the analyses that obviously depend on
it" leaves a build in which most numbers were computed by code that no longer
exists, nothing complains, each number is individually correct, and the paper
quotes them side by side. `--digest-check` is the cheap check that catches it.

`figures/` is deliberately *not* hashed: it draws the stats files and computes
nothing that is quoted, so hashing it would make the digest move for edits that
cannot move a result. `figures.make_all` instead prints the digest recorded
inside the stats files it drew from, and warns if they disagree with each other
or with the code on disk. The figures were last drawn from stats files carrying
digest `ba8c6cce34ee9c2a`.

### `export/` — for a reader, not for the paper

```bash
python3 -m export.casebook    -v                  # count the cases, write nothing
python3 -m export.casebook --table cases.csv      # ... and write them flat
python3 -m export.workbook    -o cases.xlsx  -v   # one row per case, + cases.html
python3 -m export.pair_workbook -d pairs/ -v      # one workbook per linkage
python3 -m export.pair_page   -d pairs/ -v        # ... the same rows as pages
python3 -m export.person_browser -d people/ -v    # look one person up
python3 -m export.source_browser -d sources/ -v   # one browser per source
python3 -m export.overview    -o overview.html -v # every case, and how firm it is
python3 -m export.agreement_page -o agree.html -v # the fifteen sources against each other
python3 -m export.review_tool -o review.html -v   # one case at a time
python3 -m export.sourcelink                     # one worked address per source
python3 -m export.pagetext                       # which scans this build can show
python3 -m export.pagetext miletic-I 60          # print one scan page
python3 -m export.pdfview     -o scans/          # the page viewers, on their own
python3 -m export.postgres    -o pgload/ -v      # three tables, DDL + a loader
python3 -m export.index_page  -d release/ -v     # one page over a whole folder
```

The first line is the shortest route to the study's most asked-for number — how
many linked pairs the two lists describe differently — and the second turns that
number into a file. `--table` writes one row per case with both statements, both
citations and an empty verdict column; a `.tsv` extension gives tabs, anything
else commas. Every run also prints the same count as
`build/analysis/adjudicate_stats.json` last published, so a build whose linkage
and analyses have drifted apart says so on the spot rather than at the next full
check of the paper.

The casebook is built for the Jasenovac list against the 1964 register only.
`export.pair_workbook` covers the other twenty-six linkages as well: one `.xlsx`
per linkage, named for the same stem the pair files use (`zbl__jms.xlsx`), so a
workbook and its linkage cannot drift apart in naming. It keeps the case
workbook's shape — a "read first" sheet, a hidden vocabulary sheet, a sources
sheet — and adds three things the casebook has no place for. Every row carries
each side's death place as printed, whether that place is at the Jasenovac
sites, and what the two places are to each other, so a filter on one column
answers for any pair the question the casebook answers for one. A "near misses"
sheet carries the pairs the matcher saw and declined, because a workbook showing
only what matched cannot be used to check the linkage. And a "review zone" sheet
carries the pairs held for a human, which in the published configuration is
empty for every linkage and says so on the sheet.

Three of the twenty-seven are larger than a worksheet may hold hyperlinks for —
65,530 — so their addresses are written as plain text instead. Nothing is
dropped or shortened, the "read first" sheet says which of the two cases
applies, and the HTML page has no such cap.

That page is `export.pair_page`: one `.html` per linkage, built from the same
rows, through the same cell renderer, with the same columns in the same order as
the workbook, so the two cannot come to describe different builds. It exists
because a page has no hyperlink cap and needs no program to open, and because it
can link into the `scans/` folder described below.

`export.person_browser` asks the other question. The workbooks and the pages
answer *what did this linkage do?*; the browser answers *what does this study
hold about this person?* — every record of every source that names them, side by
side, with the reference and the address for each. Nine people in ten here are
named by exactly one source, and the browser says so on the row rather than
leaving a lone result looking like a failed search: a last column states how many
further records carry the same name with no birth year to match on, and how many
carry a different one. It joins nothing through the links and marks nothing as an
error; `export/person_browser.py`'s module docstring says why. The 826,250 people
are written as one file per stretch of the alphabet, cut so that no file holds
more than 2,000 records — measured, not guessed: at 2,000 a file opens in about a
second and at 13,000 it takes nine. Which file a person lands in therefore
depends on how crowded their name is and can change with the corpus, so a person
is cited by name or by address (`people/ab_1.html#jms/000017`) and never by file
name. The contents page lists every file with the first and last name in it and
is searched by folding what is typed onto a comparison key with the study's own
tables, since the names it lists are comparison keys and not anything a source
printed — Jovanović is filed under `iovanovic`.

`export.source_browser` steps back further still: one page per source, holding
every record the study read from it, before any linkage. It is the answer to
*what is actually in this list?* — a search over every column that folds the way
the study folds, a filter and a distribution per column, and a CSV or Excel
export of whatever is on screen. On the three sources that publish a page per
person — the Memorial Site's list and the two lexicons — the name is a link to
it; on the sources that resolve to a scan page it is not, because that page is
the right page and still prints two hundred other names.

The two **year** columns are drawn a year at a time rather than binned. That is
not a cosmetic choice. Thirty equal bins over a ninety-year span is three years
to a bar, which is exactly the width that averages away a one-year spike, and
one-year spikes are the whole content of these fields: the birth years pile up
on years ending in zero and, in most of these sources, on years ending in two.
The chart marks those two digits in the same three colors the paper's age
heaping figure uses, and the marking can be switched off. What it shows is
measured, not asserted, by `analysis.age_heaping`, which also states what it
declines to explain.

These files travel. A workbook is emailed, a folder of pages is zipped and
handed on, a reviewer keeps `pairs/` from one run and re-exports `people/` three
weeks later after a fix — and the result is a folder whose parts answer to
different versions of the code with nothing about it saying so. Every exporter
above therefore writes an `exports.json` beside what it wrote, recording what the
file is, how many rows it has, and the code digest current at the moment of
writing (`export/manifest.py`). `export.index_page` turns those records into one
`index.html` over a folder: a row per file with its digest and date, and, where
the digests disagree, a warning at the top naming every build in the folder and
which files carry each. It indexes the folder it is given exactly as it finds it
— it copies nothing in, so it cannot make an incomplete folder look complete —
and it links only relatively, so it works from `file://` on a machine with no
network. Analysis reports get a digest too, read from the `_provenance` block
`analysis.runner` writes into every `*_stats.json`; anything else is shown with a
dash, which means *not recorded* and never *matches the others*. To index a
whole release, gather it first and index the gathering:

```bash
mkdir -p release/reports release/img
cp build/analysis/*_stats.json build/analysis/*_report.txt release/reports/
cp paper2/img/*.eps paper2/img/death_place_map.png paper2/img/interface.png release/img/
cp paper2/main.pdf release/
python3 -m export.index_page -d release/ -v
```

None of these exporters writes anything that is committed here. All of them name
people who were killed, and the argument in `export/workbook.py`'s module
docstring governs all of them: run them locally, over sources you already hold.

One row per case, both records side by side, every field each source states,
both citations, and an empty verdict column offering six options none of which
is a term of correctness. The terms of use travel inside the exported file
rather than beside it.

`export.workbook` writes two files, not one: `cases.xlsx` and, beside it,
`cases.html` — the same worklist as a single page that opens in any browser, for
a reader who has no spreadsheet program or would rather not open one. The page
carries no verdict column, because a static page cannot keep what is typed into
it and a column that silently discards the reader's work is worse than none;
that is what `export.review_tool` is for.

Both HTML outputs can be read in English, Croatian, German, or Italian, and in
a light or a dark theme; both choices are remembered in the browser, and they
are the only things about the reader that either page stores. `export/i18n.py`
holds the four bundles and the rules: the English wording governs, nothing read
from a source is ever translated — not a name, a place, a date, a work's title,
or the label on a link that opens a particular page of a particular scan — and
the review tool records the English verdict whichever language the reader chose
it in, so that two readers working in two languages hand back answers that go in
the same column.

Both HTML outputs, and the workbook, print an address under each citation
wherever the source publishes one — `export/sourcelink.py` builds them, opening
a scanned volume at the page of the scan the entry is printed on where the
source allows it. The citation, not the address, is the reference: it names the
edition, the document and the printed page, and it stays valid when a website is
reorganized. An address that can only open the source as a whole rather than the
record is marked as such and set quieter, so that the two kinds of offer are
visibly not the same. Note that the page of a scan is often not the page number
printed on the page.

Where the build downloaded the scan, both HTML outputs also write a `scans/`
folder beside themselves and link into it — `export/pdfview.py`. It holds one
page per cited scan, carrying only the pages some case actually cites, with the
line the record was read from marked and the whole page addressable line by
line. A link into it opens at that line, offline, in any browser, with nothing
installed. This is a transcription and not the scan: what it shows is the text
the pipeline itself read (`export/pagetext.py` — `pdftotext -layout` for the
document volumes, the classified spans for the 1964 register), never a fresh
extraction made for display, so that a reader can tell a mistake in the reading
from a mistake in the record. The publisher's address is still printed beside
it, and it is still the document of record. Each viewer offers the scanned page
itself in an `<iframe>`, but only when the button is pressed, since these files
run to tens of megabytes; on a build without the PDFs the button is not written.
A build that downloaded no scans writes no folder and no links, and both pages
are exactly what they were.

Everything above answers a question this study asked. `export/postgres.py`
answers the ones it did not: it writes the corpus and the linkage as three
tables — `sources`, `persons` (with `extra` as `jsonb`, and a GIN index on it),
`links` — so that a historian working on one village, one transport or one
surname can query directly instead of waiting for a twentieth report. Two
things about it are decisions rather than details. **The generated SQL holds no
data**: `schema.sql` is declarations, `load.sql` is `\copy` commands, and the
names live only in the three CSVs beside them, because a file of `INSERT INTO
persons VALUES (…)` is a redistributable register of dead people that happens
to be written in SQL. And **the abstention is inside the schema**, as
`COMMENT ON` text, so that `\d+ links` still says a pair is not a person after
the database has been detached from everything that came with it. Every field
is `text`, including the years: the sources print `9999` for a year they do not
know, and casting at load time would turn an unparseable value into a stated
silence. Review-zone pairs load beside the links with `zone` telling them apart.

### `tests/` — the comments, made executable

```bash
python3 -m unittest discover -s tests -t . -v    # from this directory
```

Run it from `code/`, and keep `-t .`: with `-s tests` alone the top-level
directory becomes `tests/` and `linkkit` is not importable.

Nearly every assertion in here is a case some comment in the code already
claims — the OCR metathesis `logor Star Gradišak`, the abbreviated `N.gradiška`
that was being read as the camp, the `M. Santo` whose given name was filed as
`M.`, the `g` that was matching the page reference `bš-grb=422`. So a failure
means either the code has regressed or the comment is now untrue, and the
second is the one that would otherwise survive review. Three real defects were
found by writing them, and are recorded where they were found.

One module in here holds no cases at all but a property, and that property
guards the whole parser. `tests/test_rescan.py` asks what happens when the
*same pages* are scanned better. Every fix to the Miletić parser was made
against a single text layer — the `pdftotext -layout` rendering of the scans
that happen to exist — and the rule those fixes were
made under was that a reading keys on structure — which column a value stands
in, what caption is printed over it, where in the cell a word falls — and never
on how one scan rendered one glyph. That module takes the fixtures the other
modules quote from the real documents, re-renders them the way a different OCR
would, and compares the two parses. Set the repeat mark in any of the eight
glyphs this corpus renders it as and every field, every flag and every
confidence comes out identical; capitalize Br. 277's `isto`, or re-indent its
page, and the same holds. Repair the debris this scan left and the parse may
say *more* — it may never say less, and it may never change who a record is
about. The one place a value legitimately moves fields is asserted rather than
merely allowed, so that it stays a finding and does not become a gap.

Two further properties are deliberate. Most tests **touch no build**, so they
run on a clean checkout; the few that recompute something over one
(`test_znaci_source`, `test_shared_corpus`, `test_pipeline`, `test_equivalence`,
`test_orientation_setting`) skip when there is none. The whole suite takes
several minutes. And they are **outside the
code digest** — `analysis/runner.py` hashes `analysis`, `linkkit`, `sources`
and `acquire/books.py`, and not this directory — so adding, changing or
deleting a test cannot move a published figure. A test file must never be able
to change a result.

They also run under `pytest tests`, but pytest is not required (except by `./pipeline.sh --all`, which
runs the suite under it) and is not in `requirements.txt`. The numbers in the paper are not re-derived here; they are
checked by `python3 -m analysis.run_all --digest-check`, which is a different
guarantee and a stronger one.

## Reproducibility

* **No random number generator anywhere in the pipeline (some tests draw
  seeded random inputs), and no clock in anything that computes a number.** The acquisition stages do read the clock —
  they sleep between requests and stamp the retrieval time into the download
  cache — and neither value is ever read by an analysis.
  Where a sample is needed — the visual audit draws forty pairs — it is taken
  by ordering candidates on the SHA-256 of their two identifiers and taking the
  first forty. Every pair has the same chance of selection, no seed has to be
  recorded, and re-running reproduces the identical sample, which is what lets
  hand-written verdicts survive a re-run.
* **Reports carry no timestamp, by design.** Two runs over the same build with
  the same code produce byte-identical output, so a diff between two runs shows
  only what changed. This has been checked against Python's per-process
  randomization of string hashing too: re-running under `PYTHONHASHSEED=13`
  reproduces every report byte for byte.
* **Downloads are pinned.** Where a source is a fixed file, its SHA-256 is
  recorded in `acquire/books.py` and checked on arrival. A position is pinned
  there too, in `Book.page_pins`. Volume II has lost a leaf: the scan runs from
  printed page 789 straight to 792, and the largest roster in the corpus begins
  on the far side of the break, with no surviving `Br. N` header after it
  anywhere in the volume. Neither the printed contents — which gives a page the
  file does not hold — nor the OCR can reach that, so it is stated by hand, with
  its evidence beside it, and the boundary is reported as `pinned` rather than
  counted among the ones the pipeline worked out for itself.
* **Figures are deterministic too**: `python3 -m figures.make_all --check`
  draws every figure twice and compares the bytes. The driver also prints the
  code digest the stats it drew from were produced at, and says so when that is
  not the code on disk — a figure is how a number reaches a reader who will
  never open a report, so the step that draws it has to name its provenance.

## The fifteen sources

All are public and all are cited in the paper; none is redistributed here.

| id | source | kind | delivered as |
|----|--------|------|--------------|
| `jms` | Jasenovac Memorial Site list of individual victims | post-war list | web pages, one per person |
| `mg64` | 1964 Yugoslav register of war victims (Museum of Genocide Victims, Belgrade) | post-war register | born-digital PDFs |
| `miletic` | Miletić, *Koncentracioni logor Jasenovac 1941–1945: Dokumenta* I–III | wartime documents | scanned typescript, OCR |
| `romano` | Romano, *Jevreji Jugoslavije 1941–1945* | post-war scholarship | scanned book, OCR |
| `cendo` | Švob, CENDO register of Croatia's Jewish communities | community register | scanned book |
| `pizzuti` | Pizzuti, foreign Jews interned in Italy | wartime files, post-war edition | web database |
| `auschwitz` | Auschwitz death certificates, 1942–1943 | wartime certificates | spreadsheet |
| `hbl` | *Hrvatski biografski leksikon* | reference work | web pages |
| `zbl` | *Židovski biografski leksikon* | reference work | web pages |
| `znaci` | znaci.org nominal rosters (unit rolls and memorial books) | post-war rosters | scanned books, OCR |
| `tulekovic` | Tuleković, *Knjiga iz tišine* (Međeđa; mostly after Samardžija 1984) | post-war memorial book | scanned book, OCR (Cyrillic) |
| `lukic` | Lukić, *Rat i djeca Kozare* (1979) | post-war memorial book | web pages (znaci.org's HTML edition) |
| `dizdarevic` | Dizdarević, *Radnički pokret i NOR Dervente* (1972) | post-war memorial book | scanned book, OCR |
| `baic` | *Kotar Vrginmost u NO borbi 1941–1945* (1980) | post-war memorial book | scanned book, OCR |
| `miljkovic` | Miljković, *Stradanja u Cazinskoj krajini* (2011) | post-war memorial book | PDF with a text layer (OCR) |

The five memorial books (`acquire/booklists/`, `sources/booklists.py`)
each close with a list of a place's dead, read by one module per book whose
docstring names the layout and every OCR repair it makes. Three rules apply to
all five. The village a person is listed under is taken as the birth place and
flagged `extra["birth_place_inferred"]`. The fate comes from the list a row is
in (fallen fighters, typhus dead, victims of terror), never from free text.
And four of the five are compilations the Jasenovac list cites as its own
sources (`sam-bd`, `lukic`/`dl-kd`, `md-der`, `vrg-zj`), so a list entry that
declares the book is never counted as checked by it
(`analysis.verifiability.cited_by_the_list`). Miljković is the one it does not
cite.

Only the Miletić rosters and the Auschwitz certificates are contemporaneous
with the events. The `kind` column is not a ranking of reliability; it decides
what a link can be used for. The `delivered as` column decides how deeply the
parse can be checked: a source that arrived as a table can only be checked
against that table, whereas one read off a page can be checked against the
page.

Thirteen of the fifteen are lists, and a list gives no account of where any one of
its lines came from. The two lexicons are not lists: each entry is a signed
article closing with its own apparatus — `LIT.:` for the published literature,
`IZV.:` for the unpublished sources, which in the Jewish lexicon are named
archival files down to the box. `sources/lexicon.py` records which of the two
labels an entry carries in `extra["apparatus"]`, and `analysis/dq_audit.py`
counts them twice over: once across all entries and once across the entries
that appear in a link, which is the figure a reader of a particular match
needs. That is a difference in *traceability*, not in reliability — a doubt
about one lexicon entry can be taken to one archive and settled, and a doubt
about one roster line cannot — and neither lexicon supports a rate of any
kind, because both select for public notability.

## Notes for anyone extending this

* **Blank tolerance is symmetric.** A field that *either* record leaves
  unstated is forgiven rather than treated as a disagreement, and it earns no
  corroboration: a pair's tier counts only the fields **both** records state
  (`linkkit.keys.compared_fields`). This is the Fellegi–Sunter convention, and
  it is what `linkkit.fellegisunter` does. Forgiving only the left-hand
  record's blank would make results depend on which source is put on the
  left; the sparser-source-on-the-left convention is applied, but it does not
  decide whose silence is forgiven.
* **The boundary of the Jasenovac sites is a file you can edit.** Which outlying sites
  count among the Jasenovac sites is an open question on which compilers
  differ, and this package does not settle it. It adopts one declared list,
  kept in **`linkkit/camp_places.txt`**, one place per line. By default it is
  the list of sites tabulated in L64, an early and not yet public
  version of the 1964 register; that list of names is the only thing taken from
  L64. Add a line to count a place as one of the Jasenovac sites, comment one out to
  stop; ordinary spelling works ("Dubičke krečane"), because entries are folded
  exactly as looked-up places are. Emptying the file gives the two-camps-only
  reading. The file is inside a hashed package, so **any edit changes the code
  digest** and every report records which boundary produced it.
* **Nothing is repaired.** Every count is computed from the sources as parsed.
  The defect audit (`analysis/dq_audit.py`) sizes what came out wrong and, for
  each kind of defect, how many affected records are actually inside a link.
  Repairing instead of reporting would move a judgment about a source into a
  place where no reader could see it.
* **No source is deduplicated against itself.** Every source contains records
  the matcher cannot tell apart — identical on name, father's name, birth year
  and birth place, folded as the linkage folds them. How many, per source, is
  the *records the matcher cannot tell apart* section of `analysis/dq_audit.py`.
  This is not a defect to be cleaned up before linking. In a register of
  657,101 people from a naming culture with a small stock of given names, two
  records agreeing on all four are routinely two different people — cousins
  named for the same grandfather, a village where half the households share a
  surname — so collapsing them would delete victims, and the audit sizes them
  rather than removing them. Note the deliberate restriction in that section:
  only records stating at least two of the three corroborating fields are
  counted, because a name with three blanks beside it is not a duplicate, only
  a record the source says little about. Counting those too would multiply the
  figure several-fold and measure sparseness rather than ambiguity. The
  consequence to keep in mind is arithmetic: an ambiguous record makes
  ambiguous links, so a count of links is never a count of people, and every
  count in this package says which of the two it is.
* **A percentage over an empty set is `None`, never `0`.** `analysis/runner.py`
  returns `None` for a zero denominator and the reports render it `n/a`. A
  zero and an absence are different statements and the difference matters here
  more than usual.
* **Add a new analysis to `ORDER` in `analysis/run_all.py`.** There is no
  discovery by globbing, deliberately: a glob has no order and would happily
  run an audit before the linkage it audits.
* **Every module has a docstring that says what it does and why it does it that
  way**, including the decisions that look wrong until you know the reason.
  Read it before changing the module. Several of them record a bug that was
  found the hard way.

## Requirements

**Python 3.8 or later**, the packages in `requirements.txt`, and `pdftotext`
from poppler-utils. One package version is pinned, PyMuPDF at 1.27.2.3,
because a newer one was measured to change the text extraction of Romano's
register; no other is, and the comments in `requirements.txt` say why the
guarantee is placed on the build rather than on the dependency tree.

The floor is not a guess: every module in the package byte-compiles under 3.8.
The test suite has not been re-run under 3.8 against
the current code, so that is not claimed. The published build, and every number
in the paper, was produced on **CPython 3.12.3** on Linux, and that is the only
interpreter the full pipeline has been run end to end on. A 3.8 run is expected
to reproduce it — nothing that computes a number reads a clock, a seed or a set
iteration order
(see *Reproducibility* above) — but expected is not the same as checked, and
anyone reproducing a published figure should use 3.12.

## What this code does not do

It does not decide which of two conflicting records is right. Deciding that,
case by case and with the archival competence it requires, is historians' work,
and the point of this package is that for the first time the cases can be
found.
