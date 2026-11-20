# The data behind the apps page and the standards page

Decision 22 of the design record says that the table of apps by level and the page on FedRAMP are made from data and not written by hand. This page says what the data is, what the check enforces, and how to change it.

**Designed, not tested.** The data and the check are built and tested. The mapping in the data is a reading of the design by its author: nothing in it has been tried, and nobody has assessed any of it.

## What is in the repository

| Path | What it is |
| --- | --- |
| `docs/data/apps.json` | Schema `jdub-apps/1`. The programs JDUB brings in, 63 of them, in 12 groups, each with the levels it runs at, what it does, why it is there, the NIST, ISO and DoD guidebook items it relates to, its documentation links and its state. Also the places, marks, states and fits that the rows use, the programs a person brings themselves and the gaps the page admits to |
| `docs/data/fedramp.json` | Schema `jdub-fedramp/1`. The reading of FedRAMP's 2026 rules: the stance, the standards table, the facts, the baselines, the DoD impact levels, the days to fix a flaw, the 18 control families with a verdict each, the key indicator themes, what an assessor can be handed, what changes with no internet, OSCAL, and the gaps |
| `docs/data/links.json` | Schema `jdub-links/1`. Every address the two pages use: a name, the address, the title its page gave and the day it was opened. A guide of this repository is a link of the kind `doc` |
| `docs/data/nist-800-53r5.json` | Schema `jdub-nist/1`. An extract of NIST SP 800-53 Rev 5.2.0: the id and title of each of 1,196 controls and enhancements, and the lowest NIST baseline that holds each. It keeps the hash of the catalog it was made from |
| `docs/data/dod-devsecops.json` | Schema `jdub-dod/1`. The phases and activities of the DoD Enterprise DevSecOps guidebook, version 2.5 |
| `docs/data/iso27002-2022.json` | Schema `jdub-iso/1`. The 93 controls of ISO/IEC 27002:2022, by number and title. The standard itself is paid and was not read |
| `docs/APPS.md`, `docs/STANDARDS.md` | The two pages. They are made from the files above, carry no text of their own and are never edited by hand |
| `src/jdub/standards/` | The code: `data.py` reads the files, `check.py` and `check_fedramp.py` check them, `render_apps.py`, `render_standards.py` and `render_families.py` write the pages, `pages.py` compares and writes them, and `verify.py` ties the checks together |
| `src/jdub/lint/standards.py` | The seventh check of `jdub lint` |
| `scripts/gen_standards.py` | Writes the two pages, or with `--check` only says what is wrong |
| `scripts/build_nist_extract.py` | Makes `nist-800-53r5.json` from NIST's catalog and its three baseline profiles, which are carried in as files |
| `tests/test_standards.py`, `tests/test_standards_scripts.py`, `tests/test_standards_pages.py` | The tests |

## What a row of the apps file holds

