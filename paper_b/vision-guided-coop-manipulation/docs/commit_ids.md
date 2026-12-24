# Old and new commit ids

On 2026-12-21 the history was rewritten to remove co-author lines from the commit messages; the files did not change (D52). Every commit got a new id. Result files written before that date name the old ids (`vision_version` in `trials.csv`, `env_version` as `untagged-...`, `command.txt`). This table gives the new id for each.

| Old | New | Commit |
|---|---|---|
| 65d970f (in results) | bdd7577 | Restart the simulation every 8 trials in a batch |
| 918052d (in results) | 5f36fa2 | Stage 2: add oracle check results, log D31 and D32 |
| fe52c54 (in results) | a6bea53 | Stage 2: add task state machine, oracle, runner and conditions |
| e3c38e1 (in results) | f21587a | Stage 3: add ground-truth recorder, evaluation script and sanity tests |
| 1580a3a (in results) | e9a04d1 | Stage 4: measure the grasp window, trigger the stop earlier |
| 97d0bd8 (in results) | dff850d | Stage 5: add offline scores of baseline and oracle |
| 6ee4185 (in results) | 44563be | Stage 5: add trials, headroom table and proposed weakness list |
| 9f80aca (in results) | 2e51bf9 | Use larger shared memory for camera images in batch runs |
| e33fc15 (in results) | b9c24f1 | [ENV CHANGE] Draw new image noise in every frame, clean up shared memory, add preflight |
| 099293c | 56a7e3b | Add the setup installers for Windows and WSL |
| 6093564 | c898ae3 | Merge pull request #1 from Mohamed-AhmedThe/stage-00-setup |
| 821852a | 740cdc9 | Merge pull request #2 from Mohamed-AhmedThe/stage-01-sim-env |
| 6e09447 | 35ec9db | Merge pull request #3 from Mohamed-AhmedThe/stage-02-skeleton |
| f9a6e1b | 11bcabf | Merge pull request #4 from Mohamed-AhmedThe/stage-04-baseline |
| f8bd70d | 233e84f | Move other laptops' checks to Stage 5, fix real-time factor at 0.5 |
| 01f6567 | 50c3fd1 | Pass C1-C10 on Member 1's laptop, add plan and paper |
| 9839af5 | eef782c | Point the setup at the repository's workspace instead of ~/cv_ws |
| dfa9482 | 41f1679 | Stage 0: repo skeleton, probe world, C1-C10 checks, report templates |
| 1f9e5e7 | 3c8e945 | Stage 1: add two-robot simulation environment and checks |
| 8fea404 | 56efe69 | Stage 2: add one oracle trial per condition |
| d6fa05d | 638fc9c | Stage 3: record dataset, add its description and the oracle's offline scores |
| eabb8ce | c369126 | Stage 4: add baseline checks, freeze the baseline |
| 681acf1 | aa148c8 | Stage 4: add the paper's baseline vision, debug view and parallel batches |
| 8ddc8cc | c03fc14 | Stage 5: measure baseline and oracle again on env-v1.1, update headroom and weakness list |
| b50338f | c056a89 | Update the build instructions to the repository's location |
| 717340c | 6c48816 | Update the status: setup installers are in the repository |
