# A missing deployer user is named as a missing user

Status: open
Priority: P3
Type: task

The first deployer login failed with Snowflake JWT error 390144. `skills/data-platform/scripts/snowflake_deploy.py:72` prints
only `Snowflake refused the operation (error <errno>).`, so the operator sees a number. The aws-snowflake-operations skill names
the cause in words: `"JWT token is invalid" means the user is not made yet` (`skills/aws-snowflake-operations/SKILL.md:277`).
The two are not joined.

## Parts

- [ ] Unit test: a connector error with errno 390144 from the deployer's login produces a refusal that says the deployer user is not
  made yet (or is not granted to the role), and names the access root as the place to make it. The test states the expected text
  and fails on the current message.
- [ ] `snowflake_deploy.py` maps that errno to the message; other errnos keep the current text. The message holds no account
  identifier and no key path.
- [ ] Live check: an existing deployer login still succeeds (the first `dbt build` path), recorded as a count of connections.
- [ ] Learning → skill: aws-snowflake-operations (step 4 names the error code and its cause) and the data-platform deploy notes.
