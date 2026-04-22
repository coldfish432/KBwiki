from kb.utils.slug import pageNameSlug, slugify


def test_slugify_basic() -> None:
    assert slugify("Karpathy LLM Wiki") == "karpathyLlmWiki"


def test_pageNameSlug_preservesChineseTitle() -> None:
    assert pageNameSlug("指令混合") == "指令混合"
    assert pageNameSlug("ROUGE 指标") == "ROUGE指标"
