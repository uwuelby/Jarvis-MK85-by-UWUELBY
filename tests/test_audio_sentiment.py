from memory.audio_sentiment import analyze_text_mood


def test_analyze_positive():
    emo, conf = analyze_text_mood("I am very happy and feeling great today")
    assert emo == "positive"
    assert conf > 0


def test_analyze_empty():
    emo, conf = analyze_text_mood("")
    assert emo == "neutral"
    assert conf == 0.0
