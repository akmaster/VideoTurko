"""Assembles studio/index.html from partial files while it is served.

A line of the exact form ``<!-- include partials/NAME.html -->`` (NAME: lowercase letters,
digits, ``_`` or ``-``; spaces before or after the comment are allowed) is replaced by the
bytes of studio/partials/NAME.html. One level only: include lines inside a partial stay as
they are. A page without include lines is served byte for byte as stored.

``srv`` is bound by studio/server.py at import time (see studio/sunucu/__init__.py).
"""

import re
from pathlib import Path

srv = None  # bound by studio/server.py at import time

INCLUDE_LINE = re.compile(rb"^[ \t]*<!-- include partials/([a-z0-9_-]+)\.html -->[ \t]*(\r?)$", re.MULTILINE)


def render_index_html(data: bytes, studio_dir: Path) -> bytes:
    """Returns ``data`` with every include line replaced by its partial.

    Raises FileNotFoundError for a missing partial and ValueError for a partial that resolves
    outside studio/partials (for example through a link). Both end as HTTP 500 in the caller.
    """
    if b"<!-- include partials/" not in data:
        return data
    partials_dir = Path(studio_dir) / "partials"

    def _expand(match: re.Match) -> bytes:
        name = match.group(1).decode("ascii")
        part = partials_dir / f"{name}.html"
        if not srv.is_safe_subpath(part, [partials_dir]):
            raise ValueError(f"partials/{name}.html partials klasörünün dışına çıkıyor")
        if not part.is_file():
            raise FileNotFoundError(f"partials/{name}.html bulunamadı")
        body = part.read_bytes()
        if body.endswith(b"\r\n"):
            body = body[:-2]
        elif body.endswith(b"\n"):
            body = body[:-1]
        return body + match.group(2)

    return INCLUDE_LINE.sub(_expand, data)
