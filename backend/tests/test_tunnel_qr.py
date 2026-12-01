"""The Demo Day QR printed by scripts/tunnel.py must scan in macOS Terminal.

Terminal.app draws block glyphs from the font, and in SF Mono they do not fill the line (they stop 15%
short of the top). Any cell area the glyph misses shows the background colour, so a cell must never
need a glyph to paint its top module: the background is the top module, `▄` (or a space) the bottom.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import qrcode

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import tunnel  # noqa: E402

URL = "https://dates-season-parts-biographies.trycloudflare.com"
CELL = re.compile(r"\x1b\[48;5;(\d+)m(?:\x1b\[38;5;(\d+)m)?(.)")


def _decode_rows(rows: list[str]) -> list[list[bool]]:
    """Turn the printed rows back into the module matrix, reading only background + lower-half colours."""
    dark = str(tunnel._QR_DARK)
    out: list[list[bool]] = []
    for row in rows:
        top, bottom = [], []
        assert row.endswith("\x1b[0m")
        for bg, fg, ch in CELL.findall(row):
            assert ch in (" ", "▄"), f"glyph {ch!r} would leave an unpainted strip"
            assert (ch == "▄") == bool(fg)
            top.append(bg == dark)
            bottom.append((fg or bg) == dark)
        out += [top, bottom]
    return out


def _matrix(border: int = 4) -> list[list[bool]]:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, border=border)
    qr.add_data(URL)
    qr.make(fit=True)
    m = qr.get_matrix()
    return m + [[False] * len(m[0])] * (len(m) % 2)  # odd height: last half-row is light padding


def test_qr_rows_round_trip_to_the_qr_matrix():
    assert _decode_rows(tunnel.qr_rows(URL)) == _matrix()


def test_qr_uses_fixed_black_and_white_with_a_full_quiet_zone():
    rows = tunnel.qr_rows(URL)
    colours = {int(c) for row in rows for bg, fg, _ in CELL.findall(row) for c in (bg, fg) if c}
    assert colours == {16, 231}  # theme-independent cube colours, not themed ANSI 30/107
    m = _decode_rows(rows)
    edges = m[:4] + m[-4:] + [[row[c] for c in (0, 1, 2, 3, -1, -2, -3, -4)] for row in m]
    assert not any(any(e) for e in edges)
