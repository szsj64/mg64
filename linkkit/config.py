# -*- coding: utf-8 -*-
"""One object holding every choice a linkage run makes.

Both matchers this package unifies passed these settings as three dozen
keyword arguments threaded through five call levels, which made it very easy
for a setting to be dropped on one branch and not another -- and impossible to
record in the output exactly what had been run.  Gathering them here has three
payoffs: the call signatures shrink to ``(left, right, config)``; a run can be
serialized into its own report with :meth:`LinkConfig.describe`, so every table
in the paper can be traced back to the configuration that produced it; and a
sensitivity analysis is a loop over modified copies of one object.

The defaults are the strict ones.  Every relaxation -- accepting a birth year
that differs by a year or two, accepting a value that appears only among a
record's alternative readings, accepting a record that leaves a field blank --
must be asked for explicitly, and each is reported separately in the output,
because each admits a different kind of false positive.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, replace, asdict
from typing import Any, Dict, Optional

from . import compare

DEFAULT_FS_UPPER_THRESHOLD = 8.0
DEFAULT_FS_LOWER_THRESHOLD = 2.0
#: Agreement levels for a Fellegi-Sunter comparison of the two name fields.
#:
#: **Inert unless ``fuzzy_method`` is set, and no analysis in this study sets
#: it.**  The setting reaches the comparison vector only through the fuzzy
#: branch of :func:`linkkit.fellegisunter.compute_comparison_vector`; with no string
#: metric chosen there is no partial score to cut into bands, so every field is
#: scored agree/disagree and every published m/u table has two levels.  The
#: default is kept at 3 because it is the value the machinery was written for
#: and the one a reader enabling a metric would want, but nothing published
#: depends on it -- setting it to any other integer moves no reported number.
DEFAULT_FS_LEVELS = 3
DEFAULT_FS_EM_ITERATIONS = 10


@dataclass
class LinkConfig:
    """Settings for one linkage run.

    Blocking versus comparison
    --------------------------
    ``block_on_*`` decides what goes into the key that partitions the two
    inputs into comparable groups; ``compare_*`` decides what is then checked
    within a group.  They are separate because blocking on a field makes
    agreement on it a hard precondition -- a pair that disagrees is never even
    formed -- whereas comparing it allows the disagreement to be seen,
    tolerated or scored.  Blocking on birth year is fast and produces very
    clean pairs, but it cannot find the disagreements in birth year that are
    part of what this study measures.
    """

    # ---- blocking
    block_on_father_name: bool = False
    block_on_birth_year: bool = False
    block_on_birth_place: bool = False
    #: Number of leading letters of each name part used for the initials key.
    #: Only consulted for fuzzy runs, where blocking on the full name would
    #: defeat the purpose of allowing the name to differ.
    block_letters: int = 1

    # ---- comparison
    compare_father_names: bool = False
    compare_birth_years: bool = False
    compare_birth_places: bool = False

    # ---- name handling
    prepare_names: bool = False
    sort_name_parts: bool = False

    # ---- tolerances
    #: Birth years within this many years of each other are accepted as equal.
    #: 0 means exact, which is what the paper's configuration uses; the
    #: sensitivity analysis re-runs the study at 1 through 5.
    max_birth_year_difference: int = 0
    #: Accept a value that does not match the headline field but does appear in
    #: the record's ``alt_text`` (the alternative readings the source itself
    #: records).  This is the switch that makes the linkage able to use the
    #: Jasenovac list's retained inter-source disagreements.
    allow_alternative_father_name: bool = False
    allow_alternative_birth_year: bool = False
    allow_alternative_birth_place: bool = False
    #: Accept a pair where EITHER record leaves the field blank.  Applied
    #: inline, in the ordinary comparison, and not in a separate pass: see
    #: ``_field_verdict`` in :mod:`linkkit.linkage`.  The separate pass that
    #: :attr:`has_relaxations` governs is a different thing and is described
    #: there; no configuration in this study triggers it.  The tolerance is
    #: symmetric (since 2026-09-23), so which source sits on the left no longer
    #: decides whose silence is forgiven.
    allow_empty_father_name: bool = False
    allow_empty_birth_year: bool = False
    allow_empty_birth_place: bool = False
    #: Forgive a blank (or an unknown marker) ONLY on the left record.  The
    #: study's own rule forgives either side; this switch exists for one
    #: sensitivity row (:mod:`analysis.sensitivity`, ``blanks_forgiven_on_the_list_side``),
    #: where the left record is the Jasenovac list's, and asks what the
    #: result is if the register's silences are never forgiven.  Two blanks
    #: still agree.  Added 2026-09-27 at the author's request.
    empty_forgiven_on_left_only: bool = False
    #: Compare a record with a hyphenated name ("Altarac-Nusbaum") also under
    #: each part of it (keys.alternate_blocking_keys).  Added 2026-09-28.
    split_hyphenated_names: bool = True
    #: Treat a father given as an initial ("A.", "M") as compatible with a name
    #: it begins ("Ahmo", "Milan").  Compatible only: an initial never counts as
    #: a corroborating field (``keys.compared_fields``).  Since 2026-09-26.
    allow_initial_father_name: bool = False

    # ---- fuzzy comparison
    fuzzy_method: Optional[str] = None
    fuzzy_threshold: Optional[float] = None
    #: Block a Levenshtein run of threshold 1 on each name's one-deletion
    #: neighborhood instead of its sorted initials (2026-09-28).  Two names are
    #: at most one edit apart only if they share a key in {name} plus its
    #: one-letter deletions, so every such pair meets -- including those the
    #: initials blocking cannot, where the edit falls on the first letter of a
    #: part ("Kovač"/"Covač").  It is therefore a superset of the initials run
    #: under that threshold, in blocks a few records wide instead of tens of
    #: thousands; the threshold itself is still tested on every candidate.
    deletion_blocking: bool = False
    #: Apply the fuzzy method to the father's name too, not only to the name.
    fuzzy_father: bool = False

    # ---- Fellegi-Sunter
    fs_mode: bool = False
    fs_upper: float = DEFAULT_FS_UPPER_THRESHOLD
    fs_lower: float = DEFAULT_FS_LOWER_THRESHOLD
    fs_levels: int = DEFAULT_FS_LEVELS
    fs_em_iterations: int = DEFAULT_FS_EM_ITERATIONS
    #: Path to m/u probabilities estimated on an earlier run.  Supplying them
    #: makes a run reproducible independently of which candidate pairs the
    #: blocking happened to generate, which is what makes the runs at different
    #: edit-distance thresholds comparable with one another.
    estimation_path: Optional[str] = None

    # ---- output policy
    #: Keep every candidate above the threshold rather than only the best one
    #: per left-hand record.  Needed to count how often a record has more than
    #: one plausible counterpart, which is itself a result.
    match_all: bool = False
    verbose: bool = False

    def __post_init__(self):
        if self.fuzzy_method is not None:
            if self.fuzzy_method not in compare.METHODS:
                raise ValueError(
                    f"unknown fuzzy method {self.fuzzy_method!r}; "
                    f"expected one of {', '.join(compare.METHODS)}")
            if self.fuzzy_threshold is None:
                self.fuzzy_threshold = compare.get_default_threshold(self.fuzzy_method)
        if self.deletion_blocking and not (
                self.fuzzy_method == compare.LEVENSHTEIN
                and self.fuzzy_threshold is not None and self.fuzzy_threshold <= 1):
            raise ValueError("deletion_blocking is complete only for Levenshtein "
                             "distance at most 1")
        if self.max_birth_year_difference < 0:
            raise ValueError("max_birth_year_difference must not be negative")
        if self.fs_levels < 2:
            raise ValueError("fs_levels must be at least 2")
        if self.fs_lower > self.fs_upper:
            raise ValueError("fs_lower must not exceed fs_upper")

    @property
    def uses_initial_blocking(self) -> bool:
        """Fuzzy runs block on sorted initials; exact runs block on the name.

        Except a deletion-blocked run, which blocks on the name and its
        one-deletion neighborhood (see ``deletion_blocking``).
        """
        return self.fuzzy_method is not None and not self.deletion_blocking

    @property
    def has_relaxations(self) -> bool:
        """True when a second, relaxed pass over unmatched records is wanted.

        Only a field that is *blocked* on needs one.  A blank in a blocking
        field puts a record in no block at all, so no amount of tolerance in
        the comparison can reach it; the second pass exists to drop that field
        from the key and try again.  A blank in a merely compared field needs
        no such thing, because ``allow_empty_*`` is honored inline.  Since no
        configuration in this study blocks on a corroborating field, this is
        ``False`` everywhere in the published results.
        """
        return ((self.allow_empty_father_name and self.block_on_father_name)
                or (self.allow_empty_birth_year and self.block_on_birth_year)
                or (self.allow_empty_birth_place and self.block_on_birth_place))

    def but(self, **changes) -> "LinkConfig":
        """A copy with some settings changed, for sensitivity analyses."""
        return replace(self, **changes)

    def describe(self) -> Dict[str, Any]:
        """A JSON-serializable record of the run, written into every report.

        ``verbose`` is left out: it decides what is logged, not what is
        computed, and recording it made a quiet build's pair files differ from a
        verbose one's -- and kept ``link_all --reuse`` from reusing either
        (found by the refactor's equivalence gate, 2026-09-29).
        """
        described = asdict(self)
        described.pop("verbose", None)
        return described

    def label(self) -> str:
        """A short filename-safe tag identifying the configuration.

        Every setting that changes *which pairs come out* must appear here, or
        two different runs are reported under one name.  ``match_all`` is such
        a setting and was once missing: the principal linkage keeps the best
        counterpart per left-hand record and the cross-reference linkages keep
        all of them, yet both were labeled ``exact_M0_alt``, so the run report
        printed one tag over two different rules.  When adding a setting to
        this class, ask whether it can move a pair; if it can, tag it here.

        It happened a second time, and everything from ``rawnames`` below is
        the repair.  Three configurations -- the principal one and the
        sensitivity variants ``no_name_normalization`` and ``no_empty_fields``
        -- all returned ``exact_M0_alt`` while producing 43,379, 41,329 and
        35,921 pairs, because ``prepare_names``, ``sort_name_parts``,
        ``allow_empty_*`` and the ``block_on_*`` switches had no tag.  No
        published file was mislabeled, because ``sensitivity`` keys its
        output by variant name and not by this tag, but the invariant above
        was not being kept.

        The added tags fire on the *restrictive* setting rather than the
        permissive one, so the two configurations this study publishes keep
        the tags they have always carried -- ``exact_M0_alt`` and
        ``exact_M0_alt_all`` -- and only a configuration departing from them
        gains a suffix.  That is presentation, not principle: what the
        invariant demands is that two configurations producing different pairs
        cannot share a tag, and after this they cannot.
        """
        parts = ["fs" if self.fs_mode else (self.fuzzy_method or "exact")]
        if self.fuzzy_method is not None and not self.fs_mode:
            parts.append(f"t{self.fuzzy_threshold:g}")
        parts.append(f"M{self.max_birth_year_difference}")
        if self.uses_initial_blocking:
            parts.append(f"b{self.block_letters}")
        if self.allow_alternative_birth_year or self.allow_alternative_birth_place \
                or self.allow_alternative_father_name:
            parts.append("alt")
        if self.match_all:
            parts.append("all")
        if self.allow_initial_father_name and self.compare_father_names:
            parts.append("ini")
        if self.has_relaxations:
            parts.append("relaxed")
        if self.empty_forgiven_on_left_only:
            parts.append("leftblank")
        if not self.split_hyphenated_names:
            parts.append("nohyphenparts")

        # Name handling.  Only tagged when something is being compared, which
        # is the only case in which a name key is built at all.
        if self.compare_father_names or self.compare_birth_years \
                or self.compare_birth_places:
            if not self.prepare_names:
                parts.append("rawnames")
            if not self.sort_name_parts:
                parts.append("orderedparts")
        # A field compared without tolerance for a blank on the left is a
        # stricter rule than the same field compared with it, and the
        # difference is thousands of pairs.
        if ((self.compare_father_names and not self.allow_empty_father_name)
                or (self.compare_birth_years and not self.allow_empty_birth_year)
                or (self.compare_birth_places and not self.allow_empty_birth_place)):
            parts.append("noblank")
        # Blocking on a corroborating field makes agreement on it a hard
        # precondition.  No configuration in this study sets one.
        blocked = "".join(letter for letter, on in
                          (("f", self.block_on_father_name),
                           ("y", self.block_on_birth_year),
                           ("p", self.block_on_birth_place)) if on)
        if blocked:
            parts.append("k" + blocked)
        # The Fellegi-Sunter settings that move the decision boundary.  The
        # EM iteration count and an externally supplied m/u table are in here
        # for the same reason as the thresholds: both change which pairs come
        # out.  ``estimation_path`` is reduced to a short hash of the path
        # because the label goes into filenames.
        if self.fs_mode:
            # ``fs_levels`` only reaches the comparison vector through the
            # fuzzy branch of :func:`linkkit.fellegisunter.compute_comparison_vector`;
            # with ``fuzzy_method`` unset every field is scored agree/disagree
            # and the setting is inert.  It is therefore tagged only when it
            # can take effect.  Tagging it unconditionally was worse than
            # untidy: no analysis in this study sets ``fuzzy_method``, so every
            # label a Fellegi-Sunter run could produce read ``...u8l2L3`` and
            # announced three agreement levels for a run that used two.
            levels = f"L{self.fs_levels}" if self.fuzzy_method is not None else ""
            parts.append(f"u{self.fs_upper:g}l{self.fs_lower:g}{levels}")
            if self.fs_em_iterations != DEFAULT_FS_EM_ITERATIONS:
                parts.append(f"e{self.fs_em_iterations}")
            if self.estimation_path:
                parts.append("mu" + hashlib.sha256(
                    self.estimation_path.encode("utf-8")).hexdigest()[:8])
        if self.fuzzy_father:
            parts.append("ff")
        if self.deletion_blocking:
            parts.append("del")
        return "_".join(parts)
