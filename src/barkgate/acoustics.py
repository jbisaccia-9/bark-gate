"""Pure-Python acoustic DSP feature extraction for canine vocalizations.

Extracts:
- Vocalization bursts (count, duration, inter-bark interval)
- Fundamental frequency (F0 mean/min/max) via normalized autocorrelation
- Intonation contour (rising / falling / flat / modulated)
- Harmonic-to-noise ratio (HNR dB) & spectral roughness
- Signal-to-noise ratio (SNR dB) & clipping ratio
- Breed/age/sex-normalized pitch z-score
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from .dog_profile import normalize_pitch_z
from .models import AcousticFeatures, DogProfile


# Human-voice filter (see analyze_wav). Adult speech sits ~85-255 Hz; laughter
# a little higher. A burst is only treated as a person if it is also below
# half of the dog's expected pitch, and harmonic like voiced speech.
HUMAN_VOICE_MAX_HZ = 300.0
HUMAN_VOICE_BASELINE_RATIO = 0.5
# 3 dB, not lower: at 0 dB a small dog's rough growl (~200 Hz) would be thrown out
# as "voice", and hiding a warning growl is worse than keeping some speech.
HUMAN_VOICE_MIN_HNR_DB = 3.0


def _read_mono_wav(wav_path: Path) -> tuple[list[float], int]:
    with wave.open(str(wav_path), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sampwidth != 2:
        raise ValueError(f"Expected 16-bit PCM WAV, got {sampwidth * 8}-bit.")

    total_ints = n_frames * channels
    ints = struct.unpack(f"<{total_ints}h", raw)
    if channels == 1:
        samples = [x / 32768.0 for x in ints]
    else:
        samples = [
            sum(ints[i : i + channels]) / (channels * 32768.0)
            for i in range(0, total_ints, channels)
        ]
    return samples, sr


def _estimate_frame_f0_and_hnr(
    frame: list[float],
    sr: int,
    fmin: float = 85.0,
    fmax: float = 2000.0,
) -> tuple[float | None, float]:
    """Estimate F0 (Hz) and HNR (dB) on one windowed audio frame via autocorrelation.

    Search range 85-2000 Hz: real toy-breed barks reach ~2 kHz (a Pomeranian
    and an angry small dog measured up to 2 kHz), so the old 1.4 kHz ceiling
    clipped them. Anything whose period lies outside the range (a whistle, a
    mains hum, broadband noise) returns None = unvoiced, never a made-up pitch.
    """
    n = len(frame)
    mean = sum(frame) / max(n, 1)
    centered = [x - mean for x in frame]
    energy = sum(x * x for x in centered)
    if energy < 1e-6:
        return None, 0.0

    min_lag = max(2, int(sr / fmax))
    max_lag = min(n // 2, int(sr / fmin))
    if max_lag <= min_lag:
        return None, 0.0

    # Compute normalized autocorrelation across plausible canine F0 lags.
    corrs: list[tuple[int, float]] = []
    for lag in range(min_lag, max_lag + 1):
        dot = 0.0
        for i in range(n - lag):
            dot += centered[i] * centered[i + lag]
        r = dot / energy
        corrs.append((lag, r))

    # Find first prominent local maximum >= 85% of global max (avoids octave subharmonic confusion).
    global_max = max(r for _, r in corrs)
    if global_max < 0.22:
        return None, 0.0

    best_lag = corrs[0][0]
    best_r = global_max
    for idx in range(1, len(corrs) - 1):
        lag, r = corrs[idx]
        if r >= corrs[idx - 1][1] and r >= corrs[idx + 1][1] and r >= 0.88 * global_max:
            best_lag = lag
            best_r = r
            break
    else:
        # No interior peak: the strongest correlation sits on the EDGE of the
        # search range. That is not a period - the true pitch (if any) lies
        # outside canine range (a whistle above 1.4 kHz, a hum below 85 Hz) or
        # the frame is noise. Reporting the edge value used to produce a fake
        # "pitch" pinned at exactly sr/min_lag (1454.5 Hz at 16 kHz), which a
        # handler's whistle, wind and panting all hit. Treat it as unvoiced.
        return None, 0.0

    # Octave check: a tone above the range ALSO repeats every 2 (or 3) of its
    # periods, so its strongest in-range peak is a sub-multiple of the true
    # pitch (a 2.6 kHz whistle reads as 1.33 kHz). If the signal correlates
    # just as well at 1/2 or 1/3 of the chosen period, and that shorter period
    # is above fmax, the real pitch is out of canine range: unvoiced.
    def _r_at(lag: int) -> float:
        if lag < 1:
            return 0.0
        return sum(centered[i] * centered[i + lag] for i in range(n - lag)) / energy

    for div in (2, 3):
        sub = best_lag / div
        if sr / sub > fmax:
            r_sub = max(_r_at(int(sub)), _r_at(int(sub) + 1))
            if r_sub >= 0.85 * best_r:
                return None, 0.0

    f0 = sr / best_lag
    r_clamped = max(0.01, min(0.995, best_r))
    hnr_db = 10.0 * math.log10(r_clamped / (1.0 - r_clamped))
    return f0, hnr_db


def analyze_wav(wav_path: Path, profile: DogProfile) -> AcousticFeatures:
    """Run acoustic DSP extraction on a 16-bit PCM WAV clip and normalize against DogProfile."""
    samples, sr = _read_mono_wav(wav_path)
    if not samples:
        raise ValueError("Audio track is empty.")

    # Compute short-time RMS energy in 20 ms hops (40 ms frames).
    frame_len = max(160, int(0.040 * sr))
    hop_len = max(80, int(0.020 * sr))
    rms_values: list[float] = []
    starts: list[int] = []
    for start in range(0, max(1, len(samples) - frame_len + 1), hop_len):
        chunk = samples[start : start + frame_len]
        rms = math.sqrt(sum(x * x for x in chunk) / len(chunk))
        rms_values.append(rms)
        starts.append(start)

    sorted_rms = sorted(rms_values)
    noise_floor = sorted_rms[max(0, int(0.20 * len(sorted_rms)))]
    peak_rms = sorted_rms[-1] if sorted_rms else 0.0

    # Adaptive threshold separates vocalization bursts from background noise.
    threshold = max(noise_floor * 2.8, peak_rms * 0.26, 0.015)
    active = [r >= threshold for r in rms_values]

    # Segment contiguous vocalization windows.
    windows_idx: list[tuple[int, int]] = []
    in_seg = False
    seg_start = 0
    for i, flag in enumerate(active):
        if flag and not in_seg:
            seg_start = i
            in_seg = True
        elif not flag and in_seg:
            if i - seg_start >= 3:  # >= 60 ms burst
                windows_idx.append((seg_start, i))
            in_seg = False
    if in_seg and len(active) - seg_start >= 3:
        windows_idx.append((seg_start, len(active)))

    # Merge tiny gaps (< 60 ms) within a single bark.
    merged: list[tuple[int, int]] = []
    for st, en in windows_idx:
        if merged and (st - merged[-1][1]) <= 2:
            merged[-1] = (merged[-1][0], en)
        else:
            merged.append((st, en))

    # SNR & clipping ratio
    active_rms = [r for r, f in zip(rms_values, active) if f]
    quiet_rms = [r for r, f in zip(rms_values, active) if not f]
    sig_rms = (sum(active_rms) / len(active_rms)) if active_rms else peak_rms
    bg_rms = (sum(quiet_rms) / len(quiet_rms)) if quiet_rms else max(noise_floor, 1e-5)
    snr_db = round(20.0 * math.log10(max(sig_rms, 1e-5) / max(bg_rms, 1e-5)), 2)
    clipping_ratio = round(
        sum(1 for x in samples if abs(x) >= 0.985) / max(len(samples), 1), 4
    )

    # Pitch, HNR and zero-crossing rate per burst, measured before deciding
    # which bursts are the dog's.
    per_burst: list[tuple[int, int, list[float], list[float], list[float]]] = []
    for st, en in merged:
        seg_f0s: list[float] = []
        seg_hnrs: list[float] = []
        seg_zcr: list[float] = []
        for fi in range(st, en):
            s0 = starts[fi]
            chunk = samples[s0 : s0 + frame_len]
            f0, hnr = _estimate_frame_f0_and_hnr(chunk, sr)
            if f0 is not None:
                seg_f0s.append(f0)
                seg_hnrs.append(hnr)
            # Zero-crossing rate correlates with spectral harshness/rasp.
            seg_zcr.append(
                sum(1 for a, b in zip(chunk, chunk[1:]) if (a >= 0) != (b >= 0)) / max(len(chunk) - 1, 1)
            )
        per_burst.append((st, en, seg_f0s, seg_hnrs, seg_zcr))

    # Human-voice filter: drop bursts that sound like a person talking or
    # laughing near the dog (owners often do). A burst is set aside only when
    # it is harmonic like speech AND its pitch is in the human speaking range
    # AND far below what THIS dog can produce. Small dogs and puppies can't
    # bark at 150-250 Hz, so a man's voice in a pug-puppy clip is easy to tell
    # apart. A large dog barks in that same range, so for large dogs the filter
    # rarely fires - it can't tell a voice from a bark there, and doesn't try.
    # Noisy bursts (growls, HNR below the threshold) are always kept.
    voice_ceiling = min(HUMAN_VOICE_MAX_HZ, HUMAN_VOICE_BASELINE_RATIO * profile.baseline_f0_hz)
    kept = []
    excluded_voice = 0
    for burst in per_burst:
        _, _, seg_f0s, seg_hnrs, _ = burst
        if len(seg_f0s) >= 3:
            median_f0 = sorted(seg_f0s)[len(seg_f0s) // 2]
            mean_hnr = sum(seg_hnrs) / len(seg_hnrs)
            if median_f0 < voice_ceiling and mean_hnr >= HUMAN_VOICE_MIN_HNR_DB:
                excluded_voice += 1
                continue
        kept.append(burst)

    windows_sec = [
        [round(starts[st] / sr, 3), round((starts[min(en, len(starts) - 1)] + frame_len) / sr, 3)]
        for st, en, *_ in kept
    ]

    # Pitch, intonation contour, HNR, and roughness across the dog's bursts.
    all_f0s: list[float] = []
    all_hnrs: list[float] = []
    contour_slopes: list[float] = []
    zcr_vals: list[float] = []
    for _, _, seg_f0s, seg_hnrs, seg_zcr in kept:
        all_f0s.extend(seg_f0s)
        all_hnrs.extend(seg_hnrs)
        zcr_vals.extend(seg_zcr)
        if len(seg_f0s) >= 3:
            third = max(1, len(seg_f0s) // 3)
            head_f0 = sum(seg_f0s[:third]) / third
            tail_f0 = sum(seg_f0s[-third:]) / third
            contour_slopes.append((tail_f0 - head_f0) / max(head_f0, 1.0))

    if all_f0s:
        f0_mean = round(sum(all_f0s) / len(all_f0s), 1)
        f0_min = round(min(all_f0s), 1)
        f0_max = round(max(all_f0s), 1)
    else:
        f0_mean = 0.0
        f0_min = 0.0
        f0_max = 0.0

    hnr_mean = round(sum(all_hnrs) / len(all_hnrs), 2) if all_hnrs else 0.0
    # Convert HNR into roughness 0.0 (pure tonal) .. 1.0 (harsh noisy growl/bark)
    roughness = round(max(0.0, min(1.0, (14.0 - hnr_mean) / 18.0)), 3)

    if contour_slopes:
        avg_slope = sum(contour_slopes) / len(contour_slopes)
        spread = (f0_max - f0_min) / max(f0_mean, 1.0)
        if avg_slope >= 0.08:
            contour = "rising"
        elif avg_slope <= -0.08:
            contour = "falling"
        elif spread >= 0.35:
            contour = "modulated"
        else:
            contour = "flat"
    else:
        contour = "flat"

    bark_count = len(windows_sec)
    mean_dur = (
        round(sum(w[1] - w[0] for w in windows_sec) / bark_count, 3)
        if bark_count
        else 0.0
    )
    if bark_count >= 2:
        gaps = [windows_sec[i + 1][0] - windows_sec[i][1] for i in range(bark_count - 1)]
        ibi = round(sum(gaps) / len(gaps), 3)
    else:
        ibi = 0.0

    pitch_z = normalize_pitch_z(f0_mean, profile) if f0_mean > 0 else 0.0

    return AcousticFeatures(
        f0_mean_hz=f0_mean,
        f0_min_hz=f0_min,
        f0_max_hz=f0_max,
        intonation_contour=contour,
        hnr_db=hnr_mean,
        spectral_roughness=roughness,
        bark_count=bark_count,
        mean_bark_duration_sec=mean_dur,
        inter_bark_interval_sec=ibi,
        snr_db=snr_db,
        clipping_ratio=clipping_ratio,
        vocalization_windows=windows_sec,
        baseline_f0_hz=profile.baseline_f0_hz,
        normalized_pitch_z=pitch_z,
        normalization_applied=True,
        excluded_voice_bursts=excluded_voice,
    )
