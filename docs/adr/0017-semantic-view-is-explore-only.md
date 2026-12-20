# A semantic view is an Explore-only contract

A Semantic View answers questions over one business domain, and AutoOntology holds it. It is not a physical denormalized table and not part of the Agent Decision Surface: nothing in it is an input to a Trading Decision.

The view covers the domain's Certified silver tables and the MDM and RDM tables that name them; a master or code table that several domains use is in each of them. A Metric aggregates one table at its grain. A Join links a table to its parent without multiplying the grain, and only when the data profile bears it out. Masters and codes are found with a filter (an identifier's namespace, a code set), which the view's worked query shows.

AutoOntology has one model for a database, so a view groups and explains a domain; it does not fence a question in.

Rejected alternatives were one view of the whole platform, a warehouse's own semantic view objects over Gold, and joins taken from names or keys without measuring them. A later explicit decision may bind a view into the Agent Decision Surface.
