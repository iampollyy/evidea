import gzip
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from evidea_ml.dataset import load_features
from evidea_ml.hpo import load_ontology
from evidea_ml.lab_mapping import LabMapping, Panel, load_mapping, load_panels, validate
from evidea_ml.mimic import read_table, table_path
from evidea_ml.orphadata import (
    read_icd10,
    read_natural_history,
    read_phenotypes,
    read_synonyms,
    release_of,
)

OBO = """format-version: 1.2
data-version: hp/releases/2026-09-01

[Term]
id: HP:0000001
name: All

[Term]
id: HP:0001939
name: Abnormality of metabolism/homeostasis
is_a: HP:0000001 ! All

[Term]
id: HP:0003074
name: Hyperglycemia
alt_id: HP:0000831
synonym: "High blood sugar" EXACT []
is_a: HP:0001939 ! Abnormality of metabolism/homeostasis

[Term]
id: HP:0001250
name: Seizure
is_a: HP:0000001 ! All

[Term]
id: HP:9999999
name: Old term
is_obsolete: true

[Typedef]
id: part_of
name: part of
"""

PHENOTYPES = """<?xml version="1.0" encoding="UTF-8"?>
<JDBOR date="2026-06-01" version="1.3.42">
  <HPODisorderSetStatusList>
    <HPODisorderSetStatus>
      <Disorder id="1">
        <OrphaCode>58</OrphaCode>
        <Name>Alexander disease</Name>
        <DisorderType><Name>Disease</Name></DisorderType>
        <HPODisorderAssociationList>
          <HPODisorderAssociation>
            <HPO><HPOId>HP:0003074</HPOId><HPOTerm>Hyperglycemia</HPOTerm></HPO>
            <HPOFrequency><Name>Very frequent (99-80%)</Name></HPOFrequency>
          </HPODisorderAssociation>
          <HPODisorderAssociation>
            <HPO><HPOId>HP:0001250</HPOId><HPOTerm>Seizure</HPOTerm></HPO>
            <HPOFrequency><Name>Unknown frequency</Name></HPOFrequency>
          </HPODisorderAssociation>
        </HPODisorderAssociationList>
      </Disorder>
    </HPODisorderSetStatus>
  </HPODisorderSetStatusList>
</JDBOR>
"""

NOMENCLATURE = """<?xml version="1.0" encoding="UTF-8"?>
<JDBOR date="2026-06-01" version="1.3.42">
  <DisorderList>
    <Disorder id="1">
      <OrphaCode>58</OrphaCode>
      <Name>Alexander disease</Name>
      <DisorderType><Name>Disease</Name></DisorderType>
      <SynonymList><Synonym>AxD</Synonym><Synonym> </Synonym></SynonymList>
      <ExternalReferenceList>
        <ExternalReference>
          <Source>ICD-10</Source><Reference>E75.2</Reference>
          <DisorderMappingRelation><Name>E (Exact mapping)</Name></DisorderMappingRelation>
          <DisorderMappingValidationStatus><Name>Validated</Name></DisorderMappingValidationStatus>
        </ExternalReference>
        <ExternalReference>
          <Source>ICD-10</Source><Reference>G31.8</Reference>
          <DisorderMappingRelation><Name>BTNT (broader)</Name></DisorderMappingRelation>
          <DisorderMappingValidationStatus><Name>Validated</Name></DisorderMappingValidationStatus>
        </ExternalReference>
        <ExternalReference>
          <Source>ICD-10</Source><Reference>E75.9</Reference>
          <DisorderMappingRelation><Name>NTBT (narrower)</Name></DisorderMappingRelation>
          <DisorderMappingValidationStatus><Name>Not yet validated</Name></DisorderMappingValidationStatus>
        </ExternalReference>
        <ExternalReference>
          <Source>OMIM</Source><Reference>203450</Reference>
        </ExternalReference>
      </ExternalReferenceList>
      <DisorderDisorderAssociationList>
        <Disorder id="2"><OrphaCode>999</OrphaCode></Disorder>
      </DisorderDisorderAssociationList>
    </Disorder>
  </DisorderList>
</JDBOR>
"""

NATURAL_HISTORY = """<?xml version="1.0" encoding="UTF-8"?>
<JDBOR date="2026-06-01" version="1.3.42">
  <DisorderList>
    <Disorder id="1">
      <OrphaCode>58</OrphaCode>
      <Name>Alexander disease</Name>
      <DisorderType><Name>Disease</Name></DisorderType>
      <AverageAgeOfOnsetList>
        <AverageAgeOfOnset><Name>Infancy</Name></AverageAgeOfOnset>
        <AverageAgeOfOnset><Name>Adult</Name></AverageAgeOfOnset>
      </AverageAgeOfOnsetList>
      <TypeOfInheritanceList>
        <TypeOfInheritance><Name>Autosomal dominant</Name></TypeOfInheritance>
      </TypeOfInheritanceList>
    </Disorder>
  </DisorderList>
</JDBOR>
"""


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_ontology_resolves_alt_ids_and_skips_obsolete_terms(tmp_path: Path) -> None:
    ontology = load_ontology(write(tmp_path / "hp.obo", OBO))

    assert ontology.version == "hp/releases/2026-09-01"
    assert "HP:9999999" not in ontology.terms
    assert "part_of" not in ontology.terms
    assert ontology.resolve("HP:0000831") == "HP:0003074"
    assert ontology.resolve("HP:1234567") is None
    assert ontology.terms["HP:0003074"].synonyms == ["High blood sugar"]
    assert ontology.ancestors("HP:0003074") == {"HP:0001939", "HP:0000001"}


