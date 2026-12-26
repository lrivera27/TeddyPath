from dataclasses import dataclass
from typing import NotRequired

from ...skills.definition import Definition, schedule
from .history import Commit, Draft
from .location import LibraryFiles


class Installed(Definition):
    slug: str
    manifest: NotRequired[dict[str, str]]


class Skill(Draft):
    id: str
    revision: str
    index: int | None
    project: str
    history: list[Commit]
    installed: NotRequired[Installed]


@dataclass(frozen=True, slots=True)
class LibrarySnapshot:
    files: LibraryFiles
    contents: bytes | None
    skills: list[Skill]

    def other_names(self, project: str, current: Skill | None) -> frozenset[str]:
        current_id = current["id"] if current is not None else None
        return frozenset(
            skill["name"].casefold() for skill in self.skills
            if skill["project"] == project and skill["id"] != current_id
        )


def mode(skill: Skill) -> str:
    if skill["index"] is None:
        return "edit"
    return "done" if skill["index"] == len(schedule(skill["steps"])) else "run"


def pending(skill: Skill) -> bool:
    previous = skill.get("installed")
    return previous is not None and (skill["steps"] != previous["steps"]
                                     or skill["model_invocable"] != previous["model_invocable"]
                                     or skill["description"] != previous["description"])
