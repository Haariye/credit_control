"""
Comprehensive test suite for credit_control app.

Run with:  bench run-tests --app credit_control
"""

import unittest
from unittest.mock import MagicMock

import frappe
from frappe.utils import now_datetime, add_to_date

from credit_control.utils.policy import (
    resolve_policy, get_customer_overdue_info, check_temporary_override,
    check_exempt, user_has_override_role, get_customer_credit_status,
)
from credit_control.utils.validation import (
    validate_credit_control, _is_pos_transaction, _build_context, _is_doctype_enforced,
)
from credit_control.utils.scheduler import expire_temporary_overrides
from credit_control.credit_control.doctype.credit_control_log.credit_control_log import create_log


class TestPolicyResolution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not frappe.db.exists("Credit Control Settings", "Credit Control Settings"):
            doc = frappe.new_doc("Credit Control Settings")
            doc.enabled = 1
            doc.default_ageing_days = 60
            doc.default_action = "Hard Block"
            doc.enforce_on_sales_invoice = 1
            doc.enforce_on_sales_order = 1
            doc.enforce_on_delivery_note = 1
            doc.enforce_on_pos = 1
            doc.include_unpaid = 1
            doc.include_partly_paid = 1
            doc.ignore_zero_outstanding = 1
            doc.only_submitted_invoices = 1
            doc.override_duration_hours = 24
            doc.strict_pos_control = 1
            doc.log_blocked_attempts = 1
            doc.log_overrides = 1
            doc.override_roles = "Credit Controller, Accounts Manager"
            doc.insert(ignore_permissions=True)
        else:
            doc = frappe.get_doc("Credit Control Settings")
            doc.enabled = 1
            doc.default_ageing_days = 60
            doc.default_action = "Hard Block"
            doc.override_roles = "Credit Controller, Accounts Manager"
            doc.save(ignore_permissions=True)
        frappe.db.commit()

    def test_global_default_policy(self):
        policy = resolve_policy("_Test Customer", company="_Test Company")
        self.assertIsNotNone(policy)
        self.assertEqual(policy.source_type, "Global")
        self.assertEqual(policy.allowed_days, 60)

    def test_customer_specific_override(self):
        frappe.db.set_value("Customer", "_Test Customer", "custom_allowed_credit_ageing_days", 90)
        frappe.clear_cache(doctype="Customer")
        policy = resolve_policy("_Test Customer")
        self.assertEqual(policy.source_type, "Customer")
        self.assertEqual(policy.allowed_days, 90)
        frappe.db.set_value("Customer", "_Test Customer", "custom_allowed_credit_ageing_days", 0)
        frappe.clear_cache(doctype="Customer")

    def test_disabled_returns_none(self):
        settings = frappe.get_doc("Credit Control Settings")
        settings.enabled = 0
        settings.save(ignore_permissions=True)
        frappe.clear_cache(doctype="Credit Control Settings")
        self.assertIsNone(resolve_policy("_Test Customer"))
        settings.enabled = 1
        settings.save(ignore_permissions=True)
        frappe.clear_cache(doctype="Credit Control Settings")

    def test_override_roles_parsed(self):
        policy = resolve_policy("_Test Customer")
        self.assertIn("Credit Controller", policy.override_roles)


class TestOverdueDetection(unittest.TestCase):
    def test_structure(self):
        info = get_customer_overdue_info("_Test Customer", "_Test Company")
        for key in ("has_overdue", "overdue_amount", "oldest_invoice", "oldest_overdue_days", "overdue_invoice_count"):
            self.assertIn(key, info)


