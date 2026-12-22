# Voxis implementation plan

Voxis is a Windows tray app that reads an agent's response aloud and turns speech into an editable prompt. One local voice engine serves all connected agents.

This plan replaces the Brief mode and microphone exclusions in `PLAN (1).md`. Read the full response in order. Do not summarize, paraphrase, select highlights, or refine dictated prompts. No hosted Voxis service, paid speech API, or LLM is required. Agents may still need internet access.

Start with Phase 1. Before moving on, run the [test checklist](TEST.md) for the current phase and all earlier phases. All integrations below are proposed until tested against an installed version.

## Phase 1 — Prove offline playback

Initial setup and seven tests passed on Windows. Rerun the expanded suite and verify live playback before Phase 2.

- [ ] Verify the draggable floating bar, collapse, hide, restore, pause, resume, stop, and replay during live speech.
- [ ] With another window focused, verify Ctrl+Alt+S (stop), Ctrl+Alt+R (replay), and Ctrl+Alt+V (read clipboard). Check that Exit releases the shortcuts.

- [ ] Set up Python, a virtual environment, PySide6, pytest, and directories for the app, adapters, and tests.
- [x] Define reply events with source, session, message ID, role, state, and text. Create a fake adapter and a recording test speaker.
- [ ] Accept only completed assistant replies. Deduplicate automatic events by source, session, and message ID. Allow explicit replay.
- [ ] Run Windows SAPI on a dedicated worker. Add tray controls for Play, Stop, Replay, and reading copied text on demand. Never monitor clipboard history.
- [ ] Preserve all content, including code, errors, and questions. If a suspected credential is detected, block the entire reading and show a private warning.

**Pass when** a partial reply, its final version, and a duplicate final produce exactly one speech request containing the full final text. Two distinct IDs with identical text produce two requests. With the network disconnected, verify that Stop interrupts a real Windows voice and Replay starts from the beginning.

## Phase 2 — Dictate a local draft

Prototype implemented at the user's request while Phase 1 live checks remain open. Verify both phases using [TEST.md](TEST.md) before marking them complete.

- [ ] Verify direct typing with Ctrl+Space in Windows Terminal and an editable field. Check focus-change fallback, optional preview, cancellation, and no automatic submission. Agent-specific validation remains in Phase 4.

- [ ] Add an explicit microphone control and push-to-talk shortcut. Show when recording is active and provide Cancel.
- [ ] Download a Faster Whisper model once and run transcription locally on CPU. Explain missing model or microphone access errors in the tray.
- [ ] Show the transcript in an editable preview. Allow copying or discarding it. Keep recordings temporary and release the microphone when recording ends.
- [ ] Keep the microphone off by default. Defer always-listening wake words.

**Pass when** a user can dictate offline, review the unmodified transcript, and cancel without inserting or sending text. Verify that denied microphone access leaves playback usable.

## Phase 3 — Let agents invoke Voxis

- [x] Build a local MCP server using standard input and output. Connect it to the running tray app through a Windows named pipe restricted to the current user.
- [x] Expose actions to read, stop, start dictation, enable automatic reading for a session, and turn Voxis off. Treat reply text as data and never execute it.
- [x] Test with a local client. Keep sessions separate and report unavailable actions clearly. MCP alone does not provide chat history, slash commands, or access to an input box.
- [ ] Verify access denial from another Windows account and test live tray actions. See [setup and tool names](README.md#connect-codex-cli-to-voxis).

| Requested command | Expected behavior where supported |
| --- | --- |
| `/voxis read this for me` | Read the preceding completed assistant reply in the current conversation, even if already read. |
| `/voxis listen` | Start visible dictation after microphone opt-in. |
| `/voxis start` | Read new completed replies in this session until disabled. |
| `/voxis stop` | Interrupt playback immediately. |
| `/voxis off` | Stop playback and recording, clear queued speech, and disable automatic reading for this session. |

**Pass when** the test client can invoke every action and two sessions cannot read each other's replies. Missing or ambiguous reply references must produce no speech.

## Phase 4 — Connect real agents and insert prompts

- [ ] 4.3.1 Verify live dictation on physical Windows inputs with Ctrl+Space and hands-free recording. Synthetic SAPI audio and simulated typing have separate tests.

- [x] 4.3 Implement opt-in Codex monitoring via thread/turns/list, final-answer filtering, deduplication, tray controls and Skip. Tested with Codex CLI 0.179.0 on Windows. Two-session fixtures are separate from the live ten-reply acceptance test.

- [x] 4.2 Install and discover the Codex CLI Voxis skill, resolve the current thread's previous final answer on demand, and map controls to MCP. Use `$voxis` in Codex CLI. Natural-language selection and audible playback need interactive verification.

- [x] 4.1 Register Voxis in Codex CLI and verify an explicit reply and read request through the live tray connection. Tested on Windows with Codex CLI 0.179.0 using `tools/check_codex.py`. The tray acknowledged the queue request. Audible output and automatic capture require separate checks.

- [ ] Start with Codex CLI. Check the installed version for skills, commands, completion events, and input editing support. Test a natural request such as “Call Voxis to read this” where tool invocation is supported.
- [ ] Add ChatGPT Web through an extension restricted to an explicitly enabled tab and a trusted native messaging host. Verify how the page identifies authorship and completion.
- [ ] Resolve the original reply directly from the approved source. Never ask a model to reconstruct it. If reliable access is unavailable, offer manual reading of copied text.
- [ ] Capture the intended prompt field before dictation. Insert at the cursor only if the destination is still verified. Preserve existing text. Otherwise keep the transcript in preview for manual copying. Never press Send or Enter.
- [ ] For automatic reading, ignore preexisting history on connection, queue replies by completion time, and provide Skip. Never infer completion from a pause in streaming.
- [ ] Record each agent's version, supported commands, capture method, insertion behavior, and limitations. Evaluate Claude Code, Cursor, and Antigravity individually after the first two.

**Pass when** each supported automatic source reads ten completed replies exactly once, including concurrent sessions. Test reload, reconnect, regeneration, cancellation, and streaming. Prompts, tool calls, and old replies stay silent. Verify that switching windows during dictation cannot send text to the wrong app. Mark unsupported features as manual-only.

## Phase 5 — Package and verify the Windows app

- [ ] Add pause, resume, speed, voice selection, configurable shortcuts, active source indicators, and global mute. Mute clears the queue and discards arrivals until unmuted.
- [ ] Persist settings only. Keep the last reply for replay in memory and clear it on lock or exit. Never log message bodies, audio, or transcripts.
- [ ] Package with PyInstaller. Document model installation, agent setup, browser host registration, optional launch at sign-in, and clean removal.
- [ ] Test on a clean Windows 11 account without Python. After model setup, disconnect the network and verify playback and dictation with local fixtures.

**Pass when** installation and removal work, automatic capture and recording default to off, and idle playback begins within two seconds in at least 19 of 20 local trials. Record missed, duplicate, and unwanted readings separately.
