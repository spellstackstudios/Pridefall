# AI.Me / Maistro · Phase 2 desktop guide

[Start AI.Me](../Start.cmd) and click **Guide**, or right-click either companion face and choose **Desktop guide**. Restart the app if an earlier version is running.

## Try a disposable window

1. Double-click [Demo.cmd](Demo.cmd). The sample form contains a New button, an empty Notes box, a password field, an existing value, a checkbox and two tabs. It closes automatically after one minute.
2. In AI.Me type or say “Guide me to the button for creating a new document.” The guide opens with that goal. Other prefixes are “Highlight” and “Show me where”. A live voice conversation stops when the guide opens. No voice command approves input.
3. Choose the window titled Pridefall fixture followed by a number. Refresh if needed. Keep the target visible, with the guide and companion to one side. Click **Scan controls**. Scanning with a goal already entered also runs Find.
4. Watch for the mint outline. Confirm the label and position. **Review click** opens a separate confirmation. Declining leaves the form unchanged. Approving changes New to Created. Scan again after each action.
5. Select Notes. **Review fill** takes one printable line of up to 500 characters. The confirmation shows the text. The field must still be empty when Maistro writes it. No Enter or clipboard paste is used.

## Choosing a view

- **Scan controls** reads up to 160 enabled on-screen Windows accessibility elements for one chosen window. Standard password controls are excluded. The list may contain private window labels. Choose a row manually or use **Find on screen**. Exact unique names match locally. Otherwise the selected local Ollama model can propose a numbered row. A number cannot authorize an action.
- **Explain** sends the listed labels, types and your question to the selected local model. Its full reply goes to your chat window. The guide shows a short preview. Treat suggestions as fallible.
- **Read visible text** uses local Windows OCR on the visible pixels within the window bounds, including anything overlapping it. Move other content away first. Results are words for highlighting only. This mode cannot mask all sensitive content. It does not save images to disk.
- **Screen** in chat provides a separate image preview for visual questions about icons, layout or illustrations. The guide does not click model-generated pixel coordinates.
- **Focus**, **Minimize**, **Maximize** and **Restore** apply immediately to the selected window. These are explicit direct buttons. Focus cannot override every Windows foreground restriction.

## Boundaries

The guide uses only the existing local Ollama provider, Windows UI Automation, Tk and Windows OCR. No service registration, new Python packages, remote model download or external agent is required. Other apps can have online effects when you activate their controls. Review the target before approving.

Button invocation, empty-field insertion, checkbox changes and tab selection each require confirmation. Review is bound to the window, element, geometry and current state. A changed, missing, disabled or covered target can require a new scan. A marker disappears after six seconds. A control scan expires after 90 seconds and OCR after 60. Stop or Escape invalidates pending suggestions and removes the marker. A call already delivered to Windows cannot be undone by Stop. A button invocation is a request, not proof of the downstream result.

Some legacy programs, custom canvases, games and protected windows expose no usable controls. Use pointing or manual input there. Local labels are untrusted. Keep regular user privileges. The guide never takes a model-generated command line or executes scripts supplied by a model.

## Checks

Run the following in the AI.Me folder with AI.Me closed. The last two tests open only the temporary sample application for desktop actions.

    .\.lite\Scripts\python.exe -B test_phase1.py
    .\.lite\Scripts\python.exe -B test_integration.py
    .\.lite\Scripts\python.exe -B test_phase2.py
    .\.lite\Scripts\python.exe -B test_guide.py

The model integration tests require the installed local qwen3-vl:4b model and running loopback service. See [source notes](SOURCES.md).
