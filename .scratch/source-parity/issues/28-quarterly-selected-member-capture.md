# Capture approved members from quarterly datasets

Type: task
Status: open
Blocked by: approved provider request scope and a verified member-only acquisition method.

## Need

Ticket 07's retained archive reader needs REGISTRANT.tsv and SUBMISSION.tsv. Its provider page lists quarterly ZIPs without separate member downloads. Reading selected members after downloading an archive does not satisfy a restriction on downloading other members. Neither range support nor separate-member delivery is verified by a documentation-page read.

Use one generic configured script with an allowed-member list, reusable across quarterly sources. No provider-specific application code or script. Inspect existing capture capabilities before proposing code, and obtain approval before implementing a missing generic capability. The completed delivery must be readable by the existing source engine and retain acquisition provenance and immutable original member bytes.

## Checklist

- [ ] Record approved provider, URLs, request methods, period and allowed-member scope; documentation approval is not data/probe approval
- [ ] Verify a permitted member-only acquisition method; if it uses ranges, refuse a full response before downloading excluded bodies
- [ ] Configure an existing generic capability, or implement the approved generic-script task with behavioral checks for missing members, corruption, changed archive identity and full-response refusal
- [ ] Preserve allowed member bytes, byte counts/hashes, original acquisition provenance and required-member/join-key completeness before publishing delivery receipts
- [ ] Use the supported period/facts/revision contract and add a completed delivery to the source inputs; no recurring schedule implied
- [ ] Prove local load and unchanged replay, then hosted load and catalog readback with one execution at a time
- [ ] Learning → skill
