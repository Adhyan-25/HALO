# Answer board

Open **Answer board** below Search in Workbench or click **Board** under a saved reply. Choose **Add answer** to search your saved questions, answers and model names. Filter by project to find related attempts. A board holds up to four replies. On narrow screens, swipe between cards.

## Review a change

1. Start with two answers to the same question. After running a routing comparison, you can also choose **Blind review answers** from the comparison table. Running that comparison makes model requests and may cost money. Reviewing existing answers makes no new model requests.
2. Choose **Blind review** to shuffle the cards and hide model labels, latency and estimated cost. **Choose** marks a baseline. **Reveal models** keeps the cards in place. The text itself can still identify the author.
3. Open **Checks**. For a checkout test plan, try **Includes** with “refund”, **Excludes** with “TODO” and **Max words** with “200”. Expand a score to see which checks passed, including gains and losses against the baseline. Phrases match substrings regardless of case. The word count uses whitespace. These checks cannot verify accuracy.
4. **Fix gaps** or **Try again** puts the original question and current requirements into the composer. Review the text, choose the model and send when ready. Add the new answer to the board to compare it with the baseline.
5. Highlight a passage inside a card and choose **Add to draft**. With no selection, HALO adds the whole answer. **Compose** lets you edit, check, copy or append your draft to the composer. The composer keeps any existing text and still requires Send.

## Storage

HALO saves the card references and chosen answer ID in this browser or desktop profile. Removing a card leaves the original chat intact. Deleting a source chat removes its cards and discards a combined draft containing passages from that chat. Older cards disappear when their source leaves recent history. Incognito chats are excluded.

The combined draft and unsaved checks last only in this tab. **Save checks on device** stores one reusable set of up to eight checks in this profile. **Clear board** removes the current cards, checks and draft. Use **Forget saved checks** to remove the reusable set. Clearing all history removes both.

## Design references

The layout draws on [Morphy’s documented canvas](https://www.appmorphy.com/docs). Its [public repository](https://github.com/casperaap/morphy-releases-) distributes releases. HALO implements its own board.

The blind review and revision workflow draws on Google Research’s [Harness² selection code](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/selection.py) and [experience library](https://github.com/google-research/harness2/blob/6868817518876de8fd170c6a8354daca273b6191/harness2/core/library.py). HALO keeps the review order stable for the same candidates in a tab. You choose the baseline and decide what to reuse. The board runs no automated judge or recursive agent.
