"""The harness around Spec Tracer: an LLM draws a diagram, the core checks it, the findings go back.

Separate from the core on purpose (PLAN, Q11): the core never imports this package and holds no LLM.
The verdict is always the core's, which means Lean's. This package only carries text back and forth.
"""
from .loop import ROUNDS, DrawerFailed, command_drawer, draft_prompt, run

__all__ = ["ROUNDS", "DrawerFailed", "command_drawer", "draft_prompt", "run"]
