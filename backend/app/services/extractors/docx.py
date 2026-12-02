from __future__ import annotations
from .base import Extracted, Progress, RawSegment

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def extract(path: str, progress: Progress) -> Extracted:
    import docx
    try:
        d = docx.Document(path)
    except Exception:
        raise ValueError("This Word file could not be opened. It may be corrupted.")
    page, buf, pages = 1, [], {}

    def flush():
        if buf:
            pages.setdefault(page, []).extend(buf)
            buf.clear()

    for el in d.element.body.iterchildren():
        if el.tag == W + "p":
            para = docx.text.paragraph.Paragraph(el, d)
            xml = el.xml
            if 'w:lastRenderedPageBreak' in xml or 'w:br w:type="page"' in xml:
                flush(); page += 1  # approximate page numbering
            t = para.text.strip()
            if t:
                buf.append(("# " + t) if (para.style is not None and para.style.name.lower().startswith("heading")) else t)
        elif el.tag == W + "tbl":
            tbl = docx.table.Table(el, d)
            rows = [[c.text.strip().replace("\n", " ") for c in r.cells] for r in tbl.rows]
            if rows:
                md = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * len(rows[0])]
                md += ["| " + " | ".join(r) + " |" for r in rows[1:]]
                buf.append("\n".join(md))
    flush()
    segs = [RawSegment("\n".join(t), page_no=p) for p, t in sorted(pages.items())]
    return Extracted(segs, page_count=max(pages) if pages else 1, full_text="\n\n".join(s.text for s in segs))
