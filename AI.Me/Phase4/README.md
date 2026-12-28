# Phase 4 · Watch and Auto

Open [Start.cmd](../Start.cmd), then **Tasks**. Both modes start off. Enable Screen Vision and Desktop Control for observation, and Mouse & Keyboard for input. Keep the target window restored, its controls uncovered and the Tasks panel alongside it.

## Try Watch first

1. Launch the [temporary demo windows](../Phase3/Demo.cmd). They close after three minutes.
2. Choose **Refresh windows**. Bind A to one Pridefall fixture.
3. Type **Where is the Example checkbox?** in Goal and press **Watch A**. Maistro uses the selected local Ollama model to find the checkbox. An exact label such as **Example** works without model inference.
4. Toggle Example yourself. Look for the new state in Activity. Watch sends no input. Choose **Stop** or hold Esc to finish.
5. Clear Goal and start **Watch A** again to follow changes without a fixed target. A single changed accessible control gets a temporary outline. Multiple changes appear in Activity. Pixel-only updates show a changed area size when available.

Watch samples A while running, reports changes and refreshes accessibility data even if pixels seem unchanged. It follows a moving window on the next scan. Changes to the window title or process, minimization, closing the panel, clearing the session or stopping end the watch. Inference and Windows scans can delay updates. Markers are suggestions. Check the label before clicking.

## Try a reviewed automatic run

On a fresh fixture, enter **Fill Notes with Pridefall and check Example then select Second** and choose **Draft with Ollama**. Inspect and edit the steps. Alternatively paste this into the steps editor.

```
A fill Notes = Pridefall
A check Example
A select Second
A wait Created
A uncheck Example
```

Choose **Auto**, check the window and each step, then choose **Run once**. When Maistro waits for Created, click New in that same fixture. Auto observes Created and unchecks Example. This illustrates how to wait for a visible condition or a human handoff. To request a button click from Maistro, insert **A click New** before the wait and confirm the click when prompted.

Auto runs the reviewed plan once. It observes the current target, waits up to about 25 seconds for each control, previews the target, then checks its identity and state again. Already satisfied checkboxes, selections and expand/collapse states are skipped. A changed target during preview, duplicate labels or failed verification stops the run. Auto never adds actions or retries inputs. A completed click only indicates invocation. Add a wait for the expected result.

[Phase 3 commands and examples](../Phase3/README.md) still apply. Up to four windows and 24 actions can be reviewed together. Window operations use the existing runner. Only control actions get a visual preview. Clicks, reads, transfers, navigation keys and closing windows can require additional approval. Use Pause for a checkpoint and Stop or Esc to cancel remaining steps. Actions already sent cannot be undone by stopping.

## Local processing and limits

Window pixels are sampled in memory. Only goals and visible control labels are used for Watch matching through loopback Ollama. Auto uses local Windows UI Automation. Drafting and explicit summaries use the existing local model connection. No upstream servers, remote inference, model pulls or screen recordings are required. Programs being controlled can independently access network services. Use local applications for offline workflows.

Custom canvases, games, elevated windows, protected content, changing titles and apps without accessible labels may give limited or no guidance. Auto requires accessible controls and never guesses click coordinates from pixels. A label can contain sensitive text. Activity is session-local. Saved routines contain plain text.

## Integrated source

- [Freefall](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/app/Sources/FreefallClient/FrameGate.swift) by walidboulanouar and contributors. [MIT license](licenses/Freefall.txt). The Python port in [awareness.py](../plugins/awareness.py) uses a 256 × 160 luminance grid, a difference threshold of six and a retained baseline. Pillow handles grayscale conversion and bounds.
- [OpenSky](https://github.com/Abhishek764/opensky/blob/aebc0f7d7290fe3c6e30376da79c6b5fad995eed/desktop/src/ui/overlay.ts) by Abhishek764 and contributors. [MIT license](licenses/OpenSky.txt). The Windows [marker](../AimeePhotoTest/guide_panel.py) adapts the 600 ms pulse, expanding radius and timed pointer to a click-through Tk layer with a caption.

These components run within AI.Me. The original Swift and Electron applications are not launched. Test with the bundled Python environment and test_phase4.py using temporary WPF windows and local Ollama.

