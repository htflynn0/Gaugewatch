import pytest

from gaugewatch.site.paths import gauge_path

BASE = "http://environment.data.gov.uk/flood-monitoring/id/measures/"


def test_a_gauge_page_is_named_after_the_measure() -> None:
    measure = BASE + "1029TH-level-downstage-i-15_min-mASD"
    assert gauge_path(measure) == "gauges/1029TH-level-downstage-i-15_min-mASD.html"


def test_a_bare_notation_gives_the_same_path() -> None:
    notation = "E2043-level-stage-i-15_min-mASD"
    assert gauge_path(notation) == gauge_path(BASE + notation)


def test_a_trailing_slash_is_ignored() -> None:
    assert gauge_path(BASE + "52119-level/") == "gauges/52119-level.html"


def test_unsafe_characters_become_dashes() -> None:
    assert gauge_path(BASE + "a b?c#d.e%f") == "gauges/a-b-c-d-e-f.html"


@pytest.mark.parametrize("measure", ["", "/", BASE + "..."])
def test_an_id_with_no_usable_name_is_rejected(measure: str) -> None:
    with pytest.raises(ValueError, match="no usable name"):
        gauge_path(measure)
