# HALO Composer Design

**Intent:** Make the workbench composer feel like a single ChatGPT-style prompt area, with source and model controls in the same composer and a send arrow on the right.

**Goals:** Keep the existing question input, source notes, model picker, and submit behavior. Move source notes behind a plus button, move the model picker to the composer toolbar, keep the send arrow at the right, and remove the unwanted focus border from the question field.

**Non-goals:** Add file uploads, change model behavior, change routing, or redesign the rest of the workbench.

**Approach:** Use the existing source-notes disclosure and model-picker dialog. Restyle the composer as one rounded surface with the textarea above a bottom control row. The plus button opens the source-notes field; the model button opens the existing picker; submit stays the arrow button at the right. Keep keyboard focus styles elsewhere.

**Alternatives considered:** Keep the current separate controls (does not meet the requested layout); add a new attachment system (unneeded because source notes already exist). The existing controls in one composer are the smallest compatible change.

**Call:** Match the requested ChatGPT-style placement while retaining HALO's current visual palette and existing interactions.
