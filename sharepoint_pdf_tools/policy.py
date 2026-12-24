"""Pure planning only: no file access, conversion, connector or credentials."""
from dataclasses import dataclass, fields
from enum import Enum


class Operation(str, Enum):
    PDF = "pdf"
    GREYSCALE = "greyscale"


class Mode(str, Enum):
    DERIVATIVE = "derivative"
    NEW_VERSION = "new_version"
    OVERWRITE = "overwrite"
    DELETE = "delete"


@dataclass(frozen=True)
class PolicyMetadata:
    held: bool | None = None
    record: bool | None = None
    protected: bool | None = None
    signed: bool | None = None
    retention_allows: bool | None = None
    source_read_allowed: bool | None = None
    destination_write_allowed: bool | None = None
    destination_access_compatible: bool | None = None
    destination_policy_compatible: bool | None = None
    operation_authorized: bool | None = None
    destination_exists: bool | None = None


@dataclass(frozen=True)
class Plan:
    allowed: bool
    operation: Operation | None
    reasons: tuple[str, ...]
    preserve_original: bool = True
    create_derivative: bool = False

    def audit_summary(self) -> dict:
        """Return fixed codes only; never serialize input metadata or content."""
        return {
            "decision": "allow" if self.allowed else "deny",
            "operation": self.operation.value if self.operation else "invalid",
            "reasons": list(self.reasons),
            "preserve_original": self.preserve_original,
            "create_derivative": self.create_derivative,
        }


_BLOCKING = frozenset({"held", "record", "protected", "signed", "destination_exists"})


def plan(metadata: PolicyMetadata, operation: Operation, mode: Mode = Mode.DERIVATIVE) -> Plan:
    """Fail closed; an allowed plan is not authorization to perform a write."""
    reasons = []
    valid_operation = operation if type(operation) is Operation else None
    if valid_operation is None:
        reasons.append("invalid_operation")
    if type(mode) is not Mode or mode is not Mode.DERIVATIVE:
        reasons.append("unsupported_mode")
    if type(metadata) is not PolicyMetadata:
        reasons.append("invalid_metadata")
    else:
        for field in fields(PolicyMetadata):
            value = getattr(metadata, field.name)
            if type(value) is not bool:
                reasons.append("unknown_" + field.name)
            elif field.name in _BLOCKING:
                if value:
                    reasons.append("blocked_" + field.name)
            elif not value:
                reasons.append("denied_" + field.name)
    allowed = not reasons
    return Plan(allowed, valid_operation, tuple(reasons), create_derivative=allowed)
