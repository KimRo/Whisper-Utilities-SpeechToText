"""Tell a separate-channel recording apart from ordinary stereo audio.

record_meeting.py --separate-channels puts two different sources in one stereo file
(microphone left, system audio right). Most other stereo files (e.g. an MP4 from a meeting
app) carry the same sound on both channels; treating those as microphone + system audio
would transcribe everything twice.
"""

SAME_SIGNAL_CORRELATION = 0.95   # channels correlating at least this much are one source
_BLOCK = 1_000_000               # samples per step, to limit the temporary float64 copies


def same_signal(left, right) -> bool:
    """True when both channels carry essentially the same sound (volume may differ)."""
    import numpy as np

    lr = ll = rr = 0.0
    for i in range(0, len(left), _BLOCK):
        a = left[i:i + _BLOCK].astype("float64")
        b = right[i:i + _BLOCK].astype("float64")
        lr += float(np.dot(a, b))
        ll += float(np.dot(a, a))
        rr += float(np.dot(b, b))
    if ll == 0.0 or rr == 0.0:       # a silent channel is not a copy of the other one
        return False
    return lr / (ll * rr) ** 0.5 >= SAME_SIGNAL_CORRELATION
