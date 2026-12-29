# Core CLI

Install the executable as the target of /usr/bin/tuxigami. Keep version, device.py and credentials.py next to it in a root-owned directory. The shared launcher uses Python 3 in isolated mode. Only credential commands and the three fixed helper names reach Secrets. The optional modules are selected at packaging time. Version and help work without host access.

Run python3 -IB core/tests/cli/dispatch.py to test command routing with disposable modules.
