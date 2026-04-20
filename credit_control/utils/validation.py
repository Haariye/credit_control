"""
credit_control.utils.validation — Server-side validation hooks.

Design:
  - NEVER interfere with ERPNext's own credit-limit / payment-terms logic.
  - Run as an ADDITIONAL layer.
  - Fail-safe: if our code errors, log it and let the transaction through.
  - Works identically for regular and POS Awesome flows.
"""

import frappe
from frappe.utils import flt

from credit_control.utils.policy import (
    resolve_policy,
    get_customer_overdue_info,
    check_temporary_override,
    check_exempt,
    user_has_override_role,
)
from credit_control.credit_control.doctype.credit_control_log.credit_control_log import create_log


def validate_credit_control(doc, method=None):
    """Main validation entry point — called during doc.validate()."""
    try:
        _do_validate(doc)
    except frappe.ValidationError:
        raise
    except Exception:
        frappe.log_error(
            "Credit Control validation error (fail-safe: transaction allowed)",
            frappe.get_traceback(),
        )


def log_on_submit(doc, method=None):
    """on_submit — writes a 'Passed' log for audit completeness."""
    try:
        status = doc.get("cc_credit_control_status")
        if status and status != "Passed":
            return
        settings = _get_settings()
        if not settings or not settings.enabled:
            return
        if not _is_doctype_enforced(doc.doctype, doc, settings):
            return

        ctx = _build_context(doc, settings)
        overdue = get_customer_overdue_info(doc.customer, doc.company)

        if overdue.get("has_overdue") and settings.log_warnings:
            create_log(
                action_type="Passed",
                customer=doc.customer,
                transaction_doctype=doc.doctype,
                transaction_name=doc.name,
                company=doc.company,
                pos_profile=ctx.get("pos_profile"),
                branch=ctx.get("branch"),
                salesperson=ctx.get("salesperson"),
                overdue_amount=overdue.get("overdue_amount", 0),
                actual_overdue_days=overdue.get("oldest_overdue_days", 0),
                oldest_overdue_invoice=overdue.get("oldest_invoice"),
                system_remarks="Transaction submitted — credit check passed.",
            )
    except Exception:
        frappe.log_error("Credit Control log_on_submit error", frappe.get_traceback())


# ── Core validation logic ─────────────────────────────────────────────

