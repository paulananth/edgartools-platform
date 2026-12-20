# A semantic view is an Explore-only contract

A Semantic View answers questions over one business domain. There is one per domain, never one for the platform (operator, 2026-12-20: "need separate semantic view based on domain, mdm and rdm may repeat, not a monolithic"). It is not a physical denormalized table, not a query against Silver, and not part of the Agent Decision Surface. Certifying it does not make it an input to a Trading Decision.

The view has four objects. Facts are the domain's Gold fact tables, each kept at its own grain and never joined to each other. Dimensions come from gold-approved MDM masters and RDM code sets, an RDM Dimension names its approved version, and a Dimension several domains use is repeated in each of their views. A Join links a fact to a Dimension without multiplying the fact's grain. Two Joins may reach the same Dimension when each names a different role. A Metric aggregates facts at their grain. Descriptions and synonyms are words on those objects.

We draft each view from the rules, where the facts, keys, links and definitions already are, so a view cannot differ from Gold.

Rejected alternatives were a platform-wide view, one view per fact (a domain's questions need its facts side by side), a shared dimension view the others depend on, taking the draft from AutoOntology's export (one model over Silver, no metrics), querying Silver, treating certification as agent binding, and calling the view's link an MDM relationship. A later explicit decision may bind one view version into the Agent Decision Surface. This skill does not.
