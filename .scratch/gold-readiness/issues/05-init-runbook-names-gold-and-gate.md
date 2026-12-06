# Init step 8c and step 9 name the Gold proof and its gate

Status: open
Priority: P2
Type: task
Blocked by: 01, 04

Init step 8c says Gold is built with one command and "done when every view and test passes"
(`docs/runbooks/edgar-intelligence/init.md:111-114`). Step 9 lists the eight checks and does not mention Gold
(`init.md:116`). A reader cannot tell from the runbook whether Gold is proved before a load starts, or what a missing deployer
user looks like.

## Parts

- [ ] Step 8c names the one command, the deployer as its identity, the count of views and tests expected (from the render), and
  the step that reads the result.
- [ ] Step 9 names the Gold check from ticket 01 and the count of checks, and says what a failed Gold check means.
- [ ] Step 8c names the deployer's refusal from ticket 04 and the access root as the place to make the user.
- [ ] Learning → skill: `docs/runbooks/edgar-intelligence/init.md` steps 8c and 9, and data-operations readiness notes.
