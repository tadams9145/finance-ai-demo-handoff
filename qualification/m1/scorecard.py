"""Compare predictions with the separately held, provisional 43-case key."""

import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Status = Literal["valid", "empty", "invalid", "refused"]
Disposition = Literal[
    "eligible", "open_change", "additional_review", "insufficient", "outside_scope"
]
ORACLE = Path(__file__).with_name("oracle") / "provisional.json"
SUITE_SIZE = 43
EXTRACTION_MINIMUM = 41


class ScoredLine(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    item: str = Field(min_length=1, max_length=80)
    price: str = Field(pattern=r"^[+-]?[0-9]{1,12}(\.[0-9]{1,6})?$")
    currency: str = Field(pattern=r"^[A-Z]{3}$")


class CaseValue(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    case_id: str = Field(pattern=r"^[0-9a-f]{20}$")
    agreement_id: str = Field(min_length=1, max_length=80)
    extraction_status: Status
    extracted_lines: list[ScoredLine]
    disposition: Disposition
    route: str | None

    @model_validator(mode="after")
    def check_status(self) -> Self:
        if len(self.extracted_lines) > 100 or bool(self.extracted_lines) != (
            self.extraction_status == "valid"
        ):
            raise ValueError("line count disagrees with extraction status")
        return self

    def comparable_facts(self) -> tuple[str, Status, Counter[tuple[str, Decimal, str]]]:
        lines = Counter((v.item, Decimal(v.price), v.currency) for v in self.extracted_lines)
        return self.agreement_id, self.extraction_status, lines


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate field in provisional answer key.")
    return fields


class ProvisionalKey(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    suite: Literal["acr-answer-key@1"]
    approval: Literal["provisional-synthetic"]
    cases: list[CaseValue]

    @model_validator(mode="after")
    def require_cohort(self) -> Self:
        if len(self.cases) != SUITE_SIZE or len({c.case_id for c in self.cases}) != SUITE_SIZE:
            raise ValueError("43 individually labelled case IDs required")
        return self

    @classmethod
    def load(cls) -> tuple[Self, str]:
        payload = ORACLE.read_bytes()
        return (
            cls.model_validate(json.loads(payload, object_pairs_hook=_unique_fields)),
            hashlib.sha256(payload).hexdigest(),
        )

    def rekey(self, mapping: dict[str, str]) -> Self:
        return type(self).model_validate(
            {
                "suite": self.suite,
                "approval": self.approval,
                "cases": [v.model_dump() | {"case_id": mapping[v.case_id]} for v in self.cases],
            }
        )


@dataclass(frozen=True, slots=True)
class Score:
    extraction_passed: int
    routing_passed: int
    missing: tuple[str, ...]
    unexpected: tuple[str, ...]
    duplicates: tuple[str, ...]
    mismatches: tuple[str, ...]

    @property
    def passes_provisional_thresholds(self) -> bool:
        return (
            not (self.missing or self.unexpected or self.duplicates)
            and self.extraction_passed >= EXTRACTION_MINIMUM
            and self.routing_passed == SUITE_SIZE
        )


def score(key: ProvisionalKey, observations: list[CaseValue]) -> Score:
    expected = {case.case_id: case for case in key.cases}
    counts = Counter(case.case_id for case in observations)
    extractions = routes = 0
    mismatches = []
    for value in observations:
        label = expected.get(value.case_id)
        if label is None or counts[value.case_id] != 1:
            continue
        extraction_ok = label.comparable_facts() == value.comparable_facts()
        route_ok = (label.disposition, label.route) == (value.disposition, value.route)
        extractions += extraction_ok
        routes += route_ok
        if not (extraction_ok and route_ok):
            mismatches.append(value.case_id)
    return Score(
        extractions,
        routes,
        tuple(sorted(expected.keys() - counts.keys())),
        tuple(sorted(counts.keys() - expected.keys())),
        tuple(sorted(k for k, n in counts.items() if n > 1)),
        tuple(sorted(mismatches)),
    )
