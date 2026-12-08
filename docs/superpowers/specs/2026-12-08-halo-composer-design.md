# HALO task composer design

## Goals

Keep a single task input and submit behavior. Place the model picker and send action in the composer toolbar, and keep keyboard focus visible without an intrusive outline.

## Layout

The composer contains one expandable task field and a bottom control rail. The model control opens the existing model catalogue; the send button stays at the end of the rail. Settings retain routing-pool management and cost controls.

## Accessibility

The task field keeps a visible caret and selection when typing. Focus styling is scoped to the composer control. Toolbar controls have labels, keyboard operation, and visible focus states.
