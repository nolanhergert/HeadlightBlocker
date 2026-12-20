# Working on HeadlightBlocker

Read `docs/project-brief.md` when available. Update it when a
decision changes or an experiment overturns an assumption.

Clarify with the appropriate code owner if any questions come up that 
aren't able to be resolved from the above document or requirements. More than
three questions is fine!

## Write for people

Keep code and documentation short enough to review. Lead with the question,
result and tradeoff. Link to deeper explanations for derivations, edge cases
and experimental details. Keep assumptions that affect a decision visible.

## Test the idea

- Challenge assumptions. Start with the cheapest test that could change the decision.
- Separate measurements, calculations, vendor claims and guesses. Record units,
  conditions and sources. Preserve useful negative results.
- Derive models from first principles. Check them against simple cases by hand
  and against independent measurements when available.
- Test algorithms against the same scenarios and metrics in CI. Explain changes
  to tolerances or expected results. Keep project tools focused on this project.
- Keep private information and identifiable interview notes out of public work.

## Make review easy

Use GitHub Issues for tasks. Keep each PR focused on one question or change.
Explain why in the commit message. Keep unrelated cleanup separate.

Review the diff, run relevant tests and report failures or missing checks.
Finish AI review and wait for CI on the latest revision before requesting the
project owner's final approval. Leave approvals, merges, issue closure and
repository settings to the owner. Use `Refs #123` instead of auto-closing keywords.

The owner writes the final squash commit message and merges the PR. Delete
the source branch only after merge, using GitHub’s automatic cleanup when enabled.
