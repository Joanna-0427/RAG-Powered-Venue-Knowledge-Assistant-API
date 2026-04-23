from app.services.retrieval import _keyword_score, _tokenize_question


def test_tokenize_drops_short_tokens():
    assert "a" not in _tokenize_question("a bb ccc venue")
    assert "ccc" in _tokenize_question("a bb ccc venue")


def test_keyword_score_hits():
    terms = ["catering", "outside"]
    s = _keyword_score("Outside catering is allowed with approval.", terms)
    assert s > 0.5
