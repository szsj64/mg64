# -*- coding: utf-8 -*-
"""The six stages that rebuild the Miletić corpus from znaci.org.

Run them in order, each as a module::

    python3 -m acquire.miletic.download        # 1. fetch the PDFs, verify SHA-256
    python3 -m acquire.miletic.extract         # 2. pdftotext -layout + page map
    python3 -m acquire.miletic.segment_docs    # 3. cut into numbered documents
    python3 -m acquire.miletic.parse_tables    # 4. parse the nominal lists
    python3 -m acquire.miletic.register        # 5. extract the printed name index
    python3 -m acquire.miletic.validate        # 6. check the result

or all of them with ``acquire/miletic/pipeline.sh``.  The exit status that
matters is stage 6's: stages 1 to 5 report their problems and carry on, because
a defect in one volume should not stop the other two from being built.

Stage 4 writes ``build/exports/persons.csv``, which is what
:func:`sources.miletic.load` reads.  Stage 5 writes
``build/miletic/knjiga3/register.csv``, which no source loader reads: it is the
editor's own index of the same names, kept apart from the corpus precisely so
that it can be used to measure the corpus rather than to enlarge it.
"""
