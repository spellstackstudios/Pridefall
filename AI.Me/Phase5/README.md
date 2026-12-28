# Maistro Agent · Phase 5

Restart [AI.Me](../Start.cmd) and open **Tasks**. Agent uses the Goal field. It replaces the editor when authorized, so save any routine you want to keep first. For an exact script, use [Auto](../Phase4/README.md).

## Try the hidden-control demo

1. Start [Demo.cmd](Demo.cmd). One temporary test window opens for three minutes. Keep it visible.
2. Choose **Refresh windows**. Assign the new Pridefall fixture to A. Leave B–D unbound.
3. Enter **Fill Notes with Pridefall and check Notifications** in Goal.
4. Choose **Agent**. Read the scope, leave optional button permission blank, then choose **Run once**.
5. Inspect the resulting plan and Activity. Notifications is hidden under Preferences. The agent can add the tab selection when it cannot see the checkbox. Confirm both the Notes value and the checkbox state.
6. For another goal, enter **Click New then wait for Created**. In the permission dialog you can type **A click New** to grant one press of that specific visible button. Leaving it blank gives you a prompt at the click. Check for the Created label.

The local model may produce a different plan or stop. Use the exact demo wording above for a reproducible starting point with qwen3-vl:4b. Try a new demo window before repeating a fill. The runner will not overwrite nonempty fields.

## What you delegate

Bind up to four windows or use + to select a trusted app for launch. Only bind apps you intend the agent to use. Authorizing a goal allows Ollama to choose the plan and revise it without individual script review. Selected applications can launch, move, change focus or window state. Agent can navigate tabs, select named items, change named checkboxes and fill named empty fields with literal text from the goal. These changes can have immediate effects.

Other button clicks, transfers, reads, expanding or collapsing combo boxes, inferred non-tab edits and target substitutions require confirmation. One optional button grant is restricted to an existing window, exact step and unchanged control identity and geometry. It expires with the session. There is no generated shell command, arbitrary executable path, close action or keyboard sequence in Agent mode.

Use **Pause** at checkpoints or **Stop** or Esc to cancel. Already dispatched operations can persist. In-flight inference may finish before the UI returns. There is no automatic rollback. If interrupted, inspect the app before starting another goal.

## How adaptation works

The runner observes Windows accessibility labels and asks local Ollama for a structured plan. Each next control is resolved against the live window. A missing control triggers fresh observations, then Ollama chooses among numbered live alternatives. It can open another tab and continue the pending goal, ask to substitute a label, or stop. Previously issued actions are never retried on uncertainty. Repeated identical steps are blocked. Limits are 24 steps, four route changes, three initial format attempts and a ten-minute deadline checked at checkpoints.

Completion reports planned steps. A model can omit a request or misunderstand it. Check the app for the intended end result. Use explicit waits for expected labels after button clicks. Custom canvases, elevated windows, title changes, modal dialogs, inaccessible controls and ambiguous targets may stop the session.

## Offline processing and sources

Agent uses AI.Me's existing loopback-only Ollama model checks. Control labels, the goal and recent step results can be passed to local Ollama. Screen samples for target detection stay in memory. Explicitly requested summaries use local inference after a confirmed read. Plans and progress remain visible in Tasks. Save persists the displayed routine in plain text. Applications you control can use the network independently. Use offline apps if the workflow must stay entirely local.

[Agent implementation](../plugins/autopilot.py) adapts bounded no-progress detection and replanning from the downloaded [Freefall loop](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/src/freefall/brain/loop.py) ([MIT](../Phase4/licenses/Freefall.txt)). It reuses the [Phase 4 Freefall frame detector and OpenSky overlay](../Phase4/README.md) and [Phase 3 Windows runner based on Skydive and Galley patterns](../Phase3/README.md). No upstream agent daemon is started.

Tests include [real Ollama and temporary Windows UI](../test_phase5.py) and [permission and stop checks](../test_agent_limits.py).

