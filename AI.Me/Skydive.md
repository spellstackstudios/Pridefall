# Skydive mode in Maistro

Start [AI.Me](Start.cmd) and wait for the loading bar to finish, about half a minute. Then click **Skydive**, or right-click the companion and choose **Skydive**. Click the app you want help with and check the name on the floating bar. Choose **Pin** to stay with it while switching windows. Drag the title bar out of the way if it covers a target.

Clicking **Skydive** starts local microphone capture. Wait for **Listening**, then talk normally. Pause briefly for a reply. Speak over Maistro to interrupt. It finishes its reply unless it recognises words that are not its own, so allow a second or two. Headphones make interrupting faster. **Speak** starts checked and respects global mute. **Pause**, **Stop** or Escape twice ends capture. **Resume** restarts it. **Chat** exits Skydive and restores your normal wake settings.

Say “Open a YouTube tab” to request the homepage once in your default browser. You can also point to controls. Other speech is conversational. Ask about your screen to share the selected window with local Ollama. A follow-up can use another image. The last four turns provide immediate context. Local history can also supply relevant older exchanges. With Memory enabled, saying “I prefer short answers”, “I prefer detailed answers” or “I prefer step by step answers” updates a local note. You can delete it in Memory. Audio is processed in memory.

## Live requests

Just say what you want. Maistro looks at the window in front, takes one action, looks again, and carries on until it is done. You do not need special wording.

- **Several steps:** “Open Calculator, calculate seven plus eight, then search YouTube for jazz piano and play the first video.”
- **Things on screen:** “Click the link about krill”, “check Notifications”, “type buy milk into Notes”, “open the second result”.
- **Tabs:** “Open a Chrome tab and go to YouTube”, “new tab”, “open YouTube in Edge”. The next page or search uses the blank tab.
- **Writing:** “Write a short thank-you note in Notepad.”
- **Everyday controls:** “scroll down a little”, “go back”, “new tab”, “turn it up”, “pause the music”, “save it”, “undo”.
- **Pages:** “Summarize this page”, “what does this article say”, “read this page to me”. Works on the page in front.
- **Videos and music:** “Go back 30 seconds”, “skip to 5 minutes”, “pause”, “resume”. The player must allow jumping.
- **Sites by name:** “Open Netflix”, “go to Gmail”. An installed app with that name opens first.
- **Learning:** “Show me how to tick the Example checkbox.” Maistro circles each control and waits for you to press it.

**While it works.** Talk to correct it: “no, the other one”, “no, open Paint instead”, “also scroll down”, “don’t close it”, “skip it”. Say “hold on” and “continue”. Move the mouse and it stops until you say “continue”. “Stop”, the Stop button or Escape twice ends it and turns the microphone off. “Never mind” ends it and keeps listening. If a step fails or you answer “no”, nothing after it runs.

**It starts before you finish.** Your words appear as you speak. In a request with several steps, opening apps and searching can begin while you are still talking. Say “never mind” at the end to stop. Clicks, typing and everything else wait for the whole sentence.

**It watches.** While the mic is on, Maistro notices what changes in the window in front. Ask “What just popped up?” or “What changed?”. Ask it to keep an eye on something: “Tell me when the render is finished” or “When the download is done, open Paint”. It checks a changed window with the local vision model, needs two matching looks, and gives up after two hours. Up to three at once. The window must stay open and not minimized. “Stop watching” cancels.

**It draws.** “Circle the Save button”, “underline the title”, “clear the drawings”.

**Plain talk.** “It’s too loud”, “I can’t hear this”, “let’s listen to some jazz”, “I should check my GitHub”.

**Start and stop.** Ctrl+Alt+S starts Skydive, stops it, and wakes it again. The chat window shows the shortcut if Windows gave that one to another app. Press Escape once to pause work, or twice within a second to stop everything.

**Make it yours.** “Slow down the cursor”, “cursor speed instant”, “make your text yellow”, “change the background to navy”. For the whole app: “use the lavender theme”, “change the font to Georgia”, “make it more see-through”, “turn off animations”.

**What it asks about.** Sending, posting, deleting, buying, installing, signing in, closing with unsaved risk, pressing Enter in a message or form, adding to a document that already has text, typing words you did not say, and anything in a terminal or Registry Editor. Say “yes” or “no”, or use the buttons. No answer within 30 seconds means no. It never types in a password field. Tick **Ask first** to approve every click, key and typed text.

