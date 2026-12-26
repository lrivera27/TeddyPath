from dataclasses import dataclass
from pathlib import Path

from ..contracts import Failure, Result
from ..skills.plan_skill.plan_skill_use_case import PlanSkillUseCase
from .commit_change.commit_change_use_case import CommitChangeRequest, CommitChangeUseCase, CommittedChange
from .commit_change.publication import ExportFolder, Publication
from .prepare_draft import PrepareDraftRequest, PrepareDraftUseCase
from .shared.history import Checkpoint
from .shared.location import Location
from .shared.records import LibrarySnapshot, Skill


@dataclass(frozen=True, slots=True)
class SaveSkillRequest:
    library: LibrarySnapshot
    draft: PrepareDraftRequest
    checkpoint: Checkpoint
    target: Path | ExportFolder | None = None
    draft_only: bool = False

    @classmethod
    def from_fields(
        cls,
        library: LibrarySnapshot,
        selected: Location,
        current: Skill | None,
        fields: dict[str, object],
    ) -> "SaveSkillRequest":
        names = library.other_names(selected.project, current)
        draft = PrepareDraftRequest(selected.project, current, fields, names)
        label = fields.get("label", "")
        draft_only = fields.get("draft") is True

        if draft_only or fields.get("preview") is True:
            return cls(library, draft, Checkpoint(label, "Draft saved"), draft_only=draft_only)

        if "export" in fields:
            return cls(library, draft, Checkpoint(label, "Exported copy"), ExportFolder(fields["export"]))

        return cls(library, draft, Checkpoint(label, "Skill saved"), selected.root)


@dataclass(frozen=True, slots=True)
class SaveSkillOrchestrator:
    prepare_draft: PrepareDraftUseCase
    plan_skill: PlanSkillUseCase
    commit_change: CommitChangeUseCase

    def Orchestrate(self, request: SaveSkillRequest) -> Result[CommittedChange]:
        # Prepare the board while preserving its existing installation
        draft = self.prepare_draft.Execute(request.draft)

        if isinstance(draft, Failure):
            return draft

        if request.draft_only:
            local = CommitChangeRequest(request.library, draft.value, request.checkpoint)

            # Unfinished boards need no executable plan
            return self.commit_change.Execute(local)

        # Check every step and render the exact files before any write
        planned = self.plan_skill.Execute(draft.value)

        if isinstance(planned, Failure):
            return planned

        if request.target is None:
            preview = CommitChangeRequest(request.library, draft.value, request.checkpoint)

            # Keep the preview private to the library
            return self.commit_change.Execute(preview)

        publication = Publication(request.target, planned.value)
        change = CommitChangeRequest(request.library, draft.value, request.checkpoint, publication)

        # Publish the approved plan and the new library version together
        return self.commit_change.Execute(change)
