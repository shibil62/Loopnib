"""Translate clip-local keyframes into a per-sample FFmpeg gain envelope."""

from model import ease


def gain_filter(d, fps, offset):
    keys = d["keys"].get("volume", [])
    if not keys:
        return f"volume={d['volume'] / 100}"

    # Source frame at sample n. Playback may begin inside a trimmed segment.
    x = f"({int(offset)}+n*{int(fps)}/s)"
    pieces = [(keys[0][0], str(float(keys[0][1])))]
    for left, right in zip(keys, keys[1:]):
        a, v, curve, handles = left
        b, w = right[:2]
        if b <= offset:
            continue
        if curve == "Hold" or v == w:
            pieces.append((b, str(float(v))))
            continue
        # Piecewise interpolation keeps Bézier inversion off the audio thread.
        steps = 1 if curve == "Linear" else 128
        y = v
        for i in range(steps):
            lo = a + (b - a) * i / steps
            hi = a + (b - a) * (i + 1) / steps
            z = (
                w
                if i + 1 == steps
                else v + (w - v) * ease((i + 1) / steps, curve, handles)
            )
            if hi > offset:
                pieces.append(
                    (hi, f"({float(y)}+({x}-({lo}))*({(z - y) / (hi - lo)}))")
                )
            y = z
    pieces.append((None, str(float(keys[-1][1]))))

    def tree(lo, hi):
        if hi - lo == 1:
            return pieces[lo][1]
        mid = (lo + hi) // 2
        return f"if(lt({x},{pieces[mid - 1][0]}),{tree(lo, mid)},{tree(mid, hi)})"

    # Normalize layout before aeval, including mono AAC from cameras.
    return f"aformat=channel_layouts=stereo,aeval='val(ch)*clip({tree(0, len(pieces))},0,400)/100':c=same"
