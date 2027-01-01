# <img src="media/icon.svg" alt="" width="38" align="absmiddle"> Tuxigami

[Tuxigami](https://tuxigami.com/) runs a full Linux system on your iPhone, iPad or Apple silicon Mac. [Kotux](https://kotux.org/) runs the Linux kernel on the device itself. You get Debian 13 for ARM64, a terminal, root access and `apt` without needing a remote computer.

- **Work offline.** Once your tools and dependencies are installed, you can write code, run tests and start Docker containers from local images. For remote work, use SSH from the same terminal.
- **Keep a Linux system for each project.** Tuxigami shows each Debian installation as a floppy disk. When you switch disks, it saves your open editors, shells and running programs.
- **Clone a running system.** Test an upgrade on a copy of your current session, complete with shell variables and running processes. The two disks share unchanged blocks to save space.
- **Run web apps beside your shell.** Each terminal has its own browser. Start Next.js, JupyterLab or VS Code (`code-server`) in Linux and open it in split view or full screen.
- **Use your device’s files and keys.** Edit originals from Files or Finder in Neovim. With [Tuxigami Core Extensions](#tuxigami-core-extensions), you can approve SSH logins and sign Git commits while your private keys stay in the Secure Enclave or on a YubiKey.

The **app is closed source** and available on the [App Store](https://apps.apple.com/app/id6849389133).

This repository hosts the [source for Tuxigami Core Extensions](extensions/), an optional Debian package. Use [GitHub Issues](https://github.com/jojule/tuxigami/issues) for both the app and the package.

[Report a bug](https://github.com/jojule/tuxigami/issues/new?title=Bug%3A%20) · [Request a feature](https://github.com/jojule/tuxigami/issues/new?title=Feature%20request%3A%20)

<a href="media/jupyter-shell.svg"><img src="media/jupyter-shell.svg" width="33.33%" alt="Debian terminal commands to install Python with apt, start JupyterLab and open port 8888 with tuxigami browser"></a><a href="media/screenshots/ipad-taxis.webp"><img src="media/screenshots/ipad-taxis.webp" width="66.66%" alt="Evening.ipynb in JupyterLab showing a New York City taxi pickup map and hourly trip and speed charts"></a>

*Start JupyterLab in Debian and run `tuxigami browser 8888` to open it beside the shell. In `Evening.ipynb`, DuckDB queries 4,366,094 New York taxi trips and Matplotlib draws the map.* [Watch the notebook run (35 s)](media/benchmarks/jupyter.mp4)

[Getting started](#getting-started) · [Runtime](#runtime) · [Examples](#examples) · [Files](#files-and-actions) · [Tuxigami Core Extensions](#tuxigami-core-extensions) · [Recovery](#disks-and-recovery) · [Benchmarks](#benchmarks) · [Issues](#issues-and-feature-requests)

## Getting started

1. Download and install [Tuxigami from the App Store](https://apps.apple.com/app/id6849389133).
2. Open Tuxigami and choose **Download Debian**. The download is about 204 MiB. A new disk has 3 GiB of capacity. The disk image grows as you write to it.
3. Open **Terminal → New Root Terminal** (`⇧⌘T`) to install packages.

   ```sh
   apt update && apt install git neovim python3
   ```

4. Open **New Dev Terminal** (`⌘T`) and start a local server as `dev`.

   ```sh
   mkdir -p ~/hello && cd ~/hello
   printf '<h1>It works</h1>\n' > index.html
   python3 -m http.server 5173 --bind 127.0.0.1
   ```

5. In **Ports**, select **5173 → Open in Tuxigami**. Edit `~/hello/index.html` in a second terminal and reload the page. Press `Ctrl+C` in the first terminal to stop the server.

This example works without extensions. If you install [Tuxigami Core Extensions](#tuxigami-core-extensions), you can also open the page from a terminal with `tuxigami browser 5173`.

## Runtime

| Component | Tuxigami 1.1 |
| --- | --- |
| Host | iOS 27+, iPadOS 27+ or macOS 27+ on Apple silicon |
| Linux | [Kotux 1.1](https://kotux.org/), Linux 6.18.68, Debian 13, ARM64 (`aarch64`), `dev` and `root` shells |
| Execution | On iPhone and iPad, an ARM64 interpreter accelerates common instruction sequences. On Mac, ARM64 programs run through Apple’s Hypervisor framework. |
| Packages | APT and Linux ARM64 binaries, including the .NET SDK. Start services directly. There is no systemd. |
| RAM | Automatic selection up to 2 GiB on iPhone and 3 GiB on iPad and Mac. Manual range from 768 MiB to 4 GiB, depending on the device. |
| CPU | Up to six virtual CPUs. The limit depends on the device, memory allocation, temperature and power mode. Check with `nproc`. |
| Storage | Sparse ext4 disks, expandable to 32 GiB. One disk runs at a time. |
| Terminal | libghostty, Metal, 24-bit color, Unicode, emoji, scrollback, mouse input and Kitty graphics. Up to nine named terminals per disk. |
| Audio | Foreground ALSA playback, recording and duplex audio. Microphone access is set per disk. |

<details>
<summary>Architecture, resource limits and terminal controls</summary>

<img src="media/stack.svg" width="460" alt="Debian programs run above the Kotux Linux kernel, the Apple operating system and Apple silicon.">

Change RAM and CPU limits in **Machine → Machine Details** by turning off **Automatic resource selection**. Halt and start Linux to apply changes. A suspended session resumes with its existing limits. Linux RAM is file-backed, so the host can reclaim idle pages. Memory pressure and heat can reduce concurrency.

On iPhone and iPad, the touch keyboard provides Esc, Ctrl, Alt, Tab and arrow keys, with 22 layouts and five heights. Adjust text size and margins in Settings. Swipe with two fingers to switch terminals. Pinch to zoom one terminal. iPad and Mac also have a menu bar.

In Vim, tmux and other programs that accept mouse input, hold **Shift** while dragging with a pointer to select terminal text. On iPhone and iPad, hold two fingers still for half a second to toggle **Virtual Mouse**. Slide to move the pointer, tap to click or hold to drag.

Terminal programs can request a clipboard write using OSC 52 without Core. Review the text and approve once or for the active tab. Tab access includes remote programs running over SSH. OSC 52 can’t read your clipboard.

| Shortcut | Action |
| --- | --- |
| `⇧⌘P` | Open the terminal menu |
| `⌘1` … `⌘9` | Select a terminal |
| `⌘+` / `⌘−` / `⌘0` | Zoom in, out or reset |
| `⌃⌘B` | Open the browser and cycle through available layouts |
| Control + grave accent | Move focus between browser and terminal in split view |
| `⌃⌘H` | Show or hide the browser controls |
| `⌘O` / `⇧⌘O` | Insert a quoted file path or open a file with an action |
| `⌘S` / `⇧⌘S` | Save a snapshot or suspend Linux |
| `⇧⌘1` | Switch back to the previous disk |
| `⌥⌘,` on iPhone and iPad, `⌘,` on Mac | Open Settings |

</details>

## Examples

### Web servers and the built-in browser

Each terminal has a WebKit browser. Open a server from **Ports** in Tuxigami or your default browser. In Tuxigami, use full screen, collapse the browser to a tab or drag the divider in split view. Split view needs at least 760 points of window width.

With Node.js and npm installed, create a Next.js project and run its development server.

```sh
npx --yes create-next-app@16.5.3 harbor --ts --app --no-src-dir --use-npm --yes
cd harbor && npm run dev
```

Open port 3000. Edit `app/page.tsx` in Neovim and save to see the updated page. Here Safari displays the site beside the editor and server log.

![Next.js ferry timetable on localhost in Safari beside app/page.tsx in Neovim and the Next.js development server on iPad](media/screenshots/ipad-nextjs.webp)

<details>
<summary>Browser split view, Next.js edits and port selection on iPad and iPhone</summary>

![A Linux shell beside the local ferry timetable on port 5173](media/screenshots/ipad-split.webp)

<a href="media/screenshots/ipad-nextjs-saved.webp"><img src="media/screenshots/ipad-nextjs-saved.webp" alt="Safari after the JSX edit" width="49%"></a> <a href="media/screenshots/ipad-ports.webp"><img src="media/screenshots/ipad-ports.webp" alt="Port 3000 in the terminal menu" width="49%"></a>

<a href="media/screenshots/iphone-nextjs.webp"><img src="media/screenshots/iphone-nextjs.webp" alt="Editing JSX on iPhone" width="24%"></a> <a href="media/screenshots/iphone-nextjs-saved.webp"><img src="media/screenshots/iphone-nextjs-saved.webp" alt="The update in Safari" width="24%"></a> <a href="media/screenshots/iphone-ports.webp"><img src="media/screenshots/iphone-ports.webp" alt="Opening a server from Ports" width="24%"></a>

</details>

<details>
<summary>Browser storage, WebSockets and network access</summary>

- The address bar accepts ports, URLs, searches and Linux paths. With Python 3 installed, open a folder to view its `index.html` or list its files. Downloads go to `~/Downloads`. Uploads can come from Files, Photos or the camera.
- Pages support history, find, reload, hidden browser controls, Web Inspector, sign-in redirects and external links. Cookies and site storage are separate per disk. Verify the certificate fingerprint before trusting a local HTTPS server.
- **Ports** discovers listening IPv4 TCP services. Local previews support WebSockets. While a Linux page is open, other apps on the same device can reach eligible servers on localhost.
- **Manage Ports** controls visibility, one-time or saved forwarding and Wi-Fi sharing for the current session. The kernel supports up to 64 concurrent forwarded TCP connections across services.

</details>

### JupyterLab and VS Code

Run JupyterLab or [code-server](https://github.com/coder/code-server) on the Linux disk and open its port in the built-in browser. The notebook above plots pickups for a given hour. In the VS Code example below, `rides.py` reads the same Parquet file and groups pickups by taxi zone. Edit the query in the browser, then run `python3 rides.py` in the terminal.

![Editing the Python function that queries the taxi data in VS Code through code-server](media/screenshots/ipad-code-server.webp)

### Containers and packages

With a running Docker daemon and a Compose file in the current directory, start the services and check their published ports.

```sh
docker compose up -d
docker compose ps
```

The example runs WordPress with Apache, PHP and MySQL. Select the published web port in **Ports**. To run PostgreSQL directly on Debian, install it in a root terminal with `apt update && apt install postgresql`.

<details>
<summary>WordPress and MySQL in Docker, and PostgreSQL in aptitude</summary>

<a href="media/screenshots/ipad-docker.webp"><img src="media/screenshots/ipad-docker.webp" alt="WordPress and its Compose configuration on iPad" width="58%"></a> <a href="media/screenshots/iphone-docker.webp"><img src="media/screenshots/iphone-docker.webp" alt="Running containers on iPhone" width="20%"></a> <a href="media/screenshots/iphone-blog.webp"><img src="media/screenshots/iphone-blog.webp" alt="The WordPress site in Safari" width="20%"></a>

<a href="media/screenshots/ipad-packages.webp"><img src="media/screenshots/ipad-packages.webp" alt="Debian package groups in aptitude" width="33%"></a> <a href="media/screenshots/ipad-packages-postgresql.webp"><img src="media/screenshots/ipad-packages-postgresql.webp" alt="PostgreSQL in aptitude" width="33%"></a> <a href="media/screenshots/iphone-packages.webp"><img src="media/screenshots/iphone-packages.webp" alt="Package groups on iPhone" width="15%"></a> <a href="media/screenshots/iphone-packages-postgresql.webp"><img src="media/screenshots/iphone-packages-postgresql.webp" alt="PostgreSQL on iPhone" width="15%"></a>

</details>

### Coding agents

Claude Code and Codex run in the Linux shell. They can edit the working tree and run local tests. Both require an account and an internet connection for model requests. With Node.js and npm installed, run Codex as `dev`.

```sh
npm install -g --prefix ~/.npm-global @openai/codex
~/.npm-global/bin/codex
```

In this example, Codex built a Three.js game. Safari loads it from the Vite server running on the same iPad.

![Codex in the Linux terminal beside the penguin game running in Safari on iPad](media/screenshots/ipad-agents.webp)

<details>
<summary>iPhone screenshots and a 30-second offline demo</summary>

<a href="media/screenshots/terminal-agents.webp"><img src="media/screenshots/terminal-agents.webp" alt="Coding agent in a phone terminal" width="29%"></a> <a href="media/screenshots/iphone-agents.webp"><img src="media/screenshots/iphone-agents.webp" alt="The resulting game in the browser" width="29%"></a>

[![Claude Code on an iPhone Duo](media/iphone-duo.webp)](media/airplane-mode.mp4)

[Watch the game run offline on iPhone Duo (MP4, 30 s)](media/airplane-mode.mp4) · [Play the browser example](https://tuxigami.com/penguins/)

</details>

### Terminal graphics

Programs can send images over the Kitty graphics protocol. In this example a Python script saves a Matplotlib plot as a PNG and an `icat` helper displays it inline. Chafa can also display images in the terminal.

<a href="media/screenshots/ipad-plot.webp"><img src="media/screenshots/ipad-plot.webp" alt="A Matplotlib surface plot in the iPad terminal" width="73%"></a> <a href="media/screenshots/iphone-plot.webp"><img src="media/screenshots/iphone-plot.webp" alt="The same plot on iPhone" width="25%"></a>

## Files and actions

| Entry point | What Linux receives |
| --- | --- |
| **Open With → Tuxigami** in Files or Finder | The original file. Saving from Linux changes the original. |
| **Share → Tuxigami** | Up to 16 copies for review in **Share Inbox**. **Copy to Disk** saves them under `/home/dev/Inbox`. |
| **Shared** in Files or Finder | A folder mounted at `/mnt/ios/Shared` on every disk on that device. |
| **Connect Folder** | Access to the original folder across disks. Enable writes only if Linux should be able to change or delete those files. |

Save an **Action** for any Linux program that accepts the input. For example, open source files in Neovim or Emacs, inspect a database in SQLite, preview an image in Chafa or run Git. Actions have custom icons, input filters and file defaults.

Drag in multiple files, plain text or links. Drop a folder to connect it, hover over a disk to open it, or drag selected terminal text out. Apple Shortcuts can send files, text or a web link for review before you choose an action.

<details>
<summary>Saved actions on iPhone and editing the same project on Mac</summary>

<a href="media/screenshots/iphone-actions.webp"><img src="media/screenshots/iphone-actions.webp" alt="Saved Linux actions for Neovim, Emacs, SQLite, Chafa and Git" width="20%"></a> <a href="media/screenshots/iphone-neovim.webp"><img src="media/screenshots/iphone-neovim.webp" alt="Running the Python script on iPhone" width="20%"></a> <a href="media/screenshots/mac-editor.webp"><img src="media/screenshots/mac-editor.webp" alt="Editing a Python script and CSV file in Neovim on Mac" width="58%"></a>

</details>

## Tuxigami Core Extensions

The [optional Debian package](extensions/) adds the `tuxigami` command, an SSH agent and device authentication to compatible Debian 13 ARM64 disks. It can also [accelerate Git decompression](extensions/core/accelerators/git/) with matching versions of Git and zlib.

If Tuxigami offers extensions when you start a disk, choose **Download** to install Core or **Skip** to stop offers on that disk. To install later, open **Machine → Extensions…**, choose **Check for Updates**, then select **Core**. Halt and restart Linux to start the SSH agent.

**Check for Updates at Start** is off by default for new downloads. If a disk already has extensions, Tuxigami asks before checking for updates. You can change this setting, check manually, disable extensions or remove them in **Machine → Extensions…**.

The app verifies signed offers and packages. Catalog expiry blocks new installs and updates. An installed extension continues working offline. A signed withdrawal takes effect when the app receives it.

```sh
tuxigami --help
tuxigami status --json
tuxigami doctor
pwd | tuxigami copy
tuxigami paste
tuxigami qr 'https://tuxigami.com/'
tuxigami ports
tuxigami browser .
```

Use `tuxigami paste --image` for PNG output. The CLI also supports file selection, saving copies, Quick Look, opening files in other apps, sharing, email attachments, printing, camera capture, photo selection and scanning. Photos produce JPEG files. On supported devices, a scan can include up to 16 pages in one PDF.

**Settings → Device Access** controls permissions per disk and shows recent requests. Some approvals are temporary. Clipboard writes can be remembered for a disk. Each clipboard read requires approval. Any program on the disk can use the access granted to it.

### Authentication and keys

- **App lock** covers the workspace. Even without extensions, you can configure device authentication for new `dev` and `root` terminals separately on each disk.
- **Command approval** is an opt-in feature of Tuxigami Core Extensions. Require authentication for `sudo`, `chsh` and `chfn` while leaving ordinary shells unlocked. Use Face ID, Touch ID, the device passcode or the Mac login password. **Recover Linux sign-in** removes Tuxigami’s Linux login rules after authentication and a restart.
- **Secrets** grants disks access to specific keys and tokens. Clones and imports need fresh grants. Secure Enclave keys stay on the originating device. Eligible software keys and tokens can use iCloud Keychain.
- **Password AutoFill** lets you choose a password for each request. Check the syntax with `tuxigami help password`. Pipe the output of `tuxigami password` to a trusted program that reads from standard input. Linux programs can retain passwords and tokens they receive.
- **SSH and Git** support agent access, server restrictions, SSH certificates, commit signing, GitHub public key management and a Git HTTPS credential helper. Run `ssh-add -L` to inspect the public identities available to the disk.
- **OpenPGP** supports GnuPG file signing, decryption and separate device keys under one identity.
- **YubiKey support is experimental.** Connect a wired key with CCID enabled. Use PIV for SSH login and Git signing, or OpenPGP for SSH login and GnuPG signing and decryption. Each use requires approval. This integration does not support NFC or FIDO.

### Source layout

| Path | Contents |
| --- | --- |
| [extensions/](extensions/) | Build instructions for Tuxigami Core Extensions, pinned dependencies and expected package checksum |
| [core/cli](extensions/core/cli/) and [core/device](extensions/core/device/) | `tuxigami` command dispatcher, device requests and browser relay |
| [core/secrets](extensions/core/secrets/) and [core/auth](extensions/core/auth/) | SSH, OpenPGP, credentials and PAM integration |
| [core/accelerators/git](extensions/core/accelerators/git/) | Git decompression on matching Debian Git and zlib versions |
| [protocol](extensions/protocol/) and [core/tests](extensions/core/tests/) | Guest interfaces and tests |

The [extension license](extensions/LICENSE) covers original extension code. Third-party components retain their [own licenses and notices](extensions/LICENSES/). The Apple app is distributed separately.

## Disks and recovery

Switching disks suspends the current session. Each disk keeps its own terminals, editors, shell variables and running programs. A clone can include a running session. Copy-on-write shares unchanged disk blocks, while edits, saved memory and metadata consume additional space. **Connected folders still point to the same originals on both disks.**

| Operation | Result |
| --- | --- |
| **Save Snapshot** | Save CPU state, memory and disk together while Linux runs. Frequent snapshots are on by default. The interval increases during heavy writes. |
| **Suspend** or `tuxigami suspend` | Save and pause immediately. Resume continues the session. |
| **Halt** or `tuxigami halt` | Confirm shutdown, sync the disk and stop all processes. Start the disk again for a fresh boot. |
| **Force Restart** | Discard saved RAM and boot the same disk from its last verified files. Unsaved work in memory is lost. |

After an interruption, Linux resumes from the last completed snapshot. Later changes can be lost. Connected folders keep their current contents and network clients may need to reconnect. If a kernel update requires a restart, resume the old session, save your work, choose **Machine → Halt** and start the disk again.

<details>
<summary>Disk library, suspended sessions, cloning and snapshot recovery</summary>

<a href="media/screenshots/ipad-disks.webp"><img src="media/screenshots/ipad-disks.webp" alt="Three Debian disks on iPad" width="33%"></a> <a href="media/screenshots/ipad-suspended.webp"><img src="media/screenshots/ipad-suspended.webp" alt="A suspended disk with a terminal preview" width="33%"></a> <a href="media/screenshots/iphone-disks.webp"><img src="media/screenshots/iphone-disks.webp" alt="Disk library on iPhone" width="15%"></a> <a href="media/screenshots/iphone-suspended.webp"><img src="media/screenshots/iphone-suspended.webp" alt="Resuming a suspended disk on iPhone" width="15%"></a>

<a href="media/original.webp"><img src="media/original.webp" alt="Original Debian disk" width="26%"></a> <a href="media/clone.webp"><img src="media/clone.webp" alt="Copy-on-write clone" width="26%"></a>

[![How a snapshot restores an interrupted build](media/snapshots.webp)](media/snapshots.mp4)

[Watch snapshot recovery (MP4, 15 s)](media/snapshots.mp4)

</details>

**Background execution.** On iPhone and iPad, switching apps normally pauses Linux. Request up to two hours in **Machine → Background Session** or use `⇧⌘B` for an hour. The OS can decline or end the session early. On Mac, Linux continues while the window is minimized. Quitting with `⌘Q` suspends the disk.

**Backups and portability.** Device backups can include Linux files through iCloud Backup on iPhone and iPad or Time Machine on Mac. To move a disk, save your work, choose **Machine → Halt… → Sync disk and halt**, then **Disks → … → Export**. Importing the ZIP creates a new disk with your files and installed software. The ZIP excludes connected folders and saved memory.

ZIPs are unencrypted and may contain credentials. Older ZIPs may also include a saved session. Restoring that session requires the original disk, its local key and a compatible kernel. You can also import trusted raw ext4 images in whole GiB sizes from 2 to 32 GiB.

## Benchmarks

Opening a Python script in Neovim on iPhone Duo took **0.69 s** with Tuxigami closed and **0.35 s** with the app in memory. The first open also resumed the Linux session with JupyterLab still running.

We tested pre-release builds of Tuxigami 1.1. Times are in **seconds**. We show the fastest of three attempts. For paired tasks, both times come from the attempt with the fastest first result.

**Frequent snapshots on** (default)

| Task | iPad Pro M4 | iPhone Duo | iPhone 14 | MacBook Pro M3 Max |
| --- | ---: | ---: | ---: | ---: |
| Local Git clone, edit and commit | 0.102 | 0.116 | 0.153 | 0.102 |
| `npx create-next-app` (cached packages) | 59.841 | 52.260 | 93.054 | 16.288 |
| `npm run dev` (Next.js) → interactive page | 7.227 | 7.060 | 9.995 | 1.900 |
| Save in Neovim to browser update | 0.099 | 0.100 | 0.148 | 0.090 |
| Docker vote / rebuild | 11.79 / 5.07 | 11.98 / 5.08 | 19.02 / 8.53 | 9.03 / 1.90 |
| Jupyter notebook / redraw | 8.00 / 1.96 | 7.26 / 1.74 | 12.14 / 2.69 | 1.59 / 0.26 |
| Open in Neovim, app closed / in memory | — | 0.69 / 0.35 | 1.24 / 1.00 | 1.23 / 0.26 |

The iPad had less than the required 20 GB free for the Neovim document test. We show the workflow in the video and leave that result unscored in both tables.

[Compare apps and devices on tuxigami.com](https://tuxigami.com/#benchmarks) · [Download all scored attempts and configurations (JSON)](media/benchmarks/results.json)

| [Docker · 45 s](media/benchmarks/docker.mp4) | [Jupyter · 35 s](media/benchmarks/jupyter.mp4) | [Files · 14 s](media/benchmarks/files.mp4) |
| --- | --- | --- |
| [![Watch the voting app run in Docker](media/benchmarks/docker.jpg)](media/benchmarks/docker.mp4) | [![Watch the taxi map update in Jupyter](media/benchmarks/jupyter.jpg)](media/benchmarks/jupyter.mp4) | [![Watch a Python script open in Neovim from Files](media/benchmarks/files.jpg)](media/benchmarks/files.mp4) |

We recorded these iPad demos with frequent snapshots **off**. We cut pauses and sped up some typing. The tables show the measured times.

<details>
<summary>Test conditions, snapshots off and comparison data</summary>

- **Git** clones a local repository of 1,024 files without hard links, changes one file and commits it.
- **Next.js** tests use version 16.5.1. `npx create-next-app` installs dependencies from the npm cache and generates route types. We time `npm run dev` from a warm restart until a click updates the counter, plus two browser frames. The Neovim test measures how long a saved edit takes to appear in the browser without resetting the counter.
- **Docker** starts five cached services, submits a vote and waits for the result. The second measurement rebuilds one changed service and checks the updated page.
- **Jupyter** runs the taxi notebook from a fresh Python kernel until the map arrives. We exclude JupyterLab startup and on-screen rendering. For the redraw, we rerun the last cell for three different hours and report the median time.
- **Files** opens a Python script from Files or Finder. Timing starts at app launch or document delivery on iPhone and iPad, or at the Launch Services open request on Mac. It ends when Neovim displays the script. The first open resumes suspended Linux. We verify that the same session and JupyterLab are still running. The second open starts with Linux already running.

**Frequent snapshots off**, in seconds. You can turn them off in **Machine Details**. Switching disks and suspending still save the session. If the app closes unexpectedly, you can lose changes since the last snapshot.

| Task | iPad Pro M4 | iPhone Duo | iPhone 14 | MacBook Pro M3 Max |
| --- | ---: | ---: | ---: | ---: |
| Local Git clone, edit and commit | 0.094 | 0.096 | 0.149 | 0.091 |
| `npx create-next-app` (cached packages) | 57.895 | 49.911 | 87.086 | 14.779 |
| `npm run dev` (Next.js) → interactive page | 6.935 | 6.206 | 9.592 | 1.819 |
| Save in Neovim to browser update | 0.101 | 0.115 | 0.137 | 0.091 |
| Docker vote / rebuild | 11.38 / 5.09 | 12.21 / 4.32 | 15.78 / 7.57 | 8.90 / 1.91 |
| Jupyter notebook / redraw | 7.94 / 1.92 | 7.23 / 1.65 | 11.55 / 2.66 | 1.58 / 0.27 |
| Open in Neovim, app closed / in memory | — | 0.70 / 0.37 | 1.20 / 0.98 | 1.28 / 0.25 |

The document tests and the Mac Docker and Jupyter tests used Kotux 1.1.1. The other results come from earlier Tuxigami 1.1 builds.

For the first four tasks, we also tested ViSH 1.1.1, Unkernel 1.0.0, UTM SE 5.0.9 and Pocket Distro 1.0.5 on iPad Pro M4 and iPhone Duo. Linux distributions, resource allocations and browser paths vary by app.

</details>

## Issues and feature requests

Use [GitHub Issues](https://github.com/jojule/tuxigami/issues) for the app, Tuxigami Core Extensions and their integration. Please search existing reports first.

- [Report a bug](https://github.com/jojule/tuxigami/issues/new?title=Bug%3A%20) with the device, OS, app version, steps to reproduce, expected result and actual result. For extension issues, include the package version and relevant output from `tuxigami doctor`.
- [Request a feature](https://github.com/jojule/tuxigami/issues/new?title=Feature%20request%3A%20) with the workflow you want to support and any workaround you use today.

For slowdowns, **Performance Diagnostics** can record a local report. On iPhone and iPad you can also compare with the previous interpreter. Check reports and screenshots for filenames, code, credentials and personal data before sharing. Send sensitive reports privately to [contact@tuxigami.com](mailto:contact@tuxigami.com).

[Ask Tux on the website](https://tuxigami.com/#support) · [Privacy](https://tuxigami.com/privacy.html) · [Kotux](https://kotux.org/)
