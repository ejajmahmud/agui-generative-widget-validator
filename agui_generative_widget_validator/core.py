"""Core validator for AG-UI CUSTOM and TOOL_CALL_RESULT generative widget trees."""
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


SUPPORTED_EVENT_TYPES = ("CUSTOM", "TOOL_CALL_RESULT")
URL_PROP_NAMES = {"href", "src", "url", "action", "imageurl", "iconurl", "link"}
FORBIDDEN_EVENT_PROP_RE = re.compile(r"^(?:on[A-Z_].*|dangerouslySetInnerHTML|innerHTML)$")
SCHEME_RE = re.compile(r"^\s*([a-zA-Z][a-zA-Z0-9+.-]*):")

TYPE_CHECKERS: Dict[str, Tuple[type, ...]] = {
    "str": (str,),
    "int": (int,),
    "float": (int, float),
    "bool": (bool,),
    "list": (list,),
    "dict": (dict,),
}


class AgUiWidgetError(ValueError):
    """Raised when an AG-UI event or widget root structure is malformed."""


@dataclass(frozen=True)
class ComponentSchema:
    """Allowed component properties and child constraints."""

    name: str
    prop_types: Dict[str, str]
    required_props: Tuple[str, ...] = ()
    allow_children: bool = True


DEFAULT_COMPONENT_CATALOG: Dict[str, ComponentSchema] = {
    "Card": ComponentSchema("Card", {"title": "str", "subtitle": "str", "elevated": "bool"}, required_props=("title",)),
    "Stack": ComponentSchema("Stack", {"direction": "str", "gap": "int"}, allow_children=True),
    "Text": ComponentSchema("Text", {"content": "str", "variant": "str"}, required_props=("content",), allow_children=False),
    "Badge": ComponentSchema("Badge", {"label": "str", "tone": "str"}, required_props=("label",), allow_children=False),
    "Button": ComponentSchema("Button", {"label": "str", "action": "str", "disabled": "bool"}, required_props=("label",), allow_children=False),
    "Link": ComponentSchema("Link", {"label": "str", "href": "str"}, required_props=("label", "href"), allow_children=False),
    "Image": ComponentSchema("Image", {"src": "str", "alt": "str", "width": "int", "height": "int"}, required_props=("src", "alt"), allow_children=False),
    "Table": ComponentSchema("Table", {"columns": "list", "rows": "list"}, required_props=("columns", "rows"), allow_children=False),
}


@dataclass(frozen=True)
class WidgetPolicy:
    """Security and structural constraints for AG-UI widget trees."""

    max_depth: int = 6
    max_nodes: int = 80
    blocked_url_schemes: Tuple[str, ...] = ("javascript", "data", "vbscript", "file")
    allow_unknown_components: bool = False
    allow_extra_props: bool = False


@dataclass(frozen=True)
class WidgetFinding:
    """Single validation diagnostic inside a widget tree."""

    code: str
    severity: str
    path: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "path": self.path,
            "message": self.message,
        }


@dataclass
class WidgetValidationReport:
    """Validation result for an AG-UI generative UI payload."""

    event_type: str
    valid: bool
    node_count: int
    max_depth_seen: int
    components_used: List[str]
    findings: List[WidgetFinding] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "valid": self.valid,
            "node_count": self.node_count,
            "max_depth_seen": self.max_depth_seen,
            "components_used": self.components_used,
            "findings": [f.to_dict() for f in self.findings],
        }


def _check_type(value: Any, expected: str) -> bool:
    if expected == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "float":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    py_types = TYPE_CHECKERS.get(expected)
    if py_types is None:
        return True
    return isinstance(value, py_types)


def _extract_scheme(raw_url: str) -> Optional[str]:
    stripped = re.sub(r"[\x00-\x20]+", "", raw_url)
    match = SCHEME_RE.match(stripped)
    return match.group(1).lower() if match else None


def _scan_url_strings(val: Any, path: str, blocked: Tuple[str, ...], findings: List[WidgetFinding]) -> None:
    if isinstance(val, str):
        scheme = _extract_scheme(val)
        if scheme in blocked:
            findings.append(
                WidgetFinding(
                    code="DANGEROUS_URL_SCHEME",
                    severity="error",
                    path=path,
                    message=f"Blocked dangerous URL scheme '{scheme}:' in widget property.",
                )
            )
    elif isinstance(val, list):
        for idx, item in enumerate(val):
            _scan_url_strings(item, f"{path}[{idx}]", blocked, findings)
    elif isinstance(val, dict):
        for k, v in val.items():
            _scan_url_strings(v, f"{path}.{k}", blocked, findings)


