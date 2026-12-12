# No source's pipeline sits in the platform's rules folder

Type: task
Status: open
Blocked by: none

## Question

`rules/pipelines/sec.thirteenf.extract/pipeline.yaml` is one source's pipeline, yet it lives in the platform's rules folder,
so `rules check` on an install with no source still checks it. Where does it move with the finance ark, and does
`rules/pipelines` stay as a folder the platform reads?

## Parts

- [ ] The pipeline moves with the finance ark (ticket 05's split); `rules check` with no source checks no source's pipeline
- [ ] Learning → skill
