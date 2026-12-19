"""`rd` command line.

  rd clone-voice [samples…]          one-time: Fish Audio voice clone from your recordings
  rd stills [--only NAME]            one-time: Kling anchor stills from your headshots
  rd base-clip [--from FILE]         one-time, for MuseTalk: idle anchor clip (Kling, or import one)
  rd run --edition morning           per edition: feed -> script -> voice -> avatar -> b-roll -> MP4s
  rd handoff --out DIR               backup: voice parts + plan for a Higgsfield avatar (Kling API down)
  rd import --out DIR clip.mp4 …     backup: bring the finished clips back, then `rd run --out DIR`
"""

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

from . import backup, captions, edition, fish, kling, media, musetalk, writer
from .config import PROMPTS, ROOT, PipelineError, asset, load_config, load_env, log, read_json, write_json

STEPS = ["edition", "script", "voice", "words", "avatar", "broll", "assemble"]


# ---- one-time setup ----------------------------------------------------------------------

def cmd_clone_voice(args, cfg) -> None:
    samples = [Path(p) for p in args.samples] or sorted(
        p for p in (ROOT / "assets/voice_samples").glob("*") if p.suffix.lower() in (".wav", ".mp3", ".m4a", ".flac")
    )
    if not samples:
        raise PipelineError("No samples. Record prompts/04_voice_recording_script.md into assets/voice_samples/.")
    if not args.i_own_this_voice:
        raise PipelineError("Pass --i-own-this-voice to confirm these recordings are of your own voice.")
    total = sum(media.duration(p) for p in samples)
    log(f"Cloning from {len(samples)} sample(s), {total:.0f}s total")
    if total < 10:
        raise PipelineError("Need at least 10 seconds of speech (60–180 s recommended).")
    model_id = fish.clone_voice(samples, args.title, cfg)
    log(f"Voice created: {model_id}\nAdd this line to rising_dose/.env:\n  FISH_VOICE_ID={model_id}")


def _still_prompts() -> tuple[dict, str]:
    text = (PROMPTS / "02_avatar_stills.ART.md").read_text()
    prompts = dict(re.findall(r"### \d+\. `(\w+)`[^\n]*\n```\n(.*?)\n```", text, re.S))
    negative = re.search(r"### Negative prompt[^\n]*\n```\n(.*?)\n```", text, re.S).group(1)
    return prompts, negative


def cmd_stills(args, cfg) -> None:
    prompts, negative = _still_prompts()
    face = asset("assets/reference/headshot_front.jpg")
    out_dir = asset("assets/anchor")
    record = read_json(out_dir / "stills.json", {})
    for name, prompt in prompts.items():
        if args.only and name != args.only:
            continue
        out = out_dir / f"{name}.png"
        if out.exists() and not args.force:
            log(f"{out.name} exists (use --force to regenerate)")
            continue
        aspect = "9:16" if name.endswith("9x16") else "16:9"
        if args.dry_run:
            log(f"[dry-run] Kling image {cfg['kling']['image_model']} {aspect}: {name}")
            continue
        payload = kling.still_payload(prompt, negative, face, aspect, cfg)
        task = kling.submit(cfg["kling"]["image_endpoint"], payload, cfg)
        result = kling.wait(cfg["kling"]["image_endpoint"], task, cfg)
        url = kling.result_url(result, "images")
        kling.download(url, out)
        record[name] = {"task_id": task, "prompt": prompt, "negative_prompt": negative, "aspect_ratio": aspect,
                        "model": cfg["kling"]["image_model"], "image_reference": cfg["kling"]["image_reference"],
                        "url": url, "created": dt.datetime.now().isoformat(timespec="seconds")}
        write_json(out_dir / "stills.json", record)
        log(f"Saved {out}")


def _prompt_block(name: str, heading: str = "PROMPT") -> str:
    return re.search(rf"## {heading}\n```\n(.*?)\n```", (PROMPTS / name).read_text(), re.S).group(1)


