"""Typed errors. They subclass ValueError/KeyError so existing callers
catching the builtins keep working."""


class TrackerError(Exception):
    code = "tracker_error"


class ValidationError(TrackerError, ValueError):
    code = "validation_error"


class UnknownModelError(TrackerError, KeyError):
    code = "unknown_model"


class ConfigError(TrackerError, ValueError):
    code = "config_error"