**How it decides.** Common requests and controls named on screen run without the model. For the rest, the local qwen3-vl:4b model picks one command at a time from a fixed list. When a window has few labeled controls, it uses a picture of the window. It is a small model: name the thing you want for the best results. One request can have up to 12 steps.

The reviewed planner is still available: start with “Desktop task, …”.

## Try it

Open the [temporary workshop](Phase6/Demo.cmd) and click the workshop window. Type these requests one at a time.

- **What is the button at the top called?** sends a fresh image of the target to a local Ollama vision model.
- **Point to the New button** displays a click-through outline.
- **Click that** works within 20 seconds of pointing. Maistro checks the same control again and asks for confirmation.
- **Check Example** ticks the checkbox straight away.
- **Fill Notes with Hello** works on a named empty field. The spoken transcript supplies the text.
- **Select Preferences then check Notifications** does both steps.

The bar follows foreground windows. While the mic is on it compares the window in front about once a second and reads its labels when something changed. Images go to the local model only for questions, alerts and controls without labels. Questions can include private details visible in the app. The local model can make visual mistakes. Clicking requires accessible Windows controls. OCR-only targets can be highlighted. Some protected, elevated or custom-rendered windows may not work. Completed actions cannot be undone by stopping.

In regular chat, ask **Can you see my screen?** to preview the primary monitor and choose **Send to local vision**. Live voice with screen context explicitly enabled uses a fresh screenshot without a preview. Screen Vision must be enabled.

**Open YouTube** asks Windows to launch the fixed YouTube homepage in your default browser. This is an online website. Maistro does not send your prompt or screen to YouTube. The AI models stay local.

The interaction draws on [OpenAI's Skydive overview](https://openai.com/index/meet-skydive/) and the local Freefall and OpenSky work in [Phase 4](Phase4/README.md). The bar uses local Windows accessibility and still images. It does not include OpenAI's Skydive runtime.

## Compare speech models

Choose **Test dictation** in chat or Skydive. Pick a microphone and an offline speech model. Click **Test dictation** in the panel and wait for Listening. Speak and pause to see each completed phrase. Switching models stops the test and keeps the previous transcript for comparison. Click **Test dictation** again to try the next model. Clear erases the display. Closing the panel discards the test transcripts.

**Save** applies the input and model to Mic, Live and Skydive. **Cancel** keeps your previous settings. In Skydive press **Resume** after closing the panel. The separate Ollama selector controls replies.

Parakeet v3 is the default. Windows Speech uses the installed desktop recognizer. Other local models live in speech-models, with a source.json per model recording the upstream revision. Only download_speech.py needs network access to reinstall those five models.

## Follow-up actions

Skydive keeps listening while it works. Say “Open Calculator and maximize it”, then follow up with “Restore it”. Stop cancels remaining steps and pauses the mic. The companion reads the current window again before each action.

The selected neural recognizer stays loaded after Pause, and the microphone stream closes. The saved Zonos voice uses a local worker and can begin the first phrase while Ollama is still generating later text. The optional idle wake listener remains a separate setting.

Try “Open a YouTube tab” followed by “Search Kendrick Lamar”, or “Go to the YouTube tab you just opened and search for Kendrick Lamar”. With memory on, the last site successfully requested stays available across restarts until its history is deleted. Maistro rechecks the browser before acting. Name another site to switch. A supported search can reuse a matching browser tab after verifying its address. When no single tab can be identified, or several match, Maistro opens the search in a new tab instead.

Direct search destinations include YouTube, YouTube Music, Google, Google Maps, Bing, DuckDuckGo, Wikipedia, GitHub, Reddit, Amazon US, eBay and Stack Overflow. Recognition and routing run locally. Submitting a web search shares the query with the destination.

In Skydive, say “Search here for Kendrick Lamar” to bypass the remembered site. Maistro checks the current window for one visible empty Search field and asks before filling it and pressing Enter. Existing text is preserved. Try “Scroll down”, “Go to the top”, “Refresh the page”, “Maximize it” or “Click Settings”. Window controls, permissions, and accessibility support vary by application. Stop or Escape cancels pending actions but cannot undo a submitted request.
