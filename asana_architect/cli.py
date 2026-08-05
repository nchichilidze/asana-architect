from __future__ import annotations

import typer
from sqlalchemy import select

from asana_architect.db import get_session_factory, init_db
from asana_architect.flow_engine import FlowBuildError, build_flow
from asana_architect.formatter import format_sequence
from asana_architect.models import Pose, Transition
from asana_architect.schemas import FlowIntent
from asana_architect.seed.loader import seed_database
from asana_architect.service import GenerateError, generate_from_prompt

app = typer.Typer(
    help="Asana Architect — agent-assisted yoga sequence builder.",
    no_args_is_help=True,
)


@app.command()
def seed() -> None:
    """Create tables and load pose/transition seed data (idempotent)."""
    init_db()
    session = get_session_factory()()
    try:
        pose_count, transition_count = seed_database(session)
        typer.echo(
            f"Seeded {pose_count} poses and {transition_count} transitions "
            f"into data/asana_architect.db"
        )
    finally:
        session.close()


@app.command("poses")
def list_poses() -> None:
    """List all poses in the database."""
    init_db()
    session = get_session_factory()()
    try:
        poses = session.scalars(select(Pose).order_by(Pose.slug)).all()
        if not poses:
            typer.echo("No poses found. Run `asana-architect seed` first.")
            return

        typer.echo(f"{'SLUG':<24} {'NAME':<28} {'DIFF':>4} {'HOLD(s)':>8}")
        typer.echo("-" * 68)
        for pose in poses:
            typer.echo(
                f"{pose.slug:<24} {pose.name:<28} {pose.difficulty:>4} {pose.default_hold_seconds:>8}"
            )
    finally:
        session.close()


@app.command("transitions")
def list_transitions(slug: str = typer.Argument(..., help="Source pose slug")) -> None:
    """List outgoing transitions from a pose."""
    init_db()
    session = get_session_factory()()
    try:
        pose = session.scalar(select(Pose).where(Pose.slug == slug))
        if pose is None:
            typer.echo(f"Pose not found: {slug}")
            raise typer.Exit(code=1)

        transitions = session.scalars(
            select(Transition).where(Transition.from_pose_id == pose.id)
        ).all()
        if not transitions:
            typer.echo(f"No outgoing transitions from {slug}.")
            return

        typer.echo(f"Transitions from {slug}:")
        for transition in transitions:
            target = session.get(Pose, transition.to_pose_id)
            target_slug = target.slug if target else f"id={transition.to_pose_id}"
            typer.echo(f"  -> {target_slug}")
    finally:
        session.close()


@app.command()
def build(
    duration: int = typer.Option(..., "--duration", "-d", help="Target flow duration in minutes"),
    focus: list[str] = typer.Option([], "--focus", "-f", help="Focus tags (repeatable)"),
    difficulty: int = typer.Option(3, "--difficulty", help="Maximum pose difficulty (1-5)"),
) -> None:
    """Build a flow from structured parameters (no LLM)."""
    if duration <= 0:
        typer.echo("Duration must be a positive number of minutes.")
        raise typer.Exit(code=1)

    init_db()
    intent = FlowIntent(
        target_duration_minutes=duration,
        focus_tags=focus,
        difficulty_max=difficulty,
    )
    session = get_session_factory()()
    try:
        steps = build_flow(session, intent)
        typer.echo(format_sequence(steps, include_total=True))
    except FlowBuildError as exc:
        typer.echo(f"Could not build flow: {exc}")
        raise typer.Exit(code=1) from exc
    finally:
        session.close()


@app.command()
def generate(
    prompt: str = typer.Argument(..., help="Natural-language flow description"),
    show_intent: bool = typer.Option(
        False,
        "--show-intent",
        help="Print the parsed FlowIntent JSON before the sequence",
    ),
) -> None:
    """Generate a flow from a natural-language prompt (Ollama if available, else heuristic)."""
    try:
        result = generate_from_prompt(prompt)
    except GenerateError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1) from exc

    typer.echo(f"# provider: {result.provider}")
    if show_intent:
        typer.echo(f"# intent: {result.intent.model_dump_json()}")
    typer.echo(result.sequence)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host"),
    port: int = typer.Option(8000, "--port", "-p", help="Bind port"),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload on code changes"),
) -> None:
    """Start the local chat UI (FastAPI + uvicorn)."""
    try:
        import uvicorn
    except ImportError as exc:
        typer.echo("Install web deps first: pip install -e \".[web]\"")
        raise typer.Exit(code=1) from exc

    typer.echo(f"Asana Architect UI → http://{host}:{port}")
    uvicorn.run(
        "asana_architect.web.app:app",
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    app()