def validate_widget_tree(
    root: Dict[str, Any],
    catalog: Optional[Dict[str, ComponentSchema]] = None,
    policy: Optional[WidgetPolicy] = None,
    event_type: str = "CUSTOM",
) -> WidgetValidationReport:
    """Validate a generative UI widget tree against component schemas, depth, and URL safety."""
    if not isinstance(root, dict):
        raise AgUiWidgetError("Widget root node must be a JSON object.")

    cat = catalog or DEFAULT_COMPONENT_CATALOG
    pol = policy or WidgetPolicy()
    findings: List[WidgetFinding] = []
    components_used: List[str] = []
    state = {"nodes": 0, "max_depth": 0}

    def walk(node: Any, path: str, depth: int) -> None:
        if not isinstance(node, dict):
            findings.append(
                WidgetFinding(
                    code="INVALID_WIDGET_NODE",
                    severity="error",
                    path=path,
                    message=f"Widget node must be an object, got {type(node).__name__}.",
                )
            )
            return

        state["nodes"] += 1
        state["max_depth"] = max(state["max_depth"], depth)

        if state["nodes"] > pol.max_nodes:
            findings.append(
                WidgetFinding(
                    code="MAX_NODES_EXCEEDED",
                    severity="error",
                    path=path,
                    message=f"Widget tree exceeds max_nodes={pol.max_nodes}.",
                )
            )
            return

        if depth > pol.max_depth:
            findings.append(
                WidgetFinding(
                    code="MAX_DEPTH_EXCEEDED",
                    severity="error",
                    path=path,
                    message=f"Widget nesting depth {depth} exceeds max_depth={pol.max_depth}.",
                )
            )

        comp = node.get("component") or node.get("type")
        if not isinstance(comp, str) or not comp.strip():
            findings.append(
                WidgetFinding(
                    code="MISSING_COMPONENT_NAME",
                    severity="error",
                    path=f"{path}.component",
                    message="Widget node must declare a non-empty 'component' string.",
                )
            )
            return

        if comp not in components_used:
            components_used.append(comp)

        schema = cat.get(comp)
        if schema is None and not pol.allow_unknown_components:
            findings.append(
                WidgetFinding(
                    code="DISALLOWED_COMPONENT",
                    severity="error",
                    path=path,
                    message=f"Component '{comp}' is not in the approved AG-UI catalog.",
                )
            )

        props = node.get("props")
        if props is None:
            props = {}
        elif not isinstance(props, dict):
            findings.append(
                WidgetFinding(
                    code="INVALID_PROPS_TYPE",
                    severity="error",
                    path=f"{path}.props",
                    message="Widget 'props' must be an object.",
                )
            )
            props = {}

        for prop_key, prop_val in props.items():
            prop_path = f"{path}.props.{prop_key}"
            if FORBIDDEN_EVENT_PROP_RE.match(prop_key):
                findings.append(
                    WidgetFinding(
                        code="FORBIDDEN_HTML_EVENT_PROP",
                        severity="error",
                        path=prop_path,
                        message=f"Inline DOM/event prop '{prop_key}' is forbidden.",
                    )
                )
            if prop_key.lower() in URL_PROP_NAMES or isinstance(prop_val, (str, list, dict)):
                _scan_url_strings(prop_val, prop_path, pol.blocked_url_schemes, findings)

            if schema is not None:
                expected_type = schema.prop_types.get(prop_key)
                if expected_type is None:
                    if not pol.allow_extra_props:
                        findings.append(
                            WidgetFinding(
                                code="UNDECLARED_PROP",
                                severity="error",
                                path=prop_path,
                                message=f"Prop '{prop_key}' is not declared for component '{comp}'.",
                            )
                        )
                elif not _check_type(prop_val, expected_type):
                    findings.append(
                        WidgetFinding(
                            code="PROP_TYPE_MISMATCH",
                            severity="error",
                            path=prop_path,
                            message=f"Prop '{prop_key}' on '{comp}' expects '{expected_type}', got {type(prop_val).__name__}.",
                        )
                    )

        if schema is not None:
            for req in schema.required_props:
                if req not in props:
                    findings.append(
                        WidgetFinding(
                            code="MISSING_REQUIRED_PROP",
                            severity="error",
                            path=f"{path}.props.{req}",
                            message=f"Component '{comp}' is missing required prop '{req}'.",
                        )
                    )

        children = node.get("children")
        if children is not None:
            if not isinstance(children, list):
                findings.append(
                    WidgetFinding(
                        code="INVALID_CHILDREN_TYPE",
                        severity="error",
                        path=f"{path}.children",
                        message="Widget 'children' must be a list.",
                    )
                )
            else:
                if schema is not None and not schema.allow_children and len(children) > 0:
                    findings.append(
                        WidgetFinding(
                            code="CHILDREN_NOT_ALLOWED",
                            severity="error",
                            path=f"{path}.children",
                            message=f"Leaf component '{comp}' does not accept children.",
                        )
                    )
                for idx, child in enumerate(children):
                    walk(child, f"{path}.children[{idx}]", depth + 1)

    walk(root, "root", 1)

    return WidgetValidationReport(
        event_type=event_type,
        valid=not any(f.severity == "error" for f in findings),
        node_count=state["nodes"],
        max_depth_seen=state["max_depth"],
        components_used=components_used,
        findings=findings,
    )


def validate_agui_event(
    event: Dict[str, Any],
    catalog: Optional[Dict[str, ComponentSchema]] = None,
    policy: Optional[WidgetPolicy] = None,
) -> WidgetValidationReport:
    """Extract and validate a generative UI tree from an AG-UI CUSTOM or TOOL_CALL_RESULT event."""
    if not isinstance(event, dict):
        raise AgUiWidgetError("AG-UI event must be a JSON object.")

    etype = event.get("type")
    if etype not in SUPPORTED_EVENT_TYPES:
        raise AgUiWidgetError(f"Expected AG-UI event type in {SUPPORTED_EVENT_TYPES}, got '{etype}'.")

    if etype == "CUSTOM":
        payload = event.get("value")
    else:
        raw_content = event.get("content")
        if isinstance(raw_content, str):
            try:
                payload = json.loads(raw_content)
            except json.JSONDecodeError as exc:
                raise AgUiWidgetError(f"TOOL_CALL_RESULT content is not valid JSON: {exc}") from exc
        else:
            payload = raw_content

    if isinstance(payload, dict) and "widget" in payload and isinstance(payload["widget"], dict):
        widget_root = payload["widget"]
    else:
        widget_root = payload

    if not isinstance(widget_root, dict):
        raise AgUiWidgetError("AG-UI event payload does not contain a widget object.")

    return validate_widget_tree(widget_root, catalog=catalog, policy=policy, event_type=etype)
