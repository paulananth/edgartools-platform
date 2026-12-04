# Ticket 42: the unit tests prove kinds and merging, not every source

Status: open

Operator, 2026-12-04 07:58 ET: "why unit and mdm tests take 22 mins not acceptable"; "we dont have to test each source only kinds and merging".

Measured (CI log of the last run, 4184 tests, 965 s): three catalog tests took 194 s, 169 s and 158 s each because they read every source file once per step pipeline (188 times, about 0.5 s each); a dozen more took 12 to 13 s each by building the whole catalog or mapping documents of all 25 sources.

## Parts

- [x] The three loop tests read each rules file once (they went from about 520 s together on CI to about 9 s locally) (2026-12-04 07:58 ET)
- [x] The generic catalog and coverage tests walk three representative sources (a mastering company, a silver filing, a master feed) through one shared small rules set; each source's own files stay checked by `rules check` and `rules mapdoc check` when it is onboarded (2026-12-04 07:58 ET)
- [x] `test_one_shape` reads the targets once (280 cases: 64 s on one process locally, about 8 s each on CI before) (2026-12-04 08:18 ET)
- [ ] The generic catalog, mapping and shape tests run on invented example sources, never a named committed source; committed sources are checked by the onboarding commands
- [ ] CI time of "Unit and MDM tests" measured on the PR against 965 s
- [ ] Learning → skill: testing "Which tests to run": unit tests prove kinds and merging; a test that walks every source belongs to onboarding's checks
