"""List relative ComfyUI model paths offline. The default provider is H3 video."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / ".agents/skills"
SKILL = SKILLS / "comfy-video-executor"
IMAGE_TEMPLATES = {
    "comfy-qwen-image": SKILLS / "comfy-image-executor/templates/qwen_image_2_1.json",
    "comfy-h3-image": SKILLS / "comfy-h3-image-executor/templates/h3_image.json",
}
PROVIDERS = (
    "comfy", *IMAGE_TEMPLATES, "comfy-qwen-tts", "comfy-minimax-music",
    "comfy-yue2-music", "comfy-upscale", "comfy-h3-face-refine",
)
LOADERS = {
    "UNETLoader": ("unet_name", "diffusion_models"),
    "CLIPLoader": ("clip_name", "text_encoders"),
    "VAELoader": ("vae_name", "vae"),
    "LoraLoaderModelOnly": ("lora_name", "loras"),
    "LoraLoaderBypassModelOnly": ("lora_name", "loras"),
}


def model_paths(template: Path) -> set[str]:
    paths = set()
    for node in json.loads(template.read_bytes()).values():
        loader = node["class_type"]
        inputs = node["inputs"]
        if loader not in LOADERS:
            if any(str(value).endswith(".safetensors") for value in inputs.values()):
                raise ValueError(f"{template.name}: unsupported loader {loader}")
            continue
        key, folder = LOADERS[loader]
        name = inputs[key]
        if not isinstance(name, str) or not name.endswith(".safetensors"):
            raise ValueError(f"{template.name}: invalid {key}")
        paths.add(f"models/{folder}/{name}")
    if not paths:
        raise ValueError(f"{template.name}: no models")
    return paths


def video_paths(profile: str | None, mode: str | None) -> set[str]:
    spec = json.loads((SKILL / "capability.json").read_bytes())
    sampler = next(f for f in spec["fields"] if f["key"] == "sampler_profile")
    profiles = [item["value"] for item in sampler["options"]]
    modes = [item["id"] for item in spec["modes"]]
    if profile is not None and profile not in profiles:
        raise ValueError(f"--profile must be one of {profiles}")
    if mode is not None and mode not in modes:
        raise ValueError(f"--mode must be one of {modes}")
    families = {"r2v" if m == "r2v" else "fl2va" for m in ([mode] if mode else modes)}
    paths: set[str] = set()
    for selected in [profile] if profile else profiles:
        for family in families:
            paths.update(model_paths(SKILL / "templates" / f"h3_{selected}_{family}.json"))
    return paths


def tts_paths(mode: str | None) -> set[str]:
    from lfo.comfy.models.qwen_tts import MODEL_BY_MODE, REQUIRED_MODEL_FILES

    if mode is not None and mode not in MODEL_BY_MODE:
        raise ValueError(f"--mode must be one of {list(MODEL_BY_MODE)}")
    paths = {
        f"models/qwen-tts/{directory}/{name}"
        for key, (_, directory) in MODEL_BY_MODE.items()
        if mode is None or key == mode
        for name in REQUIRED_MODEL_FILES
    }
    return paths | {
        f"models/qwen-tts/Qwen3-TTS-Tokenizer-12Hz/{name}"
        for name in ("config.json", "model.safetensors", "preprocessor_config.json")
    }


def provider_paths(provider: str, profile: str | None, mode: str | None) -> set[str]:
    if provider == "comfy":
        return video_paths(profile, mode)
    if profile is not None:
        raise ValueError("--profile is only available for comfy")
    if provider == "comfy-qwen-tts":
        return tts_paths(mode)
    if mode is not None:
        raise ValueError("--mode is only available for comfy and comfy-qwen-tts")
    if provider in IMAGE_TEMPLATES:
        return model_paths(IMAGE_TEMPLATES[provider])
    if provider == "comfy-minimax-music":
        spec = json.loads((SKILLS / "comfy-music-executor/capability.json").read_bytes())
        defaults = {f["key"]: f["default"] for f in spec["fields"] if "default" in f}
        return {
            f"models/{folder}/{defaults[key]}"
            for key, folder in (LOADERS[name] for name in ("UNETLoader", "CLIPLoader", "VAELoader"))
        }
    if provider == "comfy-yue2-music":
        from lfo.comfy.models.yue2_music import AUDIO_ENCODER, CHECKPOINT

        return {f"models/checkpoints/{CHECKPOINT}", f"models/audio_encoders/{AUDIO_ENCODER}"}
    if provider == "comfy-upscale":
        from lfo.comfy.models.upscale import WEIGHTS

        return {f"models/diffusion_models/{model}" for model, _ in WEIGHTS.values()} | {
            f"models/vae/{vae}" for _, vae in WEIGHTS.values()
        }
    if provider == "comfy-h3-face-refine":
        from lfo.comfy.models.face_refine import AUDIO_VAE, ENCODER, LORA, MODEL, VIDEO_VAE

        return {
            f"models/diffusion_models/{MODEL}", f"models/text_encoders/{ENCODER}",
            f"models/loras/{LORA}", f"models/vae/{VIDEO_VAE}", f"models/vae/{AUDIO_VAE}",
        }
    raise ValueError(f"Unsupported provider: {provider}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=PROVIDERS, default="comfy")
    parser.add_argument("--profile", help="H3 sampler profile")
    parser.add_argument("--mode", help="H3 video or Qwen3-TTS mode")
    args = parser.parse_args()
    try:
        paths = provider_paths(args.provider, args.profile, args.mode)
    except (KeyError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print("\n".join(sorted(paths)))


if __name__ == "__main__":
    main()
