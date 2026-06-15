from adaptive.recommender import check_for_recommendation
from memory.memory_layers import add_short_term


def test_nmap_recommender():
    # ensure recent short-term contains multiple nmap entries
    add_short_term({"text": "run nmap on 192.168.1.1"})
    add_short_term({"text": "scan with nmap -sV"})
    add_short_term({"text": "nmap quick scan"})
    suggestion = check_for_recommendation()
    assert suggestion is not None
    assert "nmap" in suggestion.lower()
