# Build the Windows hardware alpha

Build on Windows x64. Keep all boards disconnected through the software checks. A source build is for local testing. If you only want the simulator, [start here](../README.md#try-a-wink).

## 1. Prepare firmware

Extract the entire source tree to a short path without spaces, such as C:\BoopChat. Avoid cloud-synced folders. Install [Espressif ESP-IDF](https://docs.espressif.com/projects/esp-idf/en/v5.5.2/esp32s3/get-started/windows-setup.html) **v5.5.2** with ESP32-S3 tools. Open the ESP-IDF PowerShell shortcut. These commands assume the folder containing README.md is C:\BoopChat.

~~~powershell
Set-Location C:\BoopChat
idf.py --version
python -m pip show idf-component-manager
$env:IDF_COMPONENT_MANAGER = '0'
python tools/components.py
~~~

Use the IDF Python environment with idf-component-manager 2.5.2 for the helper. If an installed version differs, use a separate compatible environment. The helper reads [component versions and hashes](../firmware/registry.json), checks registry contents and applies local build and USB changes. First use may need internet. Stop on a mismatch. Run the helper once per clean extraction.

**Optional local echo cancellation.** For a separate ESP32-S3-only experiment, run `python tools/components.py --aec` **instead of** the last command in another clean copy. Review [ESP-SR terms](../licenses/ESP-SR.txt) first. Default USB audio lacks that echo canceller. Use a low volume for the first test. Do not redistribute the optional linked build without a license review.

~~~powershell
idf.py -C firmware build
~~~

Look for firmware\build\boop-chat.bin and firmware\build\partition_table\partition-table.bin. Stop after building. **Do not run flash, erase-flash or the generic commands printed by ESP-IDF.** Those can overwrite more than the app. Never substitute a device dump for the blank firmware template.

## 2. Build the installer

Open a **new ordinary PowerShell** window. Install Python 3.13 x64 with Tk and the Windows Python launcher. Download the original **Windows amd64 ZIP for v0.0.22** from [OpenAI tunnel-client releases](https://github.com/openai/tunnel-client/releases). Keep it zipped. For the example, save it as C:\Downloads\tunnel-client.zip or change that path below. Renaming is fine. Recompressing changes the hash.

~~~powershell
Set-Location C:\BoopChat
py -3.13 -m venv .venv
$env:Path = "$PWD\.venv\Scripts;$env:Path"
python -m pip install -r windows/requirements.txt
.\tools\package.ps1 -Client C:\Downloads\tunnel-client.zip
~~~

Stop if security settings block a script or executable. Inspect [the build script](../tools/package.ps1) and [validation checks](../tools/stage.py). Don't disable Windows protections. The script checks the partition fingerprint, firmware template, client ZIP and client programs. It stages local inputs, runs the Windows tests, builds the GUI with PyInstaller and performs an offline self-test. A successful run prints the executable hash. **dist\BoopAndChat.exe** is unsigned. The walkthroughs that mention extracting an installer ZIP apply to this locally generated dist folder. No upload is required.

## 3. Test in order

1. From the root run `python -m unittest discover -s practice -v`. The practice app is independent of the firmware.
2. Open the local build. Click **Try a wink**. For online simulation follow [Connect](../windows/CONNECT.txt) in practice mode. Keep the practice and real tunnels separate.
3. Only on a spare matching board, read [USB setup and recovery](../windows/USB-TEST.txt) **before** connecting. No spare? Stop here. The setup checks the partition layout, reads the complete flash twice and compares the reads before writing the app. A backup cannot guarantee recovery.
4. Follow the real-board section of [Connect](../windows/CONNECT.txt). Keep the app open. Use the wizard's test request and verify a physical wink. Check voice separately with a USB data cable. Confirm the mic and speaker actually route through the board.
5. Test updating and restoring on a spare before recommending an installer to new builders. Record OS, board revision, build version and pass/fail without identifiers.

## Where to change things

* **practice/** contains the standalone simulator. **windows/** holds the installer GUI, USB safeguards, monitor, gallery and wizard. **windows/kitlink/** connects the local board to the tunnel.
* **firmware/main/** controls display, motion, touch, USB audio and the device protocol. **firmware/components/board/** contains board support. **firmware/overrides/** contains changes applied to pinned components.
* Run `python -m unittest discover -s windows -v` after staging. Re-run packaging after firmware changes. Review [release planning](../windows/RELEASES.md) and [third-party terms](../THIRD-PARTY.md) before sharing builds.

Development checks used cached registry packages and an existing Windows toolchain. A fresh online dependency download, a clean second PC and spare-board recovery still need independent testing.
