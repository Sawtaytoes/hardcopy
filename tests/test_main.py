"""The command line, with no printer on the network.

``ipp`` is replaced with fakes, so nothing here opens a socket.
"""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from hardcopy import __main__ as cli
from hardcopy import ipp


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--dpi", "0"], "positive whole number"),
        (["--dpi", "-5"], "positive whole number"),
        (["--margin", "-1"], "zero or a positive number"),
        (["--margin", "nan"], "zero or a positive number"),
        (["--margin", "inf"], "zero or a positive number"),
        (["--margin", "4.25"], "no printable area"),
        (["--page", "a4", "--margin", "4.2"], "no printable area"),
    ],
)
def test_cli_refuses_a_page_with_nothing_to_print_on(options, message, capsys):
    # The photo does not exist: the options must be refused before anything is read.
    with pytest.raises(SystemExit) as stop:
        cli.run(["prepare", "missing.jpg", *options])
    assert stop.value.code == 2
    assert message in capsys.readouterr().err


def write_photos(tmp_path, count: int) -> list[str]:
    paths = []
    for number in range(1, count + 1):
        photo = np.full((400, 300, 3), 230, np.uint8)
        cv2.line(photo, (40, 200), (260, 200), (20, 20, 20), 3)
        path = tmp_path / f"page{number}.png"
        cv2.imwrite(str(path), photo)
        paths.append(str(path))
    return paths


def test_cli_names_the_pages_already_sent_when_a_later_page_fails(tmp_path, monkeypatch,
                                                                  capsys):
    jobs = iter([11, ipp.IppError("printer refused the document (0x0507) {}")])

    def print_document(*_args, **_kwargs):
        result = next(jobs)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(ipp, "validate", lambda *a, **k: {})
    monkeypatch.setattr(ipp, "print_document", print_document)
    monkeypatch.setattr(ipp, "wait_until_idle", lambda *a, **k: pytest.fail("must not wait"))

    photos = write_photos(tmp_path, 3)
    assert cli.run(["print", *photos, "--host", "printer.invalid", "--dpi", "50"]) == 1
    error = capsys.readouterr().err
    assert "page 2/3 (page2.png) failed" in error
    assert "0x0507" in error
    assert "Already sent: page 1 (page1.png)" in error
    assert "page3.png" not in error


def test_cli_says_none_were_sent_when_the_first_page_fails(tmp_path, monkeypatch, capsys):
    def refuse(*_args, **_kwargs):
        raise ipp.IppError("printer refused the document (0x0507) {}")

    monkeypatch.setattr(ipp, "validate", lambda *a, **k: {})
    monkeypatch.setattr(ipp, "print_document", refuse)

    photos = write_photos(tmp_path, 2)
    assert cli.run(["print", *photos, "--host", "printer.invalid", "--dpi", "50"]) == 1
    assert "Already sent: none" in capsys.readouterr().err
