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
- [x] Provision the operator-approved disposable Linux guest with an independent Docker engine. The guest `dockerd` ran locally with an ID different from the workstation engine and held zero containers and zero volumes. The guest is stopped and retained. (2026-12-17 18:27 ET)
- [ ] Select a real version-matched target isolated from the operator instance's catalog, credentials, volumes and source execution, and record how the target's identity and empty fixture scope are proved before writes.
- [ ] Qualify the generic publisher and a harness capable of interrupting one selected request without replacing the real server or weakening the normal ownership checks.
- [ ] Establish authorized lifecycle, reconciliation and disposal for test-owned resources only. Demonstrate that a wrong destination, missing proof of isolation, or ambiguous ownership refuses the write before it reaches the operator instance.
- [ ] Publish the named handoff and evidence for the OpenMetadata verification ticket. Treat approval of test scenarios as separate from lifecycle and write authorization.
- [ ] Learning → skill: name the owning skill section or record none.

## Qualification handoff — blocked

The operator said “go ahead with the disposable linux vm.” The selected
runner is the local isolated guest `openmetadata-fixture-98`: Ubuntu 24.04
arm64, capped at 2 CPUs, 3 GiB memory and 8 GiB disk. It was created with
file sharing, SSH agent forwarding and host-network access disabled.
No cloud resources or shared catalog lifecycle actions were used.

Both guest root and the `fixture` user lacked the checked host mount and
SSH socket. No workstation credential-variable names were visible in the
fixture shell. Before catalog bootstrap, TCP probes could not reach a
catalog over guest loopback or the checked host aliases. Docker Engine
29.1.3 and Compose 2.40.3 ran against a guest `dockerd` whose engine ID
differed from the workstation engine. The empty engine inventory was
verified before stopping only that guest. The shared catalog still
reported three healthy services and HTTP 200 on its version endpoint.
These are guest checks, not proof of a running isolated OpenMetadata
instance or of every source execution network boundary.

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

Next action: authorize bootstrapping OpenMetadata 2.0.7 **only** inside
`openmetadata-fixture-98`, including that new instance's dedicated
bootstrap credentials and fresh volumes. Recheck the guest boundary and
qualify the release and empty owned scope with read-only evidence before
asking to run the approved publication scenarios. Guest provisioning
approval did not cover catalog bootstrap, fixture publication or teardown.
This ticket and [OpenMetadata: Specify generic verification](77-openmetadata-generic-verification.md)
remain **incomplete**. No OpenMetadata fixture was started, no metadata
was written, and no publisher, interruption or teardown test ran.

Provenance: `7ec2b5209`; the existing workstation lifecycle command ran
under Python 3.12 for status only. The tracker update changed no access.
The disposable guest's bootstrap access is not covered by the platform
audit adapters; no independent access-audit PASS is claimed.
