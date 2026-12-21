# Earshot

Earshot checks every customer interaction, not a sample, against what the rep was obliged to
say and do. This is a proof of concept on made-up data. It reads finished transcripts and chat
logs; it does not process audio.

The mock data comes first, so that is what works today: a fixed format, five worked examples,
and a checker that finds mistakes. The 14 capabilities have placeholder files.

## Set up

You need Python 3.11 or later.

Windows (PowerShell):

    py -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -e ".[dev]"

If PowerShell refuses to run the activate script, use Command Prompt and
`.venv\Scripts\activate.bat` instead.

Mac or Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -e ".[dev]"

Then check that it works:

    pytest
    earshot check packs/sample

The second command should report 0 problems.

## Working on the mock data

Start with [docs/mock-data-guide.md](docs/mock-data-guide.md). Two commands help as you go:

    earshot check packs/week      lists every mistake in the pack
    earshot counts packs/week     compares the pack with the BRD's numbers

## What is where

    packs/sample/         five worked examples, kept passing at all times
    packs/week/           the main scenario: only the target counts so far
    mockgen/              scripts that will generate the week pack (placeholders)
    docs/                 the data guide, and open questions about the BRD
    src/earshot/
      inputs.py           the format of every input file
      results.py          the answers Earshot gives; labels use the same models
      pack.py, truth.py   load a pack, and load its answer key
      check.py, counts.py the two commands above
      terms.py            which terms applied on a given day
      services/           SV-01 to SV-07, plain code
      model_calls/        MC-01 to MC-04, one model request each
      agents/             AG-01 to AG-03
    tests/

A pack holds everything specific to an industry: terms, rubric, obligations and data. Swapping
the pack should be enough to demonstrate a different sector (NFR-012).

SV-01 and SV-03 are already written because the checker needs them. Every other capability is a
file that says what it must do and which requirements it covers.

## Not here yet

The database, the API, the five screens and the agent framework are not set up. The plan is
Postgres, FastAPI, React and LangGraph. The model provider is undecided, and
[docs/open-questions.md](docs/open-questions.md) lists what else needs an answer.

## Two rules

1. Nothing in `services`, `model_calls` or `agents` may read the `truth` folder. A test
   enforces this.
2. Use `EVALUATION_DATE` from the pack, never today's date. Otherwise the same data gives
   different answers next week.
