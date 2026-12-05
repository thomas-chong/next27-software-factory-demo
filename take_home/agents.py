"""Tool-free ADK role rehearsal. Not yet run on Google Cloud.

Uses the ADK agent-template workflow API (tested locally with ADK 2.14.0) documented at:
https://adk.dev/agents/workflow-agents/sequential-agents/
https://adk.dev/agents/custom-agents/
https://adk.dev/sessions/state/

No model, credentials, repository access, arbitrary tasks, or release operations.
The factories import ADK lazily so the independent checker can run offline.
"""
from dataclasses import asdict, dataclass
from typing import AsyncGenerator

from factory import ARTIFACT, CANDIDATE, DIGEST, SPEC


@dataclass(frozen=True)
class BannerCandidate:
    candidate: str
    spec: str
    artifact: str
    digest: str


SAMPLE = BannerCandidate(CANDIDATE, SPEC, ARTIFACT, DIGEST)


def check_candidate(candidate: BannerCandidate) -> bool:
    """Independent exact validation against the immutable demo fixture."""
    return type(candidate) is BannerCandidate and all(
        type(value) is str for value in asdict(candidate).values()
    ) and candidate == SAMPLE


def _decode_candidate(data: object) -> BannerCandidate | None:
    if type(data) is not dict or set(data) != {"candidate", "spec", "artifact", "digest"}:
        return None
    return BannerCandidate(**data)


def _fixture_matches(state: dict) -> bool:
    return check_candidate(_decode_candidate(state.get("banner_candidate")))


def _event(author, ctx, delta):
    from google.adk.events import Event, EventActions

    return Event(author=author, invocation_id=ctx.invocation_id,
                 actions=EventActions(state_delta=delta))


def create_checker():
    from google.adk.agents import BaseAgent
    from google.adk.agents.invocation_context import InvocationContext
    from google.adk.events import Event

    class Checker(BaseAgent):
        async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
            passed = _fixture_matches(ctx.session.state)
            yield _event(self.name, ctx, {"banner_check": {
                "invocation_id": ctx.invocation_id, "passed": passed,
                "digest": DIGEST if passed else None,
            }})

    return Checker(name="checker", description="Validate the fixed banner fixture independently.")


def create_reviewer():
    from google.adk.agents import BaseAgent
    from google.adk.agents.invocation_context import InvocationContext
    from google.adk.events import Event

    class Reviewer(BaseAgent):
        async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
            check = ctx.session.state.get("banner_check")
            passed = (_fixture_matches(ctx.session.state) and type(check) is dict
                      and check.get("passed") is True
                      and check.get("invocation_id") == ctx.invocation_id
                      and check.get("digest") == DIGEST)
            yield _event(self.name, ctx, {"banner_review": {
                "recommendation": "request_human_review" if passed else "reject",
                "digest": DIGEST if passed else None,
                "human_approval": "not_obtained",
                "release_decision": "hold",
            }})

    return Reviewer(name="reviewer", description="Recommend only; never grant approval.")


def create_coordinator():
    from google.adk.agents import BaseAgent, SequentialAgent
    from google.adk.agents.invocation_context import InvocationContext
    from google.adk.events import Event

    class PrepareFixture(BaseAgent):
        async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
            # Ignore conversation input; initialize only this inert fixture.
            yield _event(self.name, ctx, {"banner_candidate": asdict(SAMPLE),
                                         "banner_check": None, "banner_review": None})

    return SequentialAgent(name="coordinator", description="Run the fixed sample in order.",
                           sub_agents=[PrepareFixture(name="prepare_fixture"),
                                       create_checker(), create_reviewer()])
