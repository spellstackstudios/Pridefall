# Maistro live checks

## Live requests, December 22, 2026

Transcripts were entered where speech recognition delivers them, so these times exclude recognition. Windows, Chrome and input were real. No confirmations were needed.

| Request | Steps | Time |
| --- | ---: | ---: |
| Search YouTube, maximize Calculator, search Google | 3 | 5.5 s |
| Switch to Paint, pick the pencil, search Wikipedia, restore Calculator | 4 | 3.2 s |
| Open Calculator, calculate 7 + 8, search Bing, return to Paint | 4 | 3.5 s |
| Search Google, same search on DuckDuckGo, maximize Paint | 3 | 3.5 s |
| Restore Paint, switch to Calculator, search YouTube | 3 | 3.7 s |

Single actions on a named control took 0.3 to 1 s. A model decision took about 0.4 s. Questions about a window took 0.3 to 2.5 s.

Run `test_pilot.py` for offline checks. Run `test_live_pilot.py --live fixture notes calculator chrome` and `test_voice_workflows.py --live --routing` for these. They use the mouse and keyboard, so leave the PC alone while they run.

## Earlier single actions

All nine targets passed the actions below. Maistro received text at the point where Skydive normally receives a transcript. The browser and Windows controls were real. These runs did not measure microphone accuracy or the delay from speaking to hearing a reply.

## Chrome

The test opened tabs in a temporary profile, seeded a recent YouTube request in temporary memory and asked Maistro to use those tabs. It checked the selected site and the browser's reported result after each search. Times include switching tabs and waiting for verification. They depend on the network and page state.

| Site | Search | Time |
| --- | --- | ---: |
| YouTube | Kendrick Lamar in the previously opened tab | 3.4 s |
| GitHub | ollama | 3.9 s |
| DuckDuckGo | blue whales | 3.3 s |
| Google | blue whales | 2.2 s |
| Wikipedia | stellar evolution, including the redirect to the article | 1.8 s |
| Bing | nebula pictures | 1.6 s |

## Windows

The test targeted fresh windows and automatically confirmed only the expected controls in each test window. Each window was maximized and restored. These checks covered individual actions with a known target. They do not establish that Maistro can autonomously plan an arbitrary workflow.

| App | Observed result |
| --- | --- |
| Calculator | Pressed Seven, Plus, Eight and Equals, read 15 and cleared the display. |
| Paint | Selected Pencil, checked its selection state and switched back to Brushes. |
| File Explorer | Selected a temporary Maistro-check.txt and verified its selection. |

Window changes took 0.17–0.20 seconds. Control actions took 0.66–1.28 seconds with automated confirmations.

## Local startup

On the measured launch, elapsed times from Python startup were 0.66 s for the window, 1.34 s for Ollama, 36.08 s for voice synthesis and 58.92 s for speech recognition. The models load in the background. See `startup-times.json` for the latest run. The loaded Ollama model returned the first text of a short arithmetic answer in 0.17 s. Two short voice renders with the worker already loaded took 0.51 s and 0.44 s.

## Repeat the checks

Run from the AI.Me directory. Chrome will send the sample searches to the listed sites. These tests briefly take window focus. Calculator and Paint are skipped if an existing instance is detected. Check for a PASS line for each app before counting it as tested.

```powershell
.\.lite\Scripts\python.exe -B -X utf8 test_live_sites.py --live youtube github duckduckgo google wikipedia bing
.\.lite\Scripts\python.exe -B -X utf8 test_live_desktop.py --live Calculator Paint 'File Explorer'
```
