"""Multimodal canine intent inference and calibrated confidence-range engine.

Combines normalized acoustics, DogFACS visual cues, and breed/age/sex priors to
produce:
- Primary intent + runner-up candidate intents
- Concrete evidence citations tracing directly to observed signals
- Calibrated point estimate + [low%, high%] confidence interval capped at 85%
"""

from __future__ import annotations

from typing import Any

from .models import (
    AcousticFeatures,
    CANONICAL_INTENTS,
    ConfidenceEstimate,
    DogProfile,
    VisualCues,
    WELFARE_SENSITIVE_INTENTS,
)

EPISTEMIC_CAP_PCT = 85.0
MIN_CONFIDENCE_PCT = 10.0

# Caps applied when the evidence is internally inconsistent (see infer_intent_and_confidence).
PARTIAL_AGREEMENT_CAP_PCT = 72.0   # audio & vision favour different (if related) intents
UNRESOLVED_WELFARE_CAP_PCT = 60.0  # a pain/fear/guarding cue is visible but the verdict ignores it
ALERT_MAX_GAP_SEC = 0.40           # harsh barking only counts as an alarm volley if this rapid
# Below this SNR the audio can't establish that a dog is vocalizing at all
# (wind, rain and music soundtracks all measured 5-6.5 dB; every real bark
# clip so far was >= 10 dB). Video can show a dog, but not what it is saying,
# so no amount of visual evidence may turn such a clip into an intent claim.
NOISY_AUDIO_SNR_DB = 8.0
# Barks are short (~0.1-0.3 s). A call at least this long is a whine, moan or
# howl, not a bark - so bark rules must not fire on it.
LONG_CALL_SEC = 0.40
NO_CLAIM_CAP_PCT = 37.0            # just under the 38% uncertain_inconclusive cutoff

# Visual play override. Play growls and warning growls sound nearly alike (low,
# harsh, noisy), so audio alone reads a play fight as territorial. Body language
# is what tells them apart. When the video shows dogs play-wrestling and NOTHING
# threatening, play wins over a growl-like audio reading - at capped confidence.
# Deliberately narrow: a play BOW over a harsh bark stays an audio/visual
# conflict (seed scenario 06) - that dog may be conflicted, not playing.
GROWL_LIKE_AUDIO_INTENTS = frozenset({"territorial_alert", "resource_guarding"})
THREAT_VISUAL_CUES: dict[str, frozenset[str]] = {
    "eyes_brow": frozenset({"hard_stare", "whale_eye", "squinting_pain"}),
    "mouth_muzzle": frozenset({"tense_closed", "lip_curl_snarl"}),
    "posture": frozenset({"stiff_forward", "crouched_back", "hunched_guarding"}),
    "tail": frozenset({"high_stiff", "tucked_low"}),
    "ears": frozenset({"pinned_back"}),
}


def clear_visual_play(vis: VisualCues) -> bool:
    """True when the video shows play-wrestling and no threat/welfare cue at all."""
    if any(getattr(vis, ch) in bad for ch, bad in THREAT_VISUAL_CUES.items()):
        return False
    return vis.posture == "play_wrestle"

# Calm-body override. A dog whining AT someone for food or a door sounds much
# like a dog crying from distress: long, tonal, high calls a second or so apart.
# Audio alone can't tell them apart; the body can. A wagging, loose,
# soft-mouthed dog with no stress cue is asking for something
# (attention_demand), not distressed. Deliberately narrow, because hiding real
# distress is the costly mistake: tail, mouth AND posture must all be visible
# and all relaxed, and any stress cue (pinned ears, worried brow, lip lick,
# tucked tail, ...) cancels it.
CALM_TAIL = frozenset({"loose_wag"})
CALM_MOUTH = frozenset({"relaxed_open", "play_grin"})
CALM_POSTURE = frozenset({"neutral_loose", "play_bow"})
STRESS_VISUAL_CUES: dict[str, frozenset[str]] = {
    "ears": frozenset({"pinned_back"}),
    "eyes_brow": frozenset({"inner_brow_raise", "whale_eye", "squinting_pain", "hard_stare"}),
}


def clear_visual_calm(vis: VisualCues) -> bool:
    """True when tail, mouth and posture are all visibly relaxed and no stress/threat cue shows."""
    for cues in (THREAT_VISUAL_CUES, STRESS_VISUAL_CUES):
        if any(getattr(vis, ch) in bad for ch, bad in cues.items()):
            return False
    return vis.tail in CALM_TAIL and vis.mouth_muzzle in CALM_MOUTH and vis.posture in CALM_POSTURE


