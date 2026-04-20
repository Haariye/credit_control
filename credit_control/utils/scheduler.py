"""
credit_control.utils.scheduler — Background jobs.

hourly: expire_temporary_overrides
daily:  daily_credit_control_digest (placeholder)
"""

import frappe
from frappe.utils import now_datetime

from credit_control.credit_control.doctype.credit_control_log.credit_control_log import create_log


def expire_temporary_overrides():
    """Clear expired customer overrides. Runs every hour. Idempotent."""
    now = now_datetime()

    expired_customers = frappe.get_all(
        "Customer",
        filters={
            "temporary_credit_override": 1,
            "temporary_credit_override_expiry": ["<=", now],
        },
        fields=["name", "customer_name", "temporary_credit_override_expiry",
                "temporary_credit_override_reason", "temporary_credit_override_approved_by"],
    )

    for cust in expired_customers:
        try:
            frappe.db.set_value("Customer", cust.name, {
                "temporary_credit_override": 0,
                "temporary_credit_override_expiry": None,
                "temporary_credit_override_reason": None,
                "temporary_credit_override_approved_by": None,
            }, update_modified=False)

            create_log(
                action_type="Temporary Bypass Expired",
                customer=cust.name,
                reason=cust.temporary_credit_override_reason,
                approver=cust.temporary_credit_override_approved_by,
                override_expiry=cust.temporary_credit_override_expiry,
                system_remarks=f"Override expired at {cust.temporary_credit_override_expiry}. Auto-cleared.",
            )
        except Exception:
            frappe.log_error(f"Failed to expire override for {cust.name}", frappe.get_traceback())

    # Expire Override Request docs
    expired_requests = frappe.get_all(
        "Credit Control Override Request",
        filters={"status": "Approved", "override_expiry": ["<=", now]},
        pluck="name",
    )
    for req_name in expired_requests:
        try:
            frappe.db.set_value("Credit Control Override Request", req_name, "status", "Expired", update_modified=False)
        except Exception:
            frappe.log_error(f"Failed to expire override request {req_name}", frappe.get_traceback())

    if expired_customers or expired_requests:
        frappe.db.commit()


def daily_credit_control_digest():
    """Placeholder for daily summary email."""
    try:
        settings = frappe.get_cached_doc("Credit Control Settings")
        if not settings or not settings.enabled:
            return
    except Exception:
        return
    frappe.logger("credit_control").info("Daily credit control digest — completed.")
