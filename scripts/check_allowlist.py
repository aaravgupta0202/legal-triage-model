"""Gate 0: refuse to continue until every allowlist entry has been checked against the official text.

    python scripts/check_allowlist.py            # fails while anything is unverified
    python scripts/check_allowlist.py --print    # prints a compact sheet to paste into Forge / Invent prompts
"""
import argparse
import sys

from legal_lib import load_allowlist


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--print", action="store_true", help="print the citation sheet for pasting into Adaption")
    ap.add_argument("--compact", action="store_true", help="short sheet (fits Invent's 10,000-char prompt limit)")
    args = ap.parse_args()
    allow = load_allowlist()

    if args.compact:
        lines = ["ALLOWED CITATIONS (cite nothing else):"]
        for act, spec in allow["acts"].items():
            unit = "Rule" if spec.get("unit") == "Rule" else "s."
            items = "; ".join(f"{unit}{s['section']} {s['title'].lower()}" for s in spec["sections"])
            lines.append(f"- {spec['name']}: {items}")
        lines.append("- Cite by name only: " + "; ".join(i["name"].split(":")[0] + (": " + i["name"].split(":")[1].split("(")[0].strip() if ":" in i["name"] else "") for i in allow["instruments"]))
        lines.append("WHERE TO GO: " + "; ".join(f['name'].split(" (")[0] + (f" ({f['detail']})" if f["detail"] else "") for f in allow["forums"].values()))
        txt = "\n".join(lines)
        print(txt)
        print(f"\n[{len(txt)} characters]")
        return

    if args.print:
        for act, spec in allow["acts"].items():
            unit = spec.get("unit", "Section")
            print(f"## {spec['name']}")
            for s in spec["sections"]:
                print(f"- {unit} {s['section']} ({s['title']}): {s['meaning']}")
            print()
        print("## Other instruments (cite by name, not section)")
        for i in allow["instruments"]:
            print(f"- {i['name']}: {i['key_points']}")
        print("\n## Where to go")
        for f in allow["forums"].values():
            print(f"- {f['name']}" + (f": {f['detail']}" if f["detail"] else ""))
        return

    pending = []
    for act, spec in allow["acts"].items():
        for s in spec["sections"]:
            if not s.get("verified"):
                pending.append(f"{act} {s['section']} ({s['title']})")
    for i in allow["instruments"]:
        if not i.get("verified"):
            pending.append(f"instrument {i['id']}")
    for k, f in allow["forums"].items():
        if not f.get("verified"):
            pending.append(f"forum {k}: {f['detail']}")
    total = sum(len(s["sections"]) for s in allow["acts"].values())
    print(f"{total} sections, {len(allow['instruments'])} instruments, {len(allow['forums'])} forums")
    if pending:
        print(f"\nNOT VERIFIED ({len(pending)}):")
        for p in pending:
            print("  -", p)
        sys.exit(1)
    print("All entries verified.")


if __name__ == "__main__":
    main()