# Individual visual cues that, on their own, warrant a calm welfare check -
# mapped to the welfare intent whose note fits them. A single pain squint must
# never vanish just because other cues outvoted it in the ranking.
WELFARE_VISUAL_CUES: dict[tuple[str, str], str] = {
    ("eyes_brow", "squinting_pain"): "pain_or_discomfort",
    ("eyes_brow", "whale_eye"): "fearful_warning",
    ("posture", "crouched_back"): "fearful_warning",
    ("tail", "tucked_low"): "fearful_warning",
    ("mouth_muzzle", "lip_curl_snarl"): "resource_guarding",
    ("posture", "hunched_guarding"): "resource_guarding",
}


def welfare_cues(vis: VisualCues) -> list[tuple[str, str, str]]:
    """Return (channel, value, welfare_intent) for every welfare-relevant visible cue."""
    found = []
    for channel in ("eyes_brow", "posture", "tail", "mouth_muzzle"):
        value = getattr(vis, channel)
        intent = WELFARE_VISUAL_CUES.get((channel, value))
        if intent:
            found.append((channel, value, intent))
    return found


def _score_acoustics(ac: AcousticFeatures, profile: DogProfile) -> dict[str, float]:
    """Score candidate intents purely from breed/age/sex-normalized acoustic features."""
    scores: dict[str, float] = {k: 0.05 for k in CANONICAL_INTENTS if k != "uncertain_inconclusive"}
    # No voiced audio = no acoustic vote. Without this, the "no data" defaults
    # (roughness 0.78 from a 0 dB HNR, contour "flat") looked exactly like a
    # harsh flat alarm bark, so silence, snoring and chewing all scored as
    # territorial_alert. Every intent stays at the same baseline instead.
    if ac.bark_count < 1 or ac.f0_mean_hz <= 0.0:
        return scores
    z = ac.normalized_pitch_z
    rough = ac.spectral_roughness
    contour = ac.intonation_contour
    dur = ac.mean_bark_duration_sec
    ibi = ac.inter_bark_interval_sec
    count = ac.bark_count

    # Play solicitation: moderately elevated tonal pitch, rising contour, quick burst cadence.
    if z >= 0.35 and rough < 0.45:
        scores["play_solicitation"] += 0.30
    # Rising pitch reads as playful/excited only on tonal (clean) vocalizations.
    # A harsh, noisy bark can rise too - e.g. a dog barking at a fence - and
    # that is not evidence of play. (Every other play rule already requires
    # low roughness; this one didn't, so real alarm barks scored as play.)
    if contour == "rising" and rough < 0.45:
        scores["play_solicitation"] += 0.22
        scores["attention_demand"] += 0.14
        scores["greeting_excitement"] += 0.22
    if count >= 2 and 0.08 <= ibi <= 0.34 and rough < 0.45:
        scores["play_solicitation"] += 0.16
        scores["greeting_excitement"] += 0.22

    # Territorial alert: low-to-baseline pitch, harsh/rough BARK (bark-length
    # only - a long, low cry is a distress call, see below, and long low growls
    # are covered by the guarding/fear rules).
    if z <= -0.15 and rough >= 0.42 and dur < LONG_CALL_SEC:
        scores["territorial_alert"] += 0.44
    if contour in ("falling", "flat") and rough >= 0.45:
        scores["territorial_alert"] += 0.26
        scores["resource_guarding"] += 0.16
    if count >= 3 and dur <= 0.32 and rough >= 0.42:
        scores["territorial_alert"] += 0.18
    # Harsh, short, RAPID, repeated barking is the classic alarm/alert pattern
    # at ANY pitch. Real territorial barks are often not low for the breed, so
    # the low-pitch rule above alone misses them. "Rapid" matters: most real
    # barks are this harsh, and slow-paced harsh barking (a dog tied outside a
    # shop, ~0.6 s between barks) is the attention/"come back" pattern, not an
    # alarm. ALERT_MAX_GAP_SEC is the mean gap between barks.
    if count >= 3 and dur <= 0.30 and rough >= 0.50 and ibi <= ALERT_MAX_GAP_SEC:
        scores["territorial_alert"] += 0.25
        scores["fearful_warning"] += 0.08

    # Attention demand: tonal, repetitive, mid-to-high pitch, deliberate spaced barks.
    if 0.05 <= z <= 1.15 and rough < 0.42 and count >= 2:
        scores["attention_demand"] += 0.32
    if dur <= 0.26 and ibi >= 0.26:
        scores["attention_demand"] += 0.28

    # Greeting excitement: high-pitched tonal rapid bursts.
    if z >= 0.55 and rough < 0.38 and count >= 3 and ibi <= 0.25:
        scores["greeting_excitement"] += 0.38

    # Separation distress: sustained tonal whines/howls, long duration, modulated or falling.
    if dur >= 0.42 and rough < 0.40 and z >= 0.30:
        scores["separation_distress"] += 0.48
    if contour == "modulated" and dur >= 0.35:
        scores["separation_distress"] += 0.25
    # Whimpering: clean tonal cries (high harmonics-to-noise, low roughness),
    # repeated with long pauses - the "let me out / where are you" pattern.
    if ac.hnr_db >= 6.0 and rough < 0.40 and count >= 3 and ibi >= 0.5:
        scores["separation_distress"] += 0.40
        scores["attention_demand"] += 0.20

    # Distress calls: repeated, long, harmonic cries with pauses - a dog stuck,
    # shut in or left alone calling for help. Pitch can be LOW (a big dog's
    # moan), so unlike the whine rule above this one doesn't need high pitch.
    # Harmonic (HNR >= 3.5 dB) separates a cry from a noisy growl; >= 3 calls
    # spaced >= 0.5 s apart separates it from a single long yelp of pain.
    if count >= 3 and dur >= LONG_CALL_SEC and ac.hnr_db >= 3.5 and ibi >= 0.5:
        scores["separation_distress"] += 0.50
        scores["attention_demand"] += 0.20

    # Pain or discomfort: sharp high-pitched yelp OR sustained strained whine (especially seniors).
    # A yelp is an isolated (1-3), fairly tonal cry - not a run of noisy barks.
    # High pitch alone is NOT pain: real barks routinely sit far above the
    # breed baselines, and without the tonality + few-bursts requirement this
    # rule fired on almost every real bark.
    if z >= 1.10 and dur <= 0.45 and rough >= 0.20 and count <= 3 and ac.hnr_db >= 3.0:
        scores["pain_or_discomfort"] += 0.34
    if dur >= 0.45 and z >= 0.70 and rough >= 0.25:
        scores["pain_or_discomfort"] += 0.34
    if profile.age_stage == "senior" and z >= 0.65:
        scores["pain_or_discomfort"] += 0.16

    # Fearful warning / resource guarding: very harsh/low growl-bark.
    if rough >= 0.62 and z <= -0.25:
        scores["fearful_warning"] += 0.34
        scores["resource_guarding"] += 0.28
    if dur >= 0.38 and rough >= 0.65:
        scores["resource_guarding"] += 0.24
        scores["fearful_warning"] += 0.18

    # Puppy prior nudge toward play / attention when pitch is tonal and non-harsh.
    if profile.age_stage == "puppy" and rough < 0.38:
        scores["play_solicitation"] += 0.10
        scores["attention_demand"] += 0.06

    return scores