def cmd_base_clip(args, cfg) -> None:
    """The idle anchor clip MuseTalk re-lips for every edition: made once with Kling
    image-to-video from the presenter still, or imported from a clip made elsewhere."""
    out = asset(cfg["video"]["base_clip"])
    if out.exists() and not args.force:
        log(f"{out} exists (use --force to replace it)")
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.src:
        src = Path(args.src)
        if not src.exists():
            raise PipelineError(f"{src} not found.")
        media.normalize_clip(src, out)
        log(f"Saved {out} ({media.duration(out):.1f}s) from {src.name}")
        return
    still = asset(cfg["video"]["presenter_still"])
    if not still.exists():
        raise PipelineError(f"{still} is missing. Run `rd stills` first.")
    kc = cfg["kling"]
    if args.dry_run:
        log(f"[dry-run] Kling image-to-video {kc['i2v_model']} {kc['i2v_mode']} {kc['i2v_seconds']}s: idle base clip")
        return
    payload = kling.i2v_payload(still, _prompt_block("05_base_clip.ART.md"),
                                _prompt_block("05_base_clip.ART.md", "NEGATIVE"), cfg)
    task = kling.submit(kc["i2v_endpoint"], payload, cfg)
    raw = out.with_name(out.stem + "_raw.mp4")
    kling.download(kling.result_url(kling.wait(kc["i2v_endpoint"], task, cfg), "videos"), raw)
    media.normalize_clip(raw, out)
    raw.unlink()
    log(f"Saved {out} ({media.duration(out):.1f}s, Kling task {task}). Check it, then commit it.")


# ---- per-edition run -----------------------------------------------------------------------

def _work_dir(args) -> Path:
    if args.out:
        return Path(args.out).resolve()
    return ROOT / "outputs" / f"{dt.date.today().isoformat()}-{args.edition}"


