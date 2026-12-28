# AI.Me / Maistro · Voice and hands-free activation

Restart [AI.Me](../Start.cmd). Open **Memory and voice** from chat or the companion menu.

## Voice

Choose a preset marked **Zonos** under **Voice**. Adjust speed, edit the preview sentence and select **Preview**. Use **Save voice** to apply it to both faces. **Stop** interrupts synthesis or playback. Windows voices remain available. The previous setting stays selected until you choose a new one.

The installed library has 27 neural presets, including ten labeled English. Try [Savannah](Savannah.wav), [Imogen](Imogen.wav) or [Wyatt](Wyatt.wav). These samples were synthesized locally from the same sentence. The speed slider adjusts a model conditioning value, so the effect depends on the voice and language. Preset language describes the original voice. It does not translate your text.

CPU synthesis runs in short segments. The first run may take longer while Windows loads the model files. The native path does not include the optional Rust text normalizer. Numbers, unusual names, URLs and abbreviations may sound different from the Windows engine. If a model is moved, select a Windows voice or restore the local model directory.

## Wake word

1. Choose your microphone from the companion menu if needed.
2. Open **Memory and voice → Wake word**. Pick a suggested phrase or type one to six words. Use letters and spaces. Choose something distinctive that your installed Windows speech language recognizes.
3. Check **Listen while Maistro is idle** and select **Save wake settings**. Wake listening starts only when enabled. Your setting persists across restarts.
4. Wait for **Wake listening** in chat. Say **Hey Maestro** or your chosen phrase separately. Pause until the chime, then ask one question. Maistro answers and returns to standby. Use **Live** if you want repeated listening.
5. Use **Turn off** under **Wake word** to disable idle listening. Mute controls spoken replies. Live conversation and voice interruption during playback have separate controls. Exit the companion to stop the application.

A wake phrase is a trigger, not a way to identify the speaker. Nearby speech or recordings may trigger it. The listener suspends while replying, during active tasks and while the microphone picker is open. The follow-up uses the existing live voice settings, including screen context if enabled. Task requests retain their authorization dialogs. Use a quiet room and change the phrase if you get unintended activations.

## Local implementation

- [ZONOS3 Mini](https://github.com/Zyphra/ZONOS3-Mini/blob/77a3bafdeb2eb2b99d1c15d2bf3339b6062bfc74/servers/ggml/README.md) supplies the native CPU inference code. The saved model supplies the quantized backbone, ZAC decoder and preset embeddings. The [adapter](../plugins/zonos.py) sends text through standard input. The native program creates a temporary PCM WAV for Maistro’s existing lip sync and playback.
- [Build.cmd](Build.cmd) and [build.py](build.py) produce the bundled CLI with the installed MSVC, CMake and Ninja tools. Only generated copies are adapted. The build excludes server request parsing and the Metal-specific convolution path. No model pull, network listener or remote speech service is required. Keep the Code and Models folders at their current locations.
- [Wake listener](../plugins/wake.py) and [recognizer](../plugins/wake.ps1) use a local Windows speech grammar restricted to the chosen phrase. The confidence gate and cooldown adapt the approach in the downloaded [Wyoming openWakeWord handler](https://github.com/rhasspy/wyoming-openwakeword/blob/419701f64aa936ff62a820dfeac757f1afda01d1/wyoming_openwakeword/handler.py). The custom phrases use Windows recognition. No Wyoming server or pretrained wake-word network is started.
- Ollama remains the local reasoning engine. The wake listener does not save microphone recordings. The phrase, enabled state, voice choice and rate are kept separately from chat in the Phase 7 settings database. Clear all memory preserves these settings.
- [Phase 8 tests](../test_phase8.py) use synthetic WAV input, hidden Tk controls and a simulated follow-up dictation. They do not enable your microphone or play sound in the room.

