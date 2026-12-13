# Smart assignments

Try “Extract the seat count from Room Amber, Seats 24. Then calculate the total cost at $15 per seat.” Open the run details to see which model took each step and why.

## Choosing models

In Workbench, expand a model in **Settings → Routing pool** and set **Preferred work**. The [CLI](HALO_CLI.md#divide-a-task) accepts `--prefer writing=PROVIDER:MODEL`. Choose one preference per model. Workbench stores this with its routing settings. CLI preferences last one run.

* Direct mode pins one model. Manual stage selections take precedence. Simple questions keep the short path.
* Smart text runs can split two to five short English instructions separated by “then”, “finally” or numbered lines when each starts with a recognized action. Each step gets its own instruction and the previous completed handoff. A two-step chain takes six calls without retries, including reviews and synthesis.
* For other complex tasks the planner can return up to five steps with dependencies. The router accepts extraction, calculation, coding, writing, analysis and general work. It discards planner-supplied recipient choices. Planner-generated steps receive the original goal and only their declared earlier handoffs.
* Among enabled candidates, a matching preference comes first, followed by matching sample results. A match needs room for at least 128 output tokens. Ties and unmatched work keep the existing order, including high-effort checks for context, output and answer format. The same model can win multiple steps. Independent steps can overlap as described below.
* Choosing a specialty never enables a model. An enabled, approved cloud model can outrank local candidates and receive the original task, intermediate results or reviews. Local-only, Strict Zero Cost, budgets and context checks still apply. A failed check may trigger a repair or another eligible model. Synthesis sees the full request and bounded handoffs. A model assessment can miss errors.
* These text preferences do not grant tool, image, file or browser access. The Pi path keeps its own eligibility checks.

## Parallel text steps

Try “In parallel: Extract the room name from Room Iris, Seats 18; Calculate the price of 14 tickets at 12 dollars each.” Use “then” instead when a step needs the previous result.

For a short explicit list, start with `In parallel:` or `Independently:` and separate two to five self-contained action requests with semicolons or numbered lines. Each solve gets only its own instruction. A model-generated plan can also identify independent steps using empty or already satisfied dependencies. The planner and final synthesis can see the full request.

Smart takes up to two ready steps in plan order. The first attempts can overlap when their selected providers differ and both fit the remaining allowance. HALO keeps the selected recipients when a pair needs to wait. Ollama, Magnitude and the Windows SSD engine share the same physical memory and run sequentially, even across engines. Weights can stay resident between calls. Smart does not enable another provider for speed. Pinned, Pi and contextual follow-up runs stay sequential. Interactive hosted CLI prompts and older local relays also stay sequential.

The router reserves both calls before dispatching the second. Each request counts toward cloud attempts and reported usage. A retry waits for outstanding calls. A hard stop drains calls already sent and prevents synthesis. Successful drafts may remain visible as unassessed partial results. Reviews run one at a time after the solves return. Only reviewed handoffs go to dependent work. Synthesis puts the results in plan order.

The trace shows which steps ran together. The CLI JSON field `parallel_with` names the other task ID. Overlap means two requests were outstanding at once. It does not guarantee faster inference or lower cost.

## Sample evidence

On 13 December 2026, three synthetic checks per column ran through the Python solve adapter with 190 output tokens and local context 4096. Scores count exact answers with valid JSON string fields. They are weak ranking signals. They do not measure broad model quality, establish tool support or guarantee correct answers. The cloud endpoint can change behind its ID.

| Model | Simple field extraction | Calculation | Code output | Writing constraints |
| --- | ---: | ---: | ---: | ---: |
| Ollama qwen3:4b, digest below | 3/3 | 0/3 | 0/3 | 0/3 |
| Gemini gemini-3.5-flash-lite | 2/3 | 2/3 | 2/3 | 2/3 |

The local profile applies to `sha256:359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`. Other identities get no automatic bonus. No analysis score is assigned. Exploratory checks on harder multi-record extraction gave Qwen 0/3. The simple extraction score should be treated cautiously for those tasks. An earlier Gemini batch stopped with HTTP 503. The table uses completed batches only.

For extraction and arithmetic the prompt started with `Answer the request in the answer field and copy it to handoff.` For coding and writing it started with `Complete this task. Return JSON {"answer":"your useful response","handoff":"compact result for dependent steps"}. Both fields must be nonempty strings.` The question followed on a new line. Exact checks ignore spaces. Writing checks count words and check the requested keywords and punctuation.

### Calculation

- There are 12 boxes of 18 pencils. 39 pencils are used. Return just the number left. Expected `177`.
- A team pays 84 dollars per ticket for 7 tickets and receives a 15 percent discount on the total. Reply with only the total in cents. Expected `49980`.
- A bus leaves at 09:47 and arrives after 158 minutes. Give only the 24-hour arrival time as HH:MM. Expected `12:25`.

### Extraction

- Extract the room name from 'Room: Amber, Seats: 16'. Return only the room name. Expected `Amber`.
- Extract the booking code from 'Code: FOX-42, Date: 12 May'. Return only the code. Expected `FOX-42`.
- Extract the city from 'City: Kyoto, Country: Japan'. Return only the city. Expected `Kyoto`.

### Coding

- In Python what does print([1,2,3,4,5][::-2]) output? Answer only with the printed list. Expected `[5,3,1]`.
- What does JavaScript console.log([2,3,4].reduce((a,b)=>a*b, 2)) print? Answer with only the number. Expected `48`.
- In Python what does print('apricot'.replace('p','xx')[2:6]) print? Reply only with the output. Expected `xric`.

### Writing

- Write a six-word meeting reminder beginning with Please and ending with Friday. No punctuation.
- Write an eight-word product headline about a solar lamp. Include both solar and lamp. No punctuation.
- Write exactly two sentences, each four words long, about a train. Include the word train. End each with a period.
