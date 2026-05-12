from __future__ import annotations

from .models import RuleEvidence, RuleType

MINERVINI_SOURCE = "《股票魔法师2：像冠军一样思考和交易》"
WYCKOFF_SOURCE = "《威科夫2.0：市场结构、成交量分布与订单流》"
ADAPTED_SOURCE = "项目适配扩展"


def evidence(
    rule_id: str,
    source: str,
    chapter_or_page: str,
    module: str,
    passed: bool,
    details: dict | None = None,
    rule_type: RuleType = RuleType.ORIGINAL,
    score: float | None = None,
) -> RuleEvidence:
    return RuleEvidence(
        rule_id=rule_id,
        rule_type=rule_type,
        source=source,
        chapter_or_page=chapter_or_page,
        module=module,
        passed=passed,
        details=details or {},
        score=score,
    )
