"""Where each page of the site lives, so pages can link to each other.

Every page that links to a gauge page uses :func:`gauge_path`; never build the URL by
hand.
"""

import re

GAUGE_DIR = "gauges"
_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")


def gauge_path(measure_id: str) -> str:
    """The site path of a measure's gauge page, relative to the site root.

    The page is named after the last part of the EA measure ID, such as
    ``gauges/1029TH-level-stage-i-15_min-mASD.html``, so the URL stays the same from
    one build to the next. Characters other than letters, digits, ``-`` and ``_``
    become ``-``.

    Args:
        measure_id: The measure's ``@id`` URL, or its bare notation.

    Returns:
        The path, such as ``gauges/E2043-level-stage-i-15_min-mASD.html``.

    Raises:
        ValueError: If the ID has no usable last part.
    """
    name = _UNSAFE.sub("-", measure_id.rstrip("/").rsplit("/", 1)[-1])
    if not name.strip("-"):
        msg = f"measure ID has no usable name: {measure_id!r}"
        raise ValueError(msg)
    return f"{GAUGE_DIR}/{name}.html"
