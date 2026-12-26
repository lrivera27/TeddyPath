"""Wire only the library workflows needed by the selected entry point."""
from ..skills.plan_skill.plan_skill_use_case import PlanSkillUseCase
from .commit_change.commit_change_use_case import CommitChangeUseCase
from .import_scripts import ImportScriptsUseCase
from .import_scripts_orchestrator import ImportScriptsOrchestrator
from .prepare_draft import PrepareDraftUseCase
from .save_skill_orchestrator import SaveSkillOrchestrator


def create_save_skill_orchestrator() -> SaveSkillOrchestrator:
    return SaveSkillOrchestrator(PrepareDraftUseCase(), PlanSkillUseCase(), CommitChangeUseCase())


def create_import_scripts_orchestrator() -> ImportScriptsOrchestrator:
    return ImportScriptsOrchestrator(ImportScriptsUseCase(), PlanSkillUseCase(), CommitChangeUseCase())
