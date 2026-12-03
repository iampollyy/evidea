import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

FREQUENCIES = {
    "Obligate (100%)": 1.0,
    "Very frequent (99-80%)": 0.9,
    "Frequent (79-30%)": 0.55,
    "Occasional (29-5%)": 0.17,
    "Very rare (<4-1%)": 0.025,
    "Excluded (0%)": 0.0,
}

ICD_RELATIONS = {"E", "NTBT"}


@dataclass(frozen=True)
class Phenotype:
    hpo_id: str
    term: str
    frequency_label: str
    frequency: float


@dataclass
class Disorder:
    orpha_code: str
    name: str
    disorder_type: str
    phenotypes: list[Phenotype] = field(default_factory=list)
    icd10: dict[str, str] = field(default_factory=dict)
    onsets: list[str] = field(default_factory=list)
    inheritance: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Release:
    version: str
    date: str


def _text(element: ET.Element, path: str) -> str:
    return (element.findtext(path) or "").strip()


def _disorders(path: Path) -> Iterator[ET.Element]:
    for _, element in ET.iterparse(path, events=("end",)):
        if (
            element.tag == "Disorder"
            and element.find("OrphaCode") is not None
            and element.find("DisorderType") is not None
        ):
            yield element
            element.clear()


def release_of(path: Path) -> Release:
    for _, element in ET.iterparse(path, events=("start",)):
        return Release(element.get("version", "unknown"), element.get("date", "unknown"))
    return Release("unknown", "unknown")


def read_phenotypes(path: Path) -> dict[str, Disorder]:
    result: dict[str, Disorder] = {}
    for element in _disorders(path):
        code = _text(element, "OrphaCode")
        disorder = Disorder(
            orpha_code=code,
            name=_text(element, "Name"),
            disorder_type=_text(element, "DisorderType/Name"),
        )
        for association in element.iter("HPODisorderAssociation"):
            label = _text(association, "HPOFrequency/Name")
            if label not in FREQUENCIES:
                continue
            disorder.phenotypes.append(
                Phenotype(
                    hpo_id=_text(association, "HPO/HPOId"),
                    term=_text(association, "HPO/HPOTerm"),
                    frequency_label=label,
                    frequency=FREQUENCIES[label],
                )
            )
        result[code] = disorder
    return result


def read_icd10(path: Path) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for element in _disorders(path):
        codes: dict[str, str] = {}
        for reference in element.iter("ExternalReference"):
            if _text(reference, "Source") != "ICD-10":
                continue
            if _text(reference, "DisorderMappingValidationStatus/Name") != "Validated":
                continue
            relation = _text(reference, "DisorderMappingRelation/Name").split(" ")[0]
            if relation in ICD_RELATIONS:
                codes[_text(reference, "Reference")] = relation
        result[_text(element, "OrphaCode")] = codes
    return result


def read_synonyms(path: Path) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for element in _disorders(path):
        names = [_text(element, "Name")]
        names += [(item.text or "").strip() for item in element.iter("Synonym")]
        result[_text(element, "OrphaCode")] = [name for name in names if name]
    return result


def read_natural_history(path: Path) -> dict[str, tuple[list[str], list[str]]]:
    result: dict[str, tuple[list[str], list[str]]] = {}
    for element in _disorders(path):
        onsets = [_text(item, "Name") for item in element.iter("AverageAgeOfOnset")]
        inheritance = [_text(item, "Name") for item in element.iter("TypeOfInheritance")]
        result[_text(element, "OrphaCode")] = (onsets, inheritance)
    return result
