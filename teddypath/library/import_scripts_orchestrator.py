from dataclasses import dataclass

from ..contracts import Failure, Result
from ..skills.plan_skill.plan_skill_use_case import PlanSkillUseCase
from .commit_change.commit_change_use_case import CommitChangeRequest, CommitChangeUseCase, CommittedChange
from .commit_change.publication import Publication
from .import_scripts import ImportScriptsRequest, ImportScriptsUseCase
from .shared.history import Checkpoint
from .shared.records import LibrarySnapshot


@dataclass(frozen=True, slots=True)
class SyncSkillRequest:
    library: LibrarySnapshot
    scripts: ImportScriptsRequest
    checkpoint: Checkpoint


@dataclass(frozen=True, slots=True)
class ImportScriptsOrchestrator:
    import_scripts: ImportScriptsUseCase
    plan_skill: PlanSkillUseCase
    commit_change: CommitChangeUseCase

    def Orchestrate(self, request: SyncSkillRequest) -> Result[CommittedChange]:
        # Resolve the files promised in the original handoff
        imported = self.import_scripts.Execute(request.scripts)

        if isinstance(imported, Failure):
            return imported

        # Validate the completed plan before accepting any of the scripts
        plan = self.plan_skill.Execute(imported.value)

        if isinstance(plan, Failure):
            return plan

        publication = Publication(request.scripts.folder.parent, plan.value)
        change = CommitChangeRequest(request.library, imported.value, request.checkpoint, publication)

        # Commit the imported sources and their TOML together against the verified handoff.
        return self.commit_change.Execute(change)
