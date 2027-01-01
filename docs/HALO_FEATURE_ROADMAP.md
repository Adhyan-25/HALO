# HALO feature roadmap

Start with one question a user can answer easily. Did HALO help me finish my task, and could I tell what it used? Each step separates the available implementation from its remaining validation. The [README](../README.md) covers shipped features and the [implementation log](IMPLEMENTATION_PROGRESS.md#current-handoff) records verification.

## 1. Remove the biggest obstacle to a first reply

**Status** — First-chat routing and setup feedback are available. The one-week independent pilot has no results yet.

HALO already keeps a draft while the user connects a model. We still need to find out whether people can complete setup without help.

1. Ask five independent developers to try HALO for a week. Include first-time web users and Windows users with and without an installed model. Have them use an ordinary task of their own.
2. On a fresh profile, observe how they choose between cloud and local, connect a model, send a question and find the answer again. Record where they stop, what they expected, how long it took and whether they needed help.
3. Fix the most frequent blocker first. Repeat that path with fresh users. Use the existing [optional feedback export](ROUTE_REVIEW.md#optional-feedback) only with consent. Keep prompts, files and keys out of the report.

**Completion check** — Publish the sample size, versions and anonymized failures. Aim for at least four of five fresh participants reaching a useful reply without coaching and correctly identifying where their request went. Report download time separately. A small pilot guides fixes and cannot establish demand.

## 2. Make the first local download a better choice

**Status** — Model fit guidance and smaller-model recovery use estimates. The physical Windows hardware matrix remains unverified.

The Windows model fit tool already accepts hardware details. A user needs to know whether a suggested model will actually start and finish a typical request.

1. Test the same small chat and coding tasks on real Windows machines with limited RAM, shared graphics and dedicated graphics. Record model version, context length, available memory, disk space, load outcome, time to first text and peak memory.
2. Check the existing recommendations against those results. Show one suitable starting option, download size and the reason for the suggestion. If the hardware is unknown, explain what is missing. Keep manual choice available.
3. When loading fails, offer a smaller model or a shorter context and keep the draft. Ask before scanning hardware or downloading anything.

**Completion check** — On each tested configuration, the suggested model loads and completes both tasks or HALO explains the constraint before download. Publish the tested configurations and leave untested combinations unverified.

## 3. Make Smart earn its extra calls

**Status** — The [synthetic replay](ROUTE_REVIEW.md#smart-quota-replay) found fewer duplicate quota failures. Live correctness, user preference and billed cost remain open.

Smart can split work and request a review. A valid response format or a fast reply alone cannot tell us whether that extra work helped.

1. Use [blind route review](ROUTE_REVIEW.md) to compare Direct and Smart on matched writing, calculation, coding and document tasks. Hold the available models, instructions and allowances constant. Include simple prompts where a single call may win.
2. Score correctness with expected answers or tests where possible. Record blind preference for writing, failures, retries, time to first text, total time, cloud calls and estimated spend. Separate live results from [offline replays](../tools/workflow_benchmark.py).
3. Change one routing rule at a time for a task type where the results show a repeated problem. Recheck on held-out tasks. Explain the decision in **Worked for…** using the actual run.

**Completion check** — Keep a rule only when it improves task success at a comparable cost or cuts time or spend without reducing success. Report ties and regressions. Test pinned models, Local only, Strict Zero Cost and the original budget on every fallback.

## 4. Resume interrupted project work safely

**Status** — [Project review checkpoints](USER_GUIDE.md#resume-a-project-review-on-windows) recheck the selected files and resume a read-only lead. HALO never replays writes or commands from a checkpoint. Inspect interrupted actions manually.

[Chat checkpoints](USER_GUIDE.md#resume-a-chat-team-after-restart) can already pass selected findings to a new lead. Project work adds a harder problem because files may have changed while HALO was closed.

1. Start with an explicit local checkpoint after a completed review step. Preview the selected findings, remaining tasks and file versions before saving. Exclude secrets, permission tokens and Incognito sessions.
2. On reopen, ask the user to select the project again. Compare file versions, flag stale findings and let the user change direction or discard the checkpoint.
3. Resume only confirmed unfinished work. If a write or command was interrupted, inspect the result and ask for a decision before any repeat.

**Completion check** — Restart after a review, a proposed edit and an interrupted command. Verify no completed edit is duplicated, no stale approval survives and no changed file is silently overwritten.

## 5. Make the final project review easy to verify

**Status** — [GitHub review](HALO_PROJECTS.md#github-sync) shows revision details, patches and available check outcomes. Testing used a disposable Git remote and simulated GitHub responses.

HALO already supports [project editing and GitHub workflows](USER_GUIDE.md#projects-and-local-agent-teams). The value of another change is helping someone catch a mistake before it leaves their machine.

1. Put the repository, worktree, source and target branch, selected file diffs and test results together at the approval step. Clearly distinguish failed, skipped and unrun checks.
2. Tie the review to the exact file versions and branch head shown. If either changes, refresh the diff and request approval again.
3. Keep commit, push and pull request decisions separate. Let the user return to editing without losing the review.

**Completion check** — Exercise a changed branch, an unrelated file, a failed test and a cancelled push in a disposable repository. Each approval must cover only what the user saw. Cancellation must leave the remote unchanged.

## Release checks

For each change, run the affected regression tests and verify the web app and Windows release against the same source commit. Check keyboard use, small screens, privacy, cancellation and failure recovery on the affected path. Record what was simulated and what ran on real hardware.
