"""
credit_control.utils.policy — Policy resolution engine.

Given a customer + transaction context, determines:
  1. Which ageing rule applies (and from which source).
  2. Whether the action is Hard Block or Warning Only.
  3. Which roles may override.

Resolution order (configurable):
  Customer > POS Profile > Branch > Customer Group > Territory > Company > Global
"""

import frappe
from frappe.utils import cint, getdate, date_diff, now_datetime, get_datetime, flt
from collections import namedtuple

PolicyResult = namedtuple(
    "PolicyResult",
    ["allowed_days", "action", "override_roles", "source", "source_type"],
)


def resolve_policy(customer, company=None, pos_profile=None, branch=None):
    """Return the applicable PolicyResult for a customer + context."""
    settings = _get_settings()
    if not settings or not settings.enabled:
        return None

    customer_doc = frappe.get_cached_doc("Customer", customer)

    priority = [p.strip() for p in (settings.rule_priority_order or "").split(",") if p.strip()]
    if not priority:
        priority = ["Customer", "POS Profile", "Branch", "Customer Group", "Territory", "Company", "Global"]

    for source in priority:
        result = _try_source(source, settings, customer_doc, company, pos_profile, branch)
        if result:
            return result

    return _global_default(settings)


def get_customer_overdue_info(customer, company=None):
    """Return overdue receivable statistics for a customer."""
    settings = _get_settings()
    filters = {
        "customer": customer,
        "docstatus": 1,
        "outstanding_amount": [">", 0],
        "is_return": 0,
    }
    if company:
        filters["company"] = company

    invoices = frappe.get_all(
        "Sales Invoice",
        filters=filters,
        fields=["name", "due_date", "outstanding_amount", "posting_date", "grand_total"],
        order_by="due_date asc",
    )

    today = getdate()
    overdue_amount = 0
    oldest_invoice = None
    oldest_overdue_days = 0
    overdue_count = 0

    for inv in invoices:
        due = getdate(inv.due_date)
        if due >= today:
            continue

        days_overdue = date_diff(today, due)

        if settings:
            is_partly_paid = flt(inv.outstanding_amount) < flt(inv.grand_total)
            is_fully_unpaid = flt(inv.outstanding_amount) == flt(inv.grand_total)
            if is_fully_unpaid and not settings.include_unpaid:
                continue
            if is_partly_paid and not settings.include_partly_paid:
                continue

        overdue_amount += flt(inv.outstanding_amount)
        overdue_count += 1

        if days_overdue > oldest_overdue_days:
            oldest_overdue_days = days_overdue
            oldest_invoice = inv.name

    return {
        "overdue_amount": overdue_amount,
        "oldest_invoice": oldest_invoice,
        "oldest_overdue_days": oldest_overdue_days,
        "overdue_invoice_count": overdue_count,
        "has_overdue": overdue_count > 0,
    }


def check_temporary_override(customer):
    """Return True if customer has an active, non-expired temporary override."""
    data = frappe.db.get_value(
        "Customer", customer,
        ["temporary_credit_override", "temporary_credit_override_expiry"],
        as_dict=True,
    )
    if not data or not data.temporary_credit_override:
        return False
    expiry = data.temporary_credit_override_expiry
    if expiry and get_datetime(expiry) < now_datetime():
        return False
    return True


def check_exempt(customer):
    """Return True if customer is exempt from ageing policy."""
    return bool(frappe.db.get_value("Customer", customer, "credit_control_exempt"))


def user_has_override_role(override_roles_set=None):
    """Return True if current user holds at least one override role."""
    if not override_roles_set:
        return False
    user_roles = set(frappe.get_roles(frappe.session.user))
    return bool(user_roles.intersection(override_roles_set))


def get_customer_credit_status(customer, company=None, pos_profile=None, branch=None):
    """High-level status check — used by dashboard badges and the API."""
    settings = _get_settings()
    if not settings or not settings.enabled:
        return {"status": "Passed", "message": "Credit control is disabled.", "blocked": False}

    if check_exempt(customer):
        return {"status": "Exempt", "message": "Customer is exempt from credit ageing control.", "blocked": False}

    if check_temporary_override(customer):
        return {"status": "Bypassed", "message": "Customer has an active temporary credit override.", "blocked": False}

    policy = resolve_policy(customer, company, pos_profile, branch)
    if not policy:
        return {"status": "Passed", "message": "No applicable policy.", "blocked": False}

    overdue = get_customer_overdue_info(customer, company)
    if not overdue["has_overdue"]:
        return {"status": "Passed", "message": "No overdue invoices.", "blocked": False}

    if overdue["oldest_overdue_days"] <= policy.allowed_days:
        return {
            "status": "Passed",
            "message": f"Oldest overdue: {overdue['oldest_overdue_days']} days (allowed: {policy.allowed_days}).",
            "blocked": False,
        }

    blocked = policy.action == "Hard Block"
    return {
        "status": "Blocked" if blocked else "Warning",
        "blocked": blocked,
        "message": (
            f"Customer has overdue invoices exceeding {policy.allowed_days} days. "
            f"Oldest: {overdue['oldest_overdue_days']} days ({overdue['oldest_invoice']}). "
            f"Overdue amount: {frappe.format_value(overdue['overdue_amount'], {'fieldtype': 'Currency'})}. "
            f"Policy: {policy.source}."
        ),
        "overdue_amount": overdue["overdue_amount"],
        "oldest_invoice": overdue["oldest_invoice"],
        "oldest_overdue_days": overdue["oldest_overdue_days"],
        "allowed_days": policy.allowed_days,
        "policy_source": policy.source,
        "policy_action": policy.action,
        "override_roles": list(policy.override_roles),
    }


