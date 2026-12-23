"""Portable nine-task multi-agent benchmark."""
from .aero import SKILLS, TASKS
from .intent3 import BRIEFS, Executive
from .scenario3 import Scenario


def prompt_for(task, seed, agent, *, mode="plan", brief_id=None):
    """Build the exact text submitted at round zero. Does not contact a model."""
    if mode not in ("plan", "step"):
        raise ValueError("Choose plan or step for a model prompt.")
    if brief_id is not None and (
        task != "collection_delivery" or mode != "plan" or brief_id not in range(len(BRIEFS))
    ):
        raise ValueError("Select a dispatch from 0 to 7 for a collection_delivery plan.")
    sim = Scenario(task, seed)
    if agent not in sim.controlled:
        raise ValueError(f"Choose a controlled agent from {sim.controlled}.")
    brief = "" if brief_id is None else BRIEFS[brief_id]
    return Executive(mode, brief).request(sim.observe(agent))[0]
