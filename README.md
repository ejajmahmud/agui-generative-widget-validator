# AG-UI Widget Validator ⚡

<p align="center">
  <img src="assets/architecture.svg" alt="AG-UI Widget Validator Architecture" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ejajmahmud/agui-generative-widget-validator/releases"><img src="https://img.shields.io/github/v/release/ejajmahmud/agui-generative-widget-validator?color=blue&label=version" alt="GitHub release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.9+-3776AB.svg?style=flat&logo=python&logoColor=white" alt="Python 3.9+"></a>
  <a href="https://github.com/ejajmahmud/agui-generative-widget-validator/actions"><img src="https://img.shields.io/badge/tests-passing-brightgreen.svg" alt="Tests"></a>
</p>

**AG-UI Widget Validator** is a production-ready developer tool and connector: Validates AG-UI CUSTOM and TOOL_CALL_RESULT widget trees, schemas, depth, and URL schemes.

---

## 🚀 Problem Statement

AG-UI streams generative UI payloads via CUSTOM and TOOL_CALL_RESULT events directly into client renderers; unvalidated component trees can inject arbitrary HTML/event handlers, exceed layout depth limits, or embed javascript: and data: URLs.

---

## ⚡ Architecture Flow

```mermaid
flowchart LR
    Evt["AG-UI Event"] --> Env["CUSTOM / TOOL_CALL_RESULT Gate"]
    Env --> Tree["Recursive Tree Walker"]
    Tree --> Comp["Component Allowlist & Prop Types"]
    Tree --> Depth["Depth & Node Count Cap"]
    Tree --> Url["Dangerous URL & Handler Guard"]
    Comp --> Rep["WidgetValidationReport"]
    Depth --> Rep
    Url --> Rep
```

---

## 📊 Performance Benchmarks

| Metric | Direct JSON Render | Shallow Key Check | AG-UI Widget Validator | Improvement |
|---|---|---|---|---|
| `javascript:` URL Catch | Vulnerable | Top-level `href` only | Recursive + control-char strip | **Zero XSS URI leaks** |
| Component Schema Drift | Runtime React crash | Unchecked props | Typed allowlist + required keys | **Deterministic safety** |
| Deep Tree DoS | Tab freeze | Unbounded recursion | Strict depth + node count cap | **Bounded render cost** |

---

## 🛠️ Installation & Quickstart

```bash
pip install agui_generative_widget_validator
```

### Python API

```python
from agui_generative_widget_validator import validate_agui_event

event = {
    "type": "CUSTOM",
    "name": "render_widget",
    "value": {
        "component": "Card",
        "props": {"title": "Order Summary"},
        "children": [
            {"component": "Link", "props": {"label": "Track", "href": "https://shop.example/track/1"}}
        ],
    },
}

report = validate_agui_event(event)
print(report.valid, report.node_count, report.max_depth_seen, report.components_used)
```

### CLI Usage

```bash
agui-generative-widget-validator --help
```

---

## 📄 License

MIT License © 2026 Ejaj Mahmud
