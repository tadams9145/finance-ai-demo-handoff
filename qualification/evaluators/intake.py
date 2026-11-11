"""Offline structured extraction contract. A candidate conveys no read entitlement."""

from typing import Annotated

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langsmith import tracing_context
from pydantic import Field, StrictInt, ValidationError

from eva_force.contracts.types import Identifier, Wire


class AgreementCandidate(Wire):
    agreement: Identifier
    begin: Annotated[StrictInt, Field(ge=0, lt=4096)]
    end: Annotated[StrictInt, Field(gt=0, le=4096)]


def extract_fixture_candidate(excerpt: str, scripted_response: str) -> AgreementCandidate | None:
    """Only explicitly supplied synthetic text can enter this qualification fake."""
    if len(excerpt) > 4096 or len(scripted_response) > 1024:
        return None
    with tracing_context(enabled=False):
        reply = GenericFakeChatModel(messages=iter([scripted_response])).invoke(
            excerpt, config={"callbacks": []}
        )
    if not isinstance(reply.content, str):
        return None
    try:
        candidate = AgreementCandidate.model_validate_json(reply.content)
    except ValidationError:
        return None
    if excerpt[candidate.begin : candidate.end] != candidate.agreement or candidate.end > len(
        excerpt
    ):
        return None
    return candidate
