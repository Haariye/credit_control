"""credit_control.api.credit_check — Whitelisted API endpoints."""

import frappe
from frappe.utils import now_datetime, add_to_date

from credit_control.utils.policy import (
    get_customer_credit_status,
    resolve_policy,
    get_customer_overdue_info,
    check_temporary_override,
    check_exempt,
)
from credit_control.credit_control.doctype.credit_control_log.credit_control_log import create_log


@frappe.whitelist()
def check_credit_status(customer, company=None, pos_profile=None, branch=None):
    if not customer:
        return {"status": "Passed", "blocked": False, "message": "No customer specified."}
    return get_customer_credit_status(customer, company, pos_profile, branch)


@frappe.whitelist()
def get_policy_preview(customer, company=None, pos_profile=None, branch=None):
    if not customer:
        return {"error": "No customer specified."}

    policy = resolve_policy(customer, company, pos_profile, branch)
    overdue = get_customer_overdue_info(customer, company)
    is_exempt = check_exempt(customer)
    has_override = check_temporary_override(customer)

    result = {
        "customer": customer,
        "exempt": is_exempt,
        "temporary_override_active": has_override,
        "overdue": overdue,
    }

    if policy:
        result["policy"] = {
            "allowed_days": policy.allowed_days,
            "action": policy.action,
            "source": policy.source,
            "source_type": policy.source_type,
            "override_roles": list(policy.override_roles),
        }
    else:
        result["policy"] = None

    if is_exempt or has_override:
        result["would_block"] = False
        result["reason"] = "Exempt" if is_exempt else "Temporary override active"
    elif not overdue["has_overdue"]:
        result["would_block"] = False
        result["reason"] = "No overdue invoices"
    elif policy and overdue["oldest_overdue_days"] > policy.allowed_days:
        result["would_block"] = policy.action == "Hard Block"
        result["reason"] = f"Overdue by {overdue['oldest_overdue_days']} days (allowed: {policy.allowed_days})"
    else:
        result["would_block"] = False
        result["reason"] = "Within allowed ageing limit"

    return result


@frappe.whitelist()
def activate_temporary_override(customer, reason, duration_hours=None):
    if not customer:
        frappe.throw("Customer is required.")
    if not reason:
        frappe.throw("Override reason is mandatory.")

    settings = frappe.get_cached_doc("Credit Control Settings")
    allowed_roles = {r.strip() for r in (settings.override_roles or "").split(",") if r.strip()}
    allowed_roles.add("System Manager")
    user_roles = set(frappe.get_roles(frappe.session.user))
    if not user_roles.intersection(allowed_roles):
        frappe.throw("You do not have permission to activate credit overrides.", frappe.PermissionError)

    hours = int(duration_hours or settings.override_duration_hours or 24)
    expiry = add_to_date(now_datetime(), hours=hours)

    frappe.db.set_value("Customer", customer, {
        "temporary_credit_override": 1,
        "temporary_credit_override_expiry": expiry,
        "temporary_credit_override_reason": reason,
        "temporary_credit_override_approved_by": frappe.session.user,
    }, update_modified=False)

    create_log(
        action_type="Temporary Bypass Enabled",
        customer=customer,
        reason=reason,
        approver=frappe.session.user,
        override_expiry=expiry,
        system_remarks=f"Temporary override activated for {hours} hours via API.",
    )
    frappe.db.commit()
    return {"success": True, "message": f"Temporary override activated until {expiry}.", "expiry": str(expiry)}


@frappe.whitelist()
def deactivate_temporary_override(customer):
    if not customer:
        frappe.throw("Customer is required.")

    frappe.db.set_value("Customer", customer, {
        "temporary_credit_override": 0,
        "temporary_credit_override_expiry": None,
        "temporary_credit_override_reason": None,
        "temporary_credit_override_approved_by": None,
    }, update_modified=False)

    create_log(
        action_type="Temporary Bypass Expired",
        customer=customer,
        system_remarks="Override manually deactivated.",
        approver=frappe.session.user,
    )
    frappe.db.commit()
    return {"success": True, "message": "Override deactivated."}


@frappe.whitelist()
def get_blocked_customers(company=None, limit=50):
    settings = frappe.get_cached_doc("Credit Control Settings")
    if not settings or not settings.enabled:
        return []

    filters = {"docstatus": 1, "outstanding_amount": [">", 0], "is_return": 0}
    if company:
        filters["company"] = company

    customers = frappe.get_all(
        "Sales Invoice", filters=filters, fields=["customer"],
        group_by="customer", limit_page_length=int(limit) * 3,
    )

    blocked = []
    for row in customers:
        status = get_customer_credit_status(row.customer, company)
        if status.get("blocked"):
            status["customer"] = row.customer
            blocked.append(status)
        if len(blocked) >= int(limit):
            break
    return blocked
