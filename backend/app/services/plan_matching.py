import re
from typing import Iterable, List


def split_comma_list(value: str) -> List[str]:
    """Split comma-separated values (e.g. 'ชย.2, ชฟ.2') into trimmed non-empty tokens."""
    if value is None:
        return []
    return [item.strip() for item in str(value).split(",") if item and item.strip()]


def _normalize_token(text: str) -> str:
    return re.sub(r"\s+", "", str(text or "")).strip().lower()


def teacher_matches_group_plan(
    eligible_plans: Iterable[str],
    group_plan_sheet: str,
    group_id: str = "",
    major: str = "",
    vocational_year: str = "",
) -> bool:
    """
    Determine whether a teacher's eligible plan list ('แผนที่สอนได้', e.g. ['ชย.2', 'ชฟ.2'])
    matches a student group's study plan ('แผ่นงานแผนการเรียน' or group code prefix).

    Supports:
    - Wildcard '*' or 'ทุกแผน'
    - Exact match against plan_sheet (e.g. 'ชย.2' == 'ชย.2')
    - Prefix match with delimiter against plan_sheet or group_id
      (e.g. 'ชย.2' matches 'ชย.2/1', 'ชย.2-1', 'ชย.2 (ภาค 2)', 'ชย.2_2569')
    - Match against '<major><year>' if plan_sheet encodes branch+year
    """
    norm_plans = [_normalize_token(p) for p in eligible_plans if str(p).strip()]
    if not norm_plans:
        return False

    if "*" in norm_plans or "ทุกแผน" in norm_plans:
        return True

    norm_sheet = _normalize_token(group_plan_sheet)
    norm_gid = _normalize_token(group_id)
    norm_major_yr = _normalize_token(f"{major}{vocational_year}") if major else ""

    for ep in norm_plans:
        if ep == norm_sheet or (norm_gid and ep == norm_gid) or (norm_major_yr and ep == norm_major_yr):
            return True
        # Allow plan prefix match followed by non-alphanumeric separator (e.g. 'ชย.2' -> 'ชย.2/1', 'ชย.2-2569')
        for target in (norm_sheet, norm_gid):
            if target and target.startswith(ep) and len(target) > len(ep):
                next_char = target[len(ep)]
                if next_char in ("/", "-", "_", "(", "."):
                    return True
    return False
