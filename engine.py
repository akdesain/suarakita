import gc
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np
import soundfile as sf
import torch

# Enable TensorFloat-32 on Ampere+ GPUs (RTX 3050 / T4 / A100) for faster inference
if torch.cuda.is_available():
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True

BASE_DIR = Path(__file__).resolve().parent
VOICES_DIR = BASE_DIR / "voices"
OUTPUTS_DIR = BASE_DIR / "outputs"
VOICES_DIR.mkdir(exist_ok=True)
OUTPUTS_DIR.mkdir(exist_ok=True)

VOICES_INDEX = VOICES_DIR / "voices.json"
HISTORY_INDEX = OUTPUTS_DIR / "history.json"

DEFAULT_MODELS = [
    {
        "id": "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
        "label": "Qwen3-TTS 0.6B Base (Voice Clone — Cepat, Cocok RTX 3050 4GB)",
        "mode": "clone",
    },
    {
        "id": "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        "label": "Qwen3-TTS 1.7B Base (Voice Clone — Kualitas Tinggi, VRAM >= 8GB)",
        "mode": "clone",
    },
    {
        "id": "alkhrzmy/qwen3-tts-0.6b-indonesian",
        "label": "Qwen3-TTS 0.6B Indonesian Fine-Tune (Custom Voice ID)",
        "mode": "custom",
    },
]

PAUSE_TAGS = {
    "pause": 0.55,
    "jeda": 0.55,
    "short pause": 0.35,
    "jeda singkat": 0.35,
    "long pause": 0.95,
    "jeda panjang": 0.95,
    "breath": 0.30,
    "inhale": 0.30,
    "sigh": 0.45,
    "hela napas": 0.45,
}

