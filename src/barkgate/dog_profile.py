"""Universal canine breed, age, sex, and morphology normalization.

Handles any breed (including mixed/unknown dogs), age stage, and sex/neuter status:
- Acoustic baseline F0 (Hz) scales by body size, age stage, and intact male hormonal offset.
- Morphology-aware priors declare which visual channels are anatomy-occluded
  (e.g., docked/curled tails, heavy facial fur, brachycephalic muzzles) so the
  confidence engine widens intervals instead of fabricating readings.
"""

from __future__ import annotations

import re
from typing import Any

from .models import DogProfile

# Size-class vocal tract F0 baselines (mean Hz, std Hz) for adult dogs.
SIZE_CLASS_F0: dict[str, tuple[float, float]] = {
    "toy": (680.0, 130.0),
    "small": (510.0, 105.0),
    "medium": (360.0, 80.0),
    "large": (245.0, 58.0),
    "giant": (175.0, 42.0),
}

AGE_F0_MULTIPLIER: dict[str, float] = {
    "puppy": 1.38,
    "juvenile": 1.14,
    "adult": 1.00,
    "senior": 0.92,
}

VALID_SIZE_CLASSES = frozenset(SIZE_CLASS_F0.keys())
VALID_AGE_STAGES = frozenset(AGE_F0_MULTIPLIER.keys())
VALID_SEXES = frozenset({"male", "female", "unknown"})
VALID_NEUTER = frozenset({"intact", "altered", "unknown"})

