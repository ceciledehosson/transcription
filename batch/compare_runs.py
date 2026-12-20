#!/usr/bin/env python3
"""Comparer deux sorties de transcription du même fichier, sans établir de référence.

Les écarts textuels ne sont pas des erreurs validées. Le rapport est un support
privé de vérification à l'écoute, potentiellement porteur de données personnelles.
Compatible avec les sorties Faster-Whisper de transcribe_batch.py.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import statistics
import unicodedata
from pathlib import Path


def load_result(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    manifest = json.loads((path.parent / "termine.json").read_text(encoding="utf-8"))
    config = json.loads((path.parent.parent / "configuration.json").read_text(encoding="utf-8"))
    if not manifest.get("source_sha256"):
        raise ValueError(f"Empreinte source absente : {path}")
    return data, manifest, config


def tokenize(data):
    """Conserver les mots et leurs temps approximatifs ; segment en repli."""
    chars = []
    text = ""
    for i, segment in enumerate(data["segments"], 1):
        words = segment.get("words") or []
        raw = str(segment.get("text") or "")
        joined = "".join(str(w.get("word") or "") for w in words)
        if words and joined.strip() == raw.strip() and all(
            isinstance(w.get("start"), (int, float))
            and isinstance(w.get("end"), (int, float))
            and math.isfinite(w["start"]) and math.isfinite(w["end"]) for w in words
        ):
            for word in words:
                value = str(word.get("word") or "")
                text += value
                chars.extend([(word["start"], word["end"], i)] * len(value))
        else:
            text += raw
            chars.extend([(segment.get("start"), segment.get("end"), i)] * len(raw))
        text += " "
        chars.append((segment.get("end"), segment.get("end"), i))
    tokens = []
    for m in re.finditer(r"[^\W_]+", text, flags=re.UNICODE):
        a,b = m.span()
        tokens.append(dict(text=m.group(), norm=unicodedata.normalize("NFC",m.group()).casefold(),
                           start=chars[a][0], end=chars[b-1][1], segment=chars[a][2], a=a, b=b))
    return text,tokens


def stamp(t):
    if t is None:
        return "?"
    ms=round(t*1000)
    h,r=divmod(ms,3600000); m,r=divmod(r,60000); s,ms=divmod(r,1000)
    return f"{h:02}:{m:02}:{s:02}.{ms:03}"


def span(tokens,i,j):
    if i<j:
        return tokens[i]["start"],tokens[j-1]["end"]
    return tokens[i-1]["end"] if i else 0, tokens[i]["start"] if i<len(tokens) else None


def excerpt(text,tokens,i,j):
    return text[tokens[i]["a"]:tokens[j-1]["b"]].strip() if i<j else "(aucun token aligné)"


def window(text,tokens,i,j,pad=4):
    a=max(0,i-pad); b=min(len(tokens),j+pad)
    return excerpt(text,tokens,a,b)


def gaps(data,threshold):
    segments=data["segments"]
    duration=data.get("duration")
    if not segments:
        return [(0,duration)] if duration is not None and duration>=threshold else []
    intervals=[(0, segments[0]["start"])]
    intervals += [(a["end"], b["start"]) for a,b in zip(segments,segments[1:])]
    if duration is not None:
        intervals.append((segments[-1]["end"],duration))
    return [(a,b) for a,b in intervals if a is not None and b is not None and b-a>=threshold]


def write_report(left,right,destination,threshold=3):
    ad,am,ac=load_result(left); bd,bm,bc=load_result(right)
    if am["source_sha256"] != bm["source_sha256"]:
        raise ValueError("Les fichiers audio sources ont des empreintes différentes : comparaison refusée.")
    at,a=tokenize(ad); bt,b=tokenize(bd)
    matcher=difflib.SequenceMatcher(None,[x["norm"] for x in a],[x["norm"] for x in b],autojunk=False)
    ops=matcher.get_opcodes()
    eq=sum(j-i for op,i,j,k,l in ops if op=="equal")
    drift=[]
    for op,i,j,k,l in ops:
        if op!="equal":continue
        for p,q in zip(a[i:j],b[k:l]):
            if None not in (p["start"],p["end"],q["start"],q["end"]):
                drift.append(abs((p["start"]+p["end"]-q["start"]-q["end"])/2))
    changes=[x for x in ops if x[0]!="equal"]
    out=["COMPARAISON DE DEUX TRANSCRIPTIONS — AUDIT TEXTUEL",
         "Ce rapport est privé ; ne pas le publier dans GitHub.",
         "Même fichier source vérifié par SHA-256 : "+str(am["source_sha256"]),
         "Les écarts ne sont pas des erreurs validées. L'audio original est nécessaire pour confirmer omissions, ajouts et substitutions.",
         "Alignement SequenceMatcher de tokens alphabétiques/numériques (casse et ponctuation neutralisées ; apostrophes séparées). Ce n'est pas un calcul de WER.",
         "Les limites temporelles sont estimées par les modèles ; certaines correspondances peuvent être décalées, notamment dans les répétitions.",
         ""]
    for label,data,manifest,config,tokens in [
        ("A",ad,am,ac,a),("B",bd,bm,bc,b)]:
        out.extend([f"{label} : modèle={config.get('model')}, VAD={config.get('vad')}, batch demandé={config.get('batch_size')}, diarisation={config.get('diarize')}",
                    f"  Source : {manifest.get('source_file')}",
                    f"  Durée={data.get('duration')} s ; durée après VAD={data.get('duration_after_vad')} s ; calcul={manifest.get('elapsed_s')} s",
                    f"  Segments={len(data['segments'])} ; mots (espaces)={sum(len(str(s.get('text','')).split()) for s in data['segments'])} ; tokens normalisés={len(tokens)}",
                    ""])
    if ac.get("vad")!=bc.get("vad") and (int(ac.get("batch_size") or 1)>1 or int(bc.get("batch_size") or 1)>1):
        out.extend(["ATTENTION : dans le moteur utilisé ici, sans VAD, le traitement passe en mode standard ; avec VAD et batch > 1, il utilise le pipeline batch. Cette comparaison ne permet donc pas d'isoler le seul effet VAD.",""])
    out.extend([f"Tokens alignés identiques : {eq}. Similarité symétrique (2 × alignés / somme des tokens) : {matcher.ratio()*100:.2f} %.",
        f"Blocs divergents : {len(changes)}. Tokens non appariés A={len(a)-eq}, B={len(b)-eq}.",
        f"Décalage temporel médian des tokens correspondants : {statistics.median(drift):.3f} s ; décalages > 5 s : {sum(x>5 for x in drift)}." if drift else "Décalage temporel non calculable.",
        "",f"INTERVALLES DE {threshold:g} S OU PLUS SANS SEGMENT"])
    for label,data,other in [("A",ad,b),("B",bd,a)]:
        out.append(f"Version {label} :")
        for start,end in gaps(data,threshold):
            words=[w["text"] for w in other if None not in (w["start"],w["end"]) and start<=(w["start"]+w["end"])/2<end]
            out.append(f"  {stamp(start)} – {stamp(end)} ({end-start:.2f} s). Tokens de l'autre version dans cet intervalle : {' '.join(words) if words else '(aucun)'}")
        out.append("")
    out.extend(["ÉCARTS TEXTUELS — tous les blocs divergents","Insertion/suppression désigne uniquement la différence de B relativement à A, pas une omission prouvée dans l'audio.",""])
    for n,(op,i,j,k,l) in enumerate(changes,1):
        la,ra=span(a,i,j); lb,rb=span(b,k,l)
        out.extend([f"{n:03} — {op} — A {stamp(la)} – {stamp(ra)} ; B {stamp(lb)} – {stamp(rb)}",
                    f"  A : {excerpt(at,a,i,j)}",
                    f"  B : {excerpt(bt,b,k,l)}",
                    f"  Contexte A : {window(at,a,i,j)}",
                    f"  Contexte B : {window(bt,b,k,l)}",""])
    destination.write_text("\n".join(out)+"\n",encoding="utf-8")
    return {"a_tokens":len(a),"b_tokens":len(b),"matches":eq,"ratio":matcher.ratio(),"changes":len(changes)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("a",type=Path,help="premier segments.json")
    parser.add_argument("b",type=Path,help="second segments.json")
    parser.add_argument("--output",type=Path,required=True,help="rapport texte privé")
    parser.add_argument("--gap-seconds",type=float,default=3)
    args=parser.parse_args()
    if args.gap_seconds<=0:parser.error("--gap-seconds doit être positif")
    if args.output.exists():parser.error("Le rapport existe déjà : choisir un autre nom.")
    report=write_report(args.a,args.b,args.output,args.gap_seconds)
    print(report)

if __name__=="__main__":
    main()
