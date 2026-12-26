"""Per-user settings, draft persistence and step previews."""
from contextlib import AbstractContextManager, contextmanager, nullcontext
import json
from pathlib import Path
import sys
from typing import Iterator, NotRequired
from uuid import uuid4

from .definition import Definition, Problem, definition, fields_for, instruction, schedule, slug_for
from .history import Commit, Draft, checkpoint, layout, load_history, read_draft, record, settings, snapshot
from .runner import profile as profile
from .skills import Plan, implemented, build, discover, installation, legacy_manifest, linked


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


def _write(file: Path, value: object) -> bytes:
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = file.with_suffix(f".{uuid4()}.tmp")
    try:
        temp.write_bytes(data)
        temp.replace(file)
    finally:
        temp.unlink(missing_ok=True)
    return data


@contextmanager
def _saving(profile: Path) -> Iterator[None]:
    # The editor's request lock covers one launch. Protect the snapshot check
    # and publication across launches too. Closing the file releases the lock.
    with (profile / ".save.lock").open("a+b") as lock:
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("Cannot lock the library. Wait for other saves to finish and retry.") from error
        yield


def _installed(saved: object) -> Installed:
    if not isinstance(saved, dict) or not isinstance(saved.get("slug"), str):
        raise ValueError("Invalid installed skill record.")
    previous: Installed = {**definition(saved), "slug": saved["slug"]}
    manifest: object = saved.get("manifest")
    if manifest is None:
        return previous
    if not isinstance(manifest, dict) or not all(isinstance(digest, str) for digest in manifest.values()):
        raise ValueError("Invalid saved file list.")
    previous["manifest"] = manifest
    return previous


def _draft(item: object) -> Skill:
    if not isinstance(item, dict):
        raise ValueError("Invalid draft library.")
    fields = read_draft(item)
    index: object = item.get("index")
    if index is not None and (type(index) is not int or not 0 <= index <= len(schedule(fields["steps"]))):
        raise ValueError("Invalid preview position.")
    if not all(isinstance(item.get(key), str) for key in ("id", "revision")):
        raise ValueError("Invalid draft identity.")
    draft: Skill = {**fields, "id": item["id"], "revision": item["revision"],
                    "index": index, "project": item.get("project", ""),
                    "history": load_history(item.get("history", []))}
    if item.get("installed"):
        draft["installed"] = _installed(item["installed"])
    if not draft["history"]:
        draft["history"] = _legacy_history(draft)
    return draft


def _legacy_history(skill: Skill) -> list[Commit]:
    history: list[Commit] = []
    old = skill.get("installed")
    if old is not None and _pending(skill):
        original: Draft = {"name": old["name"], "description": old["description"], "steps": old["steps"],
                           "model_invocable": old["model_invocable"]}
        history.append({"saved": "", "label": "Installed version", "draft": snapshot(original)})
    history.append({"saved": "", "label": "Original version", "draft": snapshot(skill)})
    return history


def _load(snapshot: bytes | None) -> list[Skill]:
    if snapshot is None:
        return []
    data: object = json.loads(snapshot)
    if not isinstance(data, dict):
        raise ValueError("Invalid draft library.")
    if "skills" not in data:
        data.update(id=data.get("revision"), name="Name a skill")
        return [_draft(data)]
    entries: object = data["skills"]
    if not isinstance(entries, list):
        raise ValueError("Invalid draft library.")
    return [_draft(item) for item in entries]


def location(value: object) -> tuple[str, Path]:
    if not isinstance(value, str):
        raise ValueError("Choose a skills folder first.")
    exact = value.startswith("folder:")
    base = Path(value.removeprefix("folder:")) if value else Path.home()
    if not base.is_absolute() or str(base).startswith(("//", "\\\\")) or not base.is_dir() or linked(base):
        raise ValueError("Choose an existing local folder.")
    root = base if exact else base / ".claude" / "skills"
    if root.name != "skills" or root.parent.name != ".claude":
        return "folder:" + str(root), root
    for path in (root.parent, root):
        if path.is_symlink() or (path.exists() and (linked(path) or not path.is_dir())):
            raise ValueError("Choose a regular skills directory.")
    base = root.parent.parent
    return ("" if base == Path.home() else str(base)), root


def _mode(skill: Skill) -> str:
    if skill["index"] is None:
        return "edit"
    return "done" if skill["index"] == len(schedule(skill["steps"])) else "run"


def _pending(skill: Skill) -> bool:
    previous = skill.get("installed")
    return previous is not None and (skill["steps"] != previous["steps"]
                                     or skill["model_invocable"] != previous["model_invocable"]
                                     or skill["description"] != previous["description"])


