# Voxis

Voxis is a planned Windows tray app for listening to AI replies and dictating prompts. The goal is to use one local voice engine across multiple AI tools while you work.

**Project status — Planning.** This repository contains the design and implementation plan. There is no runnable app or installer yet. The first milestone is offline speech playback with Stop and Replay.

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
