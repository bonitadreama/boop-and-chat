# ![Boop & Chat](assets/banner.svg)

Give your existing ChatGPT chat a little touchscreen body. Try a wink on your PC, teach your chat a secret knock, or send a finger drawing and see what comes back.

**Windows source alpha · 0.2.0-alpha.2** · [Try a wink](#try-a-wink) · [Build the hardware version](docs/BUILD.md) · [Release notes](CHANGELOG.md) · [Suggest a feature](WISHLIST.md)

The first time we sent a drawing, it was a heart. The reply was a pink heart drawn in two strokes. You can try the sketch pad before buying anything.

## Try a wink

You need a Windows PC. Leave the board unplugged. No account, payment, microphone or coding required for practice.

1. On this project's GitHub page, choose the green **Code** button, then **Download ZIP**. If you already have the source ZIP, skip this step.
2. Right-click the ZIP in Downloads, select **Extract All**, then **Extract**. Open the folder containing this README.
3. Use [Python for Windows](https://www.python.org/downloads/windows/) with Tcl/Tk installed. We tested 64-bit Python 3.13. If you already have it, skip installation.
4. Open **practice** and double-click **BoopAndChat.pyw**. If Windows shows a security warning, stop. If it asks what app to use, see [practice help](practice/README.md).
5. Select **Practice a wink**. Look for one eye closing, reopening and a receipt. That's a simulation on your PC. Try **Sketch pad** and **Replay** next.

[Walk through the lesson](practice/README.md) · [Test ChatGPT with a simulated device](practice/SETUP.md) · [Tell us what was confusing](TRY-IT.md)

## Ready for a real screen?

This repository includes the firmware, Windows installer source, Wi-Fi bridge, gallery and ChatGPT tools. **There is no ready-to-run hardware installer in this ZIP.** The installation path still needs an independent test on a spare board, including recovery. If you don't want to build software, enjoy practice and wait for a tested installer before buying hardware.

| Goal | Start here |
| --- | --- |
| Make the Windows app from source | [Build guide](docs/BUILD.md) |
| Check the exact board and back it up | [USB walkthrough](windows/USB-TEST.txt) |
| Connect your own ChatGPT account | [Wizard and tunnel instructions](windows/CONNECT.txt) |
| Understand what leaves your PC | [Safety and privacy](docs/SAFETY.md) |
| Fix a bug or propose a feature | [Contributing](CONTRIBUTING.md) |

Only the **Waveshare ESP32-S3-Touch-AMOLED-1.8 V2** with the supported partition layout is targeted. The Windows app stays open on a trusted network with the board. ChatGPT connects through your own tunnel. Tool and voice access can vary by account. The app doesn't run a second model. Voice audio uses a USB data cable to the call device. Wireless call audio is experimental and excluded here.

## Find the board address

**Optional on Windows builds from the main branch.** In the packaged app choose **Connect ChatGPT → Open wizard at sign-in**. It's off by default. You still choose when to connect and grant access. Untick it before moving the app. The offline practice lesson and the original alpha tag are unchanged.

On a Wi-Fi build, tap **Settings** below the resting eyes. Enter the **Wi-Fi address** in the Windows wizard. **Waiting** is normal before the bridge connects. Tap **Back** to hide the address. Settings also closes after one minute or when a face arrives. You never need to type a Wi-Fi password on the touchscreen.

**Draw** and **Notes** have extra room around their edges. Tap across the middle of the screen for boops. The top and bottom strips are for controls while the eyes rest.

## Three things to try after pairing

* **A wink.** Ask your chat to use Boop & Chat to wink for three seconds and report the board's acknowledgement. A practice receipt only proves a simulated request.
* **A silent knock.** Ask it to wait once for a fresh touch and choose an expression if one arrives. Tap while the tool is waiting. A new tap alone won't start a chat turn. An inferred pickup can also be a bump.
* **Touch Notes.** Tap **Draw**, sketch, then **Send**. Leave the page open and ask the chat to read it and draw a reply within two minutes. Tap **Save** and wait for **Saved** to keep both drawings on your PC. Tap **Notes** on the board to replay them. On the main branch, keep the connected Windows wizard open with tools enabled. The gallery window is optional. On the original alpha.2 release, keep the gallery open too.

In connected mode the board reports events. The chat chooses whether to send a face. The offline tap-to-wink demo is deliberately local.

## Make it yours

We built Boop & Chat because we wanted to give our ChatGPT a little body. What yours becomes is entirely up to you.

Change the eyes. Invent new gestures. Build features we never imagined. Make something wonderfully, ridiculously yours.

And if you create something you'd love others to experience, we'd love to see it. 💛

[Share a feature idea](WISHLIST.md) or [contribute a change](CONTRIBUTING.md).

## Who helped this little face light up?

We reused [Waveshare’s board support code](https://github.com/waveshareteam/Waveshare-ESP32-components/tree/30d0ac3b8b6b27ebd402c5852819cbe0dab92749/bsp/esp32_s3_touch_amoled_1_8) with changes from OpenAI’s [openai-live-esp32](https://github.com/openai/openai-live-esp32). That gave us a starting point for the display, touch and audio hardware. We adapted the audio setup so the speaker and microphone can work together.

Boop & Chat routes tool calls from your existing chat through the OpenAI tunnel client. Voice uses the board as a USB audio device. Thanks to the people behind ESP-IDF, LVGL, TinyUSB and the other [tools and components we use](THIRD-PARTY.md).

## Free to build and share

We charge nothing for this source. Hardware and third-party services have their own costs and terms. Nobody needs your key or backup to help you. Use the project repository to check where a download came from.

Original firmware, installer and bridge code use [GPLv3 only](LICENSE). The [practice lesson](practice/LICENSE) and shared Windows studio are MIT. [Credits and third-party terms](THIRD-PARTY.md) apply separately. This independent community project is unaffiliated with OpenAI and Waveshare.

