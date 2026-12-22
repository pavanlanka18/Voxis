# Voxis

Voxis is a planned Windows tray app for listening to AI replies and dictating prompts. The goal is to use one local voice engine across multiple AI tools while you work.

**Project status — Phase 4.3.** Codex CLI supports opt-in automatic reading, on-demand reading, and voice controls. Restart the tray app and update the skill when upgrading from Phase 4.2.

## Start Voxis on demand

After setup, run `.\tools\shortcut.ps1` once in PowerShell. It starts a small Ctrl+Space listener and adds a shortcut to the current user's Windows Startup folder. The listener does not load the speech model or open the microphone. The full tray app starts when you hold Ctrl+Space. Keep holding the keys until the recording indicator appears, then speak. If you release early or switch windows during launch, hold the shortcut again in the intended window.

Tray Exit closes the app and leaves the listener available. Run `.\tools\shortcut.ps1 -Remove` to stop the listener and remove its sign-in shortcut. Restart the tray to use its standalone shortcut registration. An existing program that owns Ctrl+Space can prevent registration.

## Use Voxis in Codex CLI

After [connecting MCP](#connect-codex-cli-to-voxis), run `.\tools\install_skill.ps1` in PowerShell from this repository. The installer copies the skill to `~/.agents/skills/voxis` and points its reader at this checkout. Rerun it after moving the repository or editing the skill. Start a new Codex CLI session and check `/skills` for Voxis. Use the [Codex skill syntax](https://developers.openai.com/codex/skills/) below.

| Inside Codex | Expected action |
| --- | --- |
| `$voxis` | Open the tray or confirm it is ready. No recording or automatic reading starts. |
| `$voxis exit` or `$voxis terminate` | Close the tray, cancel recording, discard the draft and stop all reading. Ctrl+Space can still wake Voxis. |
| `$voxis read this for me` | Queue the immediately preceding completed answer, including code and questions. |
| `$voxis listen` | Keep the prompt focused as words appear. Click **■** to finish hands-free dictation. |
| `$voxis start` | Watch this Codex thread for new completed replies. Existing history and the activation turn stay silent. |
| `$voxis stop` | Finish dictation and stop shared playback. New completed replies can still play. |
| `$voxis off` | Disable this thread's automatic reading, stop shared playback and cancel recording. |

The tray shows the count of active Codex threads. **Skip current reading** advances to the next queued reply. **Disable Codex reading** disconnects all monitored threads and stops speech. Exit clears all subscriptions. Closing a Codex tab alone does not unsubscribe a thread. Use off before closing it.

Each enabled thread runs one local Codex app-server process. Voxis checks turn metadata about once a second and loads recent items when a new completion appears. Only unambiguous final answers play. When several threads are active, Voxis groups arrivals for about a second and orders them by completion timestamp within that group. If a thread loses its history boundary or the connection fails, restart reading with `$voxis start`. The raw MCP tool `voxis_start` alone still only handles supplied replies.

Natural requests such as “Voxis, read your previous reply” can also select the skill. Explicit selection is more reliable. No custom `/voxis` slash command is registered.

The reader uses the shell's current Codex thread ID and the local Codex app-server. It requests two turns, selects a single final assistant answer from the preceding completed turn and sends it directly to the tray. It does not print the reply or ask a model to reproduce it. If shell access, history, or completion markers are unavailable, copy the intended text and press Ctrl+Alt+V. A second read request refers to the newest preceding turn, which may now be a confirmation.

To uninstall the skill, remove only the generated `~/.agents/skills/voxis` directory. MCP registration is separate.

## Connect Codex CLI to Voxis

Run `.\setup.ps1` from the repository root and register the server once. New Codex sessions can start the tray on demand. Agent microphone access still requires explicit tray permission after each launch.

```powershell
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$server = (Resolve-Path .\voxis_mcp.py).Path
codex mcp add voxis -- $python $server
codex mcp list
```

Start a new Codex session to pick up a new registration. To test the connection from PowerShell without a model turn, run `.\.venv\Scripts\python.exe tools\check_codex.py` with the tray open. The check uses the experimental Codex app-server API in an ephemeral thread. It verifies that the thread starts empty, supplies a synthetic reply, and checks that Voxis queues it. Listen for “Voxis is connected to Codex.” A queued result alone cannot verify speaker output. To unregister, run `codex mcp remove voxis`.

| MCP tool | Behavior |
| --- | --- |
| `voxis_reply(message_id, text)` | Accept an exact completed assistant reply from the client. Keep only the latest text and deduplicate IDs. |
| `voxis_read(message_id?)` | Read that reply again. Missing or mismatched references stay silent. |
| `voxis_start()` | Read future replies supplied by this client automatically. |
| `voxis_stop()` | Finish dictation, stop playback and clear the shared queue. |
| `voxis_listen()` | Requires **Allow agents to start dictation**. Uses the same live typing setting as Ctrl+Space. The MCP result contains no transcript. |
| `voxis_off()` | Disable automatic reading for this connection, forget its last reply, and stop shared playback and active capture. |

Use one stdio server process per conversation. Clients sharing a process share its latest reply and automatic reading setting. The named pipe is restricted to the current Windows user. Only enable microphone access when you trust local clients. The tray permission resets on exit.

MCP does not supply previous chat messages or create slash commands. The client must supply original completed text and a stable ID. Voxis cannot independently verify that text against chat history. Use clipboard reading when an integration cannot provide it. Speech and microphone actions are shared across the desktop.

## Try local dictation

Exit any running Voxis instance from the tray. Use PowerShell in the project root with 64-bit Python 3.13. Run setup after dependency changes. Download the multilingual Faster Whisper base model once while online.

```powershell
.\setup.ps1
.\.venv\Scripts\python.exe -m app.dictation
.\.venv\Scripts\python.exe -m app
```

The last command starts the tray app and stays running. After the initial download to `.models/base`, transcription runs offline on CPU. Voxis preloads the model at startup without recording. To skip language detection for English speech, check **Faster live dictation (English only)** in the tray before recording. This setting resets on exit.

To quit Voxis, press **Ctrl+C** in the PowerShell tab that launched it with no terminal text selected, or choose **Exit** in the tray. **Stop** only ends speech. If transcription is running, the process may take a moment to finish the current model operation.

1. Focus an editable field or an idle terminal prompt in another tab. Hold **Ctrl+Space**, wait for the indicator, speak, and release both keys. Leave the cursor in place until transcription finishes.
2. **Live** appends confirmed phrases while you speak. Voxis starts decoding after 650 ms of audio. High-confidence words followed by a pause can appear on the first pass. Other words wait for agreement between overlapping transcriptions. Release the shortcut or click **■** to finish pending words. Voxis never presses Enter or copies live text. **×** or Escape cancels pending words and leaves inserted text intact. Recording stops after two minutes.
3. For preview only, uncheck **Type at cursor (Ctrl+Space and agent dictation)** in the tray for this session. The tray's **Dictate into preview** and the playback microphone always use preview. Choose **Finish**, edit the text, then **Copy** or **Discard**.

Voxis checks Windows UI Automation focus during capture and again before typing. Detected focus changes, inaccessible fields, password controls, and rejected input fall back to preview. Check for partial text before pasting. Some apps ignore simulated input even when Windows accepts it. Focus checks cannot detect every cursor move or a terminal's internal mode. Use direct mode only at an editable prompt, never in a password prompt or an app that runs single-key commands.

If focus changes, remaining words go to preview. Avoid editing until the indicator disappears. Run the offline synthetic check with `.\.venv\Scripts\python.exe -m tools.check_stream`.

If capture fails, check the Windows default microphone and desktop microphone permission. Capture uses mono 16 kHz audio in memory. No audio file is saved. Use the [phase checklist](TEST.md) to verify playback and dictation.

## Run the playback demo

Use Windows 11 with an installed desktop speech voice, a working audio output, and 64-bit Python 3.12 or 3.13 on PATH. From the project directory in PowerShell, run the setup script to create a virtual environment, install dependencies, and run the tests.

```powershell
.\setup.ps1
.\.venv\Scripts\python.exe -m app --demo
```

After setup, disconnect the network to check offline playback. The demo sends a partial reply, a final reply, and a duplicate. Expect one reading. Right-click the speaker icon in the notification area, choose **Play sample**, then **Stop** mid-sentence. **Replay** should restart from the beginning.

Omit `--demo` for a silent launch. **Read copied text** accesses the clipboard only when clicked. Use non-sensitive text. The credential check recognizes some common patterns and can miss others. **Exit** closes the app.

## Playback controls

The floating bar appears when speech starts and hides when it ends. Drag the waveform to move it. Use the arrow to collapse or expand it. The compact bar keeps Pause/Resume and Stop visible. The × hides the bar while speech continues. Choose **Show playback controls** in the tray to bring it back.

| Global shortcut | Action |
| --- | --- |
| Ctrl + Alt + S | Stop speech and clear queued readings |
| Ctrl + Alt + R | Replay the last requested text from the beginning |
| Ctrl + Alt + V | Read the current clipboard text aloud |
| Hold Ctrl+Space | Dictate to the cursor or preview |

These shortcuts work while Voxis runs, including when another app has focus. The tray menu lists any shortcuts Windows could not register. Exit older Voxis instances before restarting.

## How you'll use Voxis

In a supported conversation, type `/voxis read this for me` to hear the previous completed assistant reply in full. Voxis will preserve the original wording, including code, errors, and questions. It won't summarize the response.

To write a prompt, use `/voxis listen` or a push-to-talk shortcut. Speak, review the transcript, then send it yourself. Voxis won't rewrite your words or submit the prompt. If it can't verify the destination, the transcript will stay in a preview for you to copy.

### Planned commands

| Command | Action |
| --- | --- |
| `/voxis read this for me` | Read the previous reply on demand. |
| `/voxis listen` | Start dictation with a visible recording indicator. |
| `/voxis start` | Automatically read new replies in the current session. |
| `/voxis stop` | Stop the current reading. |
| `/voxis off` | Stop playback and recording, clear queued speech, and disable automatic reading for the session. |

## Agent support

Codex CLI and ChatGPT Web are the first integration targets. Neither has been verified yet. Command support, access to completed replies, and prompt insertion will be tested separately for each agent. Where direct integration is unavailable, the tray app will offer on-demand reading of copied text and a transcript preview.

## Local processing and privacy

- Windows SAPI will read text aloud. Faster Whisper will transcribe speech locally after a one-time model download.
- Voxis won't require cloud hosting or paid speech APIs. Connected agents may still need internet access.
- Microphone capture and automatic reading will be off by default.
- The app will keep the last reply in memory for replay and clear it on lock or exit. It won't log replies, recordings, or transcripts.

## Roadmap

1. Build and test offline speech playback.
2. Add microphone controls and editable dictation.
3. Expose voice actions through a local Model Context Protocol (MCP) server.
4. Connect agents and insert drafts into verified prompt fields.
5. Package and test the Windows app.

See [IMPLEMENTATION.md](IMPLEMENTATION.md) for the current scope, task checklists, and acceptance tests. It supersedes the [original plan](PLAN%20%281%29.md) on summarization and microphone support.
