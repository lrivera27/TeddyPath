import json

from ..contracts import Failure, Result, Success
from ..skills.definition import definition, schedule, slug_for
from .shared.history import Commit, Draft, load_history, read_draft, snapshot
from .shared.location import LibraryFiles
from .shared.records import Installed, LibrarySnapshot, Skill, pending


class LoadLibraryUseCase:
    def Execute(self, request: LibraryFiles) -> Result[LibrarySnapshot]:
        # Retain the exact bytes used for the next optimistic concurrency check
        try:
            file = request.drafts
            contents = file.read_bytes() if file.exists() else None
        except OSError as error:
            return Failure.from_error(error)

        # Rehydrate drafts and upgrade legacy history in memory only
        try:
            skills = _load(contents)
        except ValueError as error:
            return Failure.from_error(error)

        return Success(LibrarySnapshot(request, contents, skills))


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
    skills = [_draft(item) for item in entries]
    identities = {(skill["project"], skill["id"]) for skill in skills}
    if len(identities) != len(skills):
        raise ValueError("Duplicate draft identity in the selected library. No changes were made.")

    return skills


def _draft(item: object) -> Skill:
    if not isinstance(item, dict):
        raise ValueError("Invalid draft library.")
    fields = read_draft(item)
    index: object = item.get("index")
    if index is not None and (type(index) is not int or not 0 <= index <= len(schedule(fields["steps"]))):
        raise ValueError("Invalid preview position.")
    if not isinstance(item.get("project", ""), str) or not all(isinstance(item.get(key), str) for key in ("id", "revision")):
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
    if old is not None and pending(skill):
        original: Draft = {"name": old["name"], "description": old["description"], "steps": old["steps"],
                           "model_invocable": old["model_invocable"]}
        history.append({"saved": "", "label": "Installed version", "draft": snapshot(original)})
    history.append({"saved": "", "label": "Original version", "draft": snapshot(skill)})
    return history


def _installed(saved: object) -> Installed:
    if not isinstance(saved, dict) or not isinstance(saved.get("slug"), str):
        raise ValueError("Invalid installed skill record.")
    previous: Installed = {**definition(saved), "slug": saved["slug"]}
    if previous["slug"] != slug_for(previous["name"]):
        raise ValueError("Invalid installed skill folder.")

    manifest: object = saved.get("manifest")
    if manifest is None:
        return previous
    if not isinstance(manifest, dict) or not all(isinstance(digest, str) for digest in manifest.values()):
        raise ValueError("Invalid saved file list.")
    previous["manifest"] = manifest
    return previous
