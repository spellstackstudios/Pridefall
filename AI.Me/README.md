# AI.Me / Maistro · Pridefall phase 8

Start with **Start.cmd**. The two faces are views into one session. Use **Guide** for local screen guidance and reviewed Windows controls. Try “Guide me to the New button” by voice or text.

[Phase 2 instructions and demo](Phase2/README.md) · [Integration notes](Phase2/SOURCES.md)

## Launch and microphone shortcut

Starting this copy again requests a clean exit from the previous Maistro session and waits for it to finish. Save unfinished work first. If the old session cannot close within 18 seconds, close any pending dialogs and try again. The launcher leaves other applications alone.

The preferred shortcut defaults to Ctrl+Alt+M. If Windows has already assigned it, Maistro tries Ctrl+Alt+Shift+M, Ctrl+Alt+F10 and Ctrl+Shift+F9 in order for this session. The chat footer and companion menu show the active key. Right-click the companion and choose **Mic shortcut** to save a permanent choice. The Mic button remains available when all shortcuts are busy.

## Skydive mode

The main window shows separate readiness indicators for speech recognition, Ollama and voice output. Start once and let the selected models load. Closing the chat window hides it and leaves the companion running. Reopen chat from the companion menu. Launching Start.cmd again replaces the entire session, including the speech workers. The file startup-times.json records elapsed startup seconds only.

Opening [Skydive](Skydive.md) starts continuous local conversation. Talk to interrupt, use Pause to turn the microphone off, and speak or type desktop requests. Say “Open a YouTube tab” or “Open Calculator, add 7 and 8, then maximize it”. It acts straight away and asks before anything that is hard to undo. See **Live requests** in [Skydive](Skydive.md).

Choose **Skydive** in chat to follow the foreground app. [Commands and demo](Skydive.md)

## Neural speech and wake word

Open **Memory and voice** to preview and save a Zonos voice. Choose **Wake word** to enable a custom hands-free phrase. [Phase 8 guide and audio samples](Phase8/README.md)

## Memory and voice

Choose **Memory and voice** in chat or from the companion menu. Preview a Windows voice, save notes or review learned workflows. [Phase 7 instructions](Phase7/README.md)

## Desktop

In Chat or with Mic, just ask: “open a Chrome tab and go to YouTube”. Maistro does it straight away under the same rules as Skydive, with the microphone off, and the small bar closes itself afterwards. Start with “Desktop task,” to review a plan first.

Type or say **Desktop task, open Calculator** or choose **Desktop** in Tasks. Maistro resolves apps before the run. Leave the window slots empty. [Phase 6 instructions](Phase6/README.md) and [demo](Phase6/Demo.cmd).

## Agent

Open **Tasks**, bind a window, enter a goal and choose **Agent** for local planning and adaptive execution. [Phase 5 walkthrough](Phase5/README.md) and [temporary demo](Phase5/Demo.cmd).

## Watch and Auto

Open **Tasks** and bind A to an open window. **Watch A** tracks changes and highlights a goal without acting. **Auto** previews controls and follows a reviewed routine. [Phase 4 walkthrough](Phase4/README.md)

## Windows tasks

Open **Tasks** to plan up to 24 steps across four windows. Choose windows, draft with local Ollama or edit steps directly, then **Review & run**. Try the [temporary test windows](Phase3/Demo.cmd) with the [Phase 3 walkthrough](Phase3/README.md).

## First run

1. Type “My project is named Iris.” Press Enter. Switch between the portrait and sphere, then ask “What is the project name?” The last four exchanges provide bounded context. Longer entries are trimmed in context.
2. Use Mic or the active shortcut shown below it for a reviewed voice draft. Wait for the chime. Press Send to submit or Discard to cancel. Live starts repeated listening. Stop ends it. For custom microphone and shortcut settings right-click the floating companion.
3. Screen previews the primary display. Hide sensitive material first. Only Send passes the image to your chosen local model. Live View OCR and screen context during live voice are separate opt-ins in the right-click menu.
4. Escape in chat discards a pending reply. Inference may still finish on Ollama. Clear clears the app's session and chat view. Closing the chat window hides it. Right-click the floating face and choose Open conversation to return or Exit AI.Me to quit.
5. For overlay-only startup use Start.cmd --orb (last selected face). Start.cmd debug keeps a console for diagnostics.

## Local models

The default is qwen3-vl:4b on the existing loopback Ollama service at 127.0.0.1 port 11434. Keep the existing Ollama service running for that model. The app also starts its own loopback Ollama instance at port 11439 for ..\Models\Ollama with cloud and pruning disabled. It closes its own process on normal exit. Refresh reloads the menu. Only installed models are listed. Remote metadata and cloud-tagged models are rejected. No installers, automatic pulls, remote APIs, or alternate online fallbacks are used. The app does not change firewall rules or other services.

On this machine, the default answered three warm text probes in 0.072–0.188 seconds with Lite's direct prompt format. The generic chat benchmark returned empty answers for the same tag, so use vision-test.json for the app's 4B results. The synthetic red-square test took about 22 seconds. Qwen 3.5 0.8B took 107 seconds on the first request and 0.082–0.150 seconds on three warm prompts. It answered the Windows undo question incorrectly. The 9B cold request timed out at 180 seconds. Gemma 12B was discovered but not timed. These are single-run observations, not throughput guarantees. Switching to a model on E: may take minutes.

## Humanoit

Source at ..\Code\azakhary\humanoit. The optional Face → Check Humanoit GLB command reads a self-contained local binary glTF 2.0 header, counts skins, animation clips and morph targets, and rejects external resources. It never runs the editor or loads online assets. It does not render or replace the portrait. Use an Animation rig GLB export for future work. Check LICENSE and LICENSES.md before asset redistribution.

## Validation

Run from this folder with .lite\Scripts\python.exe -B -X utf8 followed by test_phase1.py for synthetic UI and policy checks, test_integration.py for a hidden app and real local model, or test_local_model.py for the local 4B text and synthetic image checks. Run integration tests with the app closed. benchmark.py separately exercises generic chat APIs and can take several minutes.

This build includes private environments copied from trusted local Lite dependencies and offline Parakeet data. Keep it on this PC and leave the folder structure intact. No internet is required by the conversation provider. Humanoit is downloaded separately and its build dependencies are not installed.

## Project scope and local memory

See Project scope. Memory and voice → History shows the most recent 100 matching events. Search older records with the search box and Older. Clear in chat resets the view. Clear all memory removes history, learned routes and notes. See [Privacy](PRIVACY.txt).

## Look

Select **Look** in the chat window, or right-click the companion and choose Look. Changes apply at once to every open window and are kept after a restart.

- **Theme**: six dark and two light colour sets. The sphere follows the theme.
- **Font** and **Text size**: fonts already on this PC, each shown in its own style.
- **Window glass**: Frosted blurs what is behind the window, Clear shows it sharp, Off is solid. **See-through** sets how much shows. Windows' own Transparency effects setting must be on for Frosted.
- **Corners**: square to very round.
- **Animations**: fades, glows and smooth resizing. Off also keeps the idle sphere still. The first start follows the Windows Animation effects setting.

In Skydive you can say “use the lavender theme”, “change the font to Georgia”, “make it more see-through”, “turn the glass off” or “turn off animations”.

Everything visual lives in `AimeePhotoTest/look.py`. `test_look.py` checks it, and `test_look.py --live` also measures the glass and text contrast.
