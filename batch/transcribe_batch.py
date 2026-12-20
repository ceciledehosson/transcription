#!/usr/bin/env python3
"""Transcrire un corpus audio, avec reprise et sorties traçables.

Aucun service d'inférence distant n'est appelé. Les modèles et dépendances
peuvent être téléchargés au premier lancement. Lieu de calcul = machine
exécutant ce script (y compris une VM Colab le cas échéant).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata as md
import json
import math
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

SCHEMA = 1
RUNNER = "2.0-preview"
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus",
                    ".wma", ".webm", ".mp4", ".mkv", ".mov", ".aiff", ".aif"}
OUTPUTS = ("segments.json", "segments.csv", "transcription.txt", "sous_titres.srt")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def json_default(value: Any) -> Any:
    # Les sorties de certains moteurs contiennent des scalaires NumPy.
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"Type JSON non pris en charge : {type(value).__name__}")


def json_clean(value: Any) -> Any:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: json_clean(val) for key, val in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_clean(val) for val in value]
    if value is None or isinstance(value, (int, str, bool)):
        return value
    return json_clean(json_default(value))


def json_bytes(data: Any) -> bytes:
    return json.dumps(json_clean(data), ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")


def atomic_write(path: Path, data: bytes) -> None:
    temporary = path.with_name(path.name + ".part")
    temporary.write_bytes(data)
    temporary.replace(path)


def atomic_json(path: Path, data: Any) -> None:
    atomic_write(path, json_bytes(data))


def stable_hash(data: Any) -> str:
    payload = json.dumps(data, ensure_ascii=False, sort_keys=True, default=json_default)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def versions(diarize: bool) -> dict[str, str]:
    packages = ["faster-whisper", "ctranslate2", "av", "onnxruntime"]
    if diarize:
        packages += ["whisperx", "pyannote-audio", "torch", "torchaudio", "transformers"]
    found = {"python": platform.python_version()}
    for package in packages:
        try:
            found[package] = md.version(package)
        except md.PackageNotFoundError:
            found[package] = "non installé"
    return found


def collect_audio(source: Path) -> list[tuple[Path, Path]]:
    source = source.expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(source)
    if source.is_file():
        if source.suffix.lower() not in AUDIO_EXTENSIONS:
            raise ValueError(f"Format non pris en charge : {source.suffix}")
        return [(source, Path(source.name))]
    found = [(p, p.relative_to(source)) for p in source.rglob("*")
             if p.is_file() and not p.is_symlink() and p.suffix.lower() in AUDIO_EXTENSIONS]
    return sorted(found, key=lambda x: x[1].as_posix().casefold())


def clean_seconds(value: Any) -> float | None:
    if value is None:
        return None
    try:
        v = float(value)
        return max(0.0, v) if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def timestamp(seconds: float, separator: str = ".") -> str:
    ms = max(0, round(seconds * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{separator}{ms:03d}"


def speaker_labels(segments: list[dict[str, Any]]) -> dict[str, str]:
    labels: dict[str, str] = {}
    for segment in segments:
        raw = segment.get("speaker")
        if raw is not None and str(raw) not in labels:
            labels[str(raw)] = f"Locuteur {len(labels) + 1}"
    return labels


def write_outputs(folder: Path, result: dict[str, Any], relative: Path) -> None:
    import io

    segments = result.get("segments", [])
    label_map = speaker_labels(segments)
    payload = dict(result, source_file=relative.as_posix(), speaker_mapping=label_map)
    atomic_json(folder / "segments.json", payload)
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["fichier", "segment", "debut_s", "fin_s", "locuteur", "texte"])
    txt: list[str] = []
    srt: list[str] = []
    count = 0

    for idx, seg in enumerate(segments, 1):
        start = clean_seconds(seg.get("start"))
        end = clean_seconds(seg.get("end"))
        raw_speaker = seg.get("speaker")
        # Aucune étiquette inventée si la diarisation n'a pas attribué le segment.
        label = label_map.get(str(raw_speaker), "") if raw_speaker is not None else ""
        if not label and result.get("diarized"):
            label = "Locuteur indéterminé"
        spoken = str(seg.get("text") or "").strip().replace("\r", " ").replace("\n", " ")
        writer.writerow([relative.as_posix(), idx, start if start is not None else "",
                         end if end is not None else "", label, spoken])
        times = f"[{timestamp(start)} – {timestamp(end)}]" if start is not None and end is not None else "[temps indéterminé]"
        prefix = f"{label} " if label else ""
        txt.append(f"{times} {prefix}{spoken}".rstrip())
        if start is not None and end is not None and spoken:
            count += 1
            srt.append(f"{count}\n{timestamp(start, ',')} --> {timestamp(max(start, end), ',')}\n{prefix}{spoken}\n")
    atomic_write(folder / "segments.csv", buffer.getvalue().encode("utf-8-sig"))
    atomic_write(folder / "transcription.txt", ("\n\n".join(txt) + ("\n" if txt else "")).encode("utf-8"))
    atomic_write(folder / "sous_titres.srt", ("\n".join(srt) + ("\n" if srt else "")).encode("utf-8"))


class FastWhisper:
    def __init__(self, config: dict[str, Any]):
        from faster_whisper import BatchedInferencePipeline, WhisperModel

        self.config = config
        self.model = WhisperModel(config["model"], device=config["device"],
                                  compute_type=config["compute_type"], cpu_threads=config["cpu_threads"])
        # Sans VAD, traitement standard : ne pas masquer les prises de parole faibles
        # par le découpage automatique en régions de parole.
        self.pipeline_class = BatchedInferencePipeline
        self.use_batch = config["vad"] and config["batch_size"] > 1

    def transcribe(self, audio: Path) -> dict[str, Any]:
        from dataclasses import asdict

        c = self.config
        kwargs = dict(language=c["language"], beam_size=5, vad_filter=c["vad"],
                      word_timestamps=True, task="transcribe", condition_on_previous_text=False)
        if c["vad"]:
            kwargs["vad_parameters"] = {"threshold": 0.35, "min_silence_duration_ms": 1000,
                                        "speech_pad_ms": 400}
        if self.use_batch:
            # Nouveau wrapper par fichier ; le modèle GPU reste chargé.
            pipeline = self.pipeline_class(model=self.model)
            iterator, info = pipeline.transcribe(str(audio), batch_size=c["batch_size"], **kwargs)
        else:
            iterator, info = self.model.transcribe(str(audio), **kwargs)
        segments = [asdict(segment) for segment in iterator]
        return {"language": info.language, "duration": info.duration,
                "duration_after_vad": getattr(info, "duration_after_vad", None),
                "diarized": False, "segments": segments}


class WhisperXDiarization:
    def __init__(self, config: dict[str, Any]):
        import whisperx
        from whisperx.diarize import DiarizationPipeline

        token = os.environ.get("HF_TOKEN")
        if not token:
            raise RuntimeError("Diarisation : HF_TOKEN absent (ne pas l'écrire dans le code).")
        self.wx = whisperx
        self.config = config
        device = config["device"]
        self.model = whisperx.load_model(config["model"], device, compute_type=config["compute_type"],
                                          language=config["language"])
        self.align_model, self.align_metadata = whisperx.load_align_model(language_code=config["language"], device=device)
        self.diarizer = DiarizationPipeline(model_name="pyannote/speaker-diarization-community-1",
                                            token=token, device=device)

    def transcribe(self, audio: Path) -> dict[str, Any]:
        from whisperx.diarize import assign_word_speakers

        c = self.config
        signal = self.wx.load_audio(str(audio))
        result = self.model.transcribe(signal, batch_size=c["batch_size"], language=c["language"])
        if result.get("segments"):
            result = self.wx.align(result["segments"], self.align_model, self.align_metadata,
                                    signal, c["device"], return_char_alignments=False)
            options = {"num_speakers": c["num_speakers"]} if c["num_speakers"] else {}
            diarized = self.diarizer(signal, **options)
            result = assign_word_speakers(diarized, result)
        result["language"] = c["language"]
        result["duration"] = len(signal) / 16000
        result["diarized"] = True
        return result


def make_engine(config: dict[str, Any]):
    return WhisperXDiarization(config) if config["diarize"] else FastWhisper(config)


def is_complete(folder: Path, source_hash: str, config_hash: str) -> bool:
    try:
        record = json.loads((folder / "termine.json").read_text(encoding="utf-8"))
        if record["source_sha256"] != source_hash or record["config_sha256"] != config_hash:
            return False
        return all((folder / name).is_file() and sha256_file(folder / name) == record["outputs"][name] for name in OUTPUTS)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def safe_error(exc: Exception) -> str:
    message = str(exc)
    token = os.environ.get("HF_TOKEN")
    return message.replace(token, "[secret]") if token else message


def run_batch(files: list[tuple[Path, Path]], destination: Path, config: dict[str, Any],
              factory: Callable = make_engine, force: bool = False) -> dict[str, Any]:
    config_hash = stable_hash(config)
    run_dir = destination / ("run_" + config_hash[:16])
    run_dir.mkdir(parents=True, exist_ok=True)
    atomic_json(run_dir / "configuration.json", config)
    engine = None
    counts = {"total": len(files), "done": 0, "skipped": 0, "failed": 0}
    entries = []
    for index, (audio, relative) in enumerate(files, 1):
        # Inclure l'extension et les sous-dossiers évite les collisions de noms.
        folder = run_dir / relative
        folder.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        print(f"\n[{index}/{len(files)}] {relative.as_posix()}", flush=True)
        try:
            fingerprint = sha256_file(audio)
            if not force and is_complete(folder, fingerprint, config_hash):
                print("  Déjà terminé et vérifié.", flush=True)
                counts["skipped"] += 1
                entries.append({"fichier": relative.as_posix(), "statut": "deja_termine"})
                continue
            (folder / "termine.json").unlink(missing_ok=True)
            if engine is None:
                engine = factory(config)
            result = engine.transcribe(audio)
            write_outputs(folder, result, relative)
            elapsed = round(time.monotonic() - started, 2)
            record = {"schema": SCHEMA, "source_file": relative.as_posix(), "source_sha256": fingerprint,
                      "source_size_bytes": audio.stat().st_size, "config_sha256": config_hash,
                      "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                      "duration_s": result.get("duration"), "elapsed_s": elapsed,
                      "n_segments": len(result.get("segments", [])),
                      "outputs": {name: sha256_file(folder / name) for name in OUTPUTS}}
            atomic_json(folder / "termine.json", record)
            (folder / "erreur.json").unlink(missing_ok=True)
            counts["done"] += 1
            entries.append({"fichier": relative.as_posix(), "statut": "termine", "duree_s": record["duration_s"], "calcul_s": elapsed})
            print(f"  Terminé en {elapsed}s ; {record['n_segments']} segments.", flush=True)
        except Exception as exc:
            counts["failed"] += 1
            message = safe_error(exc)
            atomic_json(folder / "erreur.json", {"type": type(exc).__name__, "message": message})
            entries.append({"fichier": relative.as_posix(), "statut": "echec", "type": type(exc).__name__})
            print(f"  ÉCHEC ({type(exc).__name__}) : {message}", file=sys.stderr, flush=True)
            # Une exception de traitement ne valide aucun fichier ; les autres restent relançables.
            # Après OOM, reconstruire le moteur au prochain fichier.
            if "out of memory" in message.lower() or "cuda_error_out_of_memory" in message.lower():
                engine = None
                import gc
                gc.collect()
                if "torch" in sys.modules:
                    sys.modules["torch"].cuda.empty_cache()
        atomic_json(run_dir / "bilan_dernier_lancement.json", {"compteurs": counts, "fichiers": entries})
    atomic_json(run_dir / "bilan_dernier_lancement.json", {"compteurs": counts, "fichiers": entries})
    print(f"\nBilan : {counts} — {run_dir}", flush=True)
    return counts


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Fichier ou dossier d'enregistrements")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    parser.add_argument("--model", default="large-v3", choices=["tiny", "base", "small", "medium", "large-v3", "turbo"])
    parser.add_argument("--language", default="fr")
    parser.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    parser.add_argument("--compute-type", choices=["float16", "float32", "int8", "int8_float16"], default=None)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--cpu-threads", type=int, default=4)
    parser.add_argument("--diarize", action="store_true", help="WhisperX + pyannote (HF_TOKEN requis)")
    parser.add_argument("--num-speakers", type=int, default=0, help="0 = estimation libre ; sinon nombre exact (diarisation)")
    parser.add_argument("--no-vad", action="store_true", help="Mode Faster-Whisper standard, sans préfiltrage de parole")
    parser.add_argument("--dry-run", action="store_true", help="Inventaire, sans charger de modèle")
    parser.add_argument("--force", action="store_true", help="Retraiter même les sorties déjà vérifiées")
    args = parser.parse_args(argv)
    if args.batch_size < 1 or args.cpu_threads < 1 or args.num_speakers < 0:
        parser.error("batch-size et cpu-threads doivent être positifs ; num-speakers >= 0")
    if args.diarize and args.no_vad:
        parser.error("--no-vad s'applique seulement à Faster-Whisper sans diarisation.")
    if not args.diarize and args.num_speakers:
        parser.error("--num-speakers nécessite --diarize")
    if args.device == "cpu" and args.compute_type in {"float16", "int8_float16"}:
        parser.error("Calcul CPU : utiliser int8 ou float32.")
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    files = collect_audio(args.source)
    if not files:
        print("Aucun fichier audio compatible trouvé.", file=sys.stderr)
        return 2
    print(f"{len(files)} fichier(s), {sum(p.stat().st_size for p, _ in files)/1e9:.2f} Go")
    if args.dry_run:
        for _, name in files:
            print(name.as_posix())
        return 0
    source_path = args.source.expanduser().resolve()
    destination = args.output_dir.expanduser().resolve()
    if source_path.is_dir() and (destination == source_path or source_path in destination.parents):
        print("Le dossier de sortie doit être distinct du dossier d'entrée.", file=sys.stderr)
        return 2
    if args.diarize and not os.environ.get("HF_TOKEN"):
        print("HF_TOKEN requis uniquement pour la diarisation.", file=sys.stderr)
        return 2
    config = {"schema": SCHEMA, "runner": RUNNER, "runner_sha256": sha256_file(Path(__file__)), "model": args.model, "language": args.language,
              "device": args.device, "compute_type": args.compute_type or ("float16" if args.device == "cuda" else "int8"),
              "batch_size": args.batch_size, "cpu_threads": args.cpu_threads,
              "diarize": args.diarize, "num_speakers": args.num_speakers,
              "vad": not args.no_vad, "packages": versions(args.diarize)}
    counts = run_batch(files, destination, config, force=args.force)
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