def test_lab_terms_descend_from_the_lab_roots(tmp_path: Path) -> None:
    ontology = load_ontology(write(tmp_path / "hp.obo", OBO))

    assert ontology.is_lab("HP:0003074")
    assert ontology.is_lab("HP:0001939")
    assert not ontology.is_lab("HP:0001250")


def test_phenotypes_keep_known_frequencies_only(tmp_path: Path) -> None:
    path = write(tmp_path / "product4.xml", PHENOTYPES)
    disorder = read_phenotypes(path)["58"]

    assert release_of(path).version == "1.3.42"
    assert release_of(path).date == "2026-06-01"
    assert disorder.disorder_type == "Disease"
    assert [(p.hpo_id, p.frequency) for p in disorder.phenotypes] == [("HP:0003074", 0.9)]


def test_icd10_keeps_validated_exact_and_narrower_mappings(tmp_path: Path) -> None:
    path = write(tmp_path / "product1.xml", NOMENCLATURE)

    assert read_icd10(path) == {"58": {"E75.2": "E"}}
    assert read_synonyms(path) == {"58": ["Alexander disease", "AxD"]}


def test_natural_history_lists_onsets_and_inheritance(tmp_path: Path) -> None:
    path = write(tmp_path / "product9.xml", NATURAL_HISTORY)

    assert read_natural_history(path) == {"58": (["Infancy", "Adult"], ["Autosomal dominant"])}


def test_release_of_an_empty_file_is_a_parse_error(tmp_path: Path) -> None:
    path = write(tmp_path / "empty.xml", "")
    with pytest.raises(ET.ParseError):
        release_of(path)


def test_lab_mapping_validation_reports_every_problem(tmp_path: Path) -> None:
    panels = load_panels(
        write(
            tmp_path / "panels.csv",
            "panel,panel_name,category,category_name\nCBC,Complete blood count,HEM,Haematology\n",
        )
    )
    header = "itemid,mimic_label,mimic_unit,code,name,panel,unit\n"
    mapping = load_mapping(
        write(
            tmp_path / "mapping.csv",
            header
            + "51222,Hemoglobin,g/dL,HGB,Haemoglobin,CBC,g/dL\n"
            + "51222,Hemoglobin,g/dL,HGB2,Haemoglobin,LFT,g/dL\n"
            + f"51265,Platelets,K/uL,{'X' * 51},Platelets,CBC,{'u' * 31}\n",
        )
    )

    assert panels == {"CBC": Panel("CBC", "Complete blood count", "HEM", "Haematology")}
    assert mapping[0] == LabMapping(
        "51222", "Hemoglobin", "g/dL", "HGB", "Haemoglobin", "CBC", "g/dL"
    )
    assert validate(mapping, panels) == [
        "duplicate itemid 51222",
        "HGB2: unknown panel LFT",
        f"{'X' * 51}: code longer than 50 characters",
        f"{'X' * 51}: unit longer than 30 characters",
    ]
    assert validate(mapping[:1], panels) == []


@pytest.mark.parametrize("layout", ["gz", "flat", "folder"])
def test_mimic_tables_are_found_in_every_layout(tmp_path: Path, layout: str) -> None:
    content = "subject_id,gender\n1,F\n2,M\n"
    if layout == "gz":
        with gzip.open(tmp_path / "patients.csv.gz", "wt", encoding="utf-8") as handle:
            handle.write(content)
    elif layout == "flat":
        write(tmp_path / "patients.csv", content)
    else:
        (tmp_path / "patients.csv").mkdir()
        write(tmp_path / "patients.csv" / "patients.csv", content)

    assert table_path(tmp_path, "patients").is_file()
    assert [row["gender"] for row in read_table(tmp_path, "patients")] == ["F", "M"]


def test_missing_mimic_table_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="labevents.csv not found"):
        table_path(tmp_path, "labevents")


def test_features_load_demographics_labs_and_labels(tmp_path: Path) -> None:
    path = write(
        tmp_path / "features.csv",
        "subject_id,hadm_id,labels,sources,admission_icd10,gender,age,51222_min,51265_max\n"
        "1,10,ORPHA:1|ORPHA:2,icd,1,M,54,9.5,\n"
        "2,20,,,0,F,,13.1,250\n",
    )
    data = load_features(path)

    assert data.features == ["gender_male", "age", "51222_min", "51265_max"]
    assert data.subjects == ["1", "2"]
    assert data.labels == [{"ORPHA:1", "ORPHA:2"}, set()]
    assert data.icd10.tolist() == [True, False]
    assert data.x[0, :3].tolist() == [1.0, 54.0, 9.5]
    assert math.isnan(data.x[0, 3])
    assert data.x[1, 0] == 0.0
    assert math.isnan(data.x[1, 1])
