# A few companies' facts load on their own, timed before the whole set

Status: open
Type: feature

Operator, 2026-12-08: "Load only NVIDIA's complete set in AWS and time it and optimize before the complete load". The load
takes every folder its source's inputs name, so a chosen few have their own input (`picked`) and job
(`company-facts-picked`).

## Parts

- [x] The `picked-*` folders load through their own job and the whole job leaves them out (`test_picked_company_facts_load_on_their_own_and_the_whole_job_never_takes_them` failed first; 750 load and architecture tests pass) (2026-12-08 08:37 ET)
- [ ] One company's facts loaded on AWS, with the finish and the mirror refresh, each step's time recorded
- [ ] The costliest step optimized and measured again
- [ ] The line items and measures read back from Gold
- [ ] The whole load estimated from the measured times
- [ ] Learning → skill
