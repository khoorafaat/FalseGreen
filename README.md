# FalseGreen

**A Chainguard Check for Python teams reviewing AI-written tests.** Catch an assertion that can never fail, even when the test runner reports success.

[Download the standalone Check](https://raw.githubusercontent.com/khoorafaat/FalseGreen/main/.chainguard/ci.yaml) · [Watch the 48-second replay](https://raw.githubusercontent.com/khoorafaat/FalseGreen/main/FalseGreen-demo.mp4) · [See the two commits on PR #2](https://github.com/khoorafaat/FalseGreen/pull/2/commits)

## Paid. But where is the receipt?

In our Rook rehearsal, a simulated agent wrote this passing test. Checkout never sent the receipt.

```python
send = Mock()
self.assertEqual(checkout(send), "paid")
send.assert_called_once
```

The last line retrieves a method and discards it. FalseGreen reported **FG04** at `tests/test_receipt.py:14`. Adding parentheses exposed the actual problem. The mock had been called zero times. The repair restored delivery and checked the exact message with `send.assert_called_once_with("receipt")`.

| Chainguard rehearsal | First push | Second push |
| --- | --- | --- |
| [#2 Missing receipt](https://github.com/khoorafaat/FalseGreen/pull/2) | [3b69deb](https://github.com/khoorafaat/FalseGreen/commit/3b69deb) failed FG04 | [ac6ea54](https://github.com/khoorafaat/FalseGreen/commit/ac6ea54) passed |
| [#1 Zero refund](https://github.com/khoorafaat/FalseGreen/pull/1) | [46f45ec](https://github.com/khoorafaat/FalseGreen/commit/46f45ec) failed FG03 | [daf7fa5](https://github.com/khoorafaat/FalseGreen/commit/daf7fa5) passed |

Both PRs ran on December 29, 2026, before Checkmate. The local receipt test passed on the first revision and all 14 branch tests passed after the repair.


## Try the local discount demo

Run from the repository root with Git and Python 3.12 or 3.13.

```sh
python demo/run.py
python -B -m unittest discover -s tests
```

The demo copies the Check into a temporary Git repo. The warning and middle traceback are intentional. The demo exits successfully only if all six results match.

| Checkout change | Test | FalseGreen |
| --- | --- | --- |
| Broken discount hidden by tuple | PASS | FAIL at checkout.py line 4 |
| Fix assertion | FAIL | PASS |
| Fix calculation | PASS | PASS |

## Install

1. Connect your GitHub repository to [Chainguard Checks](https://www.chainguard.dev/docs/chainguard/checks).
2. Copy just [the standalone workflow](.chainguard/ci.yaml) into .chainguard/ci.yaml. No project paths or credentials need editing. If you have a workflow already, preserve it and merge the packages and falsegreen check, including the inline script and license.
3. Run `chainctl checks validate .` with chainctl installed. Commit the workflow and test on a pull request. For a trial add `advisory: true` alongside timeout.
4. Keep running your actual tests. This Check only inspects syntax. It uses bash, git and python-3.13 in CI and needs no network calls or secrets.

For local review with the optional [CLI](tools/falsegreen.py), stage new files first. Run `python -I tools/falsegreen.py --base HEAD` to compare tracked working files with the last commit or use `--all` for a full audit.

## What gets flagged

| Rule | Example | Repair |
| --- | --- | --- |
| FG01 | assert (x for x in rows) | Use any or all according to intent |
| FG02 | self.assertTrue(ok or "failed") | self.assertTrue(ok, "failed") |
| FG03 | self.assertIsNotNone(price == 90) | self.assertEqual(price, 90) |
| FG04 | send.assert_called_once | send.assert_called_once() |

FG01 covers truthy literals, nonempty literal containers with fixed elements, lambdas and generator expressions. FG02 checks direct OR operands. FG03 assumes standard comparison semantics and unittest methods. Custom comparisons and intentional constant assertions may need review.

The scanner parses tracked .py files without importing them. With CHAINGUARD_BASE_REVISION it discounts existing findings by path, rule and expression tree, counting duplicates. Moving a finding within a file can hide an equivalent replacement. Renames may surface old issues. Without a base it audits all tracked Python files. It skips symlinks and deleted files. Git filters out unchanged paths before the Check fetches individual base blobs. Unsupported Python syntax fails the run.

Exit 0 means clean or no applicable files. Exit 1 means findings. Exit 2 indicates a handled scan or configuration error. Up to 50 annotations appear in CI. Additional findings go to the log.

## Mock detection limits

FG04 traces direct Mock, MagicMock and AsyncMock constructors from unittest.mock, including imported aliases. It reports discarded assertion methods. It allows calls and references assigned to callbacks. It is a straight-line heuristic. It can miss mocks created in branches, fixtures, decorators or factories. It does not attempt full scope or type inference.

## Maintaining the workflow

Edit tools/falsegreen.py, run `python tools/build_check.py`, then run the tests. A portability test verifies the generated YAML matches the source and executes its embedded scanner in a separate temporary Git repository. The hosted check uses the embedded source only.

## Checkmate | Rook

This baseline predates the event. See [the event plan](EVENT.md) for proposed work and evidence still needed.
