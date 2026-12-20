"""Tests for universal breed, age, sex, neuter, and morphology normalization."""

from barkgate.dog_profile import (
    list_known_breeds,
    normalize_pitch_z,
    resolve_dog_profile,
)


def test_known_breeds_and_aliases():
    assert len(list_known_breeds()) >= 60
    gsd = resolve_dog_profile("GSD", age_stage="adult", sex="male", neuter_status="intact")
    assert gsd.breed == "German Shepherd"
    assert gsd.size_class == "large"
    assert gsd.ear_type == "prick"
    # Intact adult large male gets 0.93 multiplier on 245 Hz -> ~227.9 Hz
    assert 220.0 <= gsd.baseline_f0_hz <= 235.0


def test_chihuahua_vs_great_dane_pitch_normalization():
    chi = resolve_dog_profile("Chihuahua", age_stage="adult", sex="female")
    dane = resolve_dog_profile("Great Dane", age_stage="adult", sex="male", neuter_status="altered")
    assert chi.baseline_f0_hz > 600.0
    assert dane.baseline_f0_hz < 200.0
    # A normal Chihuahua bark (~680 Hz) and normal Great Dane bark (~175 Hz) both normalize near z=0.
    assert abs(normalize_pitch_z(680.0, chi)) < 0.15
    assert abs(normalize_pitch_z(175.0, dane)) < 0.15
    # A 680 Hz bark from a Great Dane would be an extreme +12 sigma outlier!
    assert normalize_pitch_z(680.0, dane) > 8.0


def test_age_modifiers_puppy_vs_senior():
    puppy = resolve_dog_profile("Golden Retriever", age_stage="puppy")
    adult = resolve_dog_profile("Golden Retriever", age_stage="adult")
    senior = resolve_dog_profile("Golden Retriever", age_stage="senior")
    assert puppy.baseline_f0_hz > adult.baseline_f0_hz > senior.baseline_f0_hz


def test_mixed_and_unknown_breed_fallback():
    mix = resolve_dog_profile("Mystery Shelter Hound Mix", weight_kg=18.0, age_stage="adult", sex="unknown", confirmed=False)
    assert mix.size_class == "medium"
    assert mix.profile_source == "auto_estimated"
    assert mix.confirmed is False

    tiny_mix = resolve_dog_profile("Unknown Pocket Pup", weight_kg=3.2, age_stage="puppy")
    assert tiny_mix.size_class == "toy"


def test_morphology_occlusion_rules():
    frenchie = resolve_dog_profile("French Bulldog")
    assert "tail" in frenchie.morphology_occluded_channels

    oes = resolve_dog_profile("Old English Sheepdog")
    assert "eyes_brow" in oes.morphology_occluded_channels
    assert "tail" in oes.morphology_occluded_channels

    shih_tzu = resolve_dog_profile("Shih Tzu")
    assert "eyes_brow" in shih_tzu.morphology_occluded_channels
    assert "mouth_muzzle" in shih_tzu.morphology_occluded_channels


def test_external_lookup_never_overrides_catalog_anatomy():
    # A live TheDogAPI result (size/weight only) must not erase known anatomy:
    # if it did, a docked Frenchie would look long-tailed and B3 would stop
    # refusing fabricated tail readings whenever THEDOGAPI_KEY is set.
    api_hit = {"breed": "French Bulldog", "size_class": "small", "avg_weight_kg": 11.0}
    frenchie = resolve_dog_profile("French Bulldog", external_lookup=api_hit)
    assert frenchie.profile_source == "bundled_catalog"
    assert "tail" in frenchie.morphology_occluded_channels

    oes = resolve_dog_profile("Old English Sheepdog", external_lookup=api_hit)
    assert "eyes_brow" in oes.morphology_occluded_channels

    # Breeds the catalog lacks still use the API's size estimate.
    rare = resolve_dog_profile("Azawakh", external_lookup={"breed": "Azawakh", "size_class": "large"})
    assert rare.profile_source == "thedogapi"
    assert rare.size_class == "large"
