"""Customers Currently Blocked — real-time report."""
import frappe
from credit_control.utils.policy import (
    resolve_policy, get_customer_overdue_info, check_temporary_override, check_exempt,
)


def execute(filters=None):
    return get_columns(), get_data(filters)


def get_columns():
    return [
        {"fieldname":"customer","label":"Customer","fieldtype":"Link","options":"Customer","width":120},
        {"fieldname":"customer_name","label":"Customer Name","fieldtype":"Data","width":160},
        {"fieldname":"overdue_amount","label":"Overdue Outstanding","fieldtype":"Currency","width":130},
        {"fieldname":"oldest_invoice","label":"Oldest Overdue Invoice","fieldtype":"Link","options":"Sales Invoice","width":150},
        {"fieldname":"oldest_overdue_days","label":"Max Overdue Days","fieldtype":"Int","width":110},
        {"fieldname":"allowed_days","label":"Allowed Days","fieldtype":"Int","width":100},
        {"fieldname":"policy_source","label":"Policy Source","fieldtype":"Data","width":160},
        {"fieldname":"policy_action","label":"Action","fieldtype":"Data","width":100},
        {"fieldname":"exempt","label":"Exempt","fieldtype":"Check","width":70},
        {"fieldname":"override_active","label":"Override Active","fieldtype":"Check","width":100},
        {"fieldname":"override_expiry","label":"Override Expiry","fieldtype":"Datetime","width":160},
        {"fieldname":"customer_group","label":"Customer Group","fieldtype":"Link","options":"Customer Group","width":120},
        {"fieldname":"territory","label":"Territory","fieldtype":"Link","options":"Territory","width":100},
    ]


def get_data(filters):
    settings = frappe.get_cached_doc("Credit Control Settings")
    if not settings or not settings.enabled:
        return []

    inv_filters = {"docstatus":1,"outstanding_amount":[">",0],"is_return":0}
    company = filters.get("company") if filters else None
    if company:
        inv_filters["company"] = company

    customers = frappe.get_all("Sales Invoice", filters=inv_filters, fields=["customer"], group_by="customer", limit_page_length=5000)
    data = []

    for row in customers:
        cust_doc = frappe.get_cached_doc("Customer", row.customer)
        if filters:
            if filters.get("customer") and row.customer != filters["customer"]: continue
            if filters.get("customer_group") and cust_doc.customer_group != filters["customer_group"]: continue
            if filters.get("territory") and cust_doc.territory != filters["territory"]: continue

        overdue = get_customer_overdue_info(row.customer, company)
        if not overdue["has_overdue"]: continue

        policy = resolve_policy(row.customer, company)
        if not policy: continue
        if overdue["oldest_overdue_days"] <= policy.allowed_days: continue

        is_exempt = check_exempt(row.customer)
        has_override = check_temporary_override(row.customer)
        override_expiry = frappe.db.get_value("Customer", row.customer, "temporary_credit_override_expiry") if has_override else None

        data.append({
            "customer": row.customer, "customer_name": cust_doc.customer_name,
            "overdue_amount": overdue["overdue_amount"], "oldest_invoice": overdue["oldest_invoice"],
            "oldest_overdue_days": overdue["oldest_overdue_days"], "allowed_days": policy.allowed_days,
            "policy_source": policy.source, "policy_action": policy.action,
            "exempt": 1 if is_exempt else 0, "override_active": 1 if has_override else 0,
            "override_expiry": override_expiry, "customer_group": cust_doc.customer_group,
            "territory": cust_doc.territory,
        })

    data.sort(key=lambda x: x.get("oldest_overdue_days",0), reverse=True)
    return data
