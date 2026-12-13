# Boop & Chat

**Give your ChatGPT a little body. Then teach it your secret knock.**

I tapped the middle of a tiny screen, then the left, then the right twice. I picked it up. I never said the pattern out loud.

Elias read the taps back in order and chose heart-eyes. The board confirmed the animation finished. The firmware has no rule that turns four taps into hearts.

Elias is the name I use in my own chat. Yours can have any name you like.

[Suggest a feature or vote for one](../WISHLIST.md) · [Try the two-minute wink test](../TRY-IT.md)

## Make the eyes wink on your PC

**Windows practice preview · v0.1.0-preview.4**

Start here before buying a board. This folder is a simulator. The hardware you see in the demo runs a separate prototype.

1. Install [Python for Windows](https://www.python.org/downloads/windows/) if needed. We tested 64-bit Python 3.13 with Tk. No extra Python packages are needed.
2. Download the ZIP from Releases or use **Code → Download ZIP**. Right-click it, select **Extract All** and open the extracted folder.
3. Open the **practice** folder and read **START-HERE.txt** for a quick tour. Double-click **BoopAndChat.pyw**. If Windows asks which app to use, [follow the Python steps](SETUP.md#1-get-one-small-win-offline).
4. Click **Practice a wink**. One turquoise eye closes. Match the 32-character receipt to the newest LOCAL line in `receipts.txt` in the same folder.

You can do all of that offline. Try **Expression studio** to preview 17 faces. Draw with your mouse in **Sketch pad** and choose **Replay** or **Export SVG**. Your sketch stays in this window unless you export it. Closing the app discards it.

**Want your own ChatGPT to wink?** Open **ChatGPT test** and [follow the connection guide](SETUP.md#2-check-your-account-before-setting-up-anything-else). This optional step needs Windows x64, internet, a separate official tunnel client, and access to the tunnel and plugin features. It exposes only `practice_wink`. The sketch pad and face picker stay local.

| I want to… | Go here |
| --- | --- |
| Get help with Python or skip the window | [First steps](SETUP.md) |
| Try a voice call or fix a missing tool | [Chat test and troubleshooting](SETUP.md#5-try-it-in-text-then-voice) |
| Understand the physical prototype | [USB setup and the secret knock](HARDWARE.md) |
| Tell the builders where I got stuck | [Feedback guide](../CONTRIBUTING.md) |

This preview includes a simulator with one tool. The physical build is still a prototype. Hardware source is in the [parent project](../README.md). Please wait for a tested installation guide before buying parts.

## What actually happened?

1. The touchscreen recorded each press. The motion sensor suggested a pickup.
2. A program on the PC collected those events over Wi-Fi.
3. During our game, ChatGPT asked its private plugin for the new events. It received the tap positions in order.
4. ChatGPT chose a face and sent a separate instruction. The screen started the animation and sent back a matching completion record, called an ACK.

The board can also act as a USB microphone and speaker for an ordinary ChatGPT call. The audio and the controls travel separately. No second model writes the replies. A tap by itself doesn't wake a chat or choose an expression.

## What we've tested

| Test | Result |
| --- | --- |
| Secret knock | Four taps, one inferred pickup, then a separate heart-eyes command. The device confirmed completion in event 372. |
| Free account | On a separate personal account we created a tunnel and plugin and got a physical wink during a voice call. The board confirmed it in event 358. We bought no API credits for that test. |
| Hardware | Waveshare ESP32-S3-Touch-AMOLED-1.8 V2, Windows bridge, 17 expressions. Phone audio over USB was also tested with a Galaxy S26 Ultra. |
| Silent boop | A text chat waiting for a tap identified the center touch and chose heart-eyes. Silent waiting in a voice call still needs testing. |
| Touch Notes | The chat recognized a two-stroke heart, replied with a pink one, and the owner replayed the saved reply on the board. |

The Free account wink and the secret knock were separate experiments. Account access can differ. We haven't demonstrated a fully standalone build, wireless two-way call audio on the board or setup on an independent builder's machine.

## Who connects to whose device?

Each builder runs their own copy and makes a private plugin in their own account. Your chat connects through your tunnel to your PC. We don't need your password, key, conversation history or device access. Keep your key and receipts private.

## What comes next

Our next release goal is a first-time builder installing from a clean folder, backing up their own board and seeing a verified wink. We also want to test the two-sided keepsake gallery with another builder.

## What needs a cable?

For the first lesson, all you need is a Windows computer with Python. No phone, electronics or account is needed for the offline exercise.

On the physical prototype, Wi-Fi carries taps and faces. With its own power source, the board can sit in your hand while the phone handles the call. The computer running the bridge still needs to be awake. To hear the call through the board and speak into its microphone in our tested setup, connect it to the call device with a USB data cable.

## Code and tools behind the project

The practice lesson uses Python's standard library. For the optional online exercise, you download [OpenAI's tunnel client](https://github.com/openai/tunnel-client) separately.

Our hardware prototype uses board support code modified by OpenAI for [openai-live-esp32](https://github.com/openai/openai-live-esp32), [Waveshare's QMI8658 motion driver](https://github.com/waveshareteam/Waveshare-ESP32-components/tree/master/sensor/qmi8658), Espressif's ESP-IDF, USB and audio components, [TinyUSB](https://github.com/hathach/tinyusb) and [LVGL](https://github.com/lvgl/lvgl). Thank you to the people who built and maintain them. The hardware dependencies are not bundled here.

The original Windows practice code is available under the [MIT License](LICENSE).

Independent community project. ChatGPT and Waveshare are referenced to explain compatibility. No official endorsement is implied.
