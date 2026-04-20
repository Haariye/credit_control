"""Credit Control Override Request — structured approval workflow."""

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime, add_to_date

from credit_control.credit_control.doctype.credit_control_log.credit_control_log import create_log


class CreditControlOverrideRequest(Document):
    def before_insert(self):
        self.requested_by = frappe.session.user
        self.requested_at = now_datetime()

    def validate(self):
        if not self.reason:
            frappe.throw("Override reason is mandatory.")

    @frappe.whitelist()
    def approve(self):
        self._assert_approver_permission()
        settings = frappe.get_cached_doc("Credit Control Settings")
        duration_hours = settings.override_duration_hours or 24

        self.status = "Approved"
        self.approved_by = frappe.session.user
        self.approved_at = now_datetime()
        self.override_expiry = add_to_date(now_datetime(), hours=duration_hours)

        if self.request_type == "Temporary Customer Override":
            self._activate_customer_override(duration_hours)

        self.save(ignore_permissions=True)

        create_log(
            action_type="Override Granted",
            customer=self.customer,
            transaction_doctype=self.transaction_doctype,
            transaction_name=self.transaction_name,
            company=self.company,
            pos_profile=self.pos_profile,
            branch=self.branch,
            overdue_amount=self.overdue_amount,
            allowed_days=self.allowed_days,
            actual_overdue_days=self.actual_overdue_days,
            oldest_overdue_invoice=self.oldest_overdue_invoice,
            rule_source=self.rule_source,
            reason=self.reason,
            approver=frappe.session.user,
            override_expiry=self.override_expiry,
            system_remarks=f"Override request {self.name} approved",
        )
        frappe.msgprint(
            f"Override approved for {self.customer_name or self.customer}. "
            f"Expires at {self.override_expiry}.",
            alert=True, indicator="green",
        )

    @frappe.whitelist()
    def reject(self, rejection_reason=None):
        self._assert_approver_permission()
        self.status = "Rejected"
        self.approved_by = frappe.session.user
        self.approved_at = now_datetime()
        if rejection_reason:
            self.rejection_reason = rejection_reason
        self.save(ignore_permissions=True)
        frappe.msgprint(
            f"Override request for {self.customer_name or self.customer} rejected.",
            alert=True, indicator="red",
        )

    def _activate_customer_override(self, duration_hours):
        expiry = add_to_date(now_datetime(), hours=duration_hours)
        frappe.db.set_value("Customer", self.customer, {
            "temporary_credit_override": 1,
            "temporary_credit_override_expiry": expiry,
            "temporary_credit_override_reason": self.reason,
            "temporary_credit_override_approved_by": frappe.session.user,
        }, update_modified=False)

    def _assert_approver_permission(self):
        settings = frappe.get_cached_doc("Credit Control Settings")
        allowed_roles = {r.strip() for r in (settings.override_roles or "").split(",") if r.strip()}
        allowed_roles.add("System Manager")
        user_roles = set(frappe.get_roles(frappe.session.user))
        if not user_roles.intersection(allowed_roles):
            frappe.throw(
                "You do not have permission to approve/reject credit control overrides. "
                f"Required roles: {', '.join(sorted(allowed_roles))}",
                frappe.PermissionError,
            )
