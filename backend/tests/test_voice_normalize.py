from app.services.voice.normalize import normalize_utterance, transliterate_devanagari


def test_devanagari_transliteration_and_digits():
    out = transliterate_devanagari("५ पार्ले जी और २ मैगी")
    assert "5" in out
    assert "2" in out
    assert "parle" in out.lower()
    assert "maggi" in out.lower()


def test_spoken_numbers_and_dozen():
    res = normalize_utterance("ek darjan Lifebuoy sabun de do")
    assert len(res.chunks) == 1
    assert res.chunks[0].qty == 12
    assert "lifebuoy" in res.chunks[0].item_text


def test_corrections_and_negations():
    corr = normalize_utterance("teen Parle-G, nahi nahi do hi dena")
    assert len(corr.chunks) == 1
    assert corr.chunks[0].qty == 2

    neg = normalize_utterance("do Maggi aur ek Parle-G dena, Maggi mat dena")
    assert "maggi" in " ".join(neg.negated_phrases)

    pay_corr = normalize_utterance("cash nahi bhaiya upi kar raha hu, do Kurkure")
    assert pay_corr.payment_hint == "upi"
    assert pay_corr.has_correction is True
