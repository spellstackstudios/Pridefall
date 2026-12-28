# Changelog

Restart with Start.cmd after any change. A running session keeps the code it started with.

## 2026-12-27

**Added**

- `Maistro Control Panel.exe` in the main folder installs, starts and stops every part. The companion menu has a **Control panel** entry. It is built from `Installer`.
- `--skydive` opens Skydive as soon as everything is loaded.

**Fixed**

- On a PC where Windows blocks scripts, Start.cmd lets AI.Me's own helper scripts run, for that run only.
- Without the personal portrait file the Maistro sphere is used. The companion used to stop drawing.
- The extra models also work when another program, such as the control panel, already serves them.
- `Start.cmd debug` keeps its window open after an error.
- Tests use a temporary memory. `test_phase1.py` used to write its test chat into the real history.

## 2026-12-24

**Added**

- A loading bar in the chat window. Skydive stays locked until speech, the language model, the voice and the screen reader are loaded. The button, Ctrl+Alt+S, the companion menu and typing “skydive” all wait. A part that fails is named and does not lock Skydive for ever.
- Replies know the time, the window in front and what was asked for earlier in the session.
- When Skydive starts, the bar suggests things to say that fit the window in front.
- Loading the language model is tried again if Ollama is still starting.
- Read the page in front: “summarize this page”, “what does this article say”, “read this page to me”.
- Move and control videos: “go back 30 seconds”, “skip to 5 minutes”, “pause”, “resume”.
- Open common sites by name: “open Netflix”, “go to Gmail”. An installed app with the same name wins.
- Corrections while it works: “no, open Paint instead”, “also scroll down”, “don't close it”, “skip it”.
- A sentence cut off by a pause is held for 3 seconds and joined to what you say next.
- “Never mind” and “stop talking” keep the microphone on. “Stop” turns it off.

**Fixed**

- Maistro heard itself through the speakers and stopped its own replies. A sound alone no longer ends a reply or an answer it is working out. It stops when it recognises words that are not its own, usually within a second or two. Its own words are removed from what it hears, also when you talk over it.
- Its own “Shall I?” can no longer answer itself.
- Replies such as “I can't access websites” are left out of the conversation history, so the small model does not keep repeating them.
- Pictures of Chrome windows came out blank. They are now taken in a way Chrome supports.
- Password managers and windows that block screen capture are no longer read or pictured by screen questions, the watcher or alerts.
- Nothing queued runs after a failed step or after you answer “no”.
- An alert no longer gives up when the program it watches is busy for a while.
- A summary is spoken even when another step follows it.

**Not tested live:** real microphone, pictures of real Chrome windows, moving or pausing a real video, and the quality of summaries. Offline checks: `test_loading.py`, `test_skydive.py`, `test_pilot.py`, `test_desktop_routing.py`, `test_workflow.py`, `test_search_actions.py`, `test_persistent_memory.py`. `test_conversation.py` timed out waiting for the local model and passes only with a canned first answer.

## 2026-12-23

**Fixed**

- “cannot write empty image” and “Resize the target first”. Invisible helper windows (Razer 0x0, Epic 16x16, NVIDIA overlay) could be chosen as the app in use. They are ignored now, and Skydive prefers the app named on its bar.
- “Open a Chrome tab”, “new tab”, “open a new tab in Edge” had no action of their own. The next page or search goes into the blank tab.
- A step that failed while you were still talking was restarted with every new word. It is now tried once more when the sentence ends.
- Talk after a finished request (“go to YouTube. Yeah, it’s…”) no longer breaks it. Leading “um” and “okay” are ignored.
- “Open YouTube in Chrome, search …” understands the browser name.
- Chat and Mic requests such as “open chrome tab” went to the older planner, which could not do them. They run live now. “Desktop task, …” still opens the reviewed planner.
- Sites that redirect (gmail.com) and pages that load behind another app are recognised. An unconfirmed last page is reported as such and is not a failure.
- Apps that start through a helper program are recognised when their window appears.
- Several matching browser tabs open a new tab instead of stopping.
- The wake phrase is checked a second time against ordinary speech, to reduce false wake-ups.

**Not tested live:** real microphone, real Chrome tabs and real app launches. Offline checks: `test_pilot.py`, `test_desktop_routing.py`, `test_workflow.py`, `test_conversation.py`.
