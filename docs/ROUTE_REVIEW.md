# Is Smart routing worth it for this task?

Start with a task you can evaluate, such as reviewing a short function for missing tests. Remove sensitive information first. Use a new regular chat with one pinned model, then a second new chat with Smart routing. Use the exact same question and keep your model pool and allowance fixed. Check the cost before sending. Each run may use billable requests.

1. Open **Worked for…** under the second answer, or **How this ran** in history. Choose **Compare answers blind**. HALO looks for a completed reply to the same prompt in loaded history, preferring the latest different route. In the existing policy comparison, this button reviews the successful answers from that comparison.
2. Read the replies side by side or swipe between them on a narrow screen. Choose a preferred answer if one meets your needs better. Model labels are hidden, though answers can identify their author.
3. Choose **Reveal routes**. Inspect the model, whole-run latency, estimated spend, cloud tokens, retries and switches. A two-answer review shows the difference in time and cloud tokens when available. The order stays fixed. Review makes no new model calls and does not change future routing.

Equal prompt text cannot guarantee identical context, hardware, settings or provider conditions. Direct is a pinned reply. Primary only and Fallback only in a policy comparison can still run several stages. Treat each comparison as one observation.

## Optional feedback

Open **Export run feedback** after revealing routes, under **Run metrics and settings** for one run, or below the comparison table for all outcomes including failures. Select only the fields you want. The preview shows exactly what **Download JSON** writes to your device. No fields are selected by default. Unknown measurements appear as null. Costs are estimates, not invoices.

The file contains no prompts, responses, model identifiers, file paths, images or credentials. HALO does not upload it. Review it before sharing it yourself. Incognito runs are excluded.

## Product fit audit

The [roadmap](HALO_FEATURE_ROADMAP.md) prioritizes evaluating developer workflows, route transparency and privacy. This is the rationale for the scope, pending feedback from independent users.

| Reference | Need in HALO | Decision |
| --- | --- | --- |
| [Morphy workspace](https://www.appmorphy.com/docs) | Compare outputs without switching chats | Use side-by-side replies inside existing run details. A separate canvas would duplicate Search, Quote and Skills. Morphy’s [public repository](https://github.com/casperaap/morphy-releases-) distributes releases. |
| [Harness² selection](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/selection.py) | Reduce model-name bias and connect preference to measured tradeoffs | Shuffle completed answers and preserve the reveal mapping. Let the user judge. Exclude automatic judges, extra calls and prompt rewriting. |
| [Harness² experience library](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/library.py) | Learn whether the routing view changes a decision | Offer a local, field-by-field report. Avoid a second memory store and automatic learning from one choice. |

## First chat pilot

Use a fresh browser profile or Windows installation. Ask each of five independent participants for permission to observe setup. Let them choose an ordinary task and a local or online model without coaching. Record the app version, platform, time to the first useful reply, download time separately, help needed and whether they could find the reply again. Ask where they believe the request went before showing the route. Check that answer against the actual route together.

Under **Export run feedback**, participants can expand **First chat feedback** to select the outcome, expected destination and biggest obstacle. Each question can be skipped. Only selected fields appear in the local file. People who cannot finish setup can describe the obstacle without an export. Count these attempts too.

After a week, ask what they reused and where they stopped. Summarize failures and successes without identifiers. Fix the most frequent obstacle and repeat with fresh participants. Report the number who finished unaided and identified the destination correctly, including the sample size and versions. The proposed target is four of five.

## Smart quota replay

Run `node --test --test-name-pattern="matched offline" tests/general-workflow.test.cjs` for a synthetic routing check. The same model pool handles writing, calculation, coding, document extraction and a separate weight conversion. Responses and prices are fixtures. The check measures delivery and overhead. It cannot measure writing preference or live model correctness.

On the seat calculation, a model reporting quota exhaustion previously received three failed requests during one run. Smart now tries it once, reducing total calls from nine to seven while retaining three assessments. The weight conversion also finishes in seven calls in that scenario. Healthy Smart takes six calls and Direct takes one on those tasks. Smart tries the model again on the next run. A context limit alone does not trigger this rule.

For a live comparison, use identical instructions, allowances, model pool and empty history. Record correctness before revealing routes. After reveal, compare cloud calls and elapsed time. Time to first text starts at execution and includes the first visible streamed draft, even if later revised. Runs without a streamed preview leave it unknown. Track ties and failures separately.
