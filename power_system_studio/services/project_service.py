"""Project lifecycle operations shared by the UI and tests."""

from copy import deepcopy
from pathlib import Path

from power_system_studio.domain.project import NetworkProject
from power_system_studio.persistence.project_serializer import ProjectSerializer


class ProjectService:
    """Create, snapshot, save, and open projects."""

    @staticmethod
    def new_project(name: str = "Untitled Project") -> NetworkProject:
        return NetworkProject(name=name)

    @staticmethod
    def snapshot(project: NetworkProject) -> NetworkProject:
        """Return an isolated calculation snapshot safe for a worker thread."""

        return deepcopy(project)

    @staticmethod
    def save(project: NetworkProject, path: str | Path) -> Path:
        project.touch()
        return ProjectSerializer.save(project, path)

    @staticmethod
    def load(path: str | Path) -> NetworkProject:
        return ProjectSerializer.load(path)

