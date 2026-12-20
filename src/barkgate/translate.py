"""7-language canine translation engine with offline verified phrasing and optional DeepL/Google APIs.

Supported languages (7):
  en (English), es (Spanish), pt (Portuguese), zh (Mandarin),
  fr (French), ja (Japanese), ko (Korean)
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from typing import Any

from . import SUPPORTED_LANGUAGES
from .config import AppConfig
from .confidence import welfare_cues
from .models import AcousticFeatures, ConfidenceEstimate, DogProfile, LanguageTranslation, VisualCues

# Offline verified, ethology-grounded translations across all 9 canonical intents x 7 languages.
OFFLINE_TRANSLATIONS: dict[str, dict[str, str]] = {
    "play_solicitation": {
        "en": "Let's play! Come chase me or toss that toy.",
        "es": "¡Juguemos! Ven a perseguirme o lanza ese juguete.",
        "pt": "Vamos brincar! Vem me perseguir ou joga esse brinquedo.",
        "zh": "我们来玩吧！快来追我或者把玩具扔过来。",
        "fr": "Jouons ! Viens me courir après ou lance ce jouet.",
        "ja": "遊ぼう！追いかけてきて、それかおもちゃを投げて。",
        "ko": "같이 놀자! 나를 쫓아오거나 저 장난감을 던져 줘.",
    },
    "territorial_alert": {
        "en": "Someone is approaching our boundary — stay back, I am watching this space.",
        "es": "Alguien se acerca a nuestro límite; mantente atrás, estoy vigilando este espacio.",
        "pt": "Alguém está se aproximando do nosso limite — fique atrás, estou vigiando este espaço.",
        "zh": "有人正在靠近我们的边界——请后退，我正在看守这里。",
        "fr": "Quelqu'un approche de notre territoire — recule, je surveille cet endroit.",
        "ja": "誰かがテリトリーに近づいている——下がって、ここは見張っているぞ。",
        "ko": "누군가 우리 영역에 다가오고 있어 — 물러서, 내가 여기를 지키고 있어.",
    },
    "attention_demand": {
        "en": "Hey, look over here — I need your attention right now.",
        "es": "Oye, mira hacia aquí; necesito tu atención ahora mismo.",
        "pt": "Ei, olha para cá — eu preciso da sua atenção agora mesmo.",
        "zh": "喂，看这边——我现在需要你的注意。",
        "fr": "Hé, regarde par ici — j'ai besoin de ton attention maintenant.",
        "ja": "ねえ、こっちを見て——今すぐかまってほしいんだ。",
        "ko": "저기, 여기 좀 봐 — 지금 당장 네 관심이 필요해.",
    },
    "greeting_excitement": {
        "en": "You're here! I'm so excited to see you!",
        "es": "¡Llegaste! ¡Estoy muy emocionado de verte!",
        "pt": "Você chegou! Estou muito animado em ver você!",
        "zh": "你来了！见到你我太开心了！",
        "fr": "Tu es là ! Je suis tellement ravi de te voir !",
        "ja": "来たんだね！会えてすごく嬉しいよ！",
        "ko": "왔구나! 너를 봐서 정말 신나!",
    },
    "separation_distress": {
        "en": "Where did you go? I feel uneasy being left alone here.",
        "es": "¿A dónde fuiste? Me siento inquieto al quedarme solo aquí.",
        "pt": "Para onde você foi? Estou me sentindo inquieto por ficar sozinho aqui.",
        "zh": "你去哪儿了？独自留在这里让我很不安。",
        "fr": "Où es-tu parti ? Je me sens anxieux de rester seul ici.",
        "ja": "どこへ行ったの？ここにひとりぼっちで不安だよ。",
        "ko": "어디 갔어? 여기 혼자 남겨져서 불안해.",
    },
    "pain_or_discomfort": {
        "en": "Something hurts or feels wrong — please check on me gently.",
        "es": "Algo me duele o se siente mal; por favor revísame con cuidado.",
        "pt": "Algo está doendo ou desconfortável — por favor, me examine com cuidado.",
        "zh": "我有点痛或不舒服——请轻柔地检查一下我的情况。",
        "fr": "Quelque chose me fait mal ou me gêne — vérifie doucement comment je vais.",
        "ja": "どこか痛いか具合が悪いよ——やさしく様子を見てほしい。",
        "ko": "어딘가 아프거나 불편해 — 부드럽게 내 상태를 살펴봐 줘.",
    },
    "fearful_warning": {
        "en": "I feel cornered and uneasy — please give me space and don't come closer.",
        "es": "Me siento acorralado e inseguro; por favor dame espacio y no te acerques más.",
        "pt": "Estou me sentindo acuado e inseguro — por favor, me dê espaço e não se aproxime.",
        "zh": "我感到不安和受威胁——请给我空间，不要再靠近。",
        "fr": "Je me sens menacé et mal à l'aise — laisse-moi de l'espace et ne t'approche pas.",
        "ja": "怖くて落ち着かない——距離を取って、これ以上近づかないで。",
        "ko": "불안하고 위협을 느끼고 있어 — 거리를 두고 더 다가오지 말아 줘.",
    },
    "resource_guarding": {
        "en": "This item is mine right now — please back away while I have it.",
        "es": "Esto es mío ahora mismo; por favor retrocede mientras lo tengo.",
        "pt": "Isto é meu agora — por favor, afaste-se enquanto estou com ele.",
        "zh": "这个东西现在是我的——请退后，不要靠近。",
        "fr": "Ceci est à moi en ce moment — recule s'il te plaît pendant que je l'ai.",
        "ja": "これは今ぼくのものだ——持っている間は下がってほしい。",
        "ko": "이건 지금 내 거야 — 내가 가지고 있는 동안 물러서 줘.",
    },
    "uncertain_inconclusive": {
        "en": "The audio and visual cues are too noisy or conflicting to translate reliably.",
        "es": "Las señales de audio y video son demasiado ruidosas o contradictorias para traducir con fiabilidad.",
        "pt": "Os sinais de áudio e vídeo estão ruidosos ou conflitantes demais para traduzir com segurança.",
        "zh": "音频和视觉信号噪声过大或相互矛盾，无法可靠翻译。",
        "fr": "Les signaux audio et visuels sont trop bruités ou contradictoires pour traduire de façon fiable.",
        "ja": "音声と映像の手がかりにノイズや矛盾が多く、信頼できる翻訳ができません。",
        "ko": "오디오와 영상 신호가 너무 시끄럽거나 상충하여 신뢰할 수 있는 번역이 어렵습니다.",
    },
}

WELFARE_NOTES: dict[str, dict[str, str]] = {
    "pain_or_discomfort": {
        "en": "Welfare note: Vocal and facial cues suggest possible pain or physical discomfort. Avoid forceful handling and consult a veterinarian if this persists.",
        "es": "Nota de bienestar: Las señales vocales y faciales sugieren posible dolor o malestar físico. Evita manipular con fuerza y consulta a un veterinario si persiste.",
        "pt": "Nota de bem-estar: Sinais vocais e faciais sugerem possível dor ou desconforto físico. Evite manuseio brusco e consulte um veterinário se persistir.",
        "zh": "健康提示：声音和面部线索提示可能存在疼痛或身体不适。请避免用力触碰，如持续出现请咨询兽医。",
        "fr": "Note de bien-être : Les signaux vocaux et faciaux suggèrent une possible douleur ou gêne physique. Évitez toute manipulation brusque et consultez un vétérinaire si cela persiste.",
        "ja": "ケア注意：音声と表情から痛みや体調不良の可能性があります。無理に触れず、続く場合は獣医師に相談してください。",
        "ko": "건강 참고: 소리 및 표정 신호에서 통증이나 신체적 불편감이 의심됩니다. 무리한 접촉을 피하고 지속되면 수의사와 상담하세요.",
    },
    "fearful_warning": {
        "en": "Safety note: Defensive stress cues detected. Give the dog calm physical space and avoid leaning over or cornering.",
        "es": "Nota de seguridad: Se detectaron señales de estrés defensivo. Dale espacio físico tranquilo al perro y evita inclinarte sobre él.",
        "pt": "Nota de segurança: Sinais de estresse defensivo detectados. Dê espaço físico calmo ao cão e evite inclinar-se sobre ele.",
        "zh": "安全提示：检测到防御性紧张线索。请给狗狗安静的退让空间，避免俯身逼近。",
        "fr": "Note de sécurité : Signaux de stress défensif détectés. Laissez au chien un espace calme et évitez de vous pencher vers lui.",
        "ja": "安全注意：防御的なストレスのサインが見られます。落ち着いた距離を保ち、覆いかぶさったり追い詰めたりしないでください。",
        "ko": "안전 참고: 방어적 스트레스 신호가 감지되었습니다. 차분하게 거리를 두고 개 위로 몸을 숙이거나 몰아세우지 마세요.",
    },
    "resource_guarding": {
        "en": "Safety note: Resource-guarding cues detected. Avoid grabbing the object directly; use calm distance or a safe trade.",
        "es": "Nota de seguridad: Se detectaron señales de protección de recursos. Evita quitarle el objeto directamente; mantén distancia calma.",
        "pt": "Nota de segurança: Sinais de guarda de recursos detectados. Evite puxar o objeto diretamente; mantenha distância calma.",
        "zh": "安全提示：检测到护食/护物线索。请避免直接抢夺物品，保持冷静距离或采用安全交换。",
        "fr": "Note de sécurité : Signaux de protection de ressources détectés. Évitez de reprendre l'objet brusquement ; gardez une distance calme.",
        "ja": "安全注意：所有物への警戒サインが見られます。無理に取り上げず、落ち着いた距離を保ってください。",
        "ko": "안전 참고: 자원 방어 신호가 감지되었습니다. 물건을 직접 빼앗지 말고 차분히 거리를 두세요.",
    },
}

DEEPL_LANG_MAP = {
    "en": "EN",
    "es": "ES",
    "pt": "PT-BR",
    "zh": "ZH",
    "fr": "FR",
    "ja": "JA",
    "ko": "KO",
}


def _cue_summary_en(ac: AcousticFeatures, vis: VisualCues, profile: DogProfile) -> str:
    return (
        f"{profile.breed} ({profile.size_class}, {profile.age_stage}, {profile.sex}); "
        f"F0 {ac.f0_mean_hz:.0f}Hz (z={ac.normalized_pitch_z:+.2f}), {ac.intonation_contour} contour, "
        f"{ac.bark_count} bursts; ears={vis.ears}, posture={vis.posture}, mouth={vis.mouth_muzzle}."
    )


def _call_deepl(text: str, target_lang: str, api_url: str) -> str:
    api_key = os.environ.get("DEEPL_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("DEEPL_API_KEY is not set.")
    data = urllib.parse.urlencode(
        {"text": text, "source_lang": "EN", "target_lang": DEEPL_LANG_MAP[target_lang]}
    ).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=data,
        headers={
            "Authorization": f"DeepL-Auth-Key {api_key}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return str(payload["translations"][0]["text"]).strip()


def _call_google_translate(text: str, target_lang: str) -> str:
    api_key = os.environ.get("GOOGLE_TRANSLATE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GOOGLE_TRANSLATE_API_KEY is not set.")
    url = f"https://translation.googleapis.com/language/translate/v2?key={urllib.parse.quote(api_key)}"
    body = json.dumps({"q": text, "source": "en", "target": target_lang, "format": "text"}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return str(payload["data"]["translations"][0]["translatedText"]).strip()


def build_translations(
    intent: str,
    ac: AcousticFeatures,
    vis: VisualCues,
    profile: DogProfile,
    confidence: ConfidenceEstimate,
    welfare_flag: bool,
    config: AppConfig | None = None,
    custom_en_override: str | None = None,
) -> tuple[dict[str, LanguageTranslation], str]:
    """Generate verified translations in all 7 supported languages with confidence parity."""
    mode = (config.translator if config else "offline").lower()
    conf_str = confidence.formatted_range()
    cue_en = _cue_summary_en(ac, vis, profile)

    if intent in WELFARE_NOTES:
        welfare_key = intent
    elif welfare_flag:
        # Non-welfare verdict flagged by a visible cue: use the note matching that
        # cue (a pain squint gets the pain note, not the generic fear note).
        cues = welfare_cues(vis)
        welfare_key = cues[0][2] if cues else "fearful_warning"
    else:
        welfare_key = ""
    welfare_en = WELFARE_NOTES.get(welfare_key, {}).get("en", "") if welfare_flag else ""

    base_en = custom_en_override or OFFLINE_TRANSLATIONS[intent]["en"]
    translations: dict[str, LanguageTranslation] = {}

    for code, name in SUPPORTED_LANGUAGES:
        used = "offline"
        if code == "en":
            text = base_en
            w_note = welfare_en
        elif mode == "deepl" and config and config.has_deepl_key:
            try:
                text = _call_deepl(base_en, code, config.deepl_api_url)
                w_note = _call_deepl(welfare_en, code, config.deepl_api_url) if welfare_en else ""
                used = "deepl"
            except Exception:
                text = OFFLINE_TRANSLATIONS[intent][code]
                w_note = WELFARE_NOTES.get(welfare_key, {}).get(code, "") if welfare_flag else ""
                used = "offline_fallback"
        elif mode == "google" and config and config.has_google_translate_key:
            try:
                text = _call_google_translate(base_en, code)
                w_note = _call_google_translate(welfare_en, code) if welfare_en else ""
                used = "google_translate"
            except Exception:
                text = OFFLINE_TRANSLATIONS[intent][code]
                w_note = WELFARE_NOTES.get(welfare_key, {}).get(code, "") if welfare_flag else ""
                used = "offline_fallback"
        else:
            text = OFFLINE_TRANSLATIONS[intent][code]
            w_note = WELFARE_NOTES.get(welfare_key, {}).get(code, "") if welfare_flag else ""
            used = "offline"

        translations[code] = LanguageTranslation(
            lang_code=code,
            lang_name=name,
            translation=text,
            cue_summary=cue_en,
            welfare_note=w_note,
            intent_tag=intent,
            confidence_str=conf_str,
            translator_used=used,
        )

    return translations, welfare_en
