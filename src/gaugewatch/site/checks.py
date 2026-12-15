"""Accessibility and size checks for the built site.

Every check is a pure function that returns a list of human-readable problems; an
empty list means the check passes. The HTML checks parse a page with the standard
library's :mod:`html.parser` into a small element tree, then look for:

- ``<html lang>`` set;
- exactly one ``h1``, and no skipped heading levels (such as ``h2`` then ``h4``);
- ``alt`` on every ``<img>``;
- ``role="img"`` and a ``<title>`` on every ``<svg>`` not hidden with ``aria-hidden``;
- every ``svg.gw-chart`` inside a ``figure.gw-chart-figure`` that also has a table;
- accessible text on every link (its text, ``aria-label``, or a ``<title>`` inside);
- a ``<caption>`` or ``aria-label`` on every ``<table>``;
- unique ``id`` values, and a skip link whose target exists.

:func:`contrast_problems` checks the design tokens against WCAG 2.2 AA, and
:func:`size_problems` checks the size budget.
"""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from html.parser import HTMLParser

from gaugewatch.site.tokens import (
    AA_MINIMUM,
    CONTRAST_PAIRS,
    THEMES,
    ContrastKind,
    contrast_ratio,
)

# The size budget: each HTML page, and the whole site (pages and assets).
PAGE_BUDGET = 300 * 1024
SITE_BUDGET = 2 * 1024 * 1024

# Elements that never have contents or an end tag.
VOID = frozenset(
    (
        *("area", "base", "br", "col", "embed", "hr", "img"),
        *("input", "link", "meta", "source", "track", "wbr"),
    )
)
HEADINGS = {f"h{level}": level for level in range(1, 7)}


@dataclass
class Element:
    """One parsed element: its tag, attributes, and children (elements or text)."""

    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list[Element | str] = field(default_factory=list)

    def iter(self) -> Iterator[Element]:
        """Yield this element and every element inside it, in document order."""
        yield self
        for child in self.children:
            if isinstance(child, Element):
                yield from child.iter()

    def text(self) -> str:
        """Return all the text inside this element."""
        return "".join(
            child if isinstance(child, str) else child.text() for child in self.children
        )

    def classes(self) -> set[str]:
        """Return the element's CSS classes."""
        return set(self.attrs.get("class", "").split())

    def describe(self) -> str:
        """Return a short tag for messages, such as ``<svg class="gw-map">``."""
        extra = "".join(
            f' {name}="{self.attrs[name]}"'
            for name in ("id", "class")
            if name in self.attrs
        )
        return f"<{self.tag}{extra}>"


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Element("#document")
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element = Element(tag, {name: value or "" for name, value in attrs})
        self.stack[-1].children.append(element)
        if tag not in VOID:
            self.stack.append(element)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.stack[-1].children.append(
            Element(tag, {name: value or "" for name, value in attrs})
        )

    def handle_endtag(self, tag: str) -> None:
        # Close up to the matching open element; ignore a stray end tag.
        for depth in range(len(self.stack) - 1, 0, -1):
            if self.stack[depth].tag == tag:
                del self.stack[depth:]
                return

    def handle_data(self, data: str) -> None:
        self.stack[-1].children.append(data)


def parse(html: str) -> Element:
    """Parse an HTML document into an element tree rooted at ``#document``."""
    builder = _TreeBuilder()
    builder.feed(html)
    builder.close()
    return builder.root


def check_lang(root: Element) -> list[str]:
    """``<html>`` must have a non-empty ``lang``."""
    for element in root.iter():
        if element.tag == "html":
            return (
                [] if element.attrs.get("lang", "").strip() else ["<html> has no lang"]
            )
    return ["no <html> element"]


def check_headings(root: Element) -> list[str]:
    """Exactly one ``h1``, and each heading at most one level below the last."""
    problems = []
    levels = [
        (element, HEADINGS[element.tag])
        for element in root.iter()
        if element.tag in HEADINGS
    ]
    h1_count = sum(1 for _, level in levels if level == 1)
    if h1_count != 1:
        problems.append(f"expected one <h1>, found {h1_count}")
    previous = 0
    for element, level in levels:
        if level > previous + 1:
            problems.append(
                f"heading level skipped: <{element.tag}> "
                f"{element.text().strip()!r} after "
                f"{'<h' + str(previous) + '>' if previous else 'no heading'}"
            )
        previous = level
    return problems


def check_images(root: Element) -> list[str]:
    """Every ``<img>`` needs an ``alt`` (empty is fine for decoration)."""
    return [
        f"{element.describe()} {element.attrs.get('src', '')!r} has no alt"
        for element in root.iter()
        if element.tag == "img" and "alt" not in element.attrs
    ]


def check_svgs(root: Element) -> list[str]:
    """Every visible ``<svg>`` needs ``role="img"`` and a ``<title>`` child."""
    problems = []
    for element in root.iter():
        if element.tag != "svg" or element.attrs.get("aria-hidden") == "true":
            continue
        if element.attrs.get("role") != "img":
            problems.append(f'{element.describe()} has no role="img"')
        if not any(_is_tag(child, "title") for child in element.children):
            problems.append(f"{element.describe()} has no <title>")
    return problems


