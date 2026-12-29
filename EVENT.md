# Checkmate | January 28-31, 2027

Target the coding agent track. Disclose this pre-event Python scanner, demo and tests when submitting. Keep a dated record of changes.

## Substantial event-week work

- Add a second analysis pass for Python unittest.mock calls. Detect a bare mock.assert_called_once attribute that was referenced but never called. Track mock creation and imports to avoid flagging unrelated attributes. Include counterexamples and line-specific repairs.
- Test the new rule on an independent Python project. Record setup changes, runtime and any false positives. Compare against the baseline and document the results.
- Validate with chainctl and run on Chainguard. Keep one public PR showing the failure and subsequent fix on separate commits. Keep the failed run visible.

## Demo outline (under three minutes)

- 0:00 Show the incorrect checkout price beside the passing test. Explain why an agent reviewing only test status would miss it.
- 0:25 Open the failed Check on GitHub. Follow the annotation to the assertion and explain tuple truthiness.
- 0:55 Fix the assertion. Show the test now fails. Correct the discount, push and show both checks passing.
- 1:35 Show the new event-week rule and a legitimate example it leaves alone.
- 2:10 Show the two files copied into a second repository. End on the public PR and installation instructions.

## Submission

Register with the Chainguard organization UID. Verify the public repository, MIT license, PR history and video links in a private window. Include specific feedback from actual hosted runs and describe what changed during the event. Check the [event page](https://www.wemakedevs.org/hackathons/checkmate) for final requirements.

## Submission draft | Rook

FalseGreen helps Python teams review agent-written tests. It compares syntax trees across a pull request to flag newly introduced assertions that can pass when the feature is broken. It never imports the code under review. Each finding points to a line and suggests a repair.

### Pre-event evidence and platform feedback

We connected a private GitHub repository to Chainguard Checks and ran [practice PR #1](https://github.com/khoorafaat/FalseGreen/pull/1) on December 29, 2026. The initial hosted run ad0d84d1-0fce-4fc3-8dd4-d6f1b9ebc38b failed with FG03. Run 36c05b23-9108-4cbe-8a45-582559c09d2a passed after the repair. The video is a captioned replay of those results.

Offline validation caught an unsupported Python file under .chainguard. Moving it to tools resolved the error. The hosted failure output included the exact file, line and suggested fix. On Windows the WinGet build lacked the checks command, so we needed the current official binary. A version check in the setup guide would help.

Before submitting, replace the rehearsal evidence with the new event-week PR and video, describe the substantial changes, and verify public access.
