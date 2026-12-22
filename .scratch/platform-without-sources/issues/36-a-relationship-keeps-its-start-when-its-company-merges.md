# A relationship keeps its start when its Company merges

Type: task
Status: open
Owner: claude

## Question

A relationship's id is a hash that holds its two masters' ids. When one of them merges into another, the next links build makes a new id,
finds no stored relationship under it, and forgets a start that rests on when the platform first saw it. Measured with invented records on
PostgreSQL: a start of 1 February became 1 March when the Company changed id, and stayed 1 February when it did not. The relationship
itself follows the merged Company. It is so for every kind, and ticket 33 merges about 2,400 pairs of Companies.

## Parts

- [ ] A test per side (the merged Company is the source, and the target), failing first
- [ ] The links build finds a stored relationship by its masters as they are after the merge
- [ ] Two stored relationships that become one keep the earlier start
- [ ] Learning → skill