def cmd_run(args, cfg) -> None:
    work = _work_dir(args)
    work.mkdir(parents=True, exist_ok=True)
    man = read_json(work / "manifest.json", {"steps": {}})
    force = set(args.force or [])
    until = STEPS.index(args.until) if args.until else len(STEPS) - 1
    dry = args.dry_run

    def todo(step: str, path: Path) -> bool:
        return STEPS.index(step) <= until and (step in force or not path.exists())

    def save(step: str, **info) -> None:
        man["steps"][step] = {"at": dt.datetime.now().isoformat(timespec="seconds"), **info}
        write_json(work / "manifest.json", man)

    edition_name = cfg["edition"]["names"].get(args.edition, args.edition.title())
    log(f"Work dir: {work}")

    # 1-2. edition + script
    script_path = work / "script.json"
    if args.script_file:
        if todo("script", script_path):
            src = Path(args.script_file)
            script = read_json(src) if src.suffix == ".json" else writer.from_text_file(src, cfg)
            writer.validate(script, cfg)
            write_json(script_path, script)
            save("script", source=str(src))
    else:
        ed_path = work / "edition.json"
        if todo("edition", ed_path) and todo("script", script_path):  # resuming a run with a script: no fetch
            post = edition.from_file(Path(args.edition_file)) if args.edition_file else \
                edition.latest(cfg["edition"]["feed_url"], args.match)
            write_json(ed_path, post)
            save("edition", title=post["title"], link=post["link"])
        if todo("script", script_path):
            if dry:
                log(f"[dry-run] Claude {cfg['script']['model']}: write script for {edition_name}")
            else:
                script = writer.write_script(read_json(ed_path)["text"], edition_name, cfg)
                write_json(script_path, script)
                save("script", model=cfg["script"]["model"])
    if dry and not script_path.exists():
        log("[dry-run] stopping: later steps need script.json")
        return
    if until <= STEPS.index("script"):
        return
    script = read_json(script_path)
    spoken = writer.spoken_text(script)
    log(f"Script: {len(writer.strip_tags(spoken).split())} words, {len(script['stories'])} stories")

    # 3. voiceover
    voice = work / f"voice.{cfg['fish']['format']}"
    if todo("voice", voice):
        if dry:
            log(f"[dry-run] Fish TTS: {len(spoken.encode())} bytes")
            return
        fish.tts(spoken, voice, cfg)
        save("voice", seconds=round(media.duration(voice), 2), bytes=len(spoken.encode()))
    if until < STEPS.index("words"):
        return
    secs = media.duration(voice)
    log(f"Voiceover: {secs:.1f}s")

    # 4. word timestamps -> captions
    words_path = work / "words.json"
    if todo("words", words_path):
        if dry:
            log(f"[dry-run] Fish speech-to-text: {secs:.0f}s of audio")
            return
        try:
            heard = fish.transcribe_words(voice, cfg)
            write_json(work / "words_heard.json", heard)
            words = captions.align_to_script(writer.strip_tags(spoken), heard)
            source = cfg["fish"]["asr_model"]
        except PipelineError as e:
            log(f"Speech-to-text unavailable ({e}). Estimating caption timing from the script instead.")
            words = captions.estimate_words(writer.strip_tags(spoken), voice)
            source = "estimated"
        write_json(words_path, words)
        save("words", source=source)
    words = read_json(words_path)
    caps = {fmt: captions.build_ass(words, fmt, cfg, work / f"captions_{fmt}.ass") for fmt in cfg["video"]["formats"]}
    if until < STEPS.index("avatar"):
        return

    # 5. talking avatar: Kling Avatar (still + voice) or MuseTalk (looped base clip + voice)
    avatar = work / "avatar.mp4"
    kc = cfg["kling"]
    engine = args.lipsync or cfg["video"].get("lipsync", "kling")
    if engine not in ("kling", "musetalk"):
        raise PipelineError(f'lipsync must be "kling" or "musetalk", not "{engine}".')
    if todo("avatar", avatar) and engine == "musetalk":
        base = asset(cfg["video"]["base_clip"])
        if not base.exists():
            raise PipelineError(f"{base} is missing. Run `rd base-clip` once (or `rd base-clip --from clip.mp4`).")
        pred = man.get("avatar_prediction")
        if dry:
            log(f"[dry-run] MuseTalk on Replicate ({cfg['musetalk']['model']}): {secs:.0f}s"
                + (f", resume prediction {pred}" if pred else ""))
            return
        if not pred or "avatar" in force:
            looped = work / "base_looped.mp4"
            media.loop_clip(base, secs, looped)
            pred = musetalk.submit(looped, voice, cfg)
            man["avatar_prediction"] = pred
            write_json(work / "manifest.json", man)
        kling.download(musetalk.wait(pred, cfg), avatar)
        save("avatar", engine="musetalk", prediction_id=pred)
    elif todo("avatar", avatar):
        still = asset(cfg["video"]["presenter_still"])
        if not still.exists():
            raise PipelineError(f"{still} is missing. Run `rd stills` (or save your Kling presenter still there).")
        if secs > kc["avatar_max_seconds"]:
            raise PipelineError(f"Voiceover is {secs:.0f}s; Kling avatar limit is set to {kc['avatar_max_seconds']}s.")
        task = man.get("avatar_task")
        if dry:
            log(f"[dry-run] Kling avatar ({kc['avatar_mode']}): {secs:.0f}s" + (f", resume task {task}" if task else ""))
            return
        if not task or "avatar" in force:
            prompt = _prompt_block("03_talking_avatar.ART.md")
            try:
                task = kling.submit(kc["avatar_endpoint"], kling.avatar_payload(still, voice, prompt, cfg), cfg)
            except PipelineError as e:
                raise PipelineError(f"{e}\nBackup: `rd handoff --out {work}` prepares the voiceover for a "
                                    f"Higgsfield avatar instead (see README, 'Backup avatar').") from None
            man["avatar_task"] = task
            write_json(work / "manifest.json", man)
        result = kling.wait(kc["avatar_endpoint"], task, cfg)
        kling.download(kling.result_url(result, "videos"), avatar)
        save("avatar", engine="kling", task_id=task)
    if until < STEPS.index("broll"):
        return

    # 6. b-roll cutaways (Kling text-to-video), one per story, cut in at the story's start
    broll = []
    if cfg["video"]["broll"] and not args.no_broll:
        starts = captions.find_story_starts(words, [writer.strip_tags(s["text"]) for s in script["stories"]])
        tasks = man.setdefault("broll_tasks", {})
        for i, story in enumerate(script["stories"]):
            prompt = story.get("broll_prompt")
            if not prompt or starts[i] is None:
                continue
            clip = work / f"broll_{i}.mp4"
            if todo("broll", clip):
                if dry:
                    log(f"[dry-run] Kling text-to-video 5s: {prompt[:70]}…")
                    continue
                if str(i) not in tasks or "broll" in force:
                    tasks[str(i)] = kling.submit(kc["t2v_endpoint"], kling.broll_payload(prompt, "9:16", cfg), cfg)
                    write_json(work / "manifest.json", man)
                result = kling.wait(kc["t2v_endpoint"], tasks[str(i)], cfg)
                kling.download(kling.result_url(result, "videos"), clip)
            if clip.exists():
                # cut away ~2 s into the story so the viewer first sees the anchor introduce it
                broll.append((clip, round(min(starts[i] + 2.0, secs - cfg["video"]["broll_seconds"] - 0.5), 2)))
        if man.get("joins"):  # avatar made of several backup clips: hide each join under a cutaway
            broll = backup.cover_joins(broll, man["joins"], secs, cfg)
        save("broll", clips=len(broll), source=man["steps"].get("broll", {}).get("source", "kling"))
    if dry:
        log("[dry-run] would assemble: " + ", ".join(f"final_{f}.mp4" for f in cfg["video"]["formats"]))
        return

    # 7. assembly
    outputs = media.assemble(work, avatar, voice, lambda fmt: caps[fmt], broll, cfg)
    save("assemble", outputs=[o.name for o in outputs])
    if script.get("caption_post"):
        (work / "post_caption.txt").write_text(script["caption_post"] + "\n")
    for o in outputs:
        log(f"Done: {o}  ({media.duration(o):.1f}s)")


