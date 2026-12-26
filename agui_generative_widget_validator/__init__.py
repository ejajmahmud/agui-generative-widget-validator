"""AG-UI Generative Widget Validator for CUSTOM and TOOL_CALL_RESULT UI trees."""
from .core import (
    DEFAULT_COMPONENT_CATALOG,
    AgUiWidgetError,
    ComponentSchema,
    WidgetFinding,
    WidgetPolicy,
    WidgetValidationReport,
    validate_agui_event,
    validate_widget_tree,
)

__version__ = "0.1.0"
__all__ = [
    "DEFAULT_COMPONENT_CATALOG",
    "AgUiWidgetError",
    "ComponentSchema",
    "WidgetFinding",
    "WidgetPolicy",
    "WidgetValidationReport",
    "validate_agui_event",
    "validate_widget_tree",
]
