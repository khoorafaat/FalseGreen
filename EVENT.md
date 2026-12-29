# Checkmate submission workspace

**Track**  Rook · Checks for AI coding agents

**Project**  [FalseGreen](https://github.com/khoorafaat/FalseGreen) · [MIT](LICENSE) · [Standalone workflow](.chainguard/ci.yaml)

**Pitch**  An agent writes a passing test. The customer still gets no receipt. FalseGreen catches Python assertions that look convincing in a diff but never verify the behavior. One YAML file runs on Chainguard Checks, compares the pull request with its base and reports the exact line and a repair. No model keys, external services or project imports are required.

## Verified pre-event work

On December 29, 2026, we built four rules, a Git baseline comparison, the standalone workflow, integration tests and a [48-second captioned replay](https://raw.githubusercontent.com/khoorafaat/FalseGreen/main/FalseGreen-demo.mp4). The original refund scenario and the missing receipt were deliberately planted. No customer data was used.

| Practice PR | Failed run | Passed run |
| --- | --- | --- |
| [Refund](https://github.com/khoorafaat/FalseGreen/pull/1) | ad0d84d1-0fce-4fc3-8dd4-d6f1b9ebc38b | 36c05b23-9108-4cbe-8a45-582559c09d2a |
| [Receipt](https://github.com/khoorafaat/FalseGreen/pull/2) | bcef1829-acba-40cb-8ba1-51f9dc9e2e40 | 6223ddd7-5f73-4185-be90-b48510769bf9 |

**Portability**  We copied only .chainguard/ci.yaml into a fresh Git repository. Validation passed without edits. A separate automated test runs the embedded Python scanner against a temporary repository without the source CLI. Both hosted rehearsals ran in FalseGreen itself.

## Feedback for Chainguard

The hosted error named the exact file and line, so the repair was easy to verify on the same PR. Offline validation caught an unsupported Python file under .chainguard. Embedding the scanner made installation simpler. The Windows package manager installed a version without the checks command. An explicit minimum CLI version and a Windows upgrade example in onboarding would have saved us time.

## Event-week plan | January 28-31, 2027

The [event rules](https://www.wemakedevs.org/hackathons/checkmate) require significant updates during the hackathon and a PR from that period. Disclose the baseline above. These steps remain outstanding.

1. Build a new comparison that detects when an agent replaces a specific assertion with a weaker one in the same test. Start with an exact expected value becoming a non-None check on the same expression. Account for renamed variables, helper extraction and legitimately changed requirements. Report both the old and new expectation.
2. Add positive and negative regression fixtures. Test the standalone workflow on a separate project and record setup changes and false positives.
3. After shipping that rule, open a fresh PR where a wrong but non-None result passes the weakened test. Save the failed run. Restore the meaningful assertion, fix the implementation and verify a passing run on the same PR.
4. Record the new failure, file annotation, fix and passing result in under three minutes. Include the intended audience and one-file installation. Verify anonymous access to the PR, video and repo.
5. Submit under Rook with the event-week PR and video, this feedback and a dated summary of what changed. Keep the December rehearsals labeled as pre-event work.
