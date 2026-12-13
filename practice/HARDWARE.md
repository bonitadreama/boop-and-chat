# From the screen to a real wink

This is a tour of the prototype. The practice folder only runs the practice lesson. It cannot flash a board. You do not need to buy a kit or make an account to see the practice eyes.

## Two connections do different jobs

| What travels | Where it goes | What to check |
| --- | --- | --- |
| Your voice and the reply | Board microphone and speaker ↔ USB data cable ↔ phone or computer running ChatGPT | Speak near the board, then check whether muting its microphone stops your voice reaching the call. |
| Expressions | Your ChatGPT plugin → your private tunnel → your Windows PC → board over Wi-Fi | Ask for a wink. The board must confirm the same command finished. |
| Touch and motion | Board → PC event log → plugin when the chat requests it | Tap in a secret order. Ask the chat to read it back before you tell it the answer. |

The prototype uses the **Waveshare ESP32-S3-Touch-AMOLED-1.8 V2**. We tested a Windows PC and a Samsung Galaxy S26 Ultra as USB call devices. A charge-only cable can power the eyes without carrying sound. A power bank alone still leaves the microphone and speaker on the call device.

The Windows bridge stays awake on the same trusted network as the board. The board link uses HTTP with a device token. Anyone who can observe that network traffic could read it. Never open a router port to the board. The tunnel connects the chat to the PC. It does not make the final Wi-Fi link encrypted. Each builder needs their own setup and private credentials.

## What a physical test looks like

These steps describe a board that already has the prototype firmware, a paired bridge and a private hardware plugin. The practice plugin cannot perform them.

1. Connect the board over USB. On Windows, look for **Headset (usb uac)** for both input and output. Leave the normal bridge and tunnel running. You do not need VB-CABLE, Chrome Remote Desktop or a wireless microphone driver.
2. Ask the chat to list available expressions. Check that the board is connected before sending a command.
3. Ask for one wink. Look at the screen. Check for a matching completion acknowledgement. A queued request only says the command was accepted.
4. Ask the chat to mark the sensor inbox. After it confirms, tap the screen in your own pattern and lift the board. Within 30 seconds, ask what arrived and invite it to choose a face.
5. Check the tap order and the actual screen. A pickup is inferred from motion. A tap does not automatically trigger a reply. Resting eyes do not indicate a live mic.
6. End the call on the phone or PC. Stop the tunnel and bridge when you finish.

## Why the hardware download is separate

Flashing replaces software on a board. The next hardware milestone needs a tested backup and recovery path, private Wi-Fi setup, component licensing review and a clean install by someone new. A personal flash backup can contain Wi-Fi credentials. Never share one in an issue or use another person's image.

Wireless two-way audio is a separate experiment. We observed static and disconnects. The demonstrated audio route is USB.
