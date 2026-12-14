# What the primary sources say about the catalog, the ontology and quality

Type: research
Status: resolved
Blocked by: none

## Question

What do OpenMetadata, AutoOntology, the Open Data Contract Standard and OpenLineage document about ingesting any data, carrying data quality, and exposing neutral contracts, and what do they not say?

## Answer

Written in `docs/research/catalog-ontology-decoupling-2026-12-13.md`, from the sources' own pages, the 2.0.7 schemas and the repository's skills. In short: the neutral seam the sources support is a platform-owned, versioned inventory exported from the rules, projected one way into each consumer. OpenMetadata accepts quality results over REST and defines test cases that it need not execute. AutoOntology documents no quality object and imports only from databases. ODCS defines quality checks but names no executor. The note lists ten open decisions.

## Parts

- [x] The research note written, each claim cited to its source (an agent read the primary sources and the repository's skills) (2026-12-13 22:04 ET)
- [x] Learning → skill: none; the note is the learning, and the tickets take its open decisions (2026-12-13 22:04 ET)
