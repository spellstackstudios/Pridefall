# Maistro Tasks · Phase 3

Restart AI.Me with [Start.cmd](../Start.cmd). Open **Tasks** or say “New task, fill Notes with Pridefall and check Example”. Speech opens the editor. Review the goal before drafting.

## Try it on disposable windows

1. Run [Demo.cmd](Demo.cmd). Two independent windows named Pridefall fixture appear for three minutes. Move the Tasks panel clear of both.
2. Choose **Refresh windows**. Set A and B to different fixtures. Choose **Inspect labels** to see the controls.
3. For a first run, choose **Example** and **Review & run**. Approve the New button when prompted. A should show Morning review, a checked box, the Second tab and Created.
4. To try a transfer, replace the editor contents with the lines below. Approve the read and insertion, then use **Resume** after checking that Notes in B contains “Keep this”.

```
A read Existing
B paste Notes
B pause
B click New
B wait Created
```

For a model-generated plan, start fresh fixtures, bind A only, enter “Fill Notes with Pridefall and check Example then select Second” and choose **Draft with Ollama**. Check each line and edit any wrong labels before approval. Local drafts can be incomplete. You can also write steps directly.

## Reference

Each of 1–24 lines starts with a window letter A through D. Use one action per line.

| Example | Other options and limits |
| --- | --- |
| A launch | Use + to pick a trusted local executable. Launch first for that letter. No arguments. If the process hands off to another window, bind the running app manually. |
| A left | right, minimize, maximize, restore, focus, close |
| A click New | check, uncheck, select, expand, collapse and wait take a control label too. Use wait for an expected visible result. |
| A fill Notes = Morning review | Empty editable field, one printable line up to 500 characters. |
| A read Existing | Read an accessible non-password field into task memory. Optional A summarize uses Ollama. B paste Notes inserts into an empty field without the clipboard. |
| A key Tab | Escape, Home, End, PageUp, PageDown, Up, Down, Left, Right or F5 |
| A pause | Wait for Resume before proceeding. |

**Save** stores a named plan including literal text in Phase3/routines.json in plain text. Avoid secrets. **Load** restores the steps. Check the current window assignments every time.

## Limits and supervision

Review the full plan before starting. Some steps including clicks, reads, transfers, navigation keys and closing windows ask again. Keep controls visible. Pause takes effect at a checkpoint. Stop or Escape cancels remaining steps. Completed actions and requests already dispatched can persist. Inspect the app before repeating a partial run.

Windows UI Automation needs accessible controls and unique labels. Changed titles, modal dialogs, occlusion, custom canvases, elevated apps and ambiguous targets can interrupt a run. A successful click confirms invocation only. Verify the outcome with a wait or pause. Use Guide for single-step inspection.

Inference runs through local Ollama. Applications you choose can still use the network or modify files. Use local-only applications for a fully offline workflow.

## Downloaded sources

The Python runner adapts design patterns from [vicfei/Skydive](https://github.com/vicfei/Skydive/tree/d6cbaa8102578c7789d801ff7999ecbed97f99db) action-engine state_machine.rs and target.rs for review, cancellation and fresh target checks, and [wangjc683/galley](https://github.com/wangjc683/galley/tree/eda0ce1c035c833ee5018ef5c327bc049b002562) managed-ga/state-seed/memory/checklist_sop.md for step tracking. See [Skydive license](licenses/Skydive.txt), [Galley license](licenses/Galley.txt) and [Guide sources](../Phase2/SOURCES.md). The runner reuses Guide’s local Windows bridge. Neither upstream agent service is started.

