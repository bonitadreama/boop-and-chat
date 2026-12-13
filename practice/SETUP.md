# Your first wink, without a board

You will learn how to tell whether ChatGPT actually reached a program on your computer. A successful test gives you a random receipt on both sides. No electronics or programming experience required.

## 1. Get one small win offline

1. On Windows, right-click the preview ZIP and select **Extract All**. Open the extracted folder containing `lesson.py`. If Explorer hides file extensions, this may look like **lesson** with type **Python File**.
2. Click the folder address bar, type `powershell` and press Enter. A terminal opens in this folder. It's a place to type instructions. You can copy each command below as written.
3. Type `python --version` and press Enter. We tested Python 3.13. If Windows opens the Store or says Python is missing, install [Python for Windows](https://www.python.org/downloads/windows/), enable the option to add Python to PATH if offered, and reopen PowerShell. If `py --version` works, you can use `py` instead of `python` below.
4. Double-click **BoopAndChat.pyw**, or run `python practice.py` and click **Practice a wink**. Keep the window open for the optional online steps. If the window will not open, or you prefer text, run this command instead.

    ```powershell
    python lesson.py --practice
    ```

5. Look for **Local practice wink** in the window or `simulated` set to true in PowerShell. Open the new **receipts.txt** file. The last line contains the same 32-character receipt you just saw in PowerShell. Times are recorded in UTC. Close the file so you can reopen it later.

**You did it.** That receipt came from your own command. It proves the lesson runs locally. The next part tests whether your chat can request a *new* one.

## 2. Check your account before setting up anything else

A **plugin** gives ChatGPT tools it can request. **MCP** is the format used to describe those tools and return results. A **tunnel** lets your PC collect requests over an outgoing connection. Your PC must be on while you use it.

Use the same account in both browser tabs. If you have several accounts, check the profile in each tab.

1. Open [ChatGPT Plugins](https://chatgpt.com/plugins) on the web. Under **Add** or **+**, look for **Add custom MCP server**, then **Tunnel**. Leave the form open.
2. Open [Platform Tunnels](https://platform.openai.com/settings/organization/tunnels) in another tab. Check that you have the intended personal organization and **Create tunnel**.
3. If either control is unavailable, stop here. A managed account may need an administrator. Seeing the button alone doesn't prove a call will work. A paid upgrade isn't a verified fix. If you want to spend zero, stop at any payment request.

## 3. Give the lesson its own connection

1. Choose **Create tunnel**. Enter **Boop and Chat Practice** as the name and **One simulated wink on my PC** as the description.
2. Choose your own Platform organization and the ChatGPT workspace you'll use. Create the tunnel. Use the copy icon to copy its ID, which starts with `tunnel_`. Keep the page open.
3. In Boop & Chat select **ChatGPT test → Open official releases**. Find [OpenAI tunnel client](https://github.com/openai/tunnel-client/releases) **v0.0.22** for **Windows amd64** (x64). This preview checks the exact two executable hashes. If that package is unavailable, stay offline. Extract the whole package beside `BoopAndChat.pyw`. Keep the notices and companion files. Check that `tunnel-client.exe` and `cloudflared.exe` are directly beside `lesson.py`.
4. Paste the ID into **Tunnel ID**. Check that it begins with `tunnel_`.
5. Click **Open API keys**. In the organization that owns this tunnel, create a dedicated restricted project key for the lesson. Use only Tunnels Read and Use. If you cannot select those permissions, stop and check [the tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). Never use an admin key.
6. Paste it in **Secret key** in the practice window only. Click **Connect practice**. Clear your clipboard and clipboard history. Keep keys out of chat and screenshots. This app passes the key to the official client through a process environment variable. It does not save the key to a file. Other software running under your login may still access it. Use a private PC.
7. Wait for **Tunnel polling** in the sidebar. The next form can appear while the client is still connecting. A polling status alone does not confirm a tool request. If you see 429, let the client retry. Avoid creating duplicate plugins. Stop if payment is requested.

## 4. Create your own private plugin

Use **Open Plugins** or return to your ChatGPT tab. Keep the practice app running.

| Field | Enter or select |
| --- | --- |
| Name | Boop and Chat Practice |
| Description | Practice one simulated wink and return its receipt |
| Connection | Tunnel |
| Tunnel | Select the one you just created or paste its ID |
| Authentication | No authentication, for this private practice server only |

The last setting means the lesson has no extra sign-in screen. The tunnel still authenticates with your runtime key. Review the warning. If you trust the code you are running, acknowledge it and choose **Create as a plugin**. Install if prompted. You should see exactly one tool, `practice_wink`. If you see tools that control hardware, stop and check the selected tunnel.

No public directory submission is needed for your own private connection. [OpenAI's custom server instructions](https://developers.openai.com/api/docs/guides/custom-mcp-server) explain how to install and refresh it.

## 5. Try it in text, then voice

Click **First wink** in the Windows app. Start a fresh chat, type **@** and choose **Boop and Chat Practice**. Send this request.

> Call practice_wink once. This is a simulation. Give me the entire receipt_id from the tool. If the tool isn't available, tell me.

Approve the action on screen if asked. Reopen **receipts.txt**. Find a new line marked **SIMULATED  TOOL** after your **SIMULATED  LOCAL** rehearsal. The practice window shows the most recent receipt generated while it is open. A TOOL line means a tool request reached the server. Compare the full receipt to verify which request it was. An old ID, a plausible answer or an emoji alone doesn't count.

If Live is available, start a call in that chat. Ask for one more practice wink. Look for one more new line. Confirm the ID in the tool result or transcript if available. The receipt file doesn't identify whether you spoke or typed. Record which test you were doing.

## 6. Finish and disconnect

Click **ChatGPT test → Stop connection** and wait for **Practice connection off**. Closing the window also stops its client. To reconnect, reopen the app and enter your existing practice ID and active key. Reuse your plugin. To retire the lesson, remove the practice plugin in ChatGPT, revoke its dedicated key and delete only the practice tunnel in Platform. The local receipts stay on your computer until you remove them.

## If you get stuck

| What happened | What to check |
| --- | --- |
| Python cannot open the file | Type `dir`. Open PowerShell from the extracted folder where you see lesson.py. |
| Missing tunnel client | Check that the executable is in the same folder, not inside a ZIP or a second nested folder. |
| Tunnel doesn't appear | Check both accounts, workspace association and organization permissions. |
| Authentication fails | Check that you pasted the full dedicated key into the masked Secret key box. Keep the ID and key separate. |
| No tool appears | Keep the launcher running, refresh tools in plugin settings, then try a fresh chat. |
| Chat gives a receipt but no line appears | Reopen the file in the right folder. If nothing new appeared, record a failed test. |
| Text works but Live doesn't | Check for an on-screen approval. Log text and Live separately. Availability can vary. |

When asking for help, share the step number, Windows and Python versions, and a redacted error. Keep credentials, account IDs and full screenshots private.

This practice server only writes a UTC timestamp, the word SIMULATED, LOCAL or TOOL, and a receipt to its local log. The practice tool takes no arguments and has no board connection. ChatGPT still handles your conversation. The offline command and local tool exchange were tested on Windows. The new practice window still needs a full independent account test.
