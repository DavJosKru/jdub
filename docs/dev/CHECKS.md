# Checks and rules

JDUB follows the rules of SAM's repository, because it is SAM's companion. The checks below enforce them.

## The rules

- **A file of Python has at most 500 lines of code** (blank lines, comments and docstrings do not count). `vars/codestyle.env` holds the number, and `scripts/codecheck.py` counts.
- **Every function and class has a docstring in one shape**: a one-sentence summary of at most 100 characters that ends with a full stop, then `Inputs:`, `Returns:` and `Calls:`. The `Calls:` list is written by `python3 scripts/codecheck.py --write` and a plain run must print `codecheck: OK`.
- **Python 3.10 is the floor.** No syntax or library from a later version. `tests/test_repo_rules.py` parses every file against 3.10's grammar and looks for a few well-known newer names (`tomllib`, `typing.Self`, `datetime.UTC`, `except*`).
- **Nothing is hard-coded that a person might change.** A port, a name, a time or a limit is a line of `vars/jdub.env`, and `tests/test_settings.py` fails when the file and the code disagree, or when a line has no comment.
- **Every test file is listed in `tests/run_all.py`**, so that none is forgotten.
- **Guides for people never mention build steps or source paths** (`vars/lint.env` lists the words). Notes for maintainers live in `docs/dev/`.
- **Some names are banned everywhere**, in the text of every file and in file names: the long name of the platform (write "BB core"), a commercial scanner under three of its names, and the other AI assistants, coding agents and tools (JDUB works in a similar way and never names them). Say PaaS, and name only free scanners. The check builds its pattern from pieces, so its own file does not hold the names, and each assistant is split where the pieces are not words of their own, so that ordinary text such as "open code" or "as decided" is left alone.
- **Docs are always updated**: `tests/test_docs.py` fails when a command or a setting has no entry in the guides.
- **The three style scripts are SAM's, untouched.** `scripts/codecheck.py`, `scripts/docscan.py` and `scripts/commentscan.py` are copies. `scripts/FROM_SAM.txt` holds the hash of each. `tests/test_repo_rules.py` fails when one was edited by hand, and `tests/test_sam_contract.py` fails when SAM's own copy has changed since (take the new one over and write its hash in the file). Line ends do not count.

## The checks

`./jdub lint` runs seven checks, each of which can be run alone by name:

| Check | Fails when |
| --- | --- |
| `neutral` | a file above the adapters names a cloud provider |
| `airgap` | a file other than `src/jdub/seed.py` imports a network module, or an image in the lock has no fixed tag |
| `names` | a banned name appears in any text file or in the name of one |
| `docs` | a link goes nowhere, an index does not link a page, a guide's file name is not a plain name, a page does not start with `# `, or a guide for people holds a forbidden word |
| `schemas` | a schema cannot be read or uses a keyword the checker would silently ignore, a profile or example breaks its schema, or a kind has no example |
| `pin` | the shared pipeline differs from its pin; see [PIPELINES.md](PIPELINES.md) |
| `standards` | a row of `docs/data` has no control, link or reason to refer to, a control id is not in NIST's catalog or was withdrawn, a link was never opened or nothing uses it, a count does not add up, or `docs/APPS.md` or `docs/STANDARDS.md` is not what the data makes; see [STANDARDS_DATA.md](STANDARDS_DATA.md). It came with decision 22, after M1 |

## Running everything

```
python3 tests/run_all.py                 every test file, one process each
python3 -m unittest tests.test_cluster   one file
python3 scripts/codecheck.py             docstrings and the line cap (prints codecheck: OK)
python3 scripts/codecheck.py --write     rewrite the Calls: lists
python3 scripts/gen_standards.py         make docs/APPS.md and docs/STANDARDS.md from docs/data (--check changes nothing)
ruff check --select F,E9,B023 src scripts tests
./jdub lint
```

`run_all.py` prints a line per file with the number of tests and any skipped. A skipped test is not a pass: the reason is in the output.

## What the tests cannot prove

Every layer above the container runtime is tested against a stand-in that answers the way Docker and k3s are documented to. That proves the logic and says nothing about Docker, k3s or a kernel. `./jdub accept` is the run that does, and it can only be run on a computer with a container runtime. See [M1.md](M1.md).
