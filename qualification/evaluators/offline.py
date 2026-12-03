"""Disconnected native fake-model/graph evaluation; no hosted datasets or providers.

Callers supply a fixture runner that invokes the real worker graph and returns a
freshly authorized RunView. Only safe IDs enter the fake model. Financial fields
remain in the trusted projection and are excluded from evaluation run outputs.
"""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import asdict, dataclass
from typing import Literal
from unittest.mock import patch
from uuid import uuid4

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langsmith import Client, tracing_context
from langsmith.schemas import Example

from eva_force.contracts.types import RunView
from eva_force.trusted.projection import NarrationDraft, project_narration

Failure = Literal["timeout", "refusal", "filtered", "malformed", "false_approval", "wrong_refs"]


@dataclass(frozen=True, slots=True)
class OfflineCase:
    case_id: str
    expected_template: str
    expected_fallback: bool
    failure: Failure | None = None


@dataclass(frozen=True, slots=True)
class EvaluationProjection:
    template_id: str
    fallback_used: bool
    accepted_draft: bool
    fake_model_calls: int
    real_model_calls: int


def _reply(draft: str, failure: Failure | None) -> Iterator[AIMessage | str]:
    if failure == "timeout":
        raise TimeoutError("synthetic_optional_timeout")
    if failure in ("refusal", "filtered"):
        yield AIMessage(content="", additional_kwargs={"refusal": "synthetic_optional_refusal"})
    elif failure == "malformed":
        yield "{invalid"
    elif failure == "false_approval":
        yield '{"templateId":"approved","factRefs":["result"],"eventRefs":[]}'
    elif failure == "wrong_refs":
        yield '{"templateId":"awaiting_review","factRefs":["other-run"],"eventRefs":[]}'
    else:
        yield draft


def evaluate_projection(view: RunView, case: OfflineCase) -> EvaluationProjection:
    """One local scripted fake call, then the actual trusted projection checker."""
    with tracing_context(enabled=False):
        base = project_narration(view)
        selected = NarrationDraft(
            template_id=base.template_id, fact_refs=base.fact_refs, event_refs=base.event_refs
        )
        # The message contains schema-approved IDs only; no amount, subject, source or document.
        safe_prompt = selected.model_dump_json(by_alias=True)
        model = GenericFakeChatModel(messages=_reply(safe_prompt, case.failure), callbacks=[])
        try:
            response = model.invoke(safe_prompt, config={"callbacks": []})
            draft = (
                response.content
                if isinstance(response.content, str)
                and not response.additional_kwargs.get("refusal")
                else ""
            )
        except TimeoutError:
            draft = ""
        projection = project_narration(view, draft)
        return EvaluationProjection(
            template_id=projection.template_id,
            fallback_used=projection.fallback_used,
            accepted_draft=projection.accepted_draft,
            fake_model_calls=1,
            real_model_calls=0,
        )


def run_native_evaluation(
    cases: tuple[OfflineCase, ...], runner: Callable[[str], RunView]
) -> tuple[float, ...]:
    """Use native local Examples/Client.evaluate, explicitly disabling both exports.

    Tests must put an egress-denying boundary around this exact function, including
    its target and evaluator error paths. max_concurrency=0 keeps the canary bounded.
    """
    by_id = {case.case_id: case for case in cases}
    if len(by_id) != len(cases):
        raise ValueError("duplicate_case")

    def target(inputs: Mapping[str, object]) -> dict[str, object]:
        # evaluate's own local tracing scope is insufficient for nested graph callbacks.
        with tracing_context(enabled=False):
            case_id = inputs["case_id"]
            if not isinstance(case_id, str):
                raise ValueError("invalid_case")
            view = runner(case_id)
            return asdict(evaluate_projection(view, by_id[case_id]))

    def evaluator(
        outputs: Mapping[str, object] | None, reference_outputs: Mapping[str, object]
    ) -> dict[str, object]:
        with tracing_context(enabled=False):
            matches = (
                outputs is not None
                and outputs.get("template_id") == reference_outputs["template_id"]
                and outputs.get("fallback_used") == reference_outputs["fallback_used"]
                and outputs.get("fake_model_calls") == 1
                and outputs.get("real_model_calls") == 0
            )
            return {"key": "committed_projection", "score": float(matches)}

    examples = [
        Example(
            id=uuid4(),
            inputs={"case_id": case.case_id},
            outputs={
                "template_id": case.expected_template,
                "fallback_used": case.expected_fallback,
            },
        )
        for case in cases
    ]
    # Pinned 0.14.17 evaluate collects Git metadata even with uploads disabled.
    # This local-only compatibility scope removes metadata collection itself;
    # subprocess/socket guards remain active. No hosted/runtime behavior is changed.
    with (
        tracing_context(enabled=False),
        patch("langsmith.evaluation._runner.ls_env.get_git_info", return_value={}),
    ):
        client = Client(
            api_url="http://127.0.0.1:1",
            api_key="synthetic-offline",
            auto_batch_tracing=False,
            info={},
            omit_traced_runtime_info=True,
        )
        try:
            experiment = client.evaluate(
                target,
                data=examples,
                evaluators=[evaluator],
                upload_results=False,
                disable_evaluator_tracing=True,
                max_concurrency=0,
                num_repetitions=1,
                metadata={"revision_id": "synthetic-offline-v1"},
            )
            scores = []
            for row in experiment:
                feedback = row["evaluation_results"]["results"]
                scores.append(float(feedback[0].score or 0) if feedback else 0.0)
            return tuple(scores)
        finally:
            client.close()
