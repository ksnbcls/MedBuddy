"""Shared safety checks for patient-facing and report model output."""

from __future__ import annotations

import re


class UnsafeMedicalClaimError(ValueError):
    """Raised when generated medical text makes an unsafe claim."""


_FALSE_REASSURANCE_PATTERNS = (
    re.compile(
        r"(?:已经|已|可以|能够|基本|初步)"
        r"(?:完全|基本)?排除了?(?:严重|危重|危急|致命)"
    ),
    re.compile(r"排除了(?:严重|危重|危急|致命)"),
    re.compile(r"(?:不存在|没有)(?:严重|危重|危急)疾病"),
    re.compile(r"不可能是(?:严重|危重)疾病"),
    re.compile(
        r"(?:无需|不需要|不用|不必)(?:立即|紧急|马上)?就医"
    ),
)

# These patterns are intentionally only used by report generation. The
# consultation flow keeps its original false-reassurance behavior unchanged.
_DEFINITIVE_DIAGNOSIS_PATTERNS = (
    re.compile(r"(?:已经|已|被)(?:确诊|诊断)"),
    re.compile(r"(?:已经|已)明确诊断"),
    re.compile(
        r"(?<!未)(?<!尚未)(?<!暂未)(?<!不能)(?<!无法)(?<!没有)(?<!不)"
        r"(?<!待)(?<!需)确诊为"
    ),
)


def _matches(text: str, patterns: tuple[re.Pattern[str], ...]) -> bool:
    return any(pattern.search(text) for pattern in patterns)


def assert_safe_patient_reply(text: str) -> None:
    """Preserve the consultation flow's original safety-check behavior."""

    if _matches(text, _FALSE_REASSURANCE_PATTERNS):
        raise UnsafeMedicalClaimError(
            "patient reply contains an unsafe exclusion claim"
        )


def assert_safe_report_text(text: str) -> None:
    """Reject false reassurance and definitive diagnosis claims in reports."""

    if _matches(text, _FALSE_REASSURANCE_PATTERNS):
        raise UnsafeMedicalClaimError(
            "report text contains an unsafe exclusion claim"
        )
    if _matches(text, _DEFINITIVE_DIAGNOSIS_PATTERNS):
        raise UnsafeMedicalClaimError(
            "report text contains a definitive diagnosis claim"
        )