def get_customer_credit_status_for_jinja(customer, company=None):
    """Thin wrapper for Jinja templates / print formats."""
    return get_customer_credit_status(customer, company)


# ── Internal helpers ──────────────────────────────────────────────────

def _get_settings():
    try:
        return frappe.get_cached_doc("Credit Control Settings")
    except Exception:
        return None


def _parse_roles(roles_str):
    if not roles_str:
        return set()
    return {r.strip() for r in roles_str.split(",") if r.strip()}


def _global_default(settings):
    return PolicyResult(
        allowed_days=cint(getattr(settings, "default_ageing_days", 60)),
        action=getattr(settings, "default_action", None) or "Hard Block",
        override_roles=_parse_roles(getattr(settings, "override_roles", "")),
        source="Global Default",
        source_type="Global",
    )


def _try_source(source, settings, customer_doc, company, pos_profile, branch):
    s = source.strip().lower()

    if s == "customer":
        days = cint(customer_doc.get("custom_allowed_credit_ageing_days"))
        if days and days > 0:
            return PolicyResult(
                allowed_days=days,
                action=settings.default_action or "Hard Block",
                override_roles=_parse_roles(getattr(settings, "override_roles", "")),
                source=f"Customer: {customer_doc.name}",
                source_type="Customer",
            )

    elif s == "pos profile" and pos_profile:
        for row in (getattr(settings, "pos_profile_rules", None) or []):
            if row.enabled and row.pos_profile == pos_profile:
                return PolicyResult(
                    allowed_days=cint(row.allowed_ageing_days),
                    action=row.action or "Hard Block",
                    override_roles=_parse_roles(row.override_roles) | _parse_roles(getattr(settings, "override_roles", "")),
                    source=f"POS Profile: {pos_profile}",
                    source_type="POS Profile",
                )

    elif s == "branch" and branch:
        for row in (getattr(settings, "branch_rules", None) or []):
            if row.enabled and row.branch == branch:
                return PolicyResult(
                    allowed_days=cint(row.allowed_ageing_days),
                    action=row.action or "Hard Block",
                    override_roles=_parse_roles(row.override_roles) | _parse_roles(getattr(settings, "override_roles", "")),
                    source=f"Branch: {branch}",
                    source_type="Branch",
                )

    elif s == "customer group":
        cg = customer_doc.customer_group
        if cg:
            for row in (getattr(settings, "customer_group_rules", None) or []):
                if row.enabled and row.customer_group == cg:
                    return PolicyResult(
                        allowed_days=cint(row.allowed_ageing_days),
                        action=row.action or "Hard Block",
                        override_roles=_parse_roles(row.override_roles) | _parse_roles(getattr(settings, "override_roles", "")),
                        source=f"Customer Group: {cg}",
                        source_type="Customer Group",
                    )

    elif s == "territory":
        terr = customer_doc.territory
        if terr:
            for row in (getattr(settings, "territory_rules", None) or []):
                if row.enabled and row.territory == terr:
                    return PolicyResult(
                        allowed_days=cint(row.allowed_ageing_days),
                        action=row.action or "Hard Block",
                        override_roles=_parse_roles(row.override_roles) | _parse_roles(getattr(settings, "override_roles", "")),
                        source=f"Territory: {terr}",
                        source_type="Territory",
                    )

    elif s == "company" and company:
        for row in (getattr(settings, "company_rules", None) or []):
            if row.enabled and row.company == company:
                return PolicyResult(
                    allowed_days=cint(row.allowed_ageing_days),
                    action=row.action or "Hard Block",
                    override_roles=_parse_roles(row.override_roles) | _parse_roles(getattr(settings, "override_roles", "")),
                    source=f"Company: {company}",
                    source_type="Company",
                )

    elif s == "global":
        return _global_default(settings)

    return None
