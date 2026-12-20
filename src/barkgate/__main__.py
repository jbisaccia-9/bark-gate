"""CLI entry point for bark-gate (`python -m barkgate ...`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import PathBoundaryError, URLSecurityError, load_config, resolve_authorized_media_path
from .counterexamples import build_counterexamples
from .demo import run_demo
from .dog_profile import list_known_breeds, resolve_dog_profile
from .gate import check_directory, check_packet_file, evaluate_packet
from .mcp_server import run_stdio_mcp_server
from .media import is_remote_url
from .pipeline import analyze_clip, analyze_url, write_packet
from .seed import seed_corpus


def _cmd_seed(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    manifest = seed_corpus(data_dir)
    print(f"seeded bark-gate synthetic corpus in {data_dir}: {len(manifest)} multi-breed clips")
    for item in manifest:
        print(
            f"  {item['slug']:<32} {item['breed']:<22} {item['age_stage']:<9} "
            f"{item['sex']:<8} -> {item['expected_intent']}"
        )
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir)
    out_dir = Path(args.out)
    summaries = run_demo(data_dir, out_dir)
    all_ok = True
    for s in summaries:
        tag = "PASS" if s["passed"] else "FAIL"
        if not s["passed"]:
            all_ok = False
        welfare = " [WELFARE]" if s["welfare_flag"] else ""
        print(
            f"{tag}  {s['slug']:<32} {s['breed']:<20} {s['intent']:<22} "
            f"{s['confidence']:<15}{welfare}"
        )
        print(f"      EN: {s['en_translation']}")
        if s["failed_rules"]:
            print(f"      FAILED: {', '.join(s['failed_rules'])}")
    return 0 if all_ok else 1


def _cmd_counterexamples(args: argparse.Namespace) -> int:
    data_dir = Path(args.data)
    out_dir = Path(args.out_dir)
    manifest = build_counterexamples(data_dir, out_dir)
    print(f"wrote {len(manifest)} counterexamples to {out_dir}:")
    for item in manifest:
        print(f"  {item['slug']:<34} expects {item['expected_rule']}  {item['description']}")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    packet_path = Path(args.packet)
    data_dir = Path(args.data) if args.data else None
    verdict = check_packet_file(packet_path, data_dir=data_dir)
    status = "PASS" if verdict.passed else "FAIL"
    print(f"{status}  {verdict.packet_id}")
    for r in verdict.rules:
        mark = "OK  " if r.passed else "FAIL"
        print(f"  [{mark}] {r.rule}: {r.reason}")
    return 0 if verdict.passed else 1


def _cmd_check_dir(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    data_dir = Path(args.data) if args.data else None
    results = check_directory(out_dir, data_dir=data_dir)
    if not results:
        print(f"No packet.json files found in {out_dir}", file=sys.stderr)
        return 1
    passed_count = 0
    for label, verdict in results:
        if verdict.passed:
            passed_count += 1
            print(f"PASS  {label:<34} (all 7 rules cleared)")
        else:
            reasons = "; ".join(f"{r.rule}: {r.reason}" for r in verdict.rules if not r.passed)
            print(f"FAIL  {label:<34} [{','.join(verdict.failed_rules)}] {reasons}")
    print(f"summary: {passed_count}/{len(results)} packets passed")
    return 0 if passed_count == len(results) else 1


def _cmd_analyze(args: argparse.Namespace) -> int:
    cfg = load_config()
    if is_remote_url(args.media):
        uploads_dir = (Path.cwd() / "uploads").resolve()
        try:
            packet, _ = analyze_url(
                url=args.media,
                dest_dir=uploads_dir,
                breed=args.breed,
                size_class=args.size,
                age_stage=args.age,
                sex=args.sex,
                neuter_status=args.neuter,
                weight_kg=args.weight_kg,
                config=cfg,
            )
        except URLSecurityError as exc:
            print(f"REFUSED [B7]: {exc}", file=sys.stderr)
            return 1
        except Exception as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
    else:
        try:
            resolved, rel = resolve_authorized_media_path(args.media, cfg.allowed_media_roots)
        except PathBoundaryError as exc:
            print(f"REFUSED [B7]: {exc}", file=sys.stderr)
            return 1

        packet = analyze_clip(
            media_path=resolved,
            safe_relpath=rel,
            breed=args.breed,
            size_class=args.size,
            age_stage=args.age,
            sex=args.sex,
            neuter_status=args.neuter,
            weight_kg=args.weight_kg,
            config=cfg,
        )
    verdict = evaluate_packet(packet)
    if args.out:
        write_packet(packet, Path(args.out))

    if args.json:
        print(json.dumps({"packet": packet.to_dict(), "verdict": verdict.to_dict()}, indent=2, ensure_ascii=False))
    else:
        status = "PASS" if verdict.passed else "REFUSED"
        print(f"{status}  {packet.packet_id}")
        # Make a silent offline fallback impossible to miss: the packet is still
        # valid (audio-only, widened bounds), but it is NOT the live analysis asked for.
        meta = packet.provider_meta or {}
        requested, used = meta.get("requested_provider", ""), str(meta.get("used_provider", ""))
        if requested and requested != "scripted" and not used.startswith(requested):
            print(f"  WARNING:    live provider '{requested}' was not used - fell back to offline audio-only.")
            print(f"              reason: {meta.get('fallback_reason', 'provider not configured')}")
        else:
            print(f"  Provider:   {used}")
        print(f"  Dog:        {packet.dog_profile.breed} ({packet.dog_profile.size_class}, {packet.dog_profile.age_stage}, {packet.dog_profile.sex})")
        print(f"  Intent:     {packet.primary_intent}")
        print(f"  Confidence: {packet.confidence.formatted_range()} ({packet.confidence.band_label})")
        if packet.welfare_flag:
            print(f"  Welfare:    {packet.welfare_note}")
        print("  Translations (7 languages):")
        for code, tr in packet.translations.items():
            print(f"    [{code}] {tr.lang_name:<10} {tr.translation}")
        if not verdict.passed:
            print(f"  Failed gate rules: {', '.join(verdict.failed_rules)}")
    return 0 if verdict.passed else 1


def _cmd_breeds(args: argparse.Namespace) -> int:
    if args.lookup:
        profile = resolve_dog_profile(
            breed=args.lookup,
            age_stage=args.age,
            sex=args.sex,
            neuter_status=args.neuter,
            size_class=args.size,
        )
        print(json.dumps(profile.to_dict(), indent=2))
        return 0
    breeds = list_known_breeds()
    print(f"{len(breeds)} bundled breeds (+ universal mixed/unknown support):")
    print(", ".join(breeds))
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    run_stdio_mcp_server(base_dir=Path(args.base_dir) if args.base_dir else None)
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    from .serve import run_server

    run_server(data_dir=Path(args.data_dir), host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bark-gate", description="Gated canine video vocalization & expression analyzer")
    sub = p.add_subparsers(dest="cmd", required=True)

    s_seed = sub.add_parser("seed", help="Generate the synthetic multi-breed/age/sex canine corpus")
    s_seed.add_argument("data_dir", nargs="?", default="data")
    s_seed.set_defaults(func=_cmd_seed)

    s_demo = sub.add_parser("demo", help="Run the seeded corpus through the pipeline and B1-B7 gate")
    s_demo.add_argument("data_dir", nargs="?", default="data")
    s_demo.add_argument("--out", default="out/run")
    s_demo.set_defaults(func=_cmd_demo)

    s_cx = sub.add_parser("counterexamples", help="Generate the 7 isolated counterexamples (B1-B7)")
    s_cx.add_argument("out_dir", nargs="?", default="out/cx")
    s_cx.add_argument("--data", default="data")
    s_cx.set_defaults(func=_cmd_counterexamples)

    s_chk = sub.add_parser("check", help="Grade a single packet.json file against B1-B7")
    s_chk.add_argument("packet")
    s_chk.add_argument("--data", default=None)
    s_chk.set_defaults(func=_cmd_check)

    s_chkdir = sub.add_parser("check-dir", help="Grade all packet.json files in a directory against B1-B7")
    s_chkdir.add_argument("out_dir")
    s_chkdir.add_argument("--data", default=None)
    s_chkdir.set_defaults(func=_cmd_check_dir)

    s_an = sub.add_parser("analyze", help="Analyze a dog video or WAV clip inside authorized media roots")
    s_an.add_argument("media")
    s_an.add_argument("--breed", default=None)
    s_an.add_argument("--size", default=None, choices=["toy", "small", "medium", "large", "giant"])
    s_an.add_argument("--age", default=None, choices=["puppy", "juvenile", "adult", "senior"])
    s_an.add_argument("--sex", default=None, choices=["male", "female", "unknown"])
    s_an.add_argument("--neuter", default=None, choices=["intact", "altered", "unknown"])
    s_an.add_argument("--weight-kg", type=float, default=None)
    s_an.add_argument("--out", default=None)
    s_an.add_argument("--json", action="store_true")
    s_an.set_defaults(func=_cmd_analyze)

    s_br = sub.add_parser("breeds", help="List bundled breeds or inspect baseline normalization for any breed")
    s_br.add_argument("--lookup", default=None)
    s_br.add_argument("--age", default="adult")
    s_br.add_argument("--sex", default="unknown")
    s_br.add_argument("--neuter", default="unknown")
    s_br.add_argument("--size", default=None)
    s_br.set_defaults(func=_cmd_breeds)

    s_mcp = sub.add_parser("mcp", help="Run the path-jailed bark-gate MCP server over stdio")
    s_mcp.add_argument("--base-dir", default=None)
    s_mcp.set_defaults(func=_cmd_mcp)

    s_srv = sub.add_parser("serve", help="Run the local bark-gate web UI")
    s_srv.add_argument("data_dir", nargs="?", default="data")
    s_srv.add_argument("--host", default=None)
    s_srv.add_argument("--port", type=int, default=None)
    s_srv.set_defaults(func=_cmd_serve)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