def _view(skill: Skill) -> dict[str, object]:
    result: dict[str, object] = dict(id=skill["id"], revision=skill["revision"], name=skill["name"],
                                    mode=_mode(skill), count=len(skill["steps"]), pending=_pending(skill))
    index = skill["index"]
    if index is None:
        old = skill.get("installed")
        result.update(steps=skill["steps"], description=skill["description"], layout=skill.get("layout"),
                      model_invocable=skill["model_invocable"],
                      snap=skill.get("snap", False), lines=skill.get("lines", "curved"),
                      project=skill["project"], installed=old["slug"] if old else None)
        return result
    order = schedule(skill["steps"])
    result["count"] = len(order)
    if index == len(order):
        return result
    card = order[index]
    step = fields_for(skill["steps"][card])
    result.update(step=index + 1, card=card + 1, visit=order[:index+1].count(card), passes=order.count(card),
                  brief=step.get("brief"), instruction=instruction(step, card + 1), title=step.get("title"),
                  script=step.get("script"), verify=step.get("verify"), inputs=step.get("inputs", []),
                  output=step.get("output"), task="python" in step)
    return result


def summary(plan: Plan) -> dict[str, object]:
    return dict(slug=plan.slug, format=plan.format, inputs=plan.inputs, files=list(plan.files))


class Library:
    def __init__(self, directory: Path) -> None:
        self.config = directory / "config.json"
        self.appearance = directory / "appearance.json"
        self.file = directory / "skill.json"
        self.snapshot = self.file.read_bytes() if self.file.exists() else None
        self.skills = _load(self.snapshot)

    def theme(self) -> str:
        try:
            value: object = json.loads(self.appearance.read_bytes())
        except (OSError, ValueError):
            return "light"
        return "dark" if value == "dark" else "light"

    def set_theme(self, theme: object) -> None:
        if theme not in ("light", "dark"):
            raise ValueError("Choose light or dark mode.")
        _write(self.appearance, theme)

    def saved_location(self) -> str | None:
        if not self.config.exists():
            return None
        data: object = json.loads(self.config.read_bytes())
        if not isinstance(data, dict):
            raise ValueError("Invalid folder configuration.")
        if data.get("type") == "personal":
            return ""
        path: object = data.get("path")
        if data.get("type") not in ("project", "folder") or not isinstance(path, str) or not path:
            raise ValueError("Choose a folder to replace the invalid configuration.")
        return ("folder:" if data["type"] == "folder" else "") + path

    def configure(self, value: object) -> None:
        if not isinstance(value, str) or not value.startswith("folder:"):
            raise ValueError("Choose an existing folder.")
        _, root = location(value)
        discover(root)
        _write(self.config, {"type": "folder", "path": str(root)})

    def browse(self, value: object, folder: str | None = None) -> dict[str, object]:
        project, root = location(value)
        copies = discover(root)
        if folder is not None and folder not in copies:
            raise ValueError("Skill not found.")
        if folder is not None:
            return {"text": copies[folder]}

        items: list[dict[str, object]] = []
        for skill in self.skills:
            if skill["project"] != project:
                continue
            previous = skill.get("installed")
            installed = previous is not None and copies.pop(previous["slug"], None) is not None
            index = skill["index"]
            items.append(dict(id=skill["id"], name=skill["name"], count=len(skill["steps"]),
                              mode=_mode(skill), step=None if index is None else index + 1,
                              description=skill["description"], model_invocable=skill["model_invocable"],
                              installed=installed, pending=_pending(skill)))
        return {"root": str(root), "items": items, "external": sorted(copies)}

    def change(self, action: str, data: dict[str, object]) -> dict[str, object]:
        selected = self.saved_location()
        project, root = location(selected)
        current = None if action == "create" else self._find(project, data.get("id"))
        if action == "inspect" and current is not None and data.get("since") == current["revision"]:
            return {"revision": current["revision"]}
        if action == "inspect" and current is not None:
            return _view(current)
        if current is not None and current["revision"] != data.get("revision"):
            raise ValueError("Skill changed. Reload before saving.")
        if action == "history" and current is not None:
            return {"entries": current["history"]}
        if action == "files" and current is not None:
            preview = build(current)
            return {**summary(preview), "contents": {k: v.decode("utf-8") for k, v in preview.files.items()}}
        if current is None and location(data.get("project", selected))[0] != project:
            raise ValueError("The folder has changed. Reload before saving.")

        if action == "sync" and current is not None:
            skill = _sync(root, current)
        else:
            skill = _transition(current, project, action, data)
        updated = [skill if s is current else s for s in self.skills]
        if current is None:
            updated.append(skill)
        if any(s is not skill and s["project"] == project and
               s["name"].casefold() == skill["name"].casefold() for s in updated):
            raise Problem("Choose a different skill name.", "name")

        publication: AbstractContextManager[None] = nullcontext()
        destination: Path | None = None
        if action in ("create", "save"):
            publication, destination = _prepare(root, skill, data)
        if action in ("create", "save", "sync"):
            skill["history"] = checkpoint(skill["history"], skill, action, data)
        self._commit(publication, updated)
        result = _view(skill)
        if destination is not None:
            result["destination"] = str(destination)
        return result

    def _find(self, project: str, selected: object) -> Skill:
        for skill in self.skills:
            if skill["id"] == selected and skill["project"] == project:
                return skill
        raise ValueError("Skill not found in the selected folder.")

    def _commit(self, publication: AbstractContextManager[None], updated: list[Skill]) -> None:
        with _saving(self.file.parent):
            latest = self.file.read_bytes() if self.file.exists() else None
            if latest != self.snapshot:
                raise ValueError("Library changed in another session. Reopen TeddyPath.")
            with publication:
                self.snapshot = _write(self.file, {"skills": updated})
            self.skills = updated