def check_charts(root: Element) -> list[str]:
    """Every ``svg.gw-chart`` sits in a ``figure.gw-chart-figure`` with a table."""
    problems = []
    found: set[int] = set()
    for figure in root.iter():
        if figure.tag != "figure" or "gw-chart-figure" not in figure.classes():
            continue
        inside = list(figure.iter())
        charts = [e for e in inside if e.tag == "svg" and "gw-chart" in e.classes()]
        found.update(id(chart) for chart in charts)
        if charts and not any(e.tag == "table" for e in inside):
            problems.append(f"{figure.describe()} has a chart but no <table>")
    for element in root.iter():
        if (
            element.tag == "svg"
            and "gw-chart" in element.classes()
            and id(element) not in found
        ):
            problems.append(
                f'{element.describe()} is not inside <figure class="gw-chart-figure">'
            )
    return problems


def check_links(root: Element) -> list[str]:
    """Every link needs text, an ``aria-label``, or a ``<title>`` inside it."""
    problems = []
    for element in root.iter():
        if element.tag != "a" or "href" not in element.attrs:
            continue
        has_title = any(e.tag == "title" and e.text().strip() for e in element.iter())
        if not (
            element.text().strip()
            or element.attrs.get("aria-label", "").strip()
            or has_title
        ):
            problems.append(f"link to {element.attrs['href']!r} has no text")
    return problems


def check_tables(root: Element) -> list[str]:
    """Every ``<table>`` needs a ``<caption>`` or an ``aria-label``."""
    return [
        f"{element.describe()} has no <caption> or aria-label"
        for element in root.iter()
        if element.tag == "table"
        and not element.attrs.get("aria-label", "").strip()
        and not any(_is_tag(child, "caption") for child in element.children)
    ]


def check_ids(root: Element) -> list[str]:
    """Every ``id`` is used once per page."""
    seen: set[str] = set()
    problems = []
    for element in root.iter():
        ident = element.attrs.get("id")
        if ident is None:
            continue
        if ident in seen:
            problems.append(f"duplicate id {ident!r}")
        seen.add(ident)
    return problems


def check_skip_link(root: Element) -> list[str]:
    """The ``a.gw-skip-link`` must point at an element on the page."""
    ids = {element.attrs["id"] for element in root.iter() if "id" in element.attrs}
    links = [e for e in root.iter() if e.tag == "a" and "gw-skip-link" in e.classes()]
    if not links:
        return ["no skip link (a.gw-skip-link)"]
    problems = []
    for link in links:
        href = link.attrs.get("href", "")
        if not href.startswith("#") or href[1:] not in ids:
            problems.append(f"skip link target {href!r} isn't on the page")
    return problems


CHECKS: tuple[Callable[[Element], list[str]], ...] = (
    check_lang,
    check_headings,
    check_images,
    check_svgs,
    check_charts,
    check_links,
    check_tables,
    check_ids,
    check_skip_link,
)


def page_problems(path: str, html: str) -> list[str]:
    """Run every HTML check on one page; each problem starts with ``path``."""
    root = parse(html)
    return [f"{path}: {problem}" for check in CHECKS for problem in check(root)]


def site_problems(rendered: Mapping[str, str]) -> list[str]:
    """Run every HTML check on every ``.html`` file of a rendered site."""
    return [
        problem
        for path, text in sorted(rendered.items())
        if path.endswith(".html")
        for problem in page_problems(path, text)
    ]


def contrast_problems(
    pairs: list[tuple[str, str, ContrastKind]] = CONTRAST_PAIRS,
    themes: Mapping[str, Mapping[str, str]] = THEMES,
) -> list[str]:
    """Check every colour pair in every theme against its WCAG 2.2 AA minimum."""
    problems = []
    for theme, colours in themes.items():
        for foreground, background, kind in pairs:
            ratio = contrast_ratio(colours[foreground], colours[background])
            if ratio < AA_MINIMUM[kind]:
                problems.append(
                    f"{theme}: {foreground} on {background} is {ratio:.2f}:1, "
                    f"below {AA_MINIMUM[kind]}:1 for {kind}"
                )
    return problems


def size_problems(
    sizes: Mapping[str, int],
    *,
    page_budget: int = PAGE_BUDGET,
    site_budget: int = SITE_BUDGET,
) -> list[str]:
    """Check file sizes in bytes (by site path) against the size budget."""
    problems = [
        f"{path} is {size:,} bytes, over the {page_budget:,}-byte page budget"
        for path, size in sorted(sizes.items())
        if path.endswith(".html") and size > page_budget
    ]
    total = sum(sizes.values())
    if total > site_budget:
        problems.append(
            f"the site is {total:,} bytes, over the {site_budget:,}-byte budget"
        )
    return problems


def _is_tag(child: Element | str, tag: str) -> bool:
    return isinstance(child, Element) and child.tag == tag
