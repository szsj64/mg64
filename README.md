# mg64

Code for the paper

> Banić, Nikola, Mladen Koić, Krešimir Rotim, and Roman Leljak. *Linking the
> Jasenovac list, the 1964 Yugoslav register, and some further data sources.*
> Manuscript submitted for publication.

The pipeline acquires fifteen public sources on the victims of the Jasenovac
sites, loads them into one record schema, links any pair of them, and reports
where two linked records disagree. Its principal linkage joins the Jasenovac
Memorial Site's list of individual victims with the 1964 Yugoslav register of
war victims.

**What is released here is the code, not the data.** No compiled list of named
people is hosted in this repository. Running the pipeline fetches the sources
from the institutions that publish them and rebuilds every result locally. The
paper's *Responsible use* section explains why. A few real names, all already
published, do appear in tests, comments, and one parser's corrections;
[`docs/REFERENCE.md`](docs/REFERENCE.md) says where and why.

## The one rule

The pipeline reports that two sources say different things. **It never records
that either of them is mistaken.** The record schema has no field for a
verdict, and the export vocabulary has no word for an error
(`export/casebook.py`). Deciding which record is right is historians' work; the
pipeline's job is to find the cases and hand each one over with both records
and both citations.

## Quick start

Requirements: Python 3.8 or later (every published number was produced on
CPython 3.12.3 on Linux), the packages in `requirements.txt`, and `pdftotext`
from poppler-utils.

```bash
pip install -r requirements.txt
./pipeline.sh                      # acquire all sources, then analyze and draw
```

Acquisition downloads tens of thousands of pages and takes hours. With an
existing build:

```bash
./pipeline.sh --analyze-only               # the sixteen analyses and the figures
./pipeline.sh --analyze-only --export      # plus the browsing layer (about 2 GB)
./pipeline.sh --analyze-only --all         # plus the three cross-checks and the tests
```

Everything is written under a **build root**, never inside this repository:
the `--build` option, else the `JRL_BUILD` environment variable, else `../build`.
**Reuse is off by default:** with no flags the pipeline recomputes everything,
and `--reuse` opts in to reusing what has already been computed.

`--export` is opt-in on purpose. It writes searchable pages that name the
people in the sources: one browser per source, a person browser, a workbook
and a page per linkage, and a review tool meant for readers who do not
program. That aggregate should be produced deliberately, not as a side effect
of reproducing a figure.

## Checking a number

Every report carries a **code digest**, a SHA-256 over every file that can
affect a number. The paper's numbers were computed at digest
`ba8c6cce34ee9c2a`. Two runs over the same build with the same code produce
byte-identical reports: there is no random number generator, and nothing that
computes a number reads a clock.

```bash
python3 -c "from analysis.runner import code_digest; print(code_digest())"
```

## Tests

```bash
python3 -m unittest discover -s tests -t .     # or: pytest tests
```

The browser tests need Playwright and the exported pages. They skip
themselves when either is missing.

## Layout

| Directory | What it holds |
|---|---|
| `acquire/` | Downloading and parsing each source: the scanned books, the web databases, the znaci.org rosters |
| `sources/` | One loader per source, all emitting the same record |
| `linkkit/` | Name and place normalization, blocking, comparison, the linkage rule |
| `analysis/` | The sixteen analyses behind the paper; `python3 -m analysis.run_all` |
| `figures/` | The paper's figures, drawn from the analyses' output |
| `export/` | The reader's interfaces: workbooks, browsers, the review tool |
| `pipeline/` | Stage bookkeeping, caching, and cleanup for `pipeline.sh` |
| `orientation/`, `matchstats/`, `crosschecks/` | The three checks run by `--all` |
| `paper/` | The scripts that write the paper's tables and the map |
| `tests/` | The test suite |

The full reference, covering every module, every source, and every design
decision, is [`docs/REFERENCE.md`](docs/REFERENCE.md).

## Citing

See [`CITATION.cff`](CITATION.cff). Please cite both the software and the
paper.

## License

MIT; see [`LICENSE`](LICENSE). The sources the pipeline reads belong to the
institutions that publish them and are not covered by this license.
