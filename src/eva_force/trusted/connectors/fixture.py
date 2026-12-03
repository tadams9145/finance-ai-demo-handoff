"""A disconnected read-only source. Records are injected by the fixture composition."""

from datetime import date
from uuid import uuid4

from eva_force.contracts.operations import (
    EvidenceInvalid,
    Operation,
    Profile,
    QueryParameters,
    SourceRecord,
)


class FixtureSource:
    def __init__(self, records: tuple[SourceRecord, ...]):
        self.records = {(row.scope, row.subject, row.period): row for row in records}
        self.reads: list[tuple[Operation, str, date]] = []

    def read(self, parameters: QueryParameters, op: Operation, profile: Profile) -> SourceRecord:
        subject = parameters.subject
        approved = profile.reports if op == Operation.DSR_READ else profile.agreements
        if (
            parameters.scope != profile.scope
            or subject not in approved
            or op not in profile.operations
        ):
            raise EvidenceInvalid("unqualified_read")
        self.reads.append((op, subject, parameters.period))
        record = self.records.get((parameters.scope, subject, parameters.period))
        if record is None:
            raise EvidenceInvalid("missing_source")
        return record.model_copy(update={"execution_id": uuid4().hex})
