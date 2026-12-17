# Qualify an isolated OpenMetadata publication target

Type: task
Status: open
Priority: P2
Blocked by: 76
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)

## Question

How can the generic Rules publisher be exercised against a real, isolated OpenMetadata target without exposing the operator's catalog, credentials or source execution to test writes?

## Evidence

[OpenMetadata: Specify generic verification](77-openmetadata-generic-verification.md) needs a real publication, an interrupted send, removal of an owned test object, and a repeat on one controlled deployment. `bezalel rules catalog publish --root` reconciles the supplied whole-root plan under the fixed `edgartools-rules` database service, writes shared vocabulary and retires absent owned objects. Its CLI has no source-subset or test namespace selector. A small invented Rules root is not safe to publish into the existing service. The [local service guide](../../../skills/openmetadata/LOCAL-SERVER.md#local-instance-and-private-credentials) names the single configured operator instance; [OpenMetadata Deploy](../../../skills/openmetadata-deploy/SKILL.md) manages that instance, not a disposable qualification target.

## Acceptance checklist

- [ ] Select a real version-matched target isolated from the operator instance's catalog, credentials, volumes and source execution, and record how the target's identity and empty fixture scope are proved before writes.
- [ ] Qualify the generic publisher and a harness capable of interrupting one selected request without replacing the real server or weakening the normal ownership checks.
- [ ] Establish authorized lifecycle, reconciliation and disposal for test-owned resources only. Demonstrate that a wrong destination, missing proof of isolation, or ambiguous ownership refuses the write before it reaches the operator instance.
- [ ] Publish the named handoff and evidence for the OpenMetadata verification ticket. Treat approval of test scenarios as separate from lifecycle and write authorization.
- [ ] Learning → skill: name the owning skill section or record none.
