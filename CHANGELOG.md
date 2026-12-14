# Boop & Chat release history

## Unreleased

* Touch Notes now handles Save and Replay during an authorized Windows connection, even with the gallery closed. Saving still requires a tap. Rebuild the Windows app for this change. Existing Touch Notes firmware works.
* Experimental USB playback update. The firmware queues incoming speaker data and starts playback with a small buffer to reduce crackling. Rebuild and install the board app for this part. Volume settings are unchanged. Test sustained speech and music on your own hardware before relying on it.

* Windows builders can opt in to opening the connection wizard at sign-in. The launcher leaves the tunnel disconnected until you connect. No firmware update or plugin refresh is needed.

## 0.2.0-alpha.2 · Local source candidate

This is the first combined source tree. The practice lesson still runs on its own. No update is needed on an existing device to try the simulator.

### Included

* A Windows setup wizard with an offline wink, a separate simulated connection and a paired board mode. The installer checks the device layout and compares two full reads before an app write.
* Board code for the Waveshare ESP32-S3-Touch-AMOLED-1.8 V2. Expressions, motion, touch, USB microphone and speaker, Draw, Send and Touch Notes. Optional local echo cancellation requires a separate build.
* A local monitor, sensor inbox and gallery. Touch Notes are saved on request. Personal notes, account keys and preconfigured devices are excluded.
* Seven tools in the board plugin. Review the tool list before granting access. If an older plugin has fewer tools, refresh its catalog before testing new capabilities.

| Tool | What you can test |
| --- | --- |
| list_expressions | Check the connected board and match the wizard receipt |
| wink | Request a wink and check completion |
| express | Choose one of the supported expressions |
| sensor_inbox | Read recent touch and motion events |
| wait_for_touch | Wait briefly for a new tap during a turn |
| read_drawing | Request the current shared sketch |
| draw_reply | Reply to that drawing ID and check display confirmation |

### Before a public installer

The development prototype has been used for real calls and drawings. The clean installer is a separate test target. Check the [build requirements](docs/BUILD.md), [backup and rollback steps](windows/USB-TEST.txt) and [distribution notes](THIRD-PARTY.md). A clean PC build, independent spare-board installation and restore, live account tests of that build, and binary licensing review are still pending.

## 0.1.0-preview.4 · Practice

The [Windows practice preview](practice/README.md) includes a local wink, face studio, sketch replay and an optional single-tool practice tunnel. It cannot flash or operate hardware.