# Bundled curated morphology catalog across major AKC/FCI groups & popular mixed types.
# Schema: canonical_name -> (size_class, ear_type, muzzle_type, tail_type, coat_occlusion, aliases)
BREED_CATALOG: dict[str, dict[str, Any]] = {
    # Toy
    "chihuahua": {"size": "toy", "ears": "prick", "muzzle": "mesocephalic", "tail": "curled", "coat": "clear", "aliases": ["chi", "teacup chihuahua"]},
    "pomeranian": {"size": "toy", "ears": "prick", "muzzle": "mesocephalic", "tail": "curled", "coat": "moderate", "aliases": ["pom"]},
    "yorkshire terrier": {"size": "toy", "ears": "prick", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "heavy", "aliases": ["yorkie"]},
    "maltese": {"size": "toy", "ears": "drop", "muzzle": "mesocephalic", "tail": "curled", "coat": "heavy", "aliases": []},
    "papillon": {"size": "toy", "ears": "prick", "muzzle": "mesocephalic", "tail": "plumed", "coat": "clear", "aliases": []},
    "toy poodle": {"size": "toy", "ears": "drop", "muzzle": "dolichocephalic", "tail": "short_docked", "coat": "moderate", "aliases": []},
    "shih tzu": {"size": "toy", "ears": "drop", "muzzle": "brachycephalic", "tail": "curled", "coat": "heavy", "aliases": ["shihtzu"]},
    "italian greyhound": {"size": "toy", "ears": "folded", "muzzle": "dolichocephalic", "tail": "long", "coat": "clear", "aliases": ["iggy"]},
    "pekingese": {"size": "toy", "ears": "drop", "muzzle": "brachycephalic", "tail": "curled", "coat": "heavy", "aliases": []},
    "cavalier king charles spaniel": {"size": "small", "ears": "drop", "muzzle": "mesocephalic", "tail": "plumed", "coat": "clear", "aliases": ["cavalier", "ckcs"]},
    # Small
    "french bulldog": {"size": "small", "ears": "prick", "muzzle": "brachycephalic", "tail": "short_docked", "coat": "clear", "aliases": ["frenchie"]},
    "pug": {"size": "small", "ears": "folded", "muzzle": "brachycephalic", "tail": "curled", "coat": "clear", "aliases": []},
    "dachshund": {"size": "small", "ears": "drop", "muzzle": "dolichocephalic", "tail": "long", "coat": "clear", "aliases": ["wiener dog", "doxie", "miniature dachshund"]},
    "beagle": {"size": "small", "ears": "drop", "muzzle": "mesocephalic", "tail": "long", "coat": "clear", "aliases": []},
    "pembroke welsh corgi": {"size": "small", "ears": "prick", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "clear", "aliases": ["corgi", "welsh corgi"]},
    "cardigan welsh corgi": {"size": "small", "ears": "prick", "muzzle": "mesocephalic", "tail": "long", "coat": "clear", "aliases": []},
    "jack russell terrier": {"size": "small", "ears": "folded", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "clear", "aliases": ["jrt", "parson russell terrier"]},
    "boston terrier": {"size": "small", "ears": "prick", "muzzle": "brachycephalic", "tail": "short_docked", "coat": "clear", "aliases": []},
    "miniature schnauzer": {"size": "small", "ears": "folded", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "moderate", "aliases": ["schnauzer"]},
    "bichon frise": {"size": "small", "ears": "drop", "muzzle": "mesocephalic", "tail": "plumed", "coat": "heavy", "aliases": ["bichon"]},
    "shiba inu": {"size": "small", "ears": "prick", "muzzle": "mesocephalic", "tail": "curled", "coat": "clear", "aliases": ["shiba"]},
    "cocker spaniel": {"size": "small", "ears": "drop", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "moderate", "aliases": []},
    "scottish terrier": {"size": "small", "ears": "prick", "muzzle": "mesocephalic", "tail": "long", "coat": "moderate", "aliases": ["scottie"]},
    "west highland white terrier": {"size": "small", "ears": "prick", "muzzle": "mesocephalic", "tail": "long", "coat": "moderate", "aliases": ["westie"]},
    "miniature poodle": {"size": "small", "ears": "drop", "muzzle": "dolichocephalic", "tail": "short_docked", "coat": "moderate", "aliases": []},
    "lhasa apso": {"size": "small", "ears": "drop", "muzzle": "brachycephalic", "tail": "curled", "coat": "heavy", "aliases": []},
    "basenji": {"size": "small", "ears": "prick", "muzzle": "mesocephalic", "tail": "curled", "coat": "clear", "aliases": []},
    # Medium
    "border collie": {"size": "medium", "ears": "semi_prick", "muzzle": "mesocephalic", "tail": "plumed", "coat": "clear", "aliases": []},
    "australian shepherd": {"size": "medium", "ears": "folded", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "clear", "aliases": ["aussie"]},
    "english bulldog": {"size": "medium", "ears": "folded", "muzzle": "brachycephalic", "tail": "short_docked", "coat": "clear", "aliases": ["bulldog"]},
    "siberian husky": {"size": "medium", "ears": "prick", "muzzle": "mesocephalic", "tail": "plumed", "coat": "clear", "aliases": ["husky"]},
    "american staffordshire terrier": {"size": "medium", "ears": "semi_prick", "muzzle": "mesocephalic", "tail": "long", "coat": "clear", "aliases": ["pitbull", "pit bull", "amstaff", "american pit bull terrier"]},
    "basset hound": {"size": "medium", "ears": "drop", "muzzle": "dolichocephalic", "tail": "long", "coat": "clear", "aliases": ["basset"]},
    "australian cattle dog": {"size": "medium", "ears": "prick", "muzzle": "mesocephalic", "tail": "long", "coat": "clear", "aliases": ["blue heeler", "heeler", "red heeler"]},
    "samoyed": {"size": "medium", "ears": "prick", "muzzle": "mesocephalic", "tail": "curled", "coat": "moderate", "aliases": []},
    "chow chow": {"size": "medium", "ears": "prick", "muzzle": "brachycephalic", "tail": "curled", "coat": "heavy", "aliases": ["chow"]},
    "whippet": {"size": "medium", "ears": "folded", "muzzle": "dolichocephalic", "tail": "long", "coat": "clear", "aliases": []},
    "springer spaniel": {"size": "medium", "ears": "drop", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "clear", "aliases": ["english springer spaniel"]},
    "brittany": {"size": "medium", "ears": "drop", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "clear", "aliases": ["brittany spaniel"]},
    "shar pei": {"size": "medium", "ears": "folded", "muzzle": "brachycephalic", "tail": "curled", "coat": "clear", "aliases": ["chinese shar-pei"]},
    "puli": {"size": "medium", "ears": "drop", "muzzle": "mesocephalic", "tail": "curled", "coat": "heavy", "aliases": []},
    "portuguese water dog": {"size": "medium", "ears": "drop", "muzzle": "mesocephalic", "tail": "long", "coat": "moderate", "aliases": ["pwd"]},
    "vizsla": {"size": "medium", "ears": "drop", "muzzle": "dolichocephalic", "tail": "long", "coat": "clear", "aliases": []},
    "dalmatian": {"size": "medium", "ears": "drop", "muzzle": "mesocephalic", "tail": "long", "coat": "clear", "aliases": []},
    "standard poodle": {"size": "large", "ears": "drop", "muzzle": "dolichocephalic", "tail": "long", "coat": "moderate", "aliases": ["poodle"]},
    # Large
    "german shepherd": {"size": "large", "ears": "prick", "muzzle": "dolichocephalic", "tail": "plumed", "coat": "clear", "aliases": ["gsd", "german shepherd dog", "alsatian"]},
    "golden retriever": {"size": "large", "ears": "drop", "muzzle": "mesocephalic", "tail": "plumed", "coat": "clear", "aliases": ["golden"]},
    "labrador retriever": {"size": "large", "ears": "drop", "muzzle": "mesocephalic", "tail": "long", "coat": "clear", "aliases": ["lab", "labrador", "yellow lab", "black lab", "chocolate lab"]},
    "belgian malinois": {"size": "large", "ears": "prick", "muzzle": "dolichocephalic", "tail": "long", "coat": "clear", "aliases": ["malinois"]},
    "rottweiler": {"size": "large", "ears": "drop", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "clear", "aliases": ["rottie"]},
    "doberman pinscher": {"size": "large", "ears": "drop", "muzzle": "dolichocephalic", "tail": "short_docked", "coat": "clear", "aliases": ["doberman", "dobie"]},
    "boxer": {"size": "large", "ears": "drop", "muzzle": "brachycephalic", "tail": "short_docked", "coat": "clear", "aliases": []},
    "alaskan malamute": {"size": "large", "ears": "prick", "muzzle": "mesocephalic", "tail": "curled", "coat": "moderate", "aliases": ["malamute"]},
    "akita": {"size": "large", "ears": "prick", "muzzle": "mesocephalic", "tail": "curled", "coat": "clear", "aliases": ["akita inu"]},
    "weimaraner": {"size": "large", "ears": "drop", "muzzle": "dolichocephalic", "tail": "short_docked", "coat": "clear", "aliases": []},
    "greyhound": {"size": "large", "ears": "folded", "muzzle": "dolichocephalic", "tail": "long", "coat": "clear", "aliases": []},
    "rhodesian ridgeback": {"size": "large", "ears": "drop", "muzzle": "mesocephalic", "tail": "long", "coat": "clear", "aliases": ["ridgeback"]},
    "old english sheepdog": {"size": "large", "ears": "drop", "muzzle": "mesocephalic", "tail": "short_docked", "coat": "heavy", "aliases": ["oes", "sheepdog"]},
    "goldendoodle": {"size": "large", "ears": "drop", "muzzle": "mesocephalic", "tail": "plumed", "coat": "moderate", "aliases": ["labradoodle", "doodle"]},
    "german shorthaired pointer": {"size": "large", "ears": "drop", "muzzle": "dolichocephalic", "tail": "short_docked", "coat": "clear", "aliases": ["gsp"]},
    "bloodhound": {"size": "large", "ears": "drop", "muzzle": "dolichocephalic", "tail": "long", "coat": "clear", "aliases": []},
    "collie": {"size": "large", "ears": "semi_prick", "muzzle": "dolichocephalic", "tail": "plumed", "coat": "moderate", "aliases": ["rough collie", "smooth collie"]},
    # Giant
    "great dane": {"size": "giant", "ears": "drop", "muzzle": "mesocephalic", "tail": "long", "coat": "clear", "aliases": ["dane"]},
    "bernese mountain dog": {"size": "giant", "ears": "drop", "muzzle": "mesocephalic", "tail": "plumed", "coat": "moderate", "aliases": ["berner"]},
    "saint bernard": {"size": "giant", "ears": "drop", "muzzle": "brachycephalic", "tail": "plumed", "coat": "moderate", "aliases": ["st bernard"]},
    "english mastiff": {"size": "giant", "ears": "drop", "muzzle": "brachycephalic", "tail": "long", "coat": "clear", "aliases": ["mastiff", "bullmastiff"]},
    "cane corso": {"size": "giant", "ears": "drop", "muzzle": "brachycephalic", "tail": "short_docked", "coat": "clear", "aliases": ["corso"]},
    "newfoundland": {"size": "giant", "ears": "drop", "muzzle": "mesocephalic", "tail": "plumed", "coat": "heavy", "aliases": ["newfie"]},
    "great pyrenees": {"size": "giant", "ears": "drop", "muzzle": "mesocephalic", "tail": "plumed", "coat": "moderate", "aliases": ["pyrenees"]},
    "irish wolfhound": {"size": "giant", "ears": "folded", "muzzle": "dolichocephalic", "tail": "long", "coat": "moderate", "aliases": ["wolfhound"]},
    "leonberger": {"size": "giant", "ears": "drop", "muzzle": "mesocephalic", "tail": "plumed", "coat": "moderate", "aliases": []},
}

