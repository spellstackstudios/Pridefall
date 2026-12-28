# Phase 2 source notes

The Windows implementation uses the existing AI.Me Lite overlay, plugins, speech, Ollama transport and Windows OCR. The following local repositories informed the design. The Python and PowerShell implementation is a native adaptation. It does not start Node, Rust, Go, DeepSeek or a third-party assistant.

- [SkydiveKit guard](https://github.com/weishuyue/SkydiveKit/blob/9aaeb7c54dc7732d4ae18daacddaa4c8082e0de4/desktop/app/controls/guard.js), commit 9aaeb7c54dc7732d4ae18daacddaa4c8082e0de4. [MIT notice](licenses/SkydiveKit.txt). The guard separates approval from model output and rechecks the target. Here the user chooses the action, and a fresh UI Automation lookup checks the runtime ID, window identity, element bounds, current state and hit target before invoking an accessibility pattern. It does not use SkydiveKit's screenshot patch algorithm.
- [DiveMakeup overlay](https://github.com/web-casa/divemakeup/blob/9f9f6ef115efcd1a6b028eb5a7aaed2357fcfeb2/internal/ui/overlay.go), commit 9f9f6ef115efcd1a6b028eb5a7aaed2357fcfeb2. [Apache 2.0 notice](licenses/DiveMakeup.txt). The guide adapts its observation generation counter and UI thread delivery pattern. It uses a single short-lived, click-through Tk border instead of the Go overlay store.

## Local code

- [Desktop guide](../AimeePhotoTest/guide_panel.py) manages the selected window, review UI, marker and cancellation.
- [Guide operations](../plugins/guide.py) implements window controls, local Ollama matching, Windows OCR and one-shot action requests.
- [Accessibility bridge](../plugins/inspect_window.ps1) uses Windows UI Automation from a separate process. Data goes over JSON standard input. No requests from the model become executable text.
- [OCR bridge](../plugins/read_screen.ps1) preserves the existing Live View text mode and adds bounding rectangles for guidance.
