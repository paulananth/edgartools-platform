# Qualifying a match or classification rule

Read this before a matching or classification rule is proposed for activation, and when a rule's precision is argued. It states how to
draw, label and measure so the number means something. Terms follow `CONTEXT.md`; the proof a mastering change needs is in
[the mastering standard](MASTERING-STANDARD.md#proof-for-a-mastering-change).

## Draw, label, measure

- **Tune on development data; qualify on a fresh draw.** A sample that shaped a change cannot qualify it. After any change, draw again
  with a new seed. An allowance written after reading one case removes that case, and every case read while writing it, from the draw.
- **Freeze the labelling standard before the first label,** and freeze it with the rule. A change after that needs a fresh draw.
- **A label answers one question,** such as "is this filer the same legal person as this registry record", and uses only the evidence the
  standard names. Where the evidence does not decide, the label is `unresolved`, and `unresolved` counts as wrong.
- **When the rule reads a category or a code, label from evidence it does not read** (form types, listings and venues before names), so a
  rule is never graded by its own inputs.
- **A case no reading covers goes to the operator.** Labels are judgments from the retained evidence, not an adjudication by the registry.
- **Add a separate adversarial fixture,** hand labelled, selected without reading names. It holds the cases the rule must refuse, and a
  single violation in it is a failure whatever the sample says.
- **State the measure.** A one-sided lower confidence bound (Wilson) on precision against the policy's bar (for an entity type, a stated precision
  target shown by a one-sided 95% lower bound). With zero errors the links needed grow with the target: about 52 for a 95% bar and about
  2,700 for 99.9%, so size the sample from the bar before drawing. A precision measure is not a recall measure; say which one it is. Pin the sample, the fixture and the
  classifier's hashes with the result.
- **Prove each rung on its own links.** A rule that runs in passes is measured pass by pass, on the links that pass adds. Stop
  relaxing where precision falls below the bar; the links of a pass that cannot reach it go to review and are not tuned into passing.
  A pass whose population is too small to reach the bar even with no error waits for a larger population.
- **A rule is inactive until an approval is recorded.** A proposal in the policy file with no approver and no approval time is not an
  activation, and the validator refuses it as one.

## Reading evidence for a legal entity

- **Keep the legal form when names are compared.** Dropping the form from both sides matches a parent with its subsidiary and an
  operating partnership with the entity that sponsors it. Unify spellings first (corporation to corp, a state tag, a leading article); never delete the form.
- **A holding entity, its operating subsidiary, a branch, a fund and a series are different entities** even under one name.
  A foreign issuer and its own registry record in its home jurisdiction are one entity; its local subsidiary or branch is not. A renamed
  entity is one when the former names and the jurisdiction show it. A lapsed or retired registry record still names the entity; a
  duplicate or annulled one never makes a correct link; an inactive one whose filer still files is unresolved.
- **A registered agent's address is no evidence, nor is any address shared by very many entities,** legal or headquarters alike. Exclude
  an address when a routing field marks it (once the source carries one), an agent pattern matches (keep the pattern as versioned reference data), or at least a policy number of entities
  share its key; pick that number with a labelled sample. Compare a business address with a headquarters address, not a mailing address
  (post-office boxes). A country field may hold a state code; a state code means the country that has that state.
- **Address alone cannot tell a parent from its subsidiary,** so the kept legal form and a jurisdiction-conflict veto stay in every pass.
- **Uniqueness runs both ways over the whole population.** One candidate carries the name, counting a registry record's legal and other names and a filer's current and former names, branches
  excluded; and that candidate is the candidate of no other filer. The counts come from the whole source, never from the
  rows a stage happens to hold, so they are pinned evidence the rule reads.
- **A cascade hides conflicts.** A record bound in an early pass never reaches a later pass, so a better match for the same target is
  never seen. Guard the target side (it binds once), count uniqueness over the whole source, and review each pass's links separately.
  Some linkage runs every record through every key and sends conflicts to clerical review instead of cascading.

## An identifier a source states about another authority's

- **A source's own statement of another authority's identifier is a claim,** not a crosswalk. Measure how often it is filled and valid
  (a check digit) and how it agrees with the rule; it supports a match after the rule and never replaces it.
- **A registry's authority code space is not a join.** The entity ids a registration authority holds can be a different class of id
  (fund series, not filers), so equal numbers do not make equal entities.

## Examples

Read while writing this file; none is a ruling.

- Matching SEC filers to GLEIF legal entities: the legal form kept and the jurisdiction or the postal code agreeing raised the measured
  lower bound above the bar that a form-stripping rule missed; registered-agent addresses in Delaware and Cayman are the shared addresses
  that must never count; SEC's own LEI field is filled for very few filers, and GLEIF's SEC registration authority holds
  mostly fund series.
- Linkage practice in national statistics offices: a strict-to-loose cascade reviewed pass by pass (the US Census Bureau), and all keys
  applied with conflicts sent to clerical review where the precision target is highest (the UK Office for National Statistics).
