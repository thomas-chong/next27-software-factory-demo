"""Exercise the installed ADK in memory only; no model or cloud calls."""
import asyncio
from importlib.metadata import version
import os
from unittest.mock import patch

from .agents import create_coordinator


async def exercise() -> int:
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    service = InMemorySessionService()
    runner = Runner(agent=create_coordinator(), app_name="takehome", session_service=service)
    session = await service.create_session(app_name="takehome", user_id="fixture")
    events = [event async for event in runner.run_async(
        user_id="fixture", session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text="inert sample")]),
    )]
    result = await service.get_session(app_name="takehome", user_id="fixture", session_id=session.id)
    if result is None or result.state["banner_check"]["passed"] is not True:
        raise RuntimeError("in-memory checker did not pass")
    review = result.state["banner_review"]
    if review["recommendation"] != "request_human_review" or review["release_decision"] != "hold":
        raise RuntimeError("review must hold release")
    return len(events)


def blocked(*_args, **_kwargs):
    raise AssertionError("offline SDK smoke attempted network")


def main():
    # Run with a fresh HOME and no credential environment, as in the documented target.
    if any(os.environ.get(name) for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS")):
        raise SystemExit("Use a clean environment without credentials for this offline smoke test.")
    with patch("socket.create_connection", blocked), patch("socket.socket.connect", blocked), patch("socket.socket.connect_ex", blocked):
        count = asyncio.run(exercise())
    print(f"ADK {version('google-adk')}: in-memory workflow passed; {count} events; release held. Not run on Google Cloud.")


if __name__ == "__main__":
    main()
