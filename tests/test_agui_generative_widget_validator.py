"""Unit tests for agui-generative-widget-validator."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from agui_generative_widget_validator import (
    AgUiWidgetError,
    WidgetPolicy,
    validate_agui_event,
    validate_widget_tree,
)
from agui_generative_widget_validator.cli import main as cli_main


class TestAgUiGenerativeWidgetValidator(unittest.TestCase):
    def test_valid_custom_widget_passes(self) -> None:
        event = {
            "type": "CUSTOM",
            "name": "render_card",
            "value": {
                "component": "Card",
                "props": {"title": "Summary"},
                "children": [
                    {"component": "Text", "props": {"content": "All checks passed."}},
                    {"component": "Link", "props": {"label": "View", "href": "https://example.com"}},
                ],
            },
        }
        rep = validate_agui_event(event)
        self.assertTrue(rep.valid)
        self.assertEqual(rep.node_count, 3)
        self.assertEqual(rep.max_depth_seen, 2)

    def test_valid_tool_call_result_json_string_passes(self) -> None:
        event = {
            "type": "TOOL_CALL_RESULT",
            "content": json.dumps({"widget": {"component": "Badge", "props": {"label": "OK"}}}),
        }
        rep = validate_agui_event(event)
        self.assertTrue(rep.valid)
        self.assertEqual(rep.event_type, "TOOL_CALL_RESULT")

    def test_blocks_dangerous_url_schemes_even_with_whitespace(self) -> None:
        tree = {
            "component": "Link",
            "props": {"label": "Click", "href": "  java\nscript:alert(1)"},
        }
        rep = validate_widget_tree(tree)
        self.assertFalse(rep.valid)
        self.assertIn("DANGEROUS_URL_SCHEME", {f.code for f in rep.findings})

    def test_blocks_disallowed_component_and_event_props(self) -> None:
        tree = {
            "component": "ScriptBox",
            "props": {"onClick": "steal()", "dangerouslySetInnerHTML": "<svg/>"},
        }
        rep = validate_widget_tree(tree)
        self.assertFalse(rep.valid)
        codes = {f.code for f in rep.findings}
        self.assertIn("DISALLOWED_COMPONENT", codes)
        self.assertIn("FORBIDDEN_HTML_EVENT_PROP", codes)

    def test_enforces_max_depth_and_prop_types(self) -> None:
        tree = {
            "component": "Stack",
            "props": {"gap": "not_an_int"},
            "children": [
                {"component": "Stack", "children": [{"component": "Text", "props": {"content": "deep"}}]}
            ],
        }
        rep = validate_widget_tree(tree, policy=WidgetPolicy(max_depth=2))
        self.assertFalse(rep.valid)
        codes = {f.code for f in rep.findings}
        self.assertIn("PROP_TYPE_MISMATCH", codes)
        self.assertIn("MAX_DEPTH_EXCEEDED", codes)

    def test_unsupported_event_type_raises_error(self) -> None:
        with self.assertRaises(AgUiWidgetError):
            validate_agui_event({"type": "RUN_STARTED"})

    def test_cli_demo_and_input(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["--demo"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data["results"]), 2)
        self.assertFalse(data["results"][1]["report"]["valid"])

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "evt.json"
            p.write_text(json.dumps({
                "type": "CUSTOM",
                "value": {"component": "Text", "props": {"content": "hello"}},
            }), encoding="utf-8")
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = cli_main(["--input", str(p)])
            self.assertEqual(rc2, 0)
            self.assertTrue(json.loads(buf2.getvalue())["valid"])


if __name__ == "__main__":
    unittest.main()