def _score_vision(vis: VisualCues) -> dict[str, float]:
    """Score candidate intents purely from unoccluded DogFACS visual cues."""
    scores: dict[str, float] = {k: 0.05 for k in CANONICAL_INTENTS if k != "uncertain_inconclusive"}

    if vis.posture in ("play_bow", "play_wrestle"):
        scores["play_solicitation"] += 0.52
    if vis.mouth_muzzle == "play_grin":
        scores["play_solicitation"] += 0.26
        scores["greeting_excitement"] += 0.30
    if vis.tail == "loose_wag":
        scores["play_solicitation"] += 0.20
        scores["greeting_excitement"] += 0.28
        scores["attention_demand"] += 0.12

    if vis.posture == "stiff_forward":
        scores["territorial_alert"] += 0.42
        scores["resource_guarding"] += 0.20
    if vis.ears == "forward_erect":
        scores["territorial_alert"] += 0.26
        scores["attention_demand"] += 0.20
    if vis.tail == "high_stiff":
        scores["territorial_alert"] += 0.30
        scores["resource_guarding"] += 0.16
    if vis.eyes_brow == "hard_stare":
        scores["territorial_alert"] += 0.26
        scores["resource_guarding"] += 0.26

    if vis.eyes_brow == "inner_brow_raise":
        scores["attention_demand"] += 0.34
        scores["separation_distress"] += 0.26
    if vis.mouth_muzzle == "relaxed_open":
        scores["greeting_excitement"] += 0.20
        scores["attention_demand"] += 0.22
    if vis.posture == "neutral_loose":
        scores["attention_demand"] += 0.22
        scores["greeting_excitement"] += 0.24

    if vis.eyes_brow == "squinting_pain":
        scores["pain_or_discomfort"] += 0.52
    if vis.mouth_muzzle == "lip_lick_yawn":
        scores["pain_or_discomfort"] += 0.22
        scores["separation_distress"] += 0.22
        scores["fearful_warning"] += 0.18

    if vis.ears == "pinned_back":
        scores["fearful_warning"] += 0.32
        scores["pain_or_discomfort"] += 0.22
        scores["separation_distress"] += 0.16
    if vis.posture == "crouched_back":
        scores["fearful_warning"] += 0.42
        scores["pain_or_discomfort"] += 0.20
    if vis.eyes_brow == "whale_eye":
        scores["fearful_warning"] += 0.36
        scores["resource_guarding"] += 0.26
    if vis.tail == "tucked_low":
        scores["fearful_warning"] += 0.34
        scores["pain_or_discomfort"] += 0.22
        scores["separation_distress"] += 0.18
    if vis.mouth_muzzle == "lip_curl_snarl":
        scores["fearful_warning"] += 0.34
        scores["resource_guarding"] += 0.38
    if vis.posture == "hunched_guarding":
        scores["resource_guarding"] += 0.46
        scores["pain_or_discomfort"] += 0.24

    return scores


