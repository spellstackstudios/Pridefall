# Maistro and AI.Me

A personal assistant for Windows that runs on your own PC. Talk or type, and it opens apps, uses websites, reads the page in front and remembers what you asked. Speech recognition, the voice and the language model all run locally.

[Maistro Live](https://github.com/spellstackstudios/maistro-live), which builds in Unreal and Unity projects, is installed with it and opens together with it.

## Install

1. Download **Maistro-Setup.exe** from the [latest release](../../releases/latest).
2. Open it and choose **Install Maistro**. It downloads about 7.4 GB.
3. Go to **Launch** and choose **Start everything**.

The file is 4 MB. It holds the app itself and downloads the rest from the original publishers. It is not signed, so Windows may show "Windows protected your PC". Choose **More info**, then **Run anyway**, if you trust this repository.

You need 64-bit Windows 10 or 11 and about 25 GB of free space. A graphics card with 8 GB of memory is recommended.

## The control panel

The same file is the installer and the control panel.

- **Launch** starts and stops each part on its own, or everything together: Maistro, Skydive, the companion, Maistro Live, Ollama, a chat with each model, and a test for the voice and for speech recognition.
- **Install** has one button for everything Maistro uses, one for the complete suite, and one for each model. Downloads can be stopped and continue later. Every model file is checked against its published checksum.
- **Source library** lists the 332 open-source projects of the Maistro guide and downloads them in the version that was studied.
- **Activity** shows what happened.

The complete suite is about 486 GB of models and 8 GB of source code. Most of it is for other programs. Each entry says whether Maistro uses it.

## Updates

The control panel asks GitHub for the newest release when it starts. **Update now** downloads it, compares its checksum with the one GitHub publishes, and restarts. App files that change are copied to the `Backups` folder first. Settings, memory and models stay as they are.

## Privacy

Conversations stay on the PC. [What is stored and when the microphone listens](AI.Me/PRIVACY.txt). The control panel contacts the internet only to look for updates and to download what you choose. The companion portrait of the original build is personal and is not included, so the Maistro sphere is used.

## Build it yourself

You need Python 3.12. The compiler is part of Windows.

```
Installer\Build.cmd
```

To publish a version, push a tag. GitHub Actions builds the program, links it to this repository and creates the release.

```
git tag v1.0.1
git push origin v1.0.1
```

`Installer/catalog.json` lists every download with its version, size and checksum. `Maistro-Setup.exe --try` checks that each one still starts.

## Licences

Code adapted from other projects and the bundled voice program keep their own licences: see [THIRD-PARTY.md](THIRD-PARTY.md). Models have their own licences too. The **Page** button beside each one leads to them.
