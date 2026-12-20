"""bark-gate: Canine video vocalization & expression analyzer behind a calibrated gate."""

__version__ = "0.1.0"

SUPPORTED_LANGUAGES = (
    ("en", "English"),
    ("es", "Spanish"),
    ("pt", "Portuguese"),
    ("zh", "Mandarin"),
    ("fr", "French"),
    ("ja", "Japanese"),
    ("ko", "Korean"),
)

SUPPORTED_LANG_CODES = tuple(code for code, _ in SUPPORTED_LANGUAGES)
