# The readiness gate shows which account holds the store

Type: task
Status: open

A load was started with a passing gate while the worker file and the deployed logins secret still named the former account's
instance. The gate proves a store is ready, not which account holds it. The check is code: ask before coding.

## Parts

- [ ] A gate check that fails when the worker file's store is not on the account the platform's connection names
- [ ] The same check inside the loader image, from the deployed secret
- [ ] Learning → skill
