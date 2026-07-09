"""Builds a label from a PT + sample number and hands it to the print
mechanism. The print function is a clearly marked stub - the real
integration (Open Question #4 in the brief: which print mechanism the
existing Excel-driven flow actually calls) will replace it later without
touching callers.
"""

from __future__ import annotations

from app.models import Label, PTRecord


def build_label(pt_record: PTRecord) -> Label:
    """Build a label for a PT record's *current* sample count.

    Does not increment anything itself - call ScanService.add_sample()
    first if the intent is "add a sample and print its label."
    """
    return Label.build(pt=pt_record.pt, sample=pt_record.sample_count)


def print_label(label: Label) -> None:
    """STUB: send a label to the physical print mechanism.

    Today the real flow is driven from an Excel file; the exact print
    integration (print driver, printer share, watched folder - Open
    Question #4) is still to be determined. This function is the single
    isolated seam (NF4) where that integration will be dropped in.
    """
    raise NotImplementedError(
        "print_label is a stub - real print integration not yet implemented"
    )
