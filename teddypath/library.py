"""Per-user settings, draft persistence and step previews."""
from contextlib import AbstractContextManager, nullcontext
import json
import os
from pathlib import Path
from typing import NotRequired, TypedDict
from uuid import uuid4

from .skills import Definition, build, definition, discover, installation, instruction, linked


class Installed(Definition):
    slug: str


class Skill(Definition):
    id: str
    revision: str
    index: int | None
    project: NotRequired[str]
    installed: NotRequired[Installed]


def profile() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    parent = Path(base) if base else Path.home() / ".local" / "share"
    return parent / "TeddyPath"


def _write(file: Path, value: object) -> bytes:
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = file.with_suffix(f".{uuid4()}.tmp")
    try:
        temp.write_bytes(data)
        temp.replace(file)
    finally:
        temp.unlink(missing_ok=True)
    return data


def _load(snapshot: bytes | None) -> list[Skill]:
    if snapshot is None:
        return []
    data: dict[str, object] = json.loads(snapshot)
    if "skills" not in data:
        data.update(id=data["revision"], name="Name a skill")
        data = {"skills": [data]}
    result: list[Skill] = []
    entries = data["skills"]
    if not isinstance(entries, list):
        raise ValueError("Invalid draft library.")
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("Invalid draft library.")
        fields = definition(item)
        draft: Skill = {"name": fields["name"], "description": fields["description"], "steps": fields["steps"],
                         "id": item["id"], "revision": item["revision"],
                        "index": item["index"], "project": item.get("project", "")}
        if item.get("installed"):
            saved = item["installed"]
            draft["installed"] = {**definition(saved), "slug": saved["slug"]}
        result.append(draft)
    return result


def location(value: object) -> tuple[str, Path]:
    if not isinstance(value, str):
        raise ValueError("Choose a skills folder first.")
    exact = value.startswith("folder:")
    base = Path(value.removeprefix("folder:")) if value else Path.home()
    if not base.is_absolute() or str(base).startswith(("//", "\\\\")) or not base.is_dir() or linked(base):
        raise ValueError("Choose an existing local folder.")
    root = base if exact else base / ".claude" / "skills"
    if root.name == "skills" and root.parent.name == ".claude":
        for path in (root.parent, root):
            if path.is_symlink() or (path.exists() and (linked(path) or not path.is_dir())):
                raise ValueError("Choose a regular skills directory.")
        base = root.parent.parent
        return ("" if base == Path.home() else str(base)), root
    return "folder:" + str(root), root


def _mode(skill: Skill) -> str:
    if skill["index"] is None:
        return "edit"
    return "done" if skill["index"] == len(skill["steps"]) else "run"


def _view(skill: Skill) -> dict[str, object]:
    result: dict[str, object] = dict(id=skill["id"], revision=skill["revision"], name=skill["name"])
    result["mode"] = _mode(skill)
    index = skill["index"]
    if index is None:
        old = skill.get("installed")
        result.update(steps=skill["steps"], description=skill["description"],
                      project=skill.get("project", ""), installed=old["slug"] if old else None)
    elif index < len(skill["steps"]):
        result.update(step=index + 1, instruction=instruction(skill["steps"][index]))
    return result


class Library:
    def __init__(self, directory: Path) -> None:
        self.config = directory / "config.json"
        self.file = directory / "skill.json"
        self.snapshot = self.file.read_bytes() if self.file.exists() else None
        self.skills = _load(self.snapshot)

    def saved_location(self) -> str | None:
        if not self.config.exists():
            return None
        data: dict[str, str] = json.loads(self.config.read_bytes())
        if data.get("type") == "personal":
            return ""
        if data.get("type") not in ("project", "folder") or not data.get("path"):
            raise ValueError("Choose a folder to replace the invalid configuration.")
        return ("folder:" if data["type"] == "folder" else "") + data["path"]

    def configure(self, value: object) -> None:
        if not isinstance(value, str) or not value.startswith("folder:"):
            raise ValueError("Choose an existing folder.")
        _, root = location(value)
        discover(root)
        _write(self.config, {"type": "folder", "path": str(root)})

    def browse(self, value: object, folder: str | None = None) -> dict[str, object]:
        project, root = location(value)
        copies = discover(root)
        if folder is not None:
            if folder not in copies:
                raise ValueError("Skill not found.")
            return {"text": copies[folder]}
        items: list[dict[str, object]] = []
        for skill in self.skills:
            if skill.get("project", "") != project:
                continue
            previous = skill.get("installed")
            installed = previous is not None and copies.pop(previous["slug"], None) is not None
            pending = previous is not None and (skill["steps"] != previous["steps"]
                                                or skill["description"] != previous["description"])
            index = skill["index"]
            items.append(dict(id=skill["id"], name=skill["name"], count=len(skill["steps"]),
                              mode=_mode(skill), step=None if index is None else index + 1,
                              installed=installed, pending=pending))
        return {"root": str(root), "items": items, "external": sorted(copies)}

    def change(self, action: str, data: dict[str, object]) -> dict[str, object]:
        selected = self.saved_location()
        project, root = location(selected)
        if action == "create":
            if location(data.get("project", selected))[0] != project:
                raise ValueError("The folder has changed. Reload before saving.")
            fields = definition(data)
            skill: Skill = {"name": fields["name"], "description": fields["description"], "steps": fields["steps"],
                             "id": str(uuid4()), "revision": str(uuid4()),
                            "index": None, "project": project}
            updated = [*self.skills, skill]
        else:
            current = next((s for s in self.skills if s["id"] == data.get("id")
                            and s.get("project", "") == project), None)
            if current is None:
                raise ValueError("Skill not found in the selected folder.")
            if action == "inspect":
                return _view(current)
            if current["revision"] != data.get("revision"):
                raise ValueError("Skill changed. Reload before saving.")
            skill = _transition(current, action, data)
            updated = [skill if s is current else s for s in self.skills]

        if any(s is not skill and s.get("project", "") == project and
               s["name"].casefold() == skill["name"].casefold() for s in updated):
            raise ValueError("Choose a different skill name.")
        publish = action in ("create", "save") and data.get("preview") is not True
        with _publish(root, skill) if publish else nullcontext():
            latest = self.file.read_bytes() if self.file.exists() else None
            if latest != self.snapshot:
                raise ValueError("Library changed in another session. Reopen TeddyPath.")
            self.snapshot = _write(self.file, {"skills": updated})
        self.skills = updated
        return _view(skill)


def _transition(current: Skill, action: str, data: dict[str, object]) -> Skill:
    skill = current.copy()
    skill["revision"] = str(uuid4())
    index = current["index"]
    if action == "edit":
        skill["index"] = None
    elif action == "save" and index is None:
        fields = definition({**current, **data})
        skill["name"] = fields["name"]
        skill["description"] = fields["description"]
        skill["steps"] = fields["steps"]
    elif action == "start" and index is None:
        skill["index"] = 0
    elif action == "complete" and index is not None and index < len(current["steps"]):
        skill["index"] = index + 1
    else:
        raise ValueError("This action is unavailable at the current step.")
    return skill


def _publish(root: Path, skill: Skill) -> AbstractContextManager[None]:
    previous = skill.get("installed")
    plan = build(skill)
    if previous and previous["slug"] != plan.slug:
        raise ValueError("Create a new skill to change its folder name.")
    skill["installed"] = {"name": skill["name"], "description": skill["description"],
                          "steps": skill["steps"], "slug": plan.slug}
    return installation(root, plan, build(previous) if previous else None)