def _build_evidence_citations(
    ac: AcousticFeatures,
    vis: VisualCues,
    profile: DogProfile,
) -> list[str]:
    """Build explicit, verifiable citations grounded only in extracted acoustic & visual telemetry."""
    cites = [
        f"acoustic.f0_mean_hz={ac.f0_mean_hz}Hz (normalized z={ac.normalized_pitch_z:+.2f} vs {profile.size_class}/{profile.age_stage} baseline {ac.baseline_f0_hz}Hz)",
        f"acoustic.contour={ac.intonation_contour}, roughness={ac.spectral_roughness:.2f}, hnr={ac.hnr_db:.1f}dB",
        f"acoustic.cadence={ac.bark_count} bursts, mean_dur={ac.mean_bark_duration_sec:.2f}s, ibi={ac.inter_bark_interval_sec:.2f}s, snr={ac.snr_db:.1f}dB",
    ]
    for ch_name, val in (
        ("ears", vis.ears),
        ("eyes_brow", vis.eyes_brow),
        ("mouth_muzzle", vis.mouth_muzzle),
        ("posture", vis.posture),
        ("tail", vis.tail),
    ):
        if val != "occluded":
            cites.append(f"vision.{ch_name}={val}")
    if vis.occluded_channels:
        cites.append(f"vision.occluded={','.join(vis.occluded_channels)}")
    return cites


