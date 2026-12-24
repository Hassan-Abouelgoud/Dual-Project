# Working rules

Agreed in Stage 0 (task 0.6). Change them only by adding a line to `docs/decisions.md`.

## Branches and reviews

- `main` is protected: no direct pushes.
- One branch per stage: `stage-00-setup`, `stage-01-sim-env`, `stage-02-skeleton`, … Short-lived topic branches off a stage branch are fine (`stage-06/clahe`).
- Merge into `main` by pull request only, with **at least one approving review by another member**. The reviewer follows the README's team table (Member 1 reviews 8, Member 2 reviews 7, Member 3 reviews 6; everything else: whoever is free).
- A PR that changes anything listed as *fixed environment* in the README (section 2) after the `env-v1.0` tag must say so in its title (`[ENV CHANGE]`) and must re-run baseline and oracle (rule R8).

## Commits

- Small commits, present-tense messages: `add probe world`, `fix C7 light request`.
- Never commit `data/`, bags (`*.mcap`, `*.db3`) or `build/ install/ log/` (see `.gitignore`).
- Results that go in the report are committed as CSV and figures under `results/<experiment>/`, together with the config that produced them.

## Tags

- `env-v1.0`: environment frozen (end of Stage 2).
- `vision-final`: vision frozen (end of Stage 10). Nothing after this tag changes `coop_vision`.

## Decisions

Every choice that affects results gets one line in `docs/decisions.md` (date, reason, who) in the same PR that makes the change.