_ALIAS_INDEX: dict[str, str] = {}
for _name, _meta in BREED_CATALOG.items():
    _ALIAS_INDEX[_name] = _name
    for _alias in _meta["aliases"]:
        _ALIAS_INDEX[_alias.lower()] = _name


def _clean_breed_key(raw: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", raw.lower()).strip()


def infer_size_from_weight_kg(weight_kg: float | None) -> str:
    if weight_kg is None:
        return "medium"
    if weight_kg < 5.5:
        return "toy"
    if weight_kg < 12.0:
        return "small"
    if weight_kg < 25.0:
        return "medium"
    if weight_kg < 42.0:
        return "large"
    return "giant"


def compute_morphology_occlusions(
    ear_type: str,
    muzzle_type: str,
    tail_type: str,
    coat_occlusion: str,
) -> list[str]:
    """Identify visual channels limited by breed/individual anatomy."""
    occluded: list[str] = []
    if tail_type == "short_docked":
        occluded.append("tail")
    if coat_occlusion == "heavy":
        occluded.append("eyes_brow")
    if muzzle_type == "brachycephalic" and coat_occlusion == "heavy":
        occluded.append("mouth_muzzle")
    return sorted(set(occluded))


def compute_baseline_f0(
    size_class: str,
    age_stage: str,
    sex: str,
    neuter_status: str,
) -> tuple[float, float]:
    """Return expected (mean_f0_hz, std_f0_hz) for a dog's size, age, and sex."""
    size = size_class if size_class in VALID_SIZE_CLASSES else "medium"
    age = age_stage if age_stage in VALID_AGE_STAGES else "adult"
    base_mean, base_std = SIZE_CLASS_F0[size]
    mult = AGE_F0_MULTIPLIER[age]

    # Intact adult/senior males in medium-to-giant breeds show a modest lower F0 prior.
    if (
        sex == "male"
        and neuter_status == "intact"
        and age in ("adult", "senior")
        and size in ("medium", "large", "giant")
    ):
        mult *= 0.93

    return round(base_mean * mult, 1), round(base_std * mult, 1)


def resolve_dog_profile(
    breed: str = "mixed",
    *,
    size_class: str | None = None,
    age_stage: str = "adult",
    sex: str = "unknown",
    neuter_status: str = "unknown",
    ear_type: str | None = None,
    muzzle_type: str | None = None,
    tail_type: str | None = None,
    coat_occlusion: str | None = None,
    weight_kg: float | None = None,
    external_lookup: dict[str, Any] | None = None,
    confirmed: bool = True,
) -> DogProfile:
    """Resolve any breed (named, mixed, or unknown), age, and sex into a normalized DogProfile."""
    cleaned = _clean_breed_key(breed or "mixed")
    age = age_stage.lower().strip() if age_stage else "adult"
    if age not in VALID_AGE_STAGES:
        age = "adult"
    sex_norm = sex.lower().strip() if sex else "unknown"
    if sex_norm not in VALID_SEXES:
        sex_norm = "unknown"
    neuter_norm = neuter_status.lower().strip() if neuter_status else "unknown"
    if neuter_norm not in VALID_NEUTER:
        neuter_norm = "unknown"

    matched_key = _ALIAS_INDEX.get(cleaned)
    if matched_key is None and cleaned:
        # Substring match for mixes like "Labrador mix" or "German Shepherd / Husky"
        for alias, canon in sorted(_ALIAS_INDEX.items(), key=lambda kv: len(kv[0]), reverse=True):
            if alias in cleaned:
                matched_key = canon
                break

    # Precedence: the bundled catalog always wins for breeds it knows, because it
    # carries real morphology (docked tails, brachycephalic muzzles, heavy facial
    # coats) that B3 relies on to mark channels occluded. TheDogAPI only knows
    # weight/size, so it is used solely to estimate size for breeds the catalog
    # lacks - never to overwrite ear/muzzle/tail/coat anatomy.
    if matched_key is not None:
        meta = BREED_CATALOG[matched_key]
        is_mix = any(tok in cleaned for tok in ("mix", "mixed", "cross", "/"))
        canonical_breed = f"{matched_key.title()} Mix" if is_mix else matched_key.title()
        source = "bundled_catalog"
    elif external_lookup and external_lookup.get("size_class"):
        meta = {
            "size": size_class or external_lookup["size_class"],
            "ears": ear_type or "semi_prick",
            "muzzle": muzzle_type or "mesocephalic",
            "tail": tail_type or "long",
            "coat": coat_occlusion or "clear",
        }
        canonical_breed = str(external_lookup.get("breed", breed or "mixed"))
        source = "thedogapi"
    else:
        inferred_size = size_class or infer_size_from_weight_kg(weight_kg)
        meta = {
            "size": inferred_size,
            "ears": ear_type or "semi_prick",
            "muzzle": muzzle_type or "mesocephalic",
            "tail": tail_type or "long",
            "coat": coat_occlusion or "clear",
        }
        canonical_breed = breed.strip().title() if breed and breed.strip() else "Mixed / Unknown"
        source = "auto_estimated" if not confirmed else "user_supplied"

    final_size = size_class if size_class in VALID_SIZE_CLASSES else meta["size"]
    final_ears = ear_type or meta["ears"]
    final_muzzle = muzzle_type or meta["muzzle"]
    final_tail = tail_type or meta["tail"]
    final_coat = coat_occlusion or meta["coat"]

    baseline_f0, baseline_std = compute_baseline_f0(final_size, age, sex_norm, neuter_norm)
    occluded = compute_morphology_occlusions(final_ears, final_muzzle, final_tail, final_coat)

    return DogProfile(
        breed=canonical_breed,
        size_class=final_size,
        age_stage=age,
        sex=sex_norm,
        neuter_status=neuter_norm,
        ear_type=final_ears,
        muzzle_type=final_muzzle,
        tail_type=final_tail,
        coat_occlusion=final_coat,
        baseline_f0_hz=baseline_f0,
        baseline_f0_std_hz=baseline_std,
        morphology_occluded_channels=occluded,
        profile_source=source,
        confirmed=confirmed,
    )


def normalize_pitch_z(observed_f0_hz: float, profile: DogProfile) -> float:
    """Compute z-score of observed bark F0 relative to breed/size/age/sex baseline."""
    std = max(profile.baseline_f0_std_hz, 15.0)
    return round((observed_f0_hz - profile.baseline_f0_hz) / std, 3)


def list_known_breeds() -> list[str]:
    return sorted(name.title() for name in BREED_CATALOG.keys())
