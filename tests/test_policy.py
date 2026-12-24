"""All metadata is synthetic; no documents or service access are used."""
from dataclasses import fields, replace
import json
import unittest

from sharepoint_pdf_tools.policy import Mode, Operation, PolicyMetadata, plan


def permitted():
    return PolicyMetadata(
        held=False, record=False, protected=False, signed=False,
        retention_allows=True, source_read_allowed=True,
        destination_write_allowed=True, destination_access_compatible=True,
        destination_policy_compatible=True, operation_authorized=True,
        destination_exists=False,
    )


class PolicyTests(unittest.TestCase):
    def test_supported_operations_create_only_derivatives(self):
        for operation in Operation:
            with self.subTest(operation=operation):
                result = plan(permitted(), operation)
                self.assertTrue(result.allowed)
                self.assertTrue(result.create_derivative)
                self.assertTrue(result.preserve_original)
                self.assertEqual(result.reasons, ())

    def test_defaults_fail_closed(self):
        result = plan(PolicyMetadata(), Operation.PDF)
        self.assertFalse(result.allowed)
        self.assertEqual(len(result.reasons), len(fields(PolicyMetadata)))

    def test_each_unknown_or_malformed_field_denies(self):
        for operation in Operation:
            for field in fields(PolicyMetadata):
                for value in (None, "true", "false", 0, 1, [], {}):
                    with self.subTest(operation=operation, field=field.name, value=value):
                        result = plan(replace(permitted(), **{field.name: value}), operation)
                        self.assertFalse(result.allowed)
                        self.assertFalse(result.create_derivative)
                        self.assertTrue(result.preserve_original)
                        self.assertIn("unknown_" + field.name, result.reasons)

    def test_each_adverse_policy_denies(self):
        safe = permitted()
        for operation in Operation:
            for field in fields(PolicyMetadata):
                with self.subTest(operation=operation, field=field.name):
                    result = plan(replace(safe, **{field.name: not getattr(safe, field.name)}), operation)
                    self.assertFalse(result.allowed)
                    self.assertFalse(result.create_derivative)
                    self.assertTrue(result.preserve_original)

    def test_unsupported_modes_never_modify_original(self):
        for mode in (Mode.OVERWRITE, Mode.DELETE, Mode.NEW_VERSION, "derivative", None):
            result = plan(permitted(), Operation.PDF, mode)
            self.assertFalse(result.allowed)
            self.assertFalse(result.create_derivative)
            self.assertTrue(result.preserve_original)
            self.assertIn("unsupported_mode", result.reasons)

    def test_invalid_operation_is_not_echoed(self):
        result = plan(permitted(), "synthetic-private-content")
        self.assertFalse(result.allowed)
        self.assertNotIn("synthetic-private-content", json.dumps(result.audit_summary()))

    def test_invalid_metadata_is_not_echoed(self):
        result = plan({"content": "synthetic-private-content"}, Operation.PDF)
        self.assertFalse(result.allowed)
        self.assertEqual(result.reasons, ("invalid_metadata",))
        self.assertNotIn("synthetic-private-content", json.dumps(result.audit_summary()))

    def test_audit_summary_has_only_allowlisted_fields(self):
        result = plan(permitted(), Operation.GREYSCALE)
        self.assertEqual(result.audit_summary(), {
            "decision": "allow", "operation": "greyscale", "reasons": [],
            "preserve_original": True, "create_derivative": True,
        })

    def test_multiple_denials_are_preserved(self):
        result = plan(replace(permitted(), held=True, signed=True), Operation.PDF)
        self.assertEqual(result.reasons, ("blocked_held", "blocked_signed"))


if __name__ == "__main__":
    unittest.main()
