"""Tests for the site build: page discovery, rendering, writing, and the command."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from gaugewatch.cli import main
from gaugewatch.models import Reading
from gaugewatch.site import build, pages
from gaugewatch.site.build import (
    SiteError,
    SiteInput,
    load_input,
    page_modules,
    render,
    write_site,
)
from gaugewatch.snapshots import write_snapshot
from gaugewatch.stations import write_stations

NOW = datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
EMPTY = SiteInput(built_at=NOW, snapshots=(), stations=None, problems=())


def test_page_modules_are_discovered() -> None:
    names = [m.__name__.rsplit(".", 1)[-1] for m in page_modules()]
    assert "overview" in names
    assert names == sorted(names)


def test_the_overview_says_when_data_was_collected(
    tmp_path: Path,
) -> None:
    write_snapshot(tmp_path, NOW, [Reading("m1", NOW, 1.0)])
    pages = render(load_input(tmp_path, NOW))
    html = pages["index.html"]
    assert (
        'Data collected <time datetime="2026-12-15T18:00:00+00:00">'
        "15 Dec 2026 18:00 UTC</time>, from 1 measure." in html
    )
    assert "Open Government Licence v3.0" in html
    assert "not endorsed by the Environment Agency" in html
    assert '<html lang="en-GB">' in html


def test_the_site_builds_with_no_data() -> None:
    assert "No data collected yet." in render(EMPTY)["index.html"]


def test_input_carries_stations_and_problems(tmp_path: Path) -> None:
    write_snapshot(tmp_path, NOW, [])
    (tmp_path / "20261215T1700Z.csv.gz").write_bytes(b"corrupt")
    write_stations(tmp_path, NOW, {"items": [{"stationReference": "S1"}, {}]})
    site = load_input(tmp_path, NOW)
    assert site.stations is not None
    assert [s.reference for s in site.stations] == ["S1"]
    assert len(site.problems) == 2
    assert site.latest is not None


def test_two_pages_claiming_one_path_is_an_error() -> None:
    def one(_: SiteInput) -> dict[str, str]:
        return {"a.html": "1"}

    with pytest.raises(SiteError, match="two pages produce a.html"):
        render(EMPTY, [one, one])


@pytest.mark.parametrize("path", ["/etc/x.html", "../x.html", "a/../../x", ""])
def test_a_page_path_must_stay_inside_the_site(path: str) -> None:
    with pytest.raises(SiteError, match="inside the site"):
        render(EMPTY, [lambda _: {path: "x"}])


def test_write_site_writes_pages_and_copies_assets_but_not_hidden_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assets = tmp_path / "assets-src"
    (assets / "css").mkdir(parents=True)
    (assets / "css" / "site.css").write_text("body{}")
    (assets / ".gitkeep").write_text("")
    monkeypatch.setattr(build, "ASSETS", assets)
    out = tmp_path / "out"
    count = write_site({"index.html": "<p>hi</p>", "g/a.html": "a"}, out)
    assert count == 3
    assert (out / "g" / "a.html").read_text() == "a"
    assert (out / "assets" / "css" / "site.css").read_text() == "body{}"
    assert not (out / "assets" / ".gitkeep").exists()


def test_write_site_without_an_assets_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(build, "ASSETS", tmp_path / "missing")
    assert write_site({"index.html": "x"}, tmp_path / "out") == 1


def test_the_command_builds_the_site(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    snapshots, out = tmp_path / "snapshots", tmp_path / "site"
    write_snapshot(snapshots, NOW - timedelta(hours=1), [Reading("m", NOW, 2.0)])
    code = main(
        ["build-site", "--snapshots", str(snapshots), "--output", str(out)],
        clock=lambda: NOW,
    )
    assert code == 0
    assert "file(s) to" in capsys.readouterr().out
    assert "17:00 UTC</time>, from 1 measure." in (out / "index.html").read_text()


def test_the_command_lists_skipped_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "20261215T1700Z.csv.gz").write_bytes(b"corrupt")
    main(
        ["build-site", "--snapshots", str(tmp_path), "--output", str(tmp_path / "o")],
        clock=lambda: NOW,
    )
    assert "gaugewatch: note: 20261215T1700Z.csv.gz" in capsys.readouterr().err


def test_modules_without_a_build_function_are_not_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "t01_helper.py").write_text("VALUE = 1\n")
    (tmp_path / "t01_page.py").write_text(
        "def build(site):\n    return {'p.html': 'p'}\n"
    )
    monkeypatch.setattr(pages, "__path__", [str(tmp_path)])
    (module,) = page_modules()
    assert module.__name__.endswith(".t01_page")
    assert render(EMPTY, [module.build]) == {"p.html": "p"}
