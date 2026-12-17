# Qualify an isolated OpenMetadata publication target

Type: task
Status: claimed
Priority: P2
Blocked by: 76
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)

## Question

How can the generic Rules publisher be exercised against a real, isolated OpenMetadata target without exposing the operator's catalog, credentials or source execution to test writes?

## Evidence

[OpenMetadata: Specify generic verification](77-openmetadata-generic-verification.md) needs a real publication, an interrupted send, removal of an owned test object, and a repeat on one controlled deployment. `bezalel rules catalog publish --root` reconciles the supplied whole-root plan under the fixed `edgartools-rules` database service, writes shared vocabulary and retires absent owned objects. Its CLI has no source-subset or test namespace selector. A small invented Rules root is not safe to publish into the existing service. The [local service guide](../../../skills/openmetadata/LOCAL-SERVER.md#local-instance-and-private-credentials) names the single configured operator instance; [OpenMetadata Deploy](../../../skills/openmetadata-deploy/SKILL.md) manages that instance, not a disposable qualification target.

## Acceptance checklist

- [x] Inventory the configured catalog and available local guest targets. The supported status command reported three healthy operator-catalog services and HTTP 200 from the version endpoint; the local guest inventory returned zero configured guests. No isolated target was identified. (2026-12-16 21:50 ET)
- [ ] Select a real version-matched target isolated from the operator instance's catalog, credentials, volumes and source execution, and record how the target's identity and empty fixture scope are proved before writes.
- [ ] Qualify the generic publisher and a harness capable of interrupting one selected request without replacing the real server or weakening the normal ownership checks.
- [ ] Establish authorized lifecycle, reconciliation and disposal for test-owned resources only. Demonstrate that a wrong destination, missing proof of isolation, or ambiguous ownership refuses the write before it reaches the operator instance.
- [ ] Publish the named handoff and evidence for the OpenMetadata verification ticket. Treat approval of test scenarios as separate from lifecycle and write authorization.
- [ ] Learning → skill: name the owning skill section or record none.

## Qualification handoff — blocked

Use an approved dedicated guest or test runner with an independent Docker
engine. Prefer an existing approved fixture runner; otherwise provision a
disposable guest only after the operator chooses its location and authorizes
its lifecycle. Preserve the workstation catalog. A different source name,
Rules worktree, port, or Compose home alone is not isolation: the supported
lifecycle command fixes the Compose project, and the publisher uses the
same native service and shared vocabulary for each whole-root plan.

Before any fixture write, record all of the following in this ticket:

- The logical guest and Docker engine, independent networks and volumes,
  and proof that the host Docker socket, workstation credentials and source
  execution endpoints are not accessible to the fixture runner.
- A release check against the fixture endpoint, a distinct authenticated
  fixture principal and read-only enumeration proving the intended catalog
  scope is empty. HTTP 200 from a public version endpoint is not identity
  or ownership evidence.
- The approved assembled Rules revision and complete expected write and
  removal scope. Use independent test credentials from private configuration
  only; fail closed before sending if the endpoint, scope or proof differs.
- The exact test-owned teardown and the owner who confirms it. Do not
  initialize, stop, reconfigure or delete the workstation catalog.

Use the normal Rules publisher against that bound test destination. For
interruption qualification, intercept exactly one approved fixture request at
the test client's transport boundary while forwarding the other requests to
the real server. Independently read the native state before and after recovery.
A synthetic response or an HTTP acknowledgement alone is not a proof.

Next action: choose the approved isolated runner and record its identity
before any lifecycle or publication authorization. The four approved
verification scenarios do not supply that authorization. This ticket and
[OpenMetadata: Specify generic verification](77-openmetadata-generic-verification.md)
remain **incomplete**. No fixture was provisioned, no catalog metadata was
written, and no interruption or teardown was tested.

Provenance: `d2464b038`; checked the repository lifecycle and publisher
entrypoints. The workstation status check used Python 3.12 and performed
only a version endpoint GET and local service inspection. Access audit:
not applicable to this tracker change; no role, credential, connection,
grant or audited setting changed.
