"""Project a single board or just the current step for the editor."""
from ..skills.definition import fields_for, instruction, schedule, script_folder, section_folders
from ..skills.plan_skill.plan_skill_use_case import SkillPlan
from .shared.records import Skill, mode, pending


def view(skill: Skill) -> dict[str, object]:
    result: dict[str, object] = dict(id=skill["id"], revision=skill["revision"], name=skill["name"],
                                    mode=mode(skill), count=len(skill["steps"]), pending=pending(skill))
    index = skill["index"]
    if index is None:
        return {**result, **_editor_fields(skill)}
    order = schedule(skill["steps"])
    result["count"] = len(order)
    if index == len(order):
        return result
    card = order[index]
    step = fields_for(skill["steps"][card])
    folders = section_folders(skill["steps"])
    result.update(step=index + 1, card=card + 1, visit=order[:index+1].count(card), passes=order.count(card),
                  brief=step.get("brief"), instruction=instruction(step, card + 1, script_folder(folders, card)),
                  title=step.get("title"),
                  script=step.get("script"), verify=step.get("verify"), inputs=step.get("inputs", []),
                  output=step.get("output"), task="python" in step)
    if "routes" in step or "next_step" in step:
        result.update(routes=step.get("routes", {}), next_step=step.get("next_step"))
    folder = folders.get(card)
    if folder is not None:
        header = fields_for(skill["steps"][folder.start])["section"]
        result.update(section=header["name"], section_instruction=header.get("instruction", ""))
    if "tools" in step:
        result["tools"] = step["tools"]
    return result


def _editor_fields(skill: Skill) -> dict[str, object]:
    old = skill.get("installed")
    fields: dict[str, object] = dict(steps=skill["steps"], description=skill["description"], layout=skill.get("layout"),
                                     model_invocable=skill["model_invocable"],
                                     snap=skill.get("snap", False), lines=skill.get("lines", "curved"),
                                     project=skill["project"], installed=old["slug"] if old else None)
    if "alternates" in skill:
        fields["alternates"] = skill["alternates"]
    return fields


def summary(plan: SkillPlan) -> dict[str, object]:
    result: dict[str, object] = dict(slug=plan.slug, format=plan.format, inputs=plan.inputs, files=list(plan.files))
    if plan.sections:
        result["folders"] = {str(index): folder.path for index, folder in plan.sections.items()}
    return result
