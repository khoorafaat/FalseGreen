# FalseGreen

A Chainguard Check for Python teams reviewing human or agent-written tests. A checkout function charged 100 instead of 90. Why did the test pass?

```python
assert (discount(100) == 90, "wrong price")
```

Python sees a nonempty tuple. Even when the comparison returns False, the tuple is truthy. Move the message outside the parentheses.

```python
assert discount(100) == 90, "wrong price"
```

## Rook track | Can a $0 refund pass a $100 test?

[Watch the 48-second captioned replay](FalseGreen-demo.mp4) or inspect [practice PR #1](https://github.com/khoorafaat/FalseGreen/pull/1). This is a simulated agent edit from December 29, 2026.

| Commit | Local unittest | Hosted FalseGreen |
| --- | --- | --- |
| [46f45ec](https://github.com/khoorafaat/FalseGreen/commit/46f45ec) | All 8 passed | Failed with FG03 at tests/test_refund.py line 11 |
| [daf7fa5](https://github.com/khoorafaat/FalseGreen/commit/daf7fa5) | All 8 passed | Passed |

The first test asked whether the result of a comparison was different from None. Even False met that condition. When we changed the assertion to compare the amount directly, unittest reported `0 != 100`. Returning the amount fixed the regression.


## See it in a minute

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

## Why a missing pair of parentheses matters

An agent can write a test that looks like it verifies a notification. The last line below only retrieves a method. Python discards the result, so the test passes even when no email was sent.

```python
from unittest.mock import Mock

def test_receipt():
    send = Mock()
    send.assert_called_once
```

FG04 traces direct Mock, MagicMock and AsyncMock constructors from unittest.mock, including imported aliases. It reports discarded assertion methods. It allows calls and references assigned to callbacks. It is a straight-line heuristic. It can miss mocks created in branches, fixtures, decorators or factories. It does not attempt full scope or type inference.

## Maintaining the workflow

Edit tools/falsegreen.py, run `python tools/build_check.py`, then run the tests. A portability test verifies the generated YAML matches the source and executes its embedded scanner in a separate temporary Git repository. The hosted check uses the embedded source only.

## Checkmate preparation

This baseline predates the event. See [the event plan](EVENT.md) for proposed work and evidence still needed.