def _do_validate(doc):
    settings = _get_settings()
    if not settings or not settings.enabled:
        return

    if not _is_doctype_enforced(doc.doctype, doc, settings):
        return

    customer = doc.get("customer")
    if not customer:
        return

    # Ignore zero-outstanding customers
    if settings.ignore_zero_outstanding:
        total_outstanding = flt(
            frappe.db.sql(
                """SELECT IFNULL(SUM(outstanding_amount), 0)
                   FROM `tabSales Invoice`
                   WHERE customer = %s AND docstatus = 1 AND outstanding_amount > 0""",
                customer,
            )[0][0]
        )
        if total_outstanding <= 0:
            doc.cc_credit_control_status = "Passed"
            return

    # Exempt?
    if check_exempt(customer):
        doc.cc_credit_control_status = "Exempt"
        if settings.log_exemptions:
            ctx = _build_context(doc, settings)
            create_log(
                action_type="Exempt Customer Sale",
                customer=customer,
                transaction_doctype=doc.doctype,
                transaction_name=doc.name,
                company=doc.company,
                pos_profile=ctx.get("pos_profile"),
                branch=ctx.get("branch"),
                salesperson=ctx.get("salesperson"),
                system_remarks="Customer is exempt from credit ageing policy.",
            )
        return

    # Temporary override?
    if check_temporary_override(customer):
        doc.cc_credit_control_status = "Bypassed"
        if settings.log_overrides:
            ctx = _build_context(doc, settings)
            overdue = get_customer_overdue_info(customer, doc.company)
            create_log(
                action_type="Override Used",
                customer=customer,
                transaction_doctype=doc.doctype,
                transaction_name=doc.name,
                company=doc.company,
                pos_profile=ctx.get("pos_profile"),
                branch=ctx.get("branch"),
                salesperson=ctx.get("salesperson"),
                overdue_amount=overdue.get("overdue_amount", 0),
                actual_overdue_days=overdue.get("oldest_overdue_days", 0),
                oldest_overdue_invoice=overdue.get("oldest_invoice"),
                system_remarks="Temporary credit override active — transaction allowed.",
            )
        return

    # Resolve policy
    ctx = _build_context(doc, settings)
    policy = resolve_policy(
        customer=customer,
        company=doc.company,
        pos_profile=ctx.get("pos_profile"),
        branch=ctx.get("branch"),
    )
    if not policy:
        doc.cc_credit_control_status = "Passed"
        return

    # Get overdue info
    overdue = get_customer_overdue_info(customer, doc.company)

    if not overdue["has_overdue"]:
        doc.cc_credit_control_status = "Passed"
        return

    if overdue["oldest_overdue_days"] <= policy.allowed_days:
        doc.cc_credit_control_status = "Passed"
        return

    # ── VIOLATION DETECTED ────────────────────────────────────────────
    is_pos = _is_pos_transaction(doc)
    action = policy.action

    if is_pos and settings.strict_pos_control:
        action = "Hard Block"

    # Check for one-time override
    one_time_override = (
        doc.get("cc_override_reason")
        and doc.get("cc_credit_control_status") == "Overridden"
    )
    has_role = user_has_override_role(policy.override_roles)

    if one_time_override and has_role:
        doc.cc_credit_control_status = "Overridden"
        if settings.log_overrides:
            create_log(
                action_type="Override Used",
                customer=customer,
                transaction_doctype=doc.doctype,
                transaction_name=doc.name,
                company=doc.company,
                pos_profile=ctx.get("pos_profile"),
                branch=ctx.get("branch"),
                salesperson=ctx.get("salesperson"),
                overdue_amount=overdue["overdue_amount"],
                allowed_days=policy.allowed_days,
                actual_overdue_days=overdue["oldest_overdue_days"],
                oldest_overdue_invoice=overdue["oldest_invoice"],
                rule_source=policy.source,
                policy_action=action,
                reason=doc.get("cc_override_reason"),
                approver=frappe.session.user,
                system_remarks="One-time transaction override by authorised user.",
            )
        return

    # Build block/warn message
    currency = frappe.get_cached_value("Company", doc.company, "default_currency") or ""
    msg = (
        f"<b>Credit Control: {'BLOCKED' if action == 'Hard Block' else 'WARNING'}</b><br><br>"
        f"Customer <b>{customer}</b> has overdue invoices exceeding the allowed ageing limit.<br><br>"
        f"<table class='table table-bordered table-sm' style='max-width:500px'>"
        f"<tr><td>Oldest overdue invoice</td><td><b>{overdue['oldest_invoice']}</b></td></tr>"
        f"<tr><td>Overdue days</td><td><b>{overdue['oldest_overdue_days']}</b></td></tr>"
        f"<tr><td>Allowed ageing days</td><td><b>{policy.allowed_days}</b></td></tr>"
        f"<tr><td>Overdue outstanding</td><td><b>{currency} {frappe.format_value(overdue['overdue_amount'], {'fieldtype': 'Currency'})}</b></td></tr>"
        f"<tr><td>Overdue invoice count</td><td><b>{overdue['overdue_invoice_count']}</b></td></tr>"
        f"<tr><td>Policy source</td><td>{policy.source}</td></tr>"
        f"<tr><td>Policy action</td><td>{action}</td></tr>"
        f"</table>"
    )

    if action == "Hard Block":
        if settings.log_blocked_attempts:
            log_action = "POS Violation Attempt" if is_pos else "Blocked"
            create_log(
                action_type=log_action,
                customer=customer,
                transaction_doctype=doc.doctype,
                transaction_name=doc.name,
                company=doc.company,
                pos_profile=ctx.get("pos_profile"),
                branch=ctx.get("branch"),
                salesperson=ctx.get("salesperson"),
                overdue_amount=overdue["overdue_amount"],
                allowed_days=policy.allowed_days,
                actual_overdue_days=overdue["oldest_overdue_days"],
                oldest_overdue_invoice=overdue["oldest_invoice"],
                rule_source=policy.source,
                policy_action=action,
                system_remarks=f"Transaction blocked. {doc.doctype} for {customer}.",
            )
        doc.cc_credit_control_status = "Blocked"

        if has_role:
            msg += (
                "<br><b>You have override permission.</b> To proceed, set the "
                "<i>Credit Override Reason</i> field and change <i>Credit Control Status</i> "
                "to 'Overridden' before saving again."
            )

        frappe.throw(msg, title="Credit Control — Transaction Blocked", exc=frappe.ValidationError)

    else:
        # Warning Only
        doc.cc_credit_control_status = "Warning"
        if settings.log_warnings:
            create_log(
                action_type="Warning Shown",
                customer=customer,
                transaction_doctype=doc.doctype,
                transaction_name=doc.name,
                company=doc.company,
                pos_profile=ctx.get("pos_profile"),
                branch=ctx.get("branch"),
                salesperson=ctx.get("salesperson"),
                overdue_amount=overdue["overdue_amount"],
                allowed_days=policy.allowed_days,
                actual_overdue_days=overdue["oldest_overdue_days"],
                oldest_overdue_invoice=overdue["oldest_invoice"],
                rule_source=policy.source,
                policy_action=action,
                system_remarks=f"Warning shown. {doc.doctype} for {customer}.",
            )
        frappe.msgprint(msg, title="Credit Control — Warning", indicator="orange")


# ── Helpers ───────────────────────────────────────────────────────────

def _get_settings():
    try:
        return frappe.get_cached_doc("Credit Control Settings")
    except Exception:
        return None


def _is_doctype_enforced(doctype, doc, settings):
    if doctype == "Sales Invoice":
        if _is_pos_transaction(doc):
            return bool(settings.enforce_on_pos)
        return bool(settings.enforce_on_sales_invoice)
    elif doctype == "Sales Order":
        return bool(settings.enforce_on_sales_order)
    elif doctype == "Delivery Note":
        return bool(settings.enforce_on_delivery_note)
    return False


def _is_pos_transaction(doc):
    if doc.doctype != "Sales Invoice":
        return False
    return bool(doc.get("is_pos")) or bool(doc.get("pos_profile"))


def _build_context(doc, settings):
    ctx = {"pos_profile": None, "branch": None, "salesperson": None}

    if doc.get("pos_profile"):
        ctx["pos_profile"] = doc.pos_profile

    for field in ("branch", "custom_branch"):
        if doc.get(field):
            ctx["branch"] = doc.get(field)
            break

    if doc.get("sales_team"):
        for row in doc.sales_team:
            if row.sales_person:
                ctx["salesperson"] = row.sales_person
                break
    if not ctx["salesperson"]:
        ctx["salesperson"] = doc.owner

    return ctx
