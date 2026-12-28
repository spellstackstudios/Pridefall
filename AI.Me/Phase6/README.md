# Desktop · Phase 6

Restart [AI.Me](../Start.cmd). Type or say **Desktop task, open Calculator**. Review the application Maistro found, then choose **Run once**. No window selection is required. You can also enter a goal in **Tasks** and choose **Desktop**. The Desktop button ignores the manual A–D slots. The Agent button still uses them.

## Try a disposable app

1. Start [Demo.cmd](Demo.cmd) once. A window called Pridefall Workshop opens for three minutes.
2. Type **Desktop task, in Pridefall Workshop, check Example** in Maistro chat.
3. Verify the proposed window title. The demo is a local WPF window hosted by Windows PowerShell. Select **Run once**.
4. Check the Example checkbox and Activity. Try **Desktop task, in Pridefall Workshop, check Notifications** to exercise the hidden Preferences tab.

## Naming applications

- **Open Calculator and maximize it** finds Calculator, starts it if needed and asks local Ollama to plan the remaining work.
- **In Paint, select View** uses the app name. The target must expose a matching accessible control. App versions differ.
- **Open Calculator and Notepad** resolves both apps. They are assigned slots in mention order.
- If several windows match, give the full unique title in the goal. If the titles are identical, use [Agent](../Phase5/README.md) for explicit selection.

Use the displayed Windows name, a supported spoken alias, a running executable stem or an exact running title. Discovery uses literal names. It cannot reliably identify an unnamed app from what it does. Review the entire target list. If an app is missing or an extra app is listed, cancel and reword the goal. Unmatched parts of a multi-app goal may be skipped. Goals cannot provide executable paths or arguments.

## Execution and data

Discovery checks open windows, local application registrations in AppsFolder and Windows App Paths. The app list stays on this PC. Open-only requests use local Windows calls. For more complex tasks Maistro passes the goal, resolved names, selected accessibility labels and relevant progress to the existing loopback Ollama service. The generated plan cannot supply a launch command or add another app.

The scope review lists the chosen processes, package IDs or executable paths. Authorizing a run can activate and restore those windows or open the named programs, replace the editor and apply the changes described in the review. The [Phase 5 limits](../Phase5/README.md) apply to planned work after app discovery. Desktop mode asks for each button click, read and transfer. Pause works at checkpoints and Stop or Esc cancels remaining work. Already-opened apps and completed changes persist. Check the real result. Applications can use network services independently of Maistro. Choose local-only apps for a fully offline workflow.

Only a unique verified target is used. Apps that launch through an unrelated process, require shortcut arguments, display modal dialogs or change titles can interrupt execution. A launch timeout may leave the program open. Custom controls and elevated windows can be inaccessible. Keep the target unobstructed. There is no continuous background desktop scan between goals.

## Sources and tests

[Discovery](../plugins/discovery.py) adapts spoken aliases and registry lookup from [Abhishek764/OpenSky apps.py](https://github.com/Abhishek764/opensky/blob/aebc0f7d7290fe3c6e30376da79c6b5fad995eed/src/opensky/apps.py) ([MIT](licenses/OpenSky-Abhishek.txt)). [Desktop agent](../plugins/desktop_agent.py) adapts fixed executable and package activation from [saadkamal/opensky windows-apps.js](https://github.com/saadkamal/opensky/blob/c6f06e12207844797133744899ea51417d5b633b/app/windows-apps.js) ([MIT](licenses/Opensky-Saad.txt)). The Windows implementation verifies the new window against the application identity, including packaged apps inside ApplicationFrameHost. It reuses the existing [Freefall and OpenSky features](../Phase4/README.md).

[Integration test](../test_phase6.py) uses a temporary WPF window, a compiled disposable application with an injected catalog entry and local Ollama. [Routing test](../test_desktop_routing.py) covers voice phrase handling, chat and ambiguous matches.

