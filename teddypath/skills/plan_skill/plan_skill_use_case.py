from dataclasses import dataclass

from ...contracts import Failure, Result, Success
from ..definition import Definition, Fields, Problem, SectionFolder, Step, fields_for, slug_for
from ..entry import MAX_ENTRY_BYTES, RUNNER, entry
from .render import refinement_files, run_guide, runner_source, workflow_files
from .sections import section_guides
from .validation import Workflow, validate


@dataclass(frozen=True, slots=True)
class SkillPlan:
    slug: str
    files: dict[str, bytes]
    inputs: list[str]
    format: str
    sections: dict[int, SectionFolder]


class PlanSkillUseCase:
    def Execute(self, request: Definition) -> Result[SkillPlan]:
        # Validate scripts, ordering and data dependencies before generating any files
        try:
            slug = slug_for(request["name"])
            steps = self._normalize(request["steps"])
            workflow = validate(steps, request["description"])
        except Problem as error:
            return Failure.from_error(error)

        # Generate one portable plan for the editor, exports and installation
        try:
            plan = self._render(request, slug, steps, workflow)
        except (OSError, UnicodeError) as error:
            return Failure.from_error(error)

        if len(plan.files["SKILL.md"]) > MAX_ENTRY_BYTES:
            fields = "the description or section names" if workflow.sections else "the description"
            return Failure(f"Shorten {fields} or use fewer external inputs.")

        return Success(plan)

    def _normalize(self, steps: list[Step]) -> list[Fields]:
        return [fields_for(step) for step in steps]

    def _render(self, skill: Definition, slug: str, steps: list[Fields], workflow: Workflow) -> SkillPlan:
        fixed = all("script" in step or "brief" in step for step in steps)
        exact = "script" in steps[-1] or "brief" in steps[-1]
        kind = "Fixed script" if fixed else "Guided workflow"
        routed = any("routes" in step or "next_step" in step for step in steps)
        guide = run_guide(workflow.inputs, fixed, exact and not routed, tools=any(step.get("tools") for step in steps))
        if routed:
            guide += "\nIf a branch ends with script output, return its stdout exactly, including whitespace."
        bundle: dict[str, bytes] = {}

        if any("brief" in step for step in steps):
            kind = "Agent handoff"
            bundle.update(refinement_files(skill, steps, workflow))
            guide += "\nFor refinement only, read [REFINE.md](REFINE.md). If a script is missing, request refinement."

        if workflow.sections:
            guides = section_guides(steps, workflow)
            guide += guides.index
            bundle.update(guides.files)

        bundle.update(workflow_files(slug, skill, steps, workflow))
        if not skill["model_invocable"]:
            bundle["agents/openai.yaml"] = b"policy:\n  allow_implicit_invocation: false\n"

        bundle[RUNNER] = runner_source(bool(workflow.sections))
        contents = {"SKILL.md": entry(skill, slug, guide), **bundle}

        return SkillPlan(slug, contents, workflow.inputs, kind, workflow.sections)