def infer_intent_and_confidence(
    ac: AcousticFeatures,
    vis: VisualCues,
    profile: DogProfile,
) -> tuple[str, list[dict[str, Any]], ConfidenceEstimate, list[str], bool]:
    """Fuse acoustic + visual signals and return calibrated intent, confidence range, and welfare flag."""
    ac_scores = _score_acoustics(ac, profile)
    vis_scores = _score_vision(vis)

    # Weight modalities based on actual observable quality.
    observable_visual_channels = 5 - len(set(vis.occluded_channels))
    vis_weight = 0.50 * (observable_visual_channels / 5.0) * (0.4 + 0.6 * vis.frame_sharpness)
    ac_weight = 1.0 - vis_weight

    combined: dict[str, float] = {}
    for intent in ac_scores:
        combined[intent] = ac_weight * ac_scores[intent] + vis_weight * vis_scores[intent]

    ranked = sorted(combined.items(), key=lambda kv: kv[1], reverse=True)
    top_intent, top_score = ranked[0]
    second_intent, second_score = ranked[1]

    # Check acoustic vs visual modality agreement.
    ac_top = max(ac_scores.items(), key=lambda kv: kv[1])[0]
    vis_top = max(vis_scores.items(), key=lambda kv: kv[1])[0]

    # Define compatible intent neighborhoods so close pairs aren't treated as harsh conflicts.
    friendly_set = {"play_solicitation", "greeting_excitement", "attention_demand"}
    alert_defensive_set = {"territorial_alert", "resource_guarding", "fearful_warning"}
    distress_set = {"pain_or_discomfort", "separation_distress", "fearful_warning"}

    # partial_agreement: the two modalities favour DIFFERENT intents from the same
    # family (e.g. audio=play, vision=attention). That is weaker evidence than
    # true agreement, so it earns less credit and can never reach "high_calibrated".
    partial_agreement = False
    if observable_visual_channels <= 1:
        agreement = 0.55
        modality_conflict = False
    elif ac_top == vis_top:
        agreement = 0.95
        modality_conflict = False
    elif (
        (ac_top in friendly_set and vis_top in friendly_set)
        or (ac_top in alert_defensive_set and vis_top in alert_defensive_set)
        or (ac_top in distress_set and vis_top in distress_set)
    ):
        agreement = 0.65
        modality_conflict = False
        partial_agreement = True
    else:
        agreement = 0.35
        modality_conflict = True

    # Visual play override (see clear_visual_play): a growl-like audio reading
    # loses to unmistakable visual play. Scored like partial agreement - capped
    # at 72%, never high_calibrated - because the modalities did disagree.
    # Calm-body override (see clear_visual_calm) works the same way: a distress
    # reading from the audio loses to a clearly relaxed, wagging body.
    override_to = None
    if (
        top_intent in GROWL_LIKE_AUDIO_INTENTS
        and ac_top in GROWL_LIKE_AUDIO_INTENTS
        and observable_visual_channels >= 2
        and clear_visual_play(vis)
    ):
        override_to, override_tag = "play_solicitation", "visual_play_override"
    elif (
        top_intent == "separation_distress"
        and ac_top == "separation_distress"
        and observable_visual_channels >= 3
        and clear_visual_calm(vis)
    ):
        override_to, override_tag = "attention_demand", "calm_body_override"
    vision_override = override_to is not None
    if vision_override:
        overridden = top_intent
        ranked = [(override_to, combined[override_to])] + [kv for kv in ranked if kv[0] != override_to]
        top_intent, top_score = ranked[0]
        second_intent, second_score = ranked[1]
        agreement = 0.65
        modality_conflict = False
        partial_agreement = True

    # Component quality scores (0.0 .. 1.0)
    snr_norm = max(0.0, min(1.0, (ac.snr_db - 2.0) / 22.0))
    clip_pen = min(0.35, ac.clipping_ratio * 2.5)
    burst_factor = 1.0 if ac.bark_count >= 1 else 0.0
    audio_quality = round(max(0.0, min(1.0, (snr_norm - clip_pen) * burst_factor)), 3)

    vis_coverage = observable_visual_channels / 5.0
    visual_clarity = round(
        max(0.0, min(1.0, 0.50 * vis_coverage + 0.30 * vis.frame_sharpness + 0.20 * vis.visible_face_ratio)),
        3,
    )

    profile_certainty = 0.92 if profile.confirmed and profile.profile_source in ("bundled_catalog", "thedogapi") else (
        0.78 if profile.confirmed else 0.62
    )
    if profile.sex == "unknown" or profile.neuter_status == "unknown":
        profile_certainty = max(0.55, profile_certainty - 0.04)
    profile_certainty = round(profile_certainty, 3)

    # Margin between top intent and runner-up (none credited after an override).
    margin = 0.0 if vision_override else max(0.0, top_score - second_score)
    margin_factor = min(1.0, margin / 0.25)

    penalties: list[str] = []
    if ac.snr_db < 10.0:
        penalties.append(f"low_audio_snr({ac.snr_db:.1f}dB)")
    if ac.clipping_ratio > 0.05:
        penalties.append(f"audio_clipping({ac.clipping_ratio:.2%})")
    if vis.occluded_channels:
        penalties.append(f"occluded_visual_channels({','.join(vis.occluded_channels)})")
    if modality_conflict:
        penalties.append(f"audio_visual_conflict(audio={ac_top},vision={vis_top})")
    if vision_override:
        vision_word = "play" if override_to == "play_solicitation" else "calm"
        penalties.append(f"{override_tag}(audio={overridden},vision={vision_word})")
    elif partial_agreement:
        penalties.append(f"audio_visual_partial_agreement(audio={ac_top},vision={vis_top})")
    if not profile.confirmed:
        penalties.append("unconfirmed_dog_profile")

    # Calibrated point estimate bounded by signal quality and epistemic cap (85%).
    raw_conf = (
        28.0
        + 24.0 * audio_quality
        + 18.0 * visual_clarity
        + 14.0 * agreement
        + 7.0 * profile_certainty
        + 6.0 * margin_factor
    )
    if modality_conflict:
        raw_conf -= 16.0
    noisy_audio = ac.snr_db < NOISY_AUDIO_SNR_DB
    if noisy_audio:
        raw_conf -= 12.0

    # Dynamic cap tightens under poor audio or modality conflict.
    effective_cap = EPISTEMIC_CAP_PCT
    if ac.snr_db < 10.0:
        effective_cap = min(effective_cap, 65.0)
    if modality_conflict:
        effective_cap = min(effective_cap, 62.0)
    if partial_agreement:
        effective_cap = min(effective_cap, PARTIAL_AGREEMENT_CAP_PCT)
    if noisy_audio:
        # Hard floor, not just a penalty: the -12 above still let strong video
        # lift wind/music clips over the cutoff. The cap forces "no claim".
        effective_cap = min(effective_cap, NO_CLAIM_CAP_PCT)
        penalties.append(f"noisy_audio_no_claim(snr={ac.snr_db:.1f}dB<{NOISY_AUDIO_SNR_DB:.0f}dB)")
    # A welfare cue the top-ranked intent doesn't account for means the scene is
    # not understood well enough for confident output. (Checked on the fused
    # ranking before the uncertain_inconclusive downgrade below.)
    unresolved_welfare = [
        (ch, val, w) for ch, val, w in welfare_cues(vis) if top_intent not in WELFARE_SENSITIVE_INTENTS
    ]
    if unresolved_welfare:
        effective_cap = min(effective_cap, UNRESOLVED_WELFARE_CAP_PCT)
        cue_list = ",".join(f"{ch}={val}" for ch, val, _ in unresolved_welfare)
        penalties.append(f"unresolved_welfare_cue({cue_list})")

    point_pct = round(max(MIN_CONFIDENCE_PCT, min(effective_cap, raw_conf)), 1)

    # Half-width of confidence interval widens with uncertainty, occlusion, noise, and conflict.
    half_width = (
        6.0
        + (1.0 - audio_quality) * 8.0
        + (1.0 - visual_clarity) * 7.0
        + (1.0 - agreement) * 10.0
        + (1.0 - profile_certainty) * 5.0
    )
    half_width = round(max(5.0, min(22.0, half_width)), 1)
    low_pct = round(max(5.0, point_pct - half_width), 1)
    high_pct = round(min(EPISTEMIC_CAP_PCT, point_pct + half_width), 1)
    if point_pct > high_pct:
        point_pct = high_pct
    if point_pct < low_pct:
        point_pct = low_pct

    # If signal quality + agreement are too weak, classify honestly as uncertain_inconclusive.
    final_intent = top_intent
    if point_pct < 38.0 or noisy_audio or (modality_conflict and ac.snr_db < 9.5):
        final_intent = "uncertain_inconclusive"

    if point_pct >= 68.0 and not (modality_conflict or partial_agreement or unresolved_welfare):
        band = "high_calibrated"
    elif point_pct >= 52.0:
        band = "moderate"
    elif point_pct >= 38.0:
        band = "cautious"
    else:
        band = "inconclusive"

    confidence = ConfidenceEstimate(
        point_pct=point_pct,
        low_pct=low_pct,
        high_pct=high_pct,
        epistemic_cap_pct=EPISTEMIC_CAP_PCT,
        audio_quality_score=audio_quality,
        visual_clarity_score=visual_clarity,
        modality_agreement_score=round(agreement, 3),
        profile_certainty_score=profile_certainty,
        penalties=penalties,
        band_label=band,
    )

    total_top = sum(max(0.01, s) for _, s in ranked[:3])
    secondary = [
        {"intent": intent, "relative_share_pct": round(100.0 * max(0.01, sc) / total_top, 1)}
        for intent, sc in ranked[1:3]
    ]

    welfare_flag = (
        final_intent in WELFARE_SENSITIVE_INTENTS
        or (second_intent in WELFARE_SENSITIVE_INTENTS and second_score >= 0.58)
        # Any visible pain/fear/guarding cue triggers the calm welfare note even
        # when another intent wins - erring toward "please check on your dog".
        or bool(welfare_cues(vis))
    )
    citations = _build_evidence_citations(ac, vis, profile)
    return final_intent, secondary, confidence, citations, welfare_flag
