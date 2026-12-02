import pytest
from app.security import LoginLimiter
from app.services.chunking import chunk_segments
from app.services.extractors.base import RawSegment
from app.services.generation import parse_citations
from app.services.ingestion.validators import Rejected, sanitize_name, validate_head
from app.services.keyword_index import sanitize_fts_query
from app.services.retrieval import rrf


def test_validators():
    assert validate_head("a.pdf", b"%PDF-1.7 xx")[1] == "pdf"
    with pytest.raises(Rejected): validate_head("a.pdf", b"MZ\x90\x00")        # magic mismatch
    with pytest.raises(Rejected): validate_head("a.exe", b"MZ\x90\x00")        # unsupported
    assert validate_head("a.png", b"\x89PNG\r\n\x1a\n")[1] == "image"
    assert validate_head("a.m4a", b"\x00\x00\x00\x20ftypM4A ")[1] == "audio"
    assert sanitize_name("../../etc/pa ss<>wd.pdf") == "pa ss__wd.pdf"


def test_chunking_pages_and_overlap():
    segs = [RawSegment(" ".join(f"w{i}" for i in range(300)), page_no=1), RawSegment("short page two", page_no=2)]
    ch = chunk_segments(segs, "pdf", 100, 12, lambda t: len(t.split()))
    assert all(c.page_no in (1, 2) for c in ch) and ch[-1].page_no == 2
    assert len(ch) >= 4 and all(c.token_count <= 105 for c in ch)
    assert ch[1].text.split()[0] in ch[0].text.split()                         # overlap
    assert [c.position for c in ch] == list(range(len(ch)))


def test_chunking_audio_segments_whole():
    segs = [RawSegment("a b c", start_time=0, end_time=2), RawSegment("d e f", start_time=2, end_time=5), RawSegment("g h", start_time=5, end_time=6)]
    ch = chunk_segments(segs, "audio", 6, 0, lambda t: len(t.split()))
    assert (ch[0].start_time, ch[0].end_time) == (0, 5) and ch[1].start_time == 5


def test_rrf():
    s = rrf([["a", "b", "c"], ["b", "a"]])
    assert s["a"] == s["b"] > s["c"]
    assert abs(s["a"] - (1 / 61 + 1 / 62)) < 1e-9


def test_fts_sanitize():
    q = sanitize_fts_query('AND "quote" NEAR(x) * -- drop;')
    assert '"' in q and "*" not in q and "--" not in q and ";" not in q
    assert sanitize_fts_query("!!!") == ""


def test_citation_parsing():
    a, cited, unc = parse_citations("Yes [1][5]. Also [2, 9].", 2)
    assert "[5]" not in a and "[9]" not in a and cited == [1, 2] and not unc
    assert parse_citations("No markers here", 3)[2] is True


def test_login_limiter():
    l = LoginLimiter(3, 60)
    for _ in range(3): l.fail("u")
    assert l.locked_for("u") > 0
    l.ok("u"); assert l.locked_for("u") == 0
