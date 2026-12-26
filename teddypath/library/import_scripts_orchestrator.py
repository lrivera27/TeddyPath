from dataclasses import dataclass

from ..contracts import Failure, Result
from ..skills.plan_skill.plan_skill_use_case import PlanSkillUseCase
from .commit_change.commit_change_use_case import CommitChangeRequest, CommitChangeUseCase, CommittedChange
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

        change = CommitChangeRequest(request.library, imported.value, request.checkpoint)

        # Save the draft without rewriting the agent's files
        return self.commit_change.Execute(change)
