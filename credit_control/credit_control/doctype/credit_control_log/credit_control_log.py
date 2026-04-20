"""Credit Control Log — immutable audit trail."""

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


class CreditControlLog(Document):
    def before_insert(self):
        if not self.timestamp:
            self.timestamp = now_datetime()
        if not self.user:
            self.user = frappe.session.user


def create_log(
    action_type,
    customer,
    transaction_doctype=None,
    transaction_name=None,
    company=None,
    pos_profile=None,
    branch=None,
    salesperson=None,
    overdue_amount=0,
    allowed_days=0,
    actual_overdue_days=0,
    oldest_overdue_invoice=None,
    rule_source=None,
    policy_action=None,
    reason=None,
    approver=None,
    override_expiry=None,
    system_remarks=None,
):
    """Write an audit log entry. Designed to NEVER raise."""
    try:
        customer_doc = frappe.get_cached_doc("Customer", customer) if customer else None
        log = frappe.new_doc("Credit Control Log")
        log.timestamp = now_datetime()
        log.action_type = action_type
        log.customer = customer
        log.customer_name = customer_doc.customer_name if customer_doc else None
        log.customer_group = customer_doc.customer_group if customer_doc else None
        log.territory = customer_doc.territory if customer_doc else None
        log.transaction_doctype = transaction_doctype
        log.transaction_name = transaction_name
        log.company = company
        log.pos_profile = pos_profile
        log.branch = branch
        log.user = frappe.session.user
        log.salesperson = salesperson
        log.overdue_amount = overdue_amount
        log.allowed_days = allowed_days
        log.actual_overdue_days = actual_overdue_days
        log.oldest_overdue_invoice = oldest_overdue_invoice
        log.rule_source = rule_source
        log.policy_action = policy_action
        log.reason = reason
        log.approver = approver
        log.override_expiry = override_expiry
        log.system_remarks = system_remarks
        log.flags.ignore_permissions = True
        log.insert(ignore_permissions=True)
    except Exception:
        frappe.log_error("Credit Control Log creation failed", frappe.get_traceback())
