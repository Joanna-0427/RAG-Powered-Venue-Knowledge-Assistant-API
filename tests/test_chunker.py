from app.services.chunker import split_into_chunks


def test_chunker_respects_max_and_overlap():
    text = "Hello world. " * 200
    chunks = split_into_chunks(text, max_chars=200, overlap_chars=40)
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c.text) <= 220  # small slack for sentence cut


def test_empty_input():
    assert split_into_chunks("", max_chars=100, overlap_chars=10) == []
