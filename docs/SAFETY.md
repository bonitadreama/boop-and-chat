# Keep your board and account yours

## Before you trust a download

* This project offers the source for free. Anyone can sell copies under the applicable licenses. A price tag or a familiar project name doesn't prove a seller represents the maintainers.
* Start from the project's GitHub page. Compare release checksums with a trusted copy if available. A matching hash verifies the file against that reference. It cannot prove the app is harmless. Review unfamiliar changes, particularly to USB writes, network destinations and credential handling.
* Never bypass a security warning. You don't need to give a helper remote access, pay an activation fee to the project, or share a secret key. Hardware, internet and account providers have their own terms. Stop if a payment screen surprises you.

## What is connected?

| Feature | What happens |
| --- | --- |
| Offline practice | The wink and sketch stay local unless you share an export. No board or account needed. |
| Online practice | Your chat can request a simulated wink through a dedicated tunnel. Check the app receipt. |
| Paired board | Windows talks to the address you enter. The pairing token is sent over plain HTTP on the local network. Use a private, trusted network. Avoid public or shared Wi-Fi and never forward a router port. |
| Real plugin | After matching the catalog receipt and allowing access, the connected chat can request faces, recent sensor events, a bounded wait for touch and a drawing exchange. Anyone with access to the authorized account or workspace may be able to use those tools. |
| Audio | The board is a USB microphone and speaker. Your OS may switch other apps to it. Check the call's selected devices. Closing the tunnel doesn't mute USB. End the call and unplug the cable to disconnect audio. |
| Drawings | Drafts stay on the board until Send. A sent sketch can enter chat history even if you never save a note. The two-minute read window doesn't delete chat history. Save is optional. The gallery keeps encrypted drawing data under your Windows login. Software running as you may access it. Exported images are ordinary files. |

## Guard the keys and the backup

Use separate practice and hardware tunnels with only your personal workspace. Use a dedicated restricted key. Paste it only into the local wizard. Never put it in a message, ticket or repository. Only remember it on a private Windows login. If exposed, revoke it with the provider immediately. Removing the local copy won't revoke the key.

The installer replaces the board's app. A flash backup can include passwords and other people's data. Keep the entire verified folder including pairing information on private storage. Make another protected copy. Read [recovery limits](../windows/USB-TEST.txt) before starting. Stop on any failed check. Never try another board's backup.

To disconnect, stop the session, end voice and unplug the board. For permanent removal, also disable the plugin, revoke the dedicated key and remove your tunnel. If the LAN token leaked, keep the board offline until you can securely re-pair it.

## Reporting a problem

For ordinary bugs include only a description, version, OS, board model and the step that failed. Leave out screenshots, chat content, identifiers, network details, logs, dumps and keys. If GitHub private vulnerability reporting is enabled, use **Security → Report a vulnerability** for security issues. Otherwise request a private contact without posting exploit details or personal information.
