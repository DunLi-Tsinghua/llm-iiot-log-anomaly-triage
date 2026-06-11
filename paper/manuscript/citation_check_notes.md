# Citation Check Notes

Date: 2026-06-11

Scope: `paper/manuscript/references.bib`, with emphasis on all 2025 entries and any reference whose BibTeX record lacks a page range or article number.

Method: DOI/title/container spot checks against DOI resolver, Crossref-style metadata, publisher pages, and official dataset pages where available. This audit verifies bibliographic plausibility; it does not certify that every manuscript sentence is fully supported by the cited work.

## 2025 References

All 2025 entries below have DOI fields in `references.bib`. Page or article-number status is listed exactly as currently encoded; no metadata was invented during this pass.

| Key | Status |
| --- | --- |
| `aouedi2025intelligentIot` | DOI present; IEEE Communications Surveys & Tutorials; pages 1238--1292 recorded. |
| `wang2025trustworthyEdgeIntelligence` | DOI present; IEEE Communications Surveys & Tutorials; pages 1729--1757 recorded. |
| `le2025semanticLogParsing` | DOI present; ICSE 2025; pages 975--987 recorded. |
| `zhu2025cola` | DOI present; PVLDB; pages 3979--3987 recorded. |
| `he2025weaklySupervisedLog` | DOI present; ICSE 2025; pages 2918--2930 recorded. |
| `chu2025semanticEntityGraph` | DOI present; IEEE TSE; pages 581--594 recorded. |
| `ji2025domainKnowledgeLogLLM` | DOI present; CIKM 2025; pages 1135--1144 recorded. |
| `edemacu2025privacyPrompt` | DOI present; ACM Computing Surveys; pages 1--36 recorded. |
| `das2025securityPrivacyLLM` | DOI present; ACM Computing Surveys; pages 1--39 recorded. |
| `ma2025practitionersLogAD` | DOI present; IEEE TSE; pages 2455--2471 recorded. |
| `islam2025largeScaleCloudAD` | DOI present; ICSE-SEIP 2025; pages 377--388 recorded. |
| `ali2025mlLogADStudy` | DOI present; Empirical Software Engineering; no page range or article number recorded in the BibTeX entry. Flag for final metadata/page verification. |
| `huang2025logrules` | DOI present; Findings of NAACL 2025; pages 452--470 recorded. |
| `li2025hyperiiot` | DOI present; IEEE Transactions on Sustainable Computing; pages 820--829 recorded. |
| `li2025dpsiiot` | DOI present; Computer Communications; article/page identifier 108065 recorded. |

## 2026 / Author-Supplied Reference Note

- `li2025blockchainDigitalTwin`: DOI `10.1145/3772366` resolves to an ACM Computing Surveys record with publication year 2026 and article number 150. The BibTeX year is therefore set to 2026 even though the author-supplied description used 2025.

## Entries Without Conventional Page Ranges

- `loghub_zenodo_2023`: dataset record with DOI `10.5281/zenodo.8196385`; no pages are expected.
- `wu2023logRepresentation`: DOI present; no page range recorded in the BibTeX entry.
- `khan2024impactLogParsing`: DOI present; no page range recorded in the BibTeX entry.
- `ali2025mlLogADStudy`: DOI present; no page range or article number recorded in the BibTeX entry.

## Remaining Citation Warnings

1. Verify final page/article metadata for `ali2025mlLogADStudy` before camera-ready if the publisher page exposes an article number.
2. Verify whether `wu2023logRepresentation` and `khan2024impactLogParsing` should use article numbers rather than blank page fields.
3. Keep `li2025blockchainDigitalTwin` as 2026 unless a publisher record with 2025 final publication metadata is supplied.
