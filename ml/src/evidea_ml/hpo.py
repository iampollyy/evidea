from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

LAB_ROOTS = ("HP:0001939", "HP:0001871")


@dataclass
class Term:
    id: str
    name: str
    parents: list[str] = field(default_factory=list)
    synonyms: list[str] = field(default_factory=list)


class Ontology:
    def __init__(self, terms: dict[str, Term], alt_ids: dict[str, str], version: str) -> None:
        self.terms = terms
        self.alt_ids = alt_ids
        self.version = version
        self._ancestors = cache(self._compute_ancestors)

    def resolve(self, hpo_id: str) -> str | None:
        hpo_id = self.alt_ids.get(hpo_id, hpo_id)
        return hpo_id if hpo_id in self.terms else None

    def ancestors(self, hpo_id: str) -> frozenset[str]:
        return self._ancestors(hpo_id)

    def _compute_ancestors(self, hpo_id: str) -> frozenset[str]:
        result: set[str] = set()
        for parent in self.terms[hpo_id].parents:
            if parent in self.terms:
                result.add(parent)
                result |= self._ancestors(parent)
        return frozenset(result)

    def is_lab(self, hpo_id: str) -> bool:
        lineage = self.ancestors(hpo_id) | {hpo_id}
        return any(root in lineage for root in LAB_ROOTS)


def load_ontology(path: Path) -> Ontology:
    terms: dict[str, Term] = {}
    alt_ids: dict[str, str] = {}
    version = "unknown"
    current: dict[str, list[str]] | None = None

    def flush() -> None:
        if not current or "true" in current.get("is_obsolete", []):
            return
        term_id = current["id"][0]
        terms[term_id] = Term(
            id=term_id,
            name=current.get("name", [term_id])[0],
            parents=[value.split(" ! ")[0].strip() for value in current.get("is_a", [])],
            synonyms=[value.split('"')[1] for value in current.get("synonym", []) if '"' in value],
        )
        for alt in current.get("alt_id", []):
            alt_ids[alt] = term_id

    with path.open(encoding="utf-8") as handle:
        for raw in handle:
            line = raw.rstrip("\n")
            if line.startswith("data-version:"):
                version = line.split(":", 1)[1].strip()
            if line.startswith("["):
                flush()
                current = {} if line == "[Term]" else None
                continue
            if current is not None and ": " in line:
                key, value = line.split(": ", 1)
                current.setdefault(key, []).append(value)
    flush()
    return Ontology(terms, alt_ids, version)
