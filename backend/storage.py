import json
from pathlib import Path

from models import ProcessedDeck


class ProjectStore:
    def __init__(self, processed_dir: Path):
        self.processed_dir = processed_dir
        self.processed_dir.mkdir(parents=True, exist_ok=True)

    def list_projects(self) -> list[ProcessedDeck]:
        projects: list[ProcessedDeck] = []
        for path in sorted(self.processed_dir.glob("*.json")):
            try:
                projects.append(ProcessedDeck.model_validate_json(path.read_text()))
            except Exception:
                continue
        return projects

    def load_project(self, deck_id: str) -> ProcessedDeck | None:
        for project in self.list_projects():
            if project.id == deck_id:
                return project
        return None

    def save_project(self, deck: ProcessedDeck) -> Path:
        target = self.processed_dir / f"{deck.id}.json"
        target.write_text(json.dumps(deck.model_dump(mode="json"), indent=2))
        return target

    def search_projects(self, query: str, limit: int = 12) -> list[ProcessedDeck]:
        terms = [term for term in query.lower().split() if term]
        if not terms:
            return self.list_projects()[:limit]

        scored: list[tuple[int, ProcessedDeck]] = []
        for project in self.list_projects():
            haystack = json.dumps(project.model_dump(mode="json")).lower()
            score = sum(haystack.count(term) for term in terms)
            if score:
                scored.append((score, project))

        scored.sort(key=lambda item: (-item[0], item[1].project_name))
        return [project for _, project in scored[:limit]]
