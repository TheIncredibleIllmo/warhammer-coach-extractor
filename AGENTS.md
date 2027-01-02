# warhammer-coach-extractor

Python scripts that turn the owner's own rulebooks into local text. Commands: `README.md`. Design: [docs/architecture.md](https://github.com/TheIncredibleIllmo/warhammer-coach/blob/main/docs/architecture.md).

## Always
- This repo is public. Never add rules text, datasheets, photos, PDFs or Games Workshop art.
- Work in the shared folder: clone [warhammer-coach](https://github.com/TheIncredibleIllmo/warhammer-coach) and run `tools/setup.sh`. It holds the skills, the hooks, the design documents and the other repos.
- At most 3 parameters per function. Simple and readable beats clever.
- The standard library only. No packages to install. Exception, decided by the owner on 2027-01-02: `visual/web/` is the owner's own screen, a separate npm app with its own `package.json`. The scripts and `visual/server.py` stay standard library only.
- A number that could not be read is marked `CHECK`, never guessed.

## Pull requests
- `main` only changes through a pull request, and never push without the owner's yes.
- Auto-merge is on by default. It waits for the pipeline `warhammer-coach-extractor-cd`, for Claude's review (the `review` check), and for every conversation to be resolved.
- Fix every high and medium finding before you resolve its conversation. Only resolve one without a change when it is wrong, and say why. Answer low ones too: fix, or say why not.

## Code Review Rules
Report these as P1:
- Rules text, datasheets, photos, PDFs, Games Workshop art, secrets or personal data: the repo is public.
- Behaviour that changed without a test that would fail without it.
- Output that would put rulebook text inside a repo.
