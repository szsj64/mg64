# -*- coding: utf-8 -*-
"""Running the pipeline: what its stages are, what may be reused, what may go.

Three modules, and the order to read them in:

:mod:`pipeline.stages`   the map.  Every stage of the build, what writes it,
                         what reads it, what it costs, and -- the distinction
                         everything else here turns on -- whether it was
                         **downloaded** or **derived**.
:mod:`pipeline.cache`    the sidecar that lets a derived stage be skipped, and
                         the rule that it may be skipped only when both its
                         inputs and the code that made it are unchanged.
:mod:`pipeline.clean`    the purge, which removes derived artifacts and nothing
                         else, from an allowlist, after saying what it will do.

None of this is inside the code digest.  ``analysis``, ``linkkit``, ``sources``
and ``acquire/books.py`` are hashed into every published figure's provenance
(:func:`analysis.runner.code_digest`); this package is not, deliberately, so
that changing how the pipeline is *driven* never invalidates a number it
produced.  It is also the reason the caching lives here and not in
:mod:`analysis.runner`: putting it there would have made every edit to the
scheduler cost a full twenty-minute re-run of the thing being scheduled.
"""
