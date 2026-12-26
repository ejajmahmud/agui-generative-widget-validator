"""CLI entrypoint for agui-generative-widget-validator."""
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import AgUiWidgetError, WidgetPolicy, validate_agui_event


def _demo_events() -> List[Dict[str, Any]]:
    return [
        {
            "case": "valid_custom_card",
            "event": {
                "type": "CUSTOM",
                "name": "ui_widget",
                "value": {
                    "component": "Card",
                    "props": {"title": "Deployment Status", "elevated": True},
                    "children": [
                        {"component": "Badge", "props": {"label": "Healthy", "tone": "success"}},
                        {"component": "Link", "props": {"label": "Logs", "href": "https://logs.example/run/1"}},
                    ],
                },
            },
        },
        {
            "case": "xss_url_and_disallowed_component",
            "event": {
                "type": "TOOL_CALL_RESULT",
                "toolCallId": "tc-9",
                "content": json.dumps({
                    "widget": {
                        "component": "RawHtmlScript",
                        "props": {"onClick": "alert(1)", "href": "javascript:alert(1)"},
                    }
                }),
            },
        },
    ]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agui-generative-widget-validator",
        description="Validate AG-UI CUSTOM and TOOL_CALL_RESULT generative widget trees.",
    )
    parser.add_argument("--demo", action="store_true", help="Run built-in AG-UI widget validation cases")
    parser.add_argument("--input", type=str, help="Path to JSON file containing an AG-UI event")
    parser.add_argument("--max-depth", type=int, default=6, help="Maximum allowed widget nesting depth")
    args = parser.parse_args(argv)

    policy = WidgetPolicy(max_depth=args.max_depth)

    if args.demo:
        out = []
        for item in _demo_events():
            rep = validate_agui_event(item["event"], policy=policy)
            out.append({"case": item["case"], "report": rep.to_dict()})
        print(json.dumps({"demo": True, "results": out}, indent=2))
        return 0

    if not args.input:
        parser.error("Provide --input <event.json> or --demo")

    try:
        event = json.loads(Path(args.input).read_text(encoding="utf-8"))
        rep = validate_agui_event(event, policy=policy)
    except (OSError, json.JSONDecodeError, AgUiWidgetError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(rep.to_dict(), indent=2))
    return 0 if rep.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