STYLE_TAG_HINTS = {
    "excited": {"temp_delta": 0.12, "speed": 1.05},
    "antusias": {"temp_delta": 0.12, "speed": 1.05},
    "happy": {"temp_delta": 0.08, "speed": 1.03},
    "senang": {"temp_delta": 0.08, "speed": 1.03},
    "laugh": {"temp_delta": 0.15, "speed": 1.04},
    "laughs": {"temp_delta": 0.15, "speed": 1.04},
    "tertawa": {"temp_delta": 0.15, "speed": 1.04},
    "calm": {"temp_delta": -0.10, "speed": 0.95},
    "tenang": {"temp_delta": -0.10, "speed": 0.95},
    "whisper": {"temp_delta": -0.12, "speed": 0.92, "gain_db": -3.5},
    "whispers": {"temp_delta": -0.12, "speed": 0.92, "gain_db": -3.5},
    "bisik": {"temp_delta": -0.12, "speed": 0.92, "gain_db": -3.5},
    "dramatic": {"temp_delta": 0.06, "speed": 0.93},
    "dramatis": {"temp_delta": 0.06, "speed": 0.93},
    "serious": {"temp_delta": -0.08, "speed": 0.96},
    "serius": {"temp_delta": -0.08, "speed": 0.96},
    "sad": {"temp_delta": -0.10, "speed": 0.91},
    "sedih": {"temp_delta": -0.10, "speed": 0.91},
    "angry": {"temp_delta": 0.14, "speed": 1.06},
    "marah": {"temp_delta": 0.14, "speed": 1.06},
    "fast": {"temp_delta": 0.02, "speed": 1.12},
    "cepat": {"temp_delta": 0.02, "speed": 1.12},
    "slow": {"temp_delta": -0.06, "speed": 0.88},
    "lambat": {"temp_delta": -0.06, "speed": 0.88},
}


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def convert_to_clean_wav(
    input_path: Path,
    output_path: Path,
    sample_rate: int = 24000,
    max_ref_sec: float = 180.0,
) -> None:
    """Convert uploaded audio to clean mono WAV and trim leading/trailing silence for faster cloning."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(input_path),
            "-t",
            str(max_ref_sec),
            "-af",
            "silenceremove=start_periods=1:start_silence=0.1:start_threshold=-45dB",
            "-ac",
            "1",
            "-ar",
            str(sample_rate),
            "-c:a",
            "pcm_s16le",
            str(output_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 1000:
            return
        # Retry without silence filter if audio was very quiet
        cmd_plain = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(input_path),
            "-t",
            str(max_ref_sec),
            "-ac",
            "1",
            "-ar",
            str(sample_rate),
            "-c:a",
            "pcm_s16le",
            str(output_path),
        ]
        res2 = subprocess.run(cmd_plain, capture_output=True, text=True)
        if res2.returncode == 0 and output_path.exists():
            return
    data, sr = sf.read(str(input_path))
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    sf.write(str(output_path), data, sr)


def export_audio_formats(
    wav_data: np.ndarray,
    sr: int,
    base_output_path: Path,
    speed: float = 1.0,
) -> Dict[str, str]:
    """Save WAV and convert to MP3 (192kbps) with optional speed adjustment via ffmpeg."""
    wav_path = base_output_path.with_suffix(".wav")
    mp3_path = base_output_path.with_suffix(".mp3")

    peak = float(np.max(np.abs(wav_data))) if len(wav_data) > 0 else 1.0
    if peak > 0.95:
        wav_data = wav_data * (0.95 / peak)

    sf.write(str(wav_path), wav_data, sr)

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        if abs(speed - 1.0) > 0.01:
            clamped_speed = max(0.5, min(2.0, float(speed)))
            tmp_wav = base_output_path.with_name(base_output_path.stem + "_spd.wav")
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(wav_path),
                    "-filter:a",
                    f"atempo={clamped_speed:.3f}",
                    str(tmp_wav),
                ],
                capture_output=True,
            )
            if tmp_wav.exists():
                tmp_wav.replace(wav_path)

        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(wav_path),
                "-codec:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(mp3_path),
            ],
            capture_output=True,
        )

    return {
        "wav": wav_path.name,
        "mp3": mp3_path.name if mp3_path.exists() else "",
    }


def apply_chunk_dsp(wav: np.ndarray, sr: int, speed: float = 1.0, gain_db: float = 0.0) -> np.ndarray:
    """Apply subtle per-chunk speed/gain styling using ffmpeg when tag hints exist."""
    if abs(gain_db) > 0.1:
        wav = wav * (10.0 ** (gain_db / 20.0))

    if abs(speed - 1.0) <= 0.01:
        return wav

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return wav

    tmp_in = OUTPUTS_DIR / f"_tmp_in_{uuid.uuid4().hex}.wav"
    tmp_out = OUTPUTS_DIR / f"_tmp_out_{uuid.uuid4().hex}.wav"
    try:
        sf.write(str(tmp_in), wav, sr)
        clamped = max(0.75, min(1.35, speed))
        res = subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-i",
                str(tmp_in),
                "-filter:a",
                f"atempo={clamped:.3f}",
                str(tmp_out),
            ],
            capture_output=True,
        )
        if res.returncode == 0 and tmp_out.exists():
            out_wav, _ = sf.read(str(tmp_out))
            return np.asarray(out_wav, dtype=np.float32)
    finally:
        tmp_in.unlink(missing_ok=True)
        tmp_out.unlink(missing_ok=True)
    return wav


def parse_script_to_segments(
    script: str,
    strip_tags: bool = True,
    apply_tag_dynamics: bool = True,
    max_chars: int = 220,
    default_pause: float = 0.25,
) -> List[Dict[str, Any]]:
    """Split a long script (including ElevenLabs-style [tags]) into VRAM-safe chunks."""
    paragraphs = [p.strip() for p in re.split(r"\n+", script) if p.strip()]
    segments: List[Dict[str, Any]] = []

    for p_idx, para in enumerate(paragraphs):
        raw_sentences = re.split(r"(?<=[.!?…])\s+", para)
        for s_idx, sent in enumerate(raw_sentences):
            sent = sent.strip()
            if not sent:
                continue

            tags = re.findall(r"\[([^\]]+)\]", sent)
            pause_after = default_pause
            temp_delta = 0.0
            speed = 1.0
            gain_db = 0.0

            if apply_tag_dynamics:
                for raw_tag in tags:
                    key = raw_tag.strip().lower()
                    if key in PAUSE_TAGS:
                        pause_after = max(pause_after, PAUSE_TAGS[key])
                    for style_key, cfg in STYLE_TAG_HINTS.items():
                        if style_key in key:
                            temp_delta = cfg.get("temp_delta", 0.0)
                            speed = cfg.get("speed", 1.0)
                            gain_db = cfg.get("gain_db", 0.0)
                            break

            clean_text = re.sub(r"\[[^\]]+\]", "", sent) if strip_tags else sent
            clean_text = re.sub(r"\s+", " ", clean_text).strip()

            if not clean_text:
                if segments and pause_after > 0:
                    segments[-1]["pause_after"] = max(segments[-1]["pause_after"], pause_after)
                continue

            sub_chunks: List[str] = []
            if len(clean_text) <= max_chars:
                sub_chunks.append(clean_text)
            else:
                parts = re.split(r"(?<=[,;:])\s+", clean_text)
                buf = ""
                for part in parts:
                    if len(buf) + len(part) + 1 <= max_chars:
                        buf = f"{buf} {part}".strip()
                    else:
                        if buf:
                            sub_chunks.append(buf)
                        buf = part
                if buf:
                    sub_chunks.append(buf)

            for c_idx, chunk in enumerate(sub_chunks):
                is_last_in_sent = c_idx == len(sub_chunks) - 1
                is_last_in_para = is_last_in_sent and (s_idx == len(raw_sentences) - 1)
                extra_pause = 0.40 if is_last_in_para and p_idx < len(paragraphs) - 1 else 0.0
                segments.append(
                    {
                        "text": chunk,
                        "pause_after": (pause_after + extra_pause) if is_last_in_sent else 0.12,
                        "temp_delta": temp_delta,
                        "speed": speed,
                        "gain_db": gain_db,
                    }
                )

    return segments


class VoiceStudioEngine:
    def __init__(self) -> None:
        self.model: Any = None
        self.loaded_model_id: Optional[str] = None
        self.prompt_cache: Dict[str, Any] = {}

    def get_hardware_info(self) -> Dict[str, Any]:
        cuda_ok = torch.cuda.is_available()
        vram_gb = (
            round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 2)
            if cuda_ok
            else 0
        )
        return {
            "cuda_available": cuda_ok,
            "device": "cuda:0" if cuda_ok else "cpu",
            "gpu_name": torch.cuda.get_device_name(0) if cuda_ok else "CPU Only",
            "vram_gb": vram_gb,
            "loaded_model": self.loaded_model_id,
            "ffmpeg_available": shutil.which("ffmpeg") is not None,
        }

    def _recommended_batch_size(self) -> int:
        if not torch.cuda.is_available():
            return 1
        vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
        if vram_gb >= 12:
            return 4
        if vram_gb >= 6:
            return 3
        return 2  # Safe speed boost on 4GB RTX 3050 (auto-falls back to 1 on OOM)

    def unload_model(self) -> None:
        self.model = None
        self.loaded_model_id = None
        self.prompt_cache.clear()
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def load_model(self, model_id: str) -> None:
        if self.loaded_model_id == model_id and self.model is not None:
            return

        self.unload_model()

        from qwen_tts import Qwen3TTSModel

        cuda_ok = torch.cuda.is_available()
        device_map = "cuda:0" if cuda_ok else "cpu"
        dtype = torch.bfloat16 if cuda_ok else torch.float32

        load_kwargs: Dict[str, Any] = {
            "device_map": device_map,
            "dtype": dtype,
        }
        if cuda_ok:
            load_kwargs["attn_implementation"] = "sdpa"

        try:
            self.model = Qwen3TTSModel.from_pretrained(model_id, **load_kwargs)
        except Exception:
            load_kwargs.pop("attn_implementation", None)
            self.model = Qwen3TTSModel.from_pretrained(model_id, **load_kwargs)

        self.loaded_model_id = model_id

    # --- Voice Library ---
    def list_voices(self) -> List[Dict[str, Any]]:
        return _read_json(VOICES_INDEX, [])

    def add_voice(self, name: str, src_path: Path, ref_text: str = "") -> Dict[str, Any]:
        voice_id = uuid.uuid4().hex[:10]
        wav_name = f"voice_{voice_id}.wav"
        dest_wav = VOICES_DIR / wav_name
        convert_to_clean_wav(src_path, dest_wav)

        info = sf.info(str(dest_wav))
        entry = {
            "id": voice_id,
            "name": name.strip() or f"Suara {voice_id}",
            "filename": wav_name,
            "ref_text": ref_text.strip(),
            "duration_sec": round(info.duration, 2),
            "created_at": int(time.time()),
        }
        voices = self.list_voices()
        voices.insert(0, entry)
        _write_json(VOICES_INDEX, voices)
        return entry

    def delete_voice(self, voice_id: str) -> bool:
        voices = self.list_voices()
        target = next((v for v in voices if v["id"] == voice_id), None)
        if not target:
            return False
        (VOICES_DIR / target["filename"]).unlink(missing_ok=True)
        voices = [v for v in voices if v["id"] != voice_id]
        _write_json(VOICES_INDEX, voices)
        for k in list(self.prompt_cache.keys()):
            if k.startswith(f"{voice_id}:"):
                self.prompt_cache.pop(k, None)
        return True

    def get_voice(self, voice_id: str) -> Optional[Dict[str, Any]]:
        return next((v for v in self.list_voices() if v["id"] == voice_id), None)

    # --- History ---
    def list_history(self) -> List[Dict[str, Any]]:
        return _read_json(HISTORY_INDEX, [])

    def add_history(self, item: Dict[str, Any]) -> None:
        history = self.list_history()
        history.insert(0, item)
        _write_json(HISTORY_INDEX, history[:50])

    # --- Generation ---
    def _get_or_create_prompt(self, voice: Dict[str, Any], x_vector_only: bool) -> Any:
        ref_text = voice.get("ref_text", "").strip()
        effective_xvec = x_vector_only or (len(ref_text) == 0)
        cache_key = f"{voice['id']}:{self.loaded_model_id}:{effective_xvec}:{ref_text}"
        if cache_key in self.prompt_cache:
            return self.prompt_cache[cache_key]

        ref_audio_path = str(VOICES_DIR / voice["filename"])
        # Cap reference audio to first 15 seconds in memory so long uploads (e.g. 2 min) never OOM 4GB VRAM
        audio_data, audio_sr = sf.read(ref_audio_path)
        if audio_data.ndim > 1:
            audio_data = np.mean(audio_data, axis=1)
        max_samples = int(audio_sr * 15)
        if len(audio_data) > max_samples:
            audio_data = audio_data[:max_samples]
        ref_input = (np.asarray(audio_data, dtype=np.float32), int(audio_sr))

        prompt = self.model.create_voice_clone_prompt(
            ref_audio=ref_input,
            ref_text=None if effective_xvec else ref_text,
            x_vector_only_mode=effective_xvec,
        )
        self.prompt_cache[cache_key] = prompt
        return prompt

    def _run_clone_batch(
        self,
        texts: List[str],
        language: str,
        voice_clone_prompt: Any,
        temperature: float,
        top_p: float,
    ) -> tuple[List[np.ndarray], int]:
        """Run batched voice cloning with automatic OOM fallback to sequential."""
        langs = [language] * len(texts)
        try:
            with torch.inference_mode():
                try:
                    wavs, sr = self.model.generate_voice_clone(
                        text=texts,
                        language=langs,
                        voice_clone_prompt=voice_clone_prompt,
                        temperature=temperature,
                        top_p=top_p,
                    )
                except TypeError:
                    wavs, sr = self.model.generate_voice_clone(
                        text=texts,
                        language=langs,
                        voice_clone_prompt=voice_clone_prompt,
                    )
            return [np.asarray(w, dtype=np.float32) for w in wavs], int(sr)
        except (torch.cuda.OutOfMemoryError, RuntimeError):
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            # Safe sequential fallback
            out_wavs: List[np.ndarray] = []
            sr = 24000
            for t in texts:
                with torch.inference_mode():
                    try:
                        w, sr = self.model.generate_voice_clone(
                            text=t,
                            language=language,
                            voice_clone_prompt=voice_clone_prompt,
                            temperature=temperature,
                            top_p=top_p,
                        )
                    except TypeError:
                        w, sr = self.model.generate_voice_clone(
                            text=t,
                            language=language,
                            voice_clone_prompt=voice_clone_prompt,
                        )
                out_wavs.append(np.asarray(w[0], dtype=np.float32))
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            return out_wavs, int(sr)

    def generate(
        self,
        text: str,
        model_id: str = "Qwen/Qwen3-TTS-12Hz-0.6B-Base",
        voice_id: Optional[str] = None,
        language: str = "Auto",
        x_vector_only: bool = False,
        strip_tags: bool = True,
        apply_tag_dynamics: bool = True,
        speed: float = 1.0,
        pause_sec: float = 0.25,
        temperature: float = 0.7,
        top_p: float = 0.9,
        progress_cb: Optional[Callable[[int, int, str], None]] = None,
    ) -> Dict[str, Any]:
        if progress_cb:
            progress_cb(0, 1, f"Memuat model {model_id}...")
        self.load_model(model_id)

        segments = parse_script_to_segments(
            script=text,
            strip_tags=strip_tags,
            apply_tag_dynamics=apply_tag_dynamics,
            max_chars=220,
            default_pause=pause_sec,
        )
        if not segments:
            raise ValueError("Naskah kosong setelah diproses.")

        is_custom_model = "customvoice" in model_id.lower() or "indonesian" in model_id.lower()
        voice = self.get_voice(voice_id) if voice_id else None

        if not is_custom_model and voice is None:
            raise ValueError("Pilih atau upload sampel suara terlebih dahulu untuk Voice Cloning.")

        voice_clone_prompt = None
        if not is_custom_model and voice is not None:
            if progress_cb:
                progress_cb(0, len(segments), f"Menganalisis karakter suara '{voice['name']}'...")
            voice_clone_prompt = self._get_or_create_prompt(voice, x_vector_only=x_vector_only)

        all_audio: List[np.ndarray] = []
        sample_rate = 24000
        total = len(segments)
        batch_size = self._recommended_batch_size() if not is_custom_model else 1

        idx = 0
        while idx < total:
            # Group consecutive segments with identical temp_delta into a fast GPU batch
            batch_segs = [segments[idx]]
            base_td = segments[idx]["temp_delta"]
            while (
                len(batch_segs) < batch_size
                and idx + len(batch_segs) < total
                and segments[idx + len(batch_segs)]["temp_delta"] == base_td
            ):
                batch_segs.append(segments[idx + len(batch_segs)])

            end_idx = idx + len(batch_segs)
            if progress_cb:
                progress_cb(idx, total, f"Generate bagian {idx + 1}–{end_idx}/{total} (batch {len(batch_segs)}x)...")

            seg_temp = max(0.2, min(1.2, temperature + base_td))

            if is_custom_model:
                with torch.inference_mode():
                    wavs, sr = self.model.generate_custom_voice(
                        text=batch_segs[0]["text"],
                        language="Indonesian" if "indonesian" in model_id.lower() else language,
                        speaker="indonesian_speaker" if "indonesian" in model_id.lower() else "Vivian",
                    )
                batch_wavs = [np.asarray(wavs[0], dtype=np.float32)]
                sample_rate = int(sr)
            else:
                batch_wavs, sample_rate = self._run_clone_batch(
                    texts=[s["text"] for s in batch_segs],
                    language=language,
                    voice_clone_prompt=voice_clone_prompt,
                    temperature=seg_temp,
                    top_p=top_p,
                )

            for offset, (seg, chunk_wav) in enumerate(zip(batch_segs, batch_wavs)):
                global_i = idx + offset
                if apply_tag_dynamics and (abs(seg["speed"] - 1.0) > 0.01 or abs(seg["gain_db"]) > 0.1):
                    chunk_wav = apply_chunk_dsp(chunk_wav, sample_rate, seg["speed"], seg["gain_db"])
                all_audio.append(chunk_wav)
                if global_i < total - 1 and seg["pause_after"] > 0:
                    all_audio.append(np.zeros(int(sample_rate * seg["pause_after"]), dtype=np.float32))

            if torch.cuda.is_available():
                torch.cuda.empty_cache()

            idx = end_idx

        merged = np.concatenate(all_audio) if all_audio else np.zeros(1, dtype=np.float32)
        gen_id = f"vo_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        out_base = OUTPUTS_DIR / gen_id

        if progress_cb:
            progress_cb(total, total, "Menyimpan WAV & MP3...")

        files = export_audio_formats(merged, sample_rate, out_base, speed=speed)
        duration_sec = round(len(merged) / float(sample_rate) / max(0.5, speed), 2)

        record = {
            "id": gen_id,
            "voice_name": voice["name"] if voice else model_id.split("/")[-1],
            "model_id": model_id,
            "language": language,
            "text_preview": text.strip()[:140],
            "duration_sec": duration_sec,
            "chunks": total,
            "wav_url": f"/outputs/{files['wav']}",
            "mp3_url": f"/outputs/{files['mp3']}" if files["mp3"] else "",
            "created_at": int(time.time()),
        }
        self.add_history(record)
        return record
