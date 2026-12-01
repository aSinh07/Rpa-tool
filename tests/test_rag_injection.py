from backend.injection_guard import InjectionBlocked, scan_untrusted_text
from backend.rag_layer import PolicyRAG


def test_sql_injection_is_blocked():
    try:
        scan_untrusted_text("' OR '1'='1", "email")
        assert False, "SQL injection was not blocked"
    except InjectionBlocked:
        pass


def test_normal_text_is_allowed():
    assert scan_untrusted_text("RPA policy question") == "RPA policy question"


def test_rag_answer_has_citations():
    result = PolicyRAG().answer("Why should retries be idempotent")
    assert result["confidence"] == "grounded"
    assert result["citations"]


def test_rag_refuses_unknown_topic():
    result = PolicyRAG().answer("quantum toaster regulations")
    assert result["confidence"] == "insufficient"
