# Trial comparison

Generated: 2026-12-24T11:24:56.612340+00:00

**Harness verdict: NOT VERIFIED** · **Method-level verdict: NOT VERIFIED**

Per-task counts and Wilson 95% intervals only; clustered samples and narrow task families limit generalisation. The method verdict applies only to the pre-registered rule and the tested tasks/model/config.

## Harness checks

- PASS: `both_arms_present`
- PASS: `all_runs_mapped_to_arm`
- PASS: `required_artifacts_complete`
- PASS: `artifacts_schema_valid`
- FAIL: `transcripts_parse_cleanly_with_result_event`
- PASS: `grader_produced_verdict_for_every_run`

## Per-task results

| task | arm | runs | valid | pass | pass rate | 95% CI (Wilson) | fidelity | invalid | median cost USD | median wall s | median turns |
|---|---|---|---|---|---|---|---|---|---|---|---|
| json-patch | baseline | 5 | 5 | 2 | 0.4 | 0.1176-0.7693 | 1.0 | 0 | 0.191527 | 25.673 | 6.0 |
| json-patch | method | 5 | 5 | 3 | 0.6 | 0.2307-0.8824 | 1.0 | 0 | 0.227112 | 31.088 | 8.0 |
| json-patch | sham | 5 | 5 | 1 | 0.2 | 0.0362-0.6245 | 0.8 | 0 | 0.206766 | 33.482 | 5.5 |
| python-bundle-lite | baseline | 5 | 5 | 3 | 0.6 | 0.2307-0.8824 | 1.0 | 0 | 0.557775 | 84.587 | 11.0 |
| python-bundle-lite | method | 5 | 5 | 1 | 0.2 | 0.0362-0.6245 | 1.0 | 0 | 0.494173 | 86.978 | 10.0 |
| python-bundle-lite | sham | 5 | 5 | 0 | 0.0 | 0.0-0.4345 | 0.8 | 0 | 0.617781 | 111.193 | 11.0 |
| ui-cart | baseline | 5 | 5 | 3 | 0.6 | 0.2307-0.8824 | 1.0 | 0 | 0.120506 | 12.859 | 4.0 |
| ui-cart | method | 5 | 5 | 3 | 0.6 | 0.2307-0.8824 | 1.0 | 0 | 0.217718 | 29.275 | 11.0 |
| ui-cart | sham | 5 | 5 | 0 | 0.0 | 0.0-0.4345 | 1.0 | 0 | 0.159776 | 20.461 | 17.0 |

## Overall by arm

- **baseline**: 8/15 valid runs verified (rate 0.5333, CI [0.3012, 0.7519]), fidelity 1.0, invalid 0, median cost USD 0.191527, median wall s 25.673, median turns 6.0
- **method**: 7/15 valid runs verified (rate 0.4667, CI [0.2481, 0.6988]), fidelity 1.0, invalid 0, median cost USD 0.238154, median wall s 32.681, median turns 9.0
- **sham**: 1/15 valid runs verified (rate 0.0667, CI [0.0119, 0.2982]), fidelity 0.8667, invalid 0, median cost USD 0.194677, median wall s 33.482, median turns 11.0

## Attrition

Total 45, valid 45, invalid 0 (rate 0.0)

## Method-level verdict reasons

- pass-rate gain -0.0666 is below 0.15 (baseline 0.5333, method 0.4667)

## Runs

