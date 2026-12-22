from app.playback import Reply


SAMPLE = (
    "Voxis is using an offline Windows voice. "
    "You can stop this reading at any time and replay it from the beginning. "
    "Two tests failed because the database was unavailable. Should I retry?"
)


def events():
    for state in ("partial", "final", "final"):
        yield Reply("demo", "local", "1", "assistant", state,
                    SAMPLE[:20] if state == "partial" else SAMPLE)