def _existing_work(args) -> Path:
    work = Path(args.out).resolve()
    if not (work / "manifest.json").exists():
        raise PipelineError(f"{work} is not a run folder (no manifest.json). Run `rd run … --out {args.out} --until words` first.")
    return work


def cmd_handoff(args, cfg) -> None:
    work = _existing_work(args)
    backup.handoff(work, read_json(work / "script.json"), cfg)


def cmd_import(args, cfg) -> None:
    work = _existing_work(args)
    backup.import_clips(work, [Path(c) for c in args.clips], [Path(b) for b in args.broll or []], cfg)
    log(f"Next: rd run --edition <name> --out {args.out}   (captions from the new audio, b-roll, assembly)")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="rd", description="RISING Dose talking-avatar video pipeline")
    p.add_argument("--config", type=Path, help="alternate config.toml")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("clone-voice", help="clone your voice on Fish Audio from recordings")
    c.add_argument("samples", nargs="*", help="audio files (default: assets/voice_samples/*)")
    c.add_argument("--title", default="RISING Dose Anchor")
    c.add_argument("--i-own-this-voice", action="store_true", help="confirm the recordings are your own voice")

    s = sub.add_parser("stills", help="generate the anchor stills with Kling (face reference)")
    s.add_argument("--only", help="presenter_9x16 | hero_16x9 | closeup_16x9")
    s.add_argument("--force", action="store_true")
    s.add_argument("--dry-run", action="store_true")

    b = sub.add_parser("base-clip", help="one-time idle anchor clip for MuseTalk lip-sync")
    b.add_argument("--from", dest="src", help="import this clip (e.g. made with Muse Video) instead of calling Kling")
    b.add_argument("--force", action="store_true")
    b.add_argument("--dry-run", action="store_true")

    r = sub.add_parser("run", help="build the video for one edition")
    r.add_argument("--edition", default="morning", help="morning | midday | evening (sets the hook name)")
    src = r.add_mutually_exclusive_group()
    src.add_argument("--edition-file", help="use a local .txt/.md/.html edition instead of the RSS feed")
    src.add_argument("--script-file", help="skip writing: use this script (.json, or .txt paragraphs)")
    r.add_argument("--match", help="pick the newest feed post whose title contains this text")
    r.add_argument("--out", help="work directory (default outputs/<date>-<edition>)")
    r.add_argument("--until", choices=STEPS, help="stop after this step")
    r.add_argument("--force", action="append", choices=STEPS, help="redo a step (repeatable)")
    r.add_argument("--no-broll", action="store_true")
    r.add_argument("--lipsync", choices=["kling", "musetalk"], help="override [video] lipsync in config.toml")
    r.add_argument("--dry-run", action="store_true", help="show paid calls without making them")

    h = sub.add_parser("handoff", help="backup avatar: split the voiceover into parts for Higgsfield Intone")
    h.add_argument("--out", required=True, help="the run's work directory")

    m = sub.add_parser("import", help="backup avatar: join the finished clips into avatar.mp4")
    m.add_argument("--out", required=True, help="the run's work directory")
    m.add_argument("clips", nargs="+", help="avatar clips in order (one per voice part)")
    m.add_argument("--broll", nargs="+", help="b-roll clips in story order (optional)")

    args = p.parse_args(argv)
    load_env()
    cfg = load_config(args.config)
    try:
        {"clone-voice": cmd_clone_voice, "stills": cmd_stills, "base-clip": cmd_base_clip, "run": cmd_run,
         "handoff": cmd_handoff, "import": cmd_import}[args.cmd](args, cfg)
    except PipelineError as e:
        print(f"[rd] ERROR: {e}", file=sys.stderr)
        return 1
    return 0
