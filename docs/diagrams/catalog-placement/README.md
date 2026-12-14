# OpenMetadata and AutoOntology: data placement

[Interactive Archify diagram](catalog-placement.html) · [SVG preview](catalog-placement.svg)
· [Editable candidate](catalog-placement.json)

The diagram shows where each catalog gets its data and where it keeps its own. It describes placement, not
deployment sizing. The skills [openmetadata](../../../skills/openmetadata/SKILL.md) and
[auto-ontology](../../../skills/auto-ontology/SKILL.md) hold the facts it draws; it carries no source citations.

The HTML passed Archify validation and automated browser checks; it was not reviewed by eye. The SVG is the light export.
GitHub renders the SVG; open the HTML locally to explore.

To regenerate from the repository root:

```bash
node <archify>/bin/archify.mjs finalize architecture \
  docs/diagrams/catalog-placement/catalog-placement.json \
  docs/diagrams/catalog-placement/catalog-placement.html \
  --quality showcase --out-dir .archify/placement-review --json
node <archify>/bin/archify.mjs export-svg architecture \
  docs/diagrams/catalog-placement/catalog-placement.json \
  docs/diagrams/catalog-placement/catalog-placement --theme light
```

Replace `<archify>` with the installed skill directory. Use a fresh `--out-dir` for each browser-check attempt.