| Field | What it is |
| --- | --- |
| `id`, `name` | A lower-case id with dashes, and the name as the page shows it |
| `group` | One of the 12 groups of the file |
| `licence` | The licence as the project states it |
| `state` | `built` (it runs in the first milestone and passed its acceptance run), `in-sam` (SAM's pipeline defines a job for it, which may be switched off), `partly` or `designed`. The page defines each |
| `where` | For each place the program runs, a mark. The places are `A`, `DSOP`, `B`, `C`, `D`, `OPS` (the ops host) and `PIPE` (the pipeline). The marks are `on`, `opt`, `job` and `prod` |
| `what`, `why` | Two sentences, each ending with a full stop: what the program does, and why it is there |
| `nist`, `iso`, `dod` | Controls of NIST SP 800-53 Rev 5 in the catalog's form (`ac-2`, `ac-2.1`), controls of ISO/IEC 27002:2022 (`A.8.15`), and activities of the guidebook (`Phase: Activity`) |
| `fit` | How the program relates to those items: `mechanism` (it is the mechanism), `helps` (it helps with them) or `use` (it only uses them). A reading, never a claim that a control is met |
| `links` | Ids of links in `links.json`: the program's own documentation |
| `jobs` | Only for `in-sam`: the names of jobs in `pipelines/shared/pipeline.env`. The page shows each with its stage and its mode |
| `note` | Optional: what the table cannot say |

## What the check enforces

`jdub lint standards` and `python3 scripts/gen_standards.py --check` run the same code. It fails, with a line that names the row, when:

- a file has another schema name than the one above, or uses a place, mark, state or fit that the apps file does not define;
- an app has no id, name, group, licence, state, level, `what`, `why`, NIST control, link or fit, or `what` or `why` does not end with a full stop;
- a NIST id is not in the extract, is withdrawn, or (in a family) starts with another family's prefix; an ISO control or a DoD activity is not in its list;
- a row names a job that the pinned pipeline file does not define, a row in the state `in-sam` names none, or a row in another state names one;
- a link is not https, has a space, bar or bracket in its address or name, was not opened or has no day or title; a guide link goes to a file that is not in `docs`; a link is used and is not in the list; a link is in the list and nothing uses it;
- a baseline size does not equal what the extract's controls count, or the FedRAMP file's figure for NIST differs, or a FedRAMP baseline is smaller than NIST's;
- the families are not exactly the 18 that NIST's three baselines draw on, in order, with NIST's names; a family that stays names a piece of JDUB or a control it helps with; a family that is provided or partly provided names none; the same control is both helped and left;
- the key indicator themes are not 10 with 46 indicators, the impact levels are not IL2, IL4, IL5 and IL6, or the table of days has a cell that is not a positive number;
- a standard's version disagrees with its data file;
- a page is missing, or is not exactly what the data makes. The message says to write it again with the script and never to edit it by hand.

A file that cannot be read, or that has a part missing, ends the check with one line that names it.

What the check cannot do: say whether a statement is true. It finds a control that does not exist and not a control that is wrongly chosen, and it finds a link nobody opened and not a page that has changed since. The sources are the only check on that.

## Changing the data

### Adding an app

1. Open the program's documentation page and add it to `links.json`: an id, a name, `"kind": "web"`, the address, the title the page gave, `"opened": true` and today's day as `"read"`. A page that cannot be opened is not added.
2. Add the row to `apps.json`. Take NIST ids from `nist-800-53r5.json`, ISO ids from `iso27002-2022.json` and DoD activities from `dod-devsecops.json`, so that a check does not have to refuse them. Give `in-sam` only to a program that has a job in the pinned pipeline file, and name that job. Give `built` only to a program that the first milestone's acceptance run started.
3. If the program belongs to a family of controls, add its id to that family's `jdub` list in `fedramp.json`, and the controls it helps with to `helps`.
4. Run `python3 scripts/gen_standards.py`. It checks, writes the two pages and prints which it wrote. Read the difference in Git before committing it.

### Adding or removing a link

Open the page first, then record the title as the page gave it and the day. Remove a link from every row before removing it from the list, or the check says it is used and not there; remove it from the list only after, or the check says nothing uses it.

### Changing a family, a fact or a verdict

Edit `fedramp.json`. A fact names the link it rests on, and the day it was read is the link's. A verdict has rules (above) so that a family cannot say JDUB provides something and name nothing. A verdict is a judgement: change it only for a reason that can be written on the page.

### Bringing in a newer NIST catalog

1. On a computer with internet, download NIST's catalog and its low, moderate and high baseline profiles (OSCAL, JSON). The addresses are in the `source` and `profiles` of `nist-800-53r5.json`. Carry them in.
2. Run `python3 scripts/build_nist_extract.py CATALOG.json PROFILE_FOLDER docs/data/nist-800-53r5.json --read DAY`. It reads local files and fetches nothing. It stops, and writes nothing, when a profile is of another version than the catalog, when the three baselines do not nest, when a baseline names an id that the catalog lacks, or when a baseline holds a withdrawn control. The output is the same every time, with one control to a line, so that a new catalog shows as lines in a difference.
3. Run `python3 scripts/gen_standards.py --check`. It lists every row that cites a control that is gone or withdrawn, and every figure in `fedramp.json` that no longer agrees with the extract (the baseline counts, and the version of the standard in the `standards` table).
4. Fix what it names, run the script without `--check`, and read the difference.

### Making the pages again

`python3 scripts/gen_standards.py` checks the data and, if it is sound, writes `docs/APPS.md` and `docs/STANDARDS.md` and prints `wrote docs/NAME.md` for each page that changed. A page that is already right is left alone, and a run with a problem in the data writes nothing.

## How the pages are made

`data.py` loads the six files. `render_apps.py` writes the apps page: how to read it, what runs at each level, each group as three tables (what and why; licence, state and levels; and the controls, fit and documentation), the programs you bring, what the page does not say, and an appendix of every control the rows cite with the programs that cite it. `render_standards.py` and `render_families.py` write the standards page: the short version, what an assessor can be handed, the standards, what the rules say, each family with its controls, what changes with no internet, OSCAL, what the page does not say and the sources. Every figure on a page is counted from the files and not typed.

## In SAM's guides page

SAM builds one offline page from these guides. It shows every address as a link marked as leaving the page, and it loads nothing from outside: no script, image, style or font. `tests/test_sam_contract.py` fails if the page loads anything from an address, or has an address that is not a marked link. It runs only when SAM's repository is found next to this one (or `SAM_REPO` is set), so a run without it checks none of this: it was a run without SAM that let the first version of the two pages through, and the first run on a computer that had both showed it. SAM also leaves out a guide heavier than the limit in its own settings (512 KB by default); each of the two pages weighed about 60 KB when this was written.

## What is not done

- **No link is opened by a program.** The day on each link is the day a person opened it. A script that re-opens every address on a connected computer, compares the title and lists what moved would be a few dozen lines, but it needs a network, which the repository's own air-gap check keeps out of `src/` and which nothing here needs, so it is not built.
- **FedRAMP's own baseline lists were not read.** The family lists name controls of NIST's baselines, 103 of the 370 of the High one, and say so. Reading FedRAMP's lists is the next pass of decision 22's order of work.
- **The site does not read these files yet.** The pages in `docs` do.
- **No OSCAL output.** No rule that was read asks for it. Decision 22 says what the first step would be.
- **The verdicts are a reading.** No test can say that a family "partly provides" and not "provides". The sources and an assessor's judgement are the check.

## The tests

`tests/test_standards.py` reads the real data without the program's own checker, and then plants each mistake above in a copy and checks that it is found: an unknown control, a withdrawn control, an app with nothing to refer to, a link that is not in the list, a link that nothing uses, a link nobody opened, an invented job, a family that contradicts its verdict, a baseline that does not add up, a page that was edited and a page that is gone. `tests/test_standards_scripts.py` runs the two scripts in a copy of the repository. `tests/test_standards_pages.py` works the figures on the pages out again by another route: the counts by state, each level's list, every app's three rows, the appendix, the baseline and days tables, the per-family counts and the sources.

To see that a test has teeth, break the code in one place and run them: each of the checks above was broken on purpose, one at a time, and a test failed for each. A new check should get the same treatment.

```
python3 -m unittest tests.test_standards tests.test_standards_scripts tests.test_standards_pages
python3 scripts/gen_standards.py --check
./jdub lint standards
```