def _sync(root: Path, current: Skill) -> Skill:
    previous = current.get("installed")
    if previous is None or _pending(current) or current["index"] is not None:
        raise ValueError("Open the saved version before importing implementations.")
    manifest = previous.get("manifest")
    if manifest is None:
        raise ValueError("No saved file list.")
    steps, updated = implemented(root / previous["slug"], current["steps"], manifest)
    skill = current.copy()
    skill.update(steps=steps, revision=str(uuid4()))
    build(skill)
    skill["installed"] = {**previous, "steps": steps, "manifest": updated}
    return skill


def _restore(skill: Skill, data: dict[str, object]) -> Skill:
    number = data.get("version")
    history = skill["history"]
    if type(number) is not int or not 1 <= number <= len(history):
        raise ValueError("Choose an existing version.")
    target = history[number - 1]["draft"].copy()
    history = record(history, skill, "Board before restore")
    if "working" in data:
        working = data["working"]
        if not isinstance(working, dict):
            raise ValueError("Invalid working draft.")
        history = record(history, read_draft(working), "Unsaved edits before restore")
    if skill.get("installed"):
        target["name"] = skill["name"]
    skill.pop("layout", None)
    skill.update(target)
    skill["history"] = record(history, skill, f"Restored version {number}", named=True)
    return skill


def _transition(current: Skill | None, project: str, action: str, data: dict[str, object]) -> Skill:
    revision = str(uuid4())
    if current is None:
        return {**definition(data), "id": str(uuid4()), "revision": revision, "index": None, "project": project, "history": []}
    skill = current.copy()
    skill["revision"] = revision
    index = current["index"]
    if action == "restore" and index is None:
        return _restore(skill, data)
    if action == "edit":
        skill["index"] = None
        return skill
    if action == "save" and index is None:
        fields = definition({**current, **data})
        skill.update(fields)
        return skill
    if action == "layout" and index is None:
        settings(skill, data)
        skill["layout"] = layout(data.get("layout"), len(current["steps"]))
        return skill
    if action == "start" and index is None:
        build(skill)
        skill["index"] = 0
        return skill
    if action == "complete" and index is not None and index < len(schedule(current["steps"])):
        skill["index"] = index + 1
        return skill
    raise ValueError("This action is unavailable at the current step.")


def _prepare(root: Path, skill: Skill, data: dict[str, object]) -> tuple[AbstractContextManager[None], Path | None]:
    previous = skill.get("installed")
    settings(skill, data)
    if data.get("layout") is not None:
        skill["layout"] = layout(data["layout"], len(skill["steps"]))
    if len(skill.get("layout", [])) != len(skill["steps"]):
        skill.pop("layout", None)

    if previous and previous["slug"] != slug_for(skill["name"]):
        raise Problem("Create a new skill to change its folder name.", "name")
    if data.get("draft") is True:
        return nullcontext(), None
    plan = build(skill)
    if data.get("preview") is True:
        return nullcontext(), None
    target = data.get("export")
    if "export" in data and (not isinstance(target, str) or not target.startswith("folder:")):
        raise ValueError("Choose a folder for the exported copy.")
    if target is not None:
        _, parent = location(target)
        return installation(parent, plan, None), parent / plan.slug

    manifest = previous.get("manifest") if previous else None
    if previous and manifest is None:
        manifest = legacy_manifest(previous)
    skill["installed"] = {"name": skill["name"], "description": skill["description"],
                          "model_invocable": skill["model_invocable"],
                          "steps": skill["steps"], "slug": plan.slug, "manifest": plan.manifest()}
    return installation(root, plan, manifest), root / plan.slug
