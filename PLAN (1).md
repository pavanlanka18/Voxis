# Universal AI Voice Companion

**Goal** — Type a prompt in your usual coding tool, keep working, and hear the important parts of the finished reply once. One Windows tray app handles speech for every connected agent.

**First demo** — Send a prompt in ChatGPT Web, then one in Codex CLI. Hear both replies through the same voice without copying either. Stop or replay either from the tray. These are proposed integration targets. Verify each against the installed version before claiming support.

## What the user hears

An agent returns a long explanation, a code block and a test report. In Brief mode the companion reads the relevant sentences aloud.

> I added the login endpoint. Two tests failed because the database was unavailable. Should I retry?

Keep failures, uncertainty and questions intact. Never infer that a task succeeded. Full mode reads all cleaned prose. Manual mode reads copied text only when the user presses a shortcut.

## Design

Use Python, PySide6 for tray controls, an installed offline Windows voice through SAPI, a Markdown parser and pytest. Start without paid APIs, an LLM, a GPU or a microphone.

| Component | Responsibility |
|---|---|
| Source adapter | Identify new, completed assistant replies in one approved app or tab |
| Event router | Validate source and session, discard duplicates and order concurrent replies |
| Text filter | Remove code, logs and sensitive strings, then select sentences |
| Speech worker | Play one reply at a time without blocking the interface |
| Tray menu | Show connected sources, playback state, mute, stop, replay, speed and voice |

Every adapter emits the same event. Keep app-specific logic outside the speech worker.

```json
{"source":"demo","session":"project-a","message_id":"42","role":"assistant","state":"final","text":"Two tests failed. Should I retry?"}
```

Only accept final assistant events. Deduplicate by source, session and message ID. Two distinct replies with identical text must both play. On connection, mark existing messages as seen. If completion or authorship is unclear, stay silent and show manual mode.

## Build in order

### 1. Prove the speech loop

- [ ] Create a Python virtual environment, initialize Git and add app, adapters and tests directories.
- [ ] Implement the event model and a fake adapter that sends a saved sample reply.
- [ ] Run speech in a dedicated worker. Add play, stop and replay before building settings.
- [ ] Add a tray action to speak copied text on demand. Never poll clipboard history.

**Pass when** the sample plays offline, Stop interrupts mid-sentence and Replay starts again. A repeated event stays silent.

### 2. Make replies easy to listen to

- [ ] Parse Markdown into blocks. Skip fenced code, diffs, raw URLs, tables and terminal output. Preserve short technical names in prose.
- [ ] In Brief mode, select the opening result, explicit failures or warnings and the final question. Use original sentences. Aim for 60 words and flag omitted detail.
- [ ] If only code remains, say “Code is ready to review.” If a credential is suspected, suppress playback and show a private warning.
- [ ] Add pause, resume, speed, voice selection and configurable shortcuts. Mute clears the queue and discards new arrivals until unmuted.

**Pass when** a long reply containing a late failure still announces the failure. No command or secret from the test set is spoken.

### 3. Connect two different agents

- [ ] **ChatGPT Web** — Prototype a browser extension scoped to an explicitly enabled tab. Inspect how the page identifies assistant messages and completion. Send approved events through a browser native messaging host to the tray app.
- [ ] **Codex CLI** — Check the installed CLI for structured final-response events or a supported completion hook. Build an opt-in wrapper for sessions started through the companion if needed. Keep normal terminal output visible.
- [ ] Test each source with streaming, regeneration, cancellation, reload and reconnect. Never decide a message is finished solely because text stopped changing.
- [ ] Announce the source when multiple agents are active. Queue by completion time, with a Skip control.

**Pass when** ten completed replies per source play exactly once, including two simultaneous sessions. Old messages, prompts, tool calls and canceled responses stay silent. If a source lacks reliable signals, label it manual-only and document the blocker.

### 4. Expand and ship

- [ ] Evaluate Claude Code, Cursor and Antigravity separately. Prefer supported events or extensions. Explore Windows accessibility only for explicitly selected windows. Keep the manual shortcut available everywhere text can be copied.
- [ ] Record app version, capture method, known limits and test results for each integration. Recheck after app updates.
- [ ] Package the tray app with PyInstaller. Document browser host registration, CLI setup, optional launch at sign-in and clean removal.
- [ ] Test on a clean Windows 11 account with no Python installation. Disconnect the network and verify local speech using fixtures.

## Privacy and release checks

- Start with automatic capture disabled. Show which sources are active and provide a global silence shortcut.
- Store settings only. Keep the last cleaned reply in memory for replay and clear it on lock or exit. Do not log message bodies or send them to another service.
- Treat incoming text as data. Never run commands or approve agent actions. Restrict local communication to the current user and trusted extension.
- Measure time from final event to first audio with an idle queue. Target under two seconds in at least 19 of 20 local trials. Record missed, duplicate and unwanted readings separately.

## First coding task

Build phase 1 only. Feed the worker three events in order — a partial reply, its final version and a duplicate final event. Verify that the speaker receives exactly one request. Then test the same controls with a real Windows voice.