class TestExemptAndOverride(unittest.TestCase):
    def test_exempt(self):
        frappe.db.set_value("Customer", "_Test Customer", "credit_control_exempt", 1)
        self.assertTrue(check_exempt("_Test Customer"))
        frappe.db.set_value("Customer", "_Test Customer", "credit_control_exempt", 0)

    def test_override_active(self):
        frappe.db.set_value("Customer", "_Test Customer", {
            "temporary_credit_override": 1,
            "temporary_credit_override_expiry": add_to_date(now_datetime(), hours=12),
        }, update_modified=False)
        self.assertTrue(check_temporary_override("_Test Customer"))
        frappe.db.set_value("Customer", "_Test Customer", {
            "temporary_credit_override": 0, "temporary_credit_override_expiry": None,
        }, update_modified=False)

    def test_override_expired(self):
        frappe.db.set_value("Customer", "_Test Customer", {
            "temporary_credit_override": 1,
            "temporary_credit_override_expiry": add_to_date(now_datetime(), hours=-2),
        }, update_modified=False)
        self.assertFalse(check_temporary_override("_Test Customer"))
        frappe.db.set_value("Customer", "_Test Customer", {
            "temporary_credit_override": 0, "temporary_credit_override_expiry": None,
        }, update_modified=False)


class TestValidationHelpers(unittest.TestCase):
    def test_pos_detection(self):
        doc = MagicMock()
        doc.doctype = "Sales Invoice"
        doc.get.side_effect = lambda k: {"is_pos": 1, "pos_profile": "Test"}.get(k)
        self.assertTrue(_is_pos_transaction(doc))

    def test_non_invoice_not_pos(self):
        doc = MagicMock()
        doc.doctype = "Sales Order"
        self.assertFalse(_is_pos_transaction(doc))

    def test_enforcement_flags(self):
        settings = frappe.get_cached_doc("Credit Control Settings")
        doc = MagicMock()
        doc.doctype = "Sales Invoice"
        doc.get.side_effect = lambda k: None
        self.assertTrue(_is_doctype_enforced("Sales Invoice", doc, settings))


class TestAuditLogging(unittest.TestCase):
    def test_create_log(self):
        count_before = frappe.db.count("Credit Control Log")
        create_log(action_type="Blocked", customer="_Test Customer", company="_Test Company",
                   overdue_amount=5000, allowed_days=60, actual_overdue_days=90,
                   system_remarks="Unit test")
        self.assertEqual(frappe.db.count("Credit Control Log"), count_before + 1)

    def test_create_log_never_raises(self):
        try:
            create_log(action_type="Blocked", customer=None, system_remarks="Bad data test")
        except Exception:
            self.fail("create_log raised with bad data")


class TestSchedulerExpiry(unittest.TestCase):
    def test_expire(self):
        frappe.db.set_value("Customer", "_Test Customer", {
            "temporary_credit_override": 1,
            "temporary_credit_override_expiry": add_to_date(now_datetime(), hours=-2),
            "temporary_credit_override_reason": "Test",
            "temporary_credit_override_approved_by": "Administrator",
        }, update_modified=False)
        frappe.db.commit()
        expire_temporary_overrides()
        self.assertFalse(bool(frappe.db.get_value("Customer", "_Test Customer", "temporary_credit_override")))


class TestCreditStatus(unittest.TestCase):
    def test_disabled_passes(self):
        settings = frappe.get_doc("Credit Control Settings")
        settings.enabled = 0
        settings.save(ignore_permissions=True)
        frappe.clear_cache(doctype="Credit Control Settings")
        status = get_customer_credit_status("_Test Customer")
        self.assertEqual(status["status"], "Passed")
        settings.enabled = 1
        settings.save(ignore_permissions=True)
        frappe.clear_cache(doctype="Credit Control Settings")

    def test_exempt_passes(self):
        frappe.db.set_value("Customer", "_Test Customer", "credit_control_exempt", 1)
        frappe.clear_cache(doctype="Customer")
        status = get_customer_credit_status("_Test Customer")
        self.assertEqual(status["status"], "Exempt")
        frappe.db.set_value("Customer", "_Test Customer", "credit_control_exempt", 0)
        frappe.clear_cache(doctype="Customer")
