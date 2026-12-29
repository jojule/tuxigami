# Device commands and preview relay

The Core CLI dispatches device.py only for non-credential requests. It sends bounded device messages through /dev/kotux-services. The host enforces the active disk and its permissions. The browser uses a separate unprivileged command channel to run relay.py with a fixed loopback port and optionally an absolute directory. web_files.py serves files over private socket pairs and never opens a listening socket. All three files use the Python 3 standard library.

Run python3 -IB core/tests/device/browser-files.py as an ordinary user. The commands test runs against the installed package in the offline guest suite. The relay test exercises the actual PTY framing without a VM.

The browser, `tuxigami suspend` and `tuxigami halt` require a controlling Tuxigami console. Requests outside a console fail locally. The two machine commands take no arguments. They send the operation and terminal slot to the host. Suspend saves and pauses the session immediately. Halt asks for confirmation every time before syncing the disk and stopping all Linux processes. Cancelling halt returns exit status 130. Either action can be blocked in Device Access.
