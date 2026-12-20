# 13. The reviewer's findings on the check and the MCP helper

Status: open

Advisory findings on PR #2874, read after it merged.

- [ ] The skill says to stop an unidentified listener on the port; only a confirmed MCP server may be stopped
- [ ] `init` clears a working installation before the new one is known to install
- [ ] The sign-in check passes a discovery document with no token endpoint, and crashes on one that is not an object
- [ ] The check waits for a whole response body, so a streaming answer can hold it
- [ ] `status` takes two databases' tables of one schema and name as one table: judge whether an import can hold that
- [ ] Learning → skill
