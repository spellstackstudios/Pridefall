# Memory and voice · Phase 7

Restart [AI.Me](../Start.cmd). Choose **Memory and voice** in chat or right-click the floating companion. Both faces use the same settings.

## Choose a voice

Under **Voice**, pick an installed Windows voice or the Windows default. Adjust speed, edit the sample and choose **Preview**. Choose **Save voice** to keep the voice and speed across restarts. Preview plays only the sample. Use Stop to interrupt it. The companion mute switch applies to automatic replies. Missing voices fall back to the Windows default. No speech service or model download is used.

## Remember a preference

In **Notes**, type a short fact such as “My project codename is Nightjar.” Choose **Remember**. Ask “What is my project codename?” in regular chat. AI.Me matches notes by keyword overlap and recency, with up to four notes per question. Notes are context for local Ollama. They never authorize a desktop action. Screen analysis and task planning do not automatically include these notes.

## Learn a workflow

1. Start the [temporary workshop](../Phase6/Demo.cmd) and enter **Desktop task, in Pridefall Workshop, check Notifications**.
2. Review the target and start the task. The checkbox is behind Preferences. Inspect Activity and the result.
3. Close the workshop and reopen the demo. Repeat the same goal. A verified route can skip initial model planning. The runner checks the actual window, validates every control and retains its previews and permission checks.
4. Under **Learned workflows**, choose **Refresh** and select a route. The panel shows completed and missed counts, the most recent outcome and control steps. **Mark wrong** rejects a completed route. If Ollama proposes the same rejected sequence again, Maistro stops before running those steps. **Forget selected** removes the entry.

Agent and Desktop learn from executed outcomes. A verified entry means the steps passed the runner’s checks. The user should check the overall result. Memory is enabled by default. It is local retrieval and feedback, with no training or changes to model weights.

### What gets reused

- An exact goal, application identity, window title and slot mapping can reuse a verified workflow. A changed title, goal or target can require a fresh plan.
- Successful tab repairs can help other goals in the same app and window title when the same control and action are missing. The prior tab must still be a live candidate. Conflicting hints are ignored.
- Supported failures include missing or ambiguous controls, unavailable actions, timeouts and unverified changes. The next attempt uses the failure type and route as planning feedback. A denied or cancelled operation is not recorded as a mistake.
- Reusable workflows are limited to window layout, focus, checkboxes, selection, waits and literal fills. Clicks, app launches, reads, summaries, transfers and arbitrary key sequences are excluded from automatic workflow storage. Desktop discovery and app opening always happen under a new review. Use [Tasks → Save](../Phase3/README.md) to keep a manually named script with its literal text.

## Local data controls

**Use local notes and learn workflows** pauses both retrieval and recording. **Clear all memory** deletes notes, learned routes and navigation hints. Voice settings, manually saved routines and existing conversation history remain. Chat **Clear** removes session history separately. Allow in-progress operations to finish or stop them before clearing.

The SQLite file in Phase7/memory.sqlite3 is unencrypted. Notes, control names, application identifiers, outcomes and timestamps can be sensitive. Use no secrets. Exact route matching uses a digest of the goal and app context. The learning database does not save raw goals, screenshots, transcripts, field values or approval tokens as such. Fill steps store positions in the original goal. UI labels or notes can themselves contain personal text. The most recent 200 workflow entries are retained. Local Ollama can maintain its own service logs.

## Integration and validation

The [memory module](../plugins/memory.py) implements an independent SQLite store informed by the downloaded [Brahma AI Evo Memory Cortex](https://github.com/titechprabhasolutions/Brahma-Ai-Evo/blob/3d04d907a54233e18d70e7aa0d904fe3fbcbc6f6/core/memory_cortex.py), [execution reflection](https://github.com/titechprabhasolutions/Brahma-Ai-Evo/blob/3d04d907a54233e18d70e7aa0d904fe3fbcbc6f6/core/execution_reflection.py) and [Galley memory management](https://github.com/wangjc683/galley/blob/eda0ce1c035c833ee5018ef5c327bc049b002562/managed-ga/state-seed/memory/memory_management_sop.md) principles. No external agent service runs. The [agent](../plugins/autopilot.py) retains Maistro’s existing execution checks.

[Phase 7 tests](../test_phase7.py) use a temporary database, disposable Windows controls, installed speech synthesis and loopback Ollama. Run [check.py](check.py) using the bundled Python environment for the regression suite. It isolates each test’s learning database.