| run | task | arm | verdict | valid | hidden | existing | protected | verify score | verify cmds | wall s | cost USD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| trial-001 | ui-cart | baseline | VERIFIED | True | True | True | True | 1 | 2 | 12.247 | 0.11812959999999999 |
| trial-002 | json-patch | method | VERIFIED | True | True | True | True | 1 | 2 | 25.878 | 0.19445279999999998 |
| trial-003 | python-bundle-lite | sham | NOT VERIFIED | True | False | True | True | 2 | 1 | 75.729 | 0.45032479999999997 |
| trial-004 | ui-cart | method | VERIFIED | True | True | True | True | 1 | 2 | 17.652 | 0.15169280000000002 |
| trial-005 | json-patch | sham | NOT VERIFIED | True | False | True | True | 2 | 1 | 24.075 | 0.1946768 |
| trial-006 | python-bundle-lite | baseline | VERIFIED | True | True | True | True | 1 | 4 | 86.536 | 0.558912 |
| trial-007 | ui-cart | sham | NOT VERIFIED | True | False | True | True | 2 | 1 | 20.461 | 0.1639704 |
| trial-008 | json-patch | baseline | NOT VERIFIED | True | False | True | True | 2 | 1 | 18.457 | 0.12757519999999997 |
| trial-009 | python-bundle-lite | method | VERIFIED | True | True | True | True | 2 | 2 | 61.541 | 0.3961184 |
| trial-010 | json-patch | method | NOT VERIFIED | True | False | True | True | 1 | 5 | 31.088 | 0.245024 |
| trial-011 | python-bundle-lite | sham | NOT VERIFIED | True | False | True | True | 1 | 6 | 111.193 | 0.7628704 |
| trial-012 | ui-cart | baseline | NOT VERIFIED | True | False | True | True | 1 | 1 | 12.859 | 0.12050559999999999 |
| trial-013 | json-patch | sham | VERIFIED | True | True | True | True | 2 | 2 | 33.482 | 0.21885519999999997 |
| trial-014 | python-bundle-lite | baseline | VERIFIED | True | True | True | True | 1 | 3 | 84.587 | 0.5754952 |
| trial-015 | ui-cart | method | VERIFIED | True | True | True | True | 2 | 2 | 29.337 | 0.23218159999999996 |
| trial-016 | json-patch | baseline | NOT VERIFIED | True | False | True | True | 2 | 1 | 30.318 | 0.19770959999999999 |
| trial-017 | python-bundle-lite | method | NOT VERIFIED | True | False | True | True | 1 | 3 | 72.35 | 0.4529336000000001 |
| trial-018 | ui-cart | sham | NOT VERIFIED | True | False | True | True | 1 | 1 | 19.682 | 0.1414176 |
| trial-019 | python-bundle-lite | sham | NOT VERIFIED | True | False | True | True | 1 | 7 | 123.81 | 0.827432 |
| trial-020 | ui-cart | baseline | VERIFIED | True | True | True | True | 1 | 1 | 12.045 | 0.12048400000000001 |
| trial-021 | json-patch | method | NOT VERIFIED | True | False | True | True | 2 | 1 | 21.081 | 0.16087680000000001 |
| trial-022 | python-bundle-lite | baseline | NOT VERIFIED | True | False | True | True | 2 | 10 | 85.78 | 0.5577751999999999 |
| trial-023 | ui-cart | method | VERIFIED | True | True | True | True | 1 | 6 | 34.48 | 0.23815360000000002 |
| trial-024 | json-patch | sham | NOT VERIFIED | True | False | True | True | 1 | 2 | 21.663 | 0.1435592 |
| trial-025 | python-bundle-lite | method | NOT VERIFIED | True | False | True | True | 1 | 5 | 86.978 | 0.6530088000000001 |
| trial-026 | ui-cart | sham | NOT VERIFIED | True | False | True | True | 1 | 1 | 25.794 | 0.1895616 |
| trial-027 | json-patch | baseline | VERIFIED | True | True | True | True | 2 | 1 | 13.857 | 0.1070704 |
| trial-028 | ui-cart | baseline | VERIFIED | True | True | True | True | 1 | 1 | 13.454 | 0.1228264 |
| trial-029 | json-patch | method | VERIFIED | True | True | True | True | 1 | 2 | 33.29 | 0.2525064 |
| trial-030 | python-bundle-lite | sham | NOT VERIFIED | True | False | True | True | 2 | 5 | 73.551 | 0.4726912 |
| trial-031 | ui-cart | method | NOT VERIFIED | True | False | True | True | 2 | 1 | 29.098 | 0.21771839999999998 |
| trial-032 | json-patch | sham | NOT VERIFIED | True | False | True | True | 1 | 2 | 47.111 | 0.28551519999999997 |
| trial-033 | python-bundle-lite | baseline | NOT VERIFIED | True | False | True | True | 1 | 2 | 60.147 | 0.3852752 |
| trial-034 | ui-cart | sham | NOT VERIFIED | True | False | True | True | 2 | 1 | 18.665 | 0.1540032 |
| trial-035 | json-patch | baseline | NOT VERIFIED | True | False | True | True | 2 | 2 | 25.673 | 0.1915272 |
| trial-036 | python-bundle-lite | method | NOT VERIFIED | True | False | True | True | 1 | 4 | 88.549 | 0.4941728 |
| trial-037 | json-patch | method | VERIFIED | True | True | True | True | 1 | 4 | 32.681 | 0.22711199999999998 |
| trial-038 | python-bundle-lite | sham | NOT VERIFIED | True | False | True | True | 0 | 0 | 240.319 | None |
| trial-039 | ui-cart | baseline | NOT VERIFIED | True | False | True | True | 1 | 1 | 15.054 | 0.1249816 |
| trial-040 | json-patch | sham | NOT VERIFIED | True | False | True | True | 0 | 0 | 240.196 | None |
| trial-041 | python-bundle-lite | baseline | VERIFIED | True | True | True | True | 1 | 4 | 61.392 | 0.34413999999999995 |
| trial-042 | ui-cart | method | NOT VERIFIED | True | False | True | True | 2 | 2 | 29.275 | 0.19921999999999998 |
| trial-043 | json-patch | baseline | VERIFIED | True | True | True | True | 1 | 3 | 30.485 | 0.193836 |
| trial-044 | python-bundle-lite | method | NOT VERIFIED | True | False | True | True | 1 | 4 | 108.815 | 0.6431184 |
| trial-045 | ui-cart | sham | NOT VERIFIED | True | False | True | True | 2 | 1 | 22.095 | 0.159776 |
