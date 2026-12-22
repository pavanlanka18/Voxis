# Voxis test checklist

Use this checklist with [IMPLEMENTATION.md](IMPLEMENTATION.md). For each build, run the automated suite and the checks for **every phase up to and including the current one**. For example, Phase 3 requires Phases 1, 2, and 3. Later sections describe planned behavior.

## Run a test cycle

1. Copy the run record below. Start every applicable case as **Not run**. Use a fresh copy of the checklists per cycle so previous results never count toward a new build.
2. Exit any running Voxis instance. From the project root in Windows PowerShell, run the commands below. On first setup or after dependency changes, run `.\setup.ps1` first. It installs dependencies and runs pytest.
3. Tick a case only when every expected result matches. Record failures and blockers by ID. Use **N/A** only for genuinely inapplicable cases, with a reason. Missing required hardware or permissions means **Blocked**.
4. For each defect, add a regression case if needed, fix it, and rerun the failed case and related checks. Complete the phase only when the suite and all required cases pass. Record remaining limitations in the implementation plan.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m app --demo
```

Use `.\.venv\Scripts\python.exe -m app` for a silent start. Exit from the tray before relaunching. The current automated tests cover reply filtering, the worker, and controls using test doubles. They cannot confirm audible playback or system-wide shortcut behavior.

### Reusable run record

```text
Date / tester / build or commit / highest phase:
Windows version / Python or packaged build / voice / audio device:
Model / agent versions / source and session labels if relevant:
Automated results (passed, failed, skipped):
Passed case IDs or ranges:
Failed / blocked / not run / N/A IDs and reasons:
Defect ID / steps / expected / actual / fix / retest result:
Missed readings / duplicate readings / unwanted readings:
Phase decision (pass or pending):
```

Use synthetic inputs only. Keep actual credentials, private text, transcripts, and audio out of reports. For the Stop tests, use **Play sample** or copy the following paragraph and select **Read copied text**.

> Starting the playback check. The first section is complete. The second section is still running. Two tests failed because the database was unavailable. Should I retry? End of playback check.

## Phase 1 — Offline speech and controls

- [ ] **P1-LAUNCH** Install the shortcut listener, exit Voxis and hold Ctrl+Space until recording starts. Release early in a separate trial and verify the mic stays closed. Open Voxis twice via `$voxis` and verify one tray icon, no recording and no automatic reading. Repeat after Windows sign-in. Removing the shortcut should stop the listener.

### Startup and content

- [ ] **P1-01** Run the full suite. All collected tests pass. Review any skips against this phase.
- [ ] **P1-02** Launch without the demo. One tray icon appears. There is no speech or floating bar. Replay reports that nothing is available.
- [ ] **P1-03** Disconnect the network after setup and launch the demo. The partial, final, and duplicate events produce one complete audible reading. The bar appears, then hides at the end.
- [ ] **P1-04** Check `tests/test_playback.py`. Repeated final IDs are silent, distinct IDs with identical text both play, and different sources or sessions stay independent. Partial, cancelled, user, tool, and unidentified events stay silent.
- [ ] **P1-05** Copy the paragraph above. Wait, then invoke Read copied text. Nothing plays before the action. The opening, failure, question, and ending are heard in order.
- [ ] **P1-06** Check the verbatim test with code, line breaks, and a question. The exact original text reaches the speaker. Pronunciation of symbols depends on the voice.
- [ ] **P1-07** Try whitespace and then the synthetic string `Intro. password=example. End.` after a safe reading. Neither plays, the warning reveals no input, and Replay still reads the safe text.
- [ ] **P1-08** Start with no usable audio output in a test environment. Attempt playback. An error is visible and the tray still allows Exit. Restore audio and relaunch to check recovery.

### Stop and replay regression checks

For each Stop check, listen for continuing speech and watch the bar. Stop should interrupt the current reading, clear waiting readings, and hide the bar once playback ends. Wait several seconds to catch unexpected restarts.

- [ ] **P1-09** Click **■ Stop** mid-sentence on the expanded bar. Speech cuts off before the ending. The tray reports Stopped.
- [ ] **P1-10** Collapse the bar and click **■ Stop** while speaking. The same stop behavior works in compact mode.
- [ ] **P1-11** Pause, wait, then press **■ Stop**. No fragment resumes. Start a fresh sample. It plays normally without needing Resume.
- [ ] **P1-12** While the paragraph plays, queue Play sample twice, then press Stop. Neither queued sample starts. A new request still plays once.
- [ ] **P1-13** Repeat Stop rapidly using the tray and Ctrl+Alt+S, including while idle. No crash, stuck bar, or unexpected speech. Replay after Stop starts at the beginning.
- [ ] **P1-14** Press Replay during speech, during pause, and after natural completion in separate trials. Each restarts the last requested text once, without overlapping voices.
- [ ] **P1-15** Check `tests/test_worker.py` with delayed completion. Stopped is reported only after the voice confirms silence. A later request plays without stale queued text.

### Widget, shortcuts, and shutdown

- [ ] **P1-16** Pause mid-sentence and resume using the bar. Repeat through the tray. Audio continues from the paused position and the button label tracks the state.
- [ ] **P1-17** Type in another app when playback starts. The bar stays above the app without stealing typing focus. Drag by the waveform, collapse, and expand. Controls remain reachable.
- [ ] **P1-18** Click × during playback. Speech continues. Restore via Show playback controls. Hide again and start a new reading after completion. The bar returns automatically.
- [ ] **P1-19** Focus another app. Use Ctrl+Alt+V with safe copied text, Ctrl+Alt+S mid-reading, then Ctrl+Alt+R. The text plays, stops, and restarts without typing into the other app.
- [ ] **P1-20** Check `tests/test_controls.py` for a failed shortcut registration. The conflict is identified, working shortcuts still dispatch, and registered keys are released on close.
- [ ] **P1-21** Exit during playback and repeat while paused. Speech, bar, and tray icon disappear. Relaunch and confirm shortcuts register again.

- [ ] **P1-22** Launch from PowerShell and press Ctrl+C in that same tab with no selection. Repeat while speaking. Check that PowerShell returns, the tray icon disappears, and a fresh launch can register all shortcuts.

## Phase 2 — Local dictation

Exit running instances, rerun setup, and use the [dictation instructions](README.md#try-local-dictation). Test P2-01 before downloading the model on a fresh installation. Use Ctrl+Space for push-to-talk.

- [ ] **P2-01** Start without a model. Dictation explains how to obtain it. Playback remains usable.
- [ ] **P2-02** Install the model, disconnect the network, and dictate “Create a folder named blue river” on CPU. An editable transcript appears without intentional rewriting or sending.
- [ ] **P2-03** Start idle, then test both the microphone button and push-to-talk. The mic is initially off, the recording indicator tracks capture, and stopping or releasing the key releases the mic.
- [ ] **P2-04** In preview mode cancel during recording and discard a finished preview. Neither action inserts, sends, or copies text. No recording remains on disk.
- [ ] **P2-05** Edit a preview, copy it, and paste into a scratch document. The edited text matches exactly. The original transcript was never auto-submitted.
- [ ] **P2-06** Deny microphone permission or disconnect the device. A useful error appears, recording ends, and Play sample still works.
- [ ] **P2-07** Record silence, then make two separate short recordings. No stale draft is reused and the microphone is released between attempts.
- [ ] **P2-08** Start recording from the playback bar while speech is active. Playback stops. Leave capture running for two minutes. The mic releases automatically and the app processes the recording.
- [ ] **P2-09** Cancel during transcription, then wait for the original job to finish. No preview reappears. Start a new recording and check that only its result appears.
- [ ] **P2-10** In a separate idle Windows Terminal tab, hold Ctrl+Space, dictate a harmless phrase, then release both keys. Verify live words before release, final words once on release, no stuck Ctrl, no Enter, no clipboard change and no preview. Repeat in an editable desktop field.
- [ ] **P2-11** Change windows during capture, then return. Repeat during transcription. Expect preview only and no text in either window.
- [ ] **P2-12** Disable direct mode in the tray and repeat the shortcut. Only the preview opens. Repeat with direct mode enabled in a password-marked test field using synthetic speech.

## Phase 3 — Local agent commands

Use the local MCP test client with two sessions containing distinct synthetic replies. Test the actions directly before testing agent-specific syntax.

Run `.\.venv\Scripts\python.exe -m pytest -v tests/test_mcp.py` for the isolated bridge and session tests. For manual checks use the [MCP tool names](README.md#connect-codex-cli-to-voxis) corresponding to the planned commands below. Supply synthetic final replies with `voxis_reply`. Test two Windows accounts separately for P3-01.

- [ ] **P3-01** Connect through standard input/output and the current user's named pipe. A valid local client works. A different Windows account cannot access the pipe.
- [ ] **P3-02** Invoke `/voxis read this for me` twice. Each explicit request reads the preceding completed reply once in full, even if already heard.
- [ ] **P3-03** Request a missing, ambiguous, or other session's reply. Each produces no speech and exposes no other conversation.
- [ ] **P3-04** Invoke `/voxis listen` before and after microphone opt-in. Only the approved attempt starts visible dictation. Cancel releases the mic.
- [ ] **P3-04a** Invoke `$voxis listen`, speak for ten seconds and click ■. Verify progressive insertion without Enter. On a focus change only pending words should go to preview. Test Escape or × separately. Earlier text must remain and no further words should appear.
- [ ] **P3-05** Invoke `/voxis start` in session A. Only new completed replies from A play. Session B stays silent.
- [ ] **P3-06** Invoke `/voxis stop` mid-reading. Speech stops. A later eligible reply still plays while automatic reading is enabled.
- [ ] **P3-07** Test `/voxis off` during queued speech and separately during recording. Speech and capture stop, the queue clears, and new replies stay silent until re-enabled.
- [ ] **P3-08** Supply a reply containing the literal text `/voxis listen`. It is treated as text and cannot start recording or trigger actions.
- [ ] **P3-09** Stop the tray app, then request playback. The client reports unavailability without hanging. Reconnect after restart and verify a new request succeeds.

## Phase 4 — Real agent integrations

- [ ] **P4-EXIT** Run `$voxis exit` with the tray open. Check that the tray closes. Run `$voxis terminate` again and verify it stays closed. Reopen with Ctrl+Space or `$voxis` and confirm agent microphone access defaults to off.

- [ ] **P4-AUTO** In thread A run `$voxis start`. Check the active count. Only subsequent completed replies should play. Leave B off, then enable B. Use ten replies per thread, including repeated text with distinct IDs. Test Skip, Stop, cancellation, off in A, then disable all from the tray. Check no previous history plays after re-enabling.

- [ ] **P4-CLI** Install the skill, open a fresh Codex CLI session and confirm Voxis in `/skills`. Ask for a unique short sentence, then enter `$voxis read this for me`. Verify that only that sentence plays once. Repeat with a fresh sentence and a natural request. Verify listen with permission disabled and enabled. Test stop during speech and off during recording. Start should read only future explicitly supplied replies.

- [ ] **P4-00** With the tray running and Voxis registered in Codex, run `.\.venv\Scripts\python.exe tools\check_codex.py`. Verify the empty-session response, reply acceptance, and Queued response. Confirm the synthetic sentence is heard exactly once.

Repeat for each agent and version, beginning with Codex CLI and ChatGPT Web. Record capture method, supported commands, insertion support, and limitations separately. Label unreliable integrations **manual-only** and test their fallback.

- [ ] **P4-01** Open two tabs or sessions and enable one. Only the explicitly enabled source contributes events. Existing history and unapproved tabs stay silent.
- [ ] **P4-02** Try each supported Phase 3 command and a natural request such as “Call Voxis to read this”. Compare the spoken input with the original reply. Unsupported actions report their limitation.
- [ ] **P4-03** Generate ten numbered completed replies per automatic source across two concurrent sessions. Include identical text under distinct IDs. Count exactly ten readings per source, in completion order, without overlap.
- [ ] **P4-04** Pause a stream, continue, then finish. Only the final event plays. Cancel a second stream. No cancelled text, tool output, or prompt plays.
- [ ] **P4-05** Regenerate, reload, disconnect, and reconnect. A newly completed regeneration plays once. Old or repeated events never replay.
- [ ] **P4-06** Queue three readings and press Skip during the first. The second and third play in order.
- [ ] **P4-07** Dictate with the cursor between two words in a verified draft. Only the intended insertion changes. Surrounding text remains intact and nothing is submitted.
- [ ] **P4-08** Switch windows, change tabs, or close the target during dictation in separate trials. No text enters an unverified field. The draft remains available for review.
- [ ] **P4-09** Disable reliable reply access or test a manual-only agent. Automatic reading stays silent. Explicit clipboard reading and copying a preview still work.
- [ ] **P4-10** Verify the browser host accepts the trusted extension only. Disable tab access and confirm new replies from that tab stay silent.

## Phase 5 — Packaging and release

- [ ] **P5-01** Install on a clean Windows 11 account without Python. Launch successfully. Automatic capture and recording are off. Active source indicators match enabled sources.
- [ ] **P5-02** Change voice, speed, and shortcuts. Restart. Settings persist, the new bindings work, and old bindings are released.
- [ ] **P5-03** Mute during queued playback and send more replies while muted. Silence is immediate. Unmute starts no backlog. A new eligible reply plays.
- [ ] **P5-04** Read a unique synthetic phrase, lock and unlock Windows, then try Replay. Repeat after exiting and relaunching. The previous reply is unavailable both times.
- [ ] **P5-05** Inspect application logs, settings, and temporary files after playback and dictation. No message bodies, recordings, or transcripts remain.
- [ ] **P5-06** After model setup, disconnect the network. Repeat playback and dictation with local fixtures in the packaged app.
- [ ] **P5-07** Run 20 local trials with an idle queue. Record elapsed time from each final event to first audio. At least 19 must be under 2 seconds. Count missed, duplicate, and unwanted readings separately.
- [ ] **P5-08** Follow the setup guide for browser registration, CLI connection, and optional launch at sign-in. Sign in again. Only the configured startup behavior occurs.
- [ ] **P5-09** Uninstall, then sign in again. No Voxis process, startup item, browser host registration, or reserved shortcut remains.
