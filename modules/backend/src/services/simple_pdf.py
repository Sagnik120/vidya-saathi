"""A minimal text-only PDF writer (no dependencies).

Used to build the demo textbook and test fixtures: real PDFs whose text pypdf
can extract page by page, so citations to "p. 3" can be checked end to end.
"""
from __future__ import annotations

import textwrap


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", "replace").decode("latin-1")


def make_pdf(pages: list[list[str]], width: int = 595, height: int = 842) -> bytes:
    """pages: each a list of paragraphs. A paragraph starting with '# ' is drawn as a heading."""
    objects: list[bytes] = []

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    bold = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    pages_id = len(objects) + 1 + 2 * len(pages)  # reserved below
    kids = []
    for paragraphs in pages:
        lines: list[tuple[str, bool]] = []
        for para in paragraphs:
            if para.startswith("# "):
                lines += [("", False), (para[2:], True)]
            else:
                lines += [(l, False) for l in textwrap.wrap(para, 88)] + [("", False)]
        ops = ["BT", "14 TL", f"50 {height - 60} Td"]
        for text, is_heading in lines:
            ops.append(f"/F{2 if is_heading else 1} {13 if is_heading else 10} Tf ({_escape(text)}) Tj T*")
        ops.append("ET")
        stream = "\n".join(ops).encode("latin-1", "replace")
        content = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        page = add(("<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R "
                    "/Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> >>"
                    % (pages_id, width, height, content, font, bold)).encode())
        kids.append(page)
    assert len(objects) + 1 == pages_id
    add(("<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(f"{k} 0 R" for k in kids), len(kids))).encode())
    catalog = add(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id)

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, catalog, xref)
    return bytes(out)
