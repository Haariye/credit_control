"""
Post-install and post-migrate hooks.
Creates custom fields on ERPNext doctypes and seeds default settings.
Idempotent — safe to run multiple times.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

CUSTOM_FIELDS = {
    # ── Customer ──────────────────────────────────────────────────────
    "Customer": [
        {
            "fieldname": "credit_control_section",
            "label": "Credit Control (Ageing Policy)",
            "fieldtype": "Section Break",
            "insert_after": "payment_terms",
            "collapsible": 1,
            "module": "Credit Control",
        },
        {
            "fieldname": "custom_allowed_credit_ageing_days",
            "label": "Allowed Credit Ageing Days",
            "fieldtype": "Int",
            "insert_after": "credit_control_section",
            "description": "Override the global/group/territory ageing limit. 0 = use policy default.",
            "module": "Credit Control",
        },
        {
            "fieldname": "credit_control_exempt",
            "label": "Exempt from Credit Ageing Control",
            "fieldtype": "Check",
            "insert_after": "custom_allowed_credit_ageing_days",
            "description": "If checked, this customer is never blocked by the ageing policy.",
            "module": "Credit Control",
        },
        {
            "fieldname": "credit_control_notes",
            "label": "Credit Control Notes",
            "fieldtype": "Small Text",
            "insert_after": "credit_control_exempt",
            "module": "Credit Control",
        },
        {
            "fieldname": "credit_control_col_break",
            "fieldtype": "Column Break",
            "insert_after": "credit_control_notes",
            "module": "Credit Control",
        },
        {
            "fieldname": "temporary_credit_override",
            "label": "Temporary Credit Override Active",
            "fieldtype": "Check",
            "insert_after": "credit_control_col_break",
            "description": "Allows temporary bypass of ageing block. Auto-expires.",
            "module": "Credit Control",
        },
        {
            "fieldname": "temporary_credit_override_expiry",
            "label": "Override Expiry",
            "fieldtype": "Datetime",
            "insert_after": "temporary_credit_override",
            "read_only": 1,
            "module": "Credit Control",
        },
        {
            "fieldname": "temporary_credit_override_reason",
            "label": "Override Reason",
            "fieldtype": "Small Text",
            "insert_after": "temporary_credit_override_expiry",
            "mandatory_depends_on": "eval:doc.temporary_credit_override==1",
            "module": "Credit Control",
        },
        {
            "fieldname": "temporary_credit_override_approved_by",
            "label": "Override Approved By",
            "fieldtype": "Link",
            "options": "User",
            "insert_after": "temporary_credit_override_reason",
            "read_only": 1,
            "module": "Credit Control",
        },
        {
            "fieldname": "credit_control_status_html",
            "label": "Credit Status",
            "fieldtype": "HTML",
            "insert_after": "temporary_credit_override_approved_by",
            "module": "Credit Control",
            "options": "<div id='credit-control-status-badge'></div>",
        },
    ],

    # ── POS Profile ───────────────────────────────────────────────────
    "POS Profile": [
        {
            "fieldname": "credit_control_section",
            "label": "Credit Control (Ageing Policy)",
            "fieldtype": "Section Break",
            "insert_after": "accounting_dimensions_section",
            "collapsible": 1,
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_enable_credit_control",
            "label": "Enable Credit Control for this POS Profile",
            "fieldtype": "Check",
            "insert_after": "credit_control_section",
            "default": "0",
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_allowed_ageing_days",
            "label": "Allowed Ageing Days",
            "fieldtype": "Int",
            "insert_after": "cc_enable_credit_control",
            "depends_on": "eval:doc.cc_enable_credit_control==1",
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_hard_block",
            "label": "Hard Block (vs Warning Only)",
            "fieldtype": "Check",
            "insert_after": "cc_allowed_ageing_days",
            "default": "1",
            "depends_on": "eval:doc.cc_enable_credit_control==1",
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_col_break",
            "fieldtype": "Column Break",
            "insert_after": "cc_hard_block",
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_allow_temporary_override",
            "label": "Allow Temporary Override",
            "fieldtype": "Check",
            "insert_after": "cc_col_break",
            "depends_on": "eval:doc.cc_enable_credit_control==1",
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_override_roles",
            "label": "Override Roles (comma-separated)",
            "fieldtype": "Small Text",
            "insert_after": "cc_allow_temporary_override",
            "depends_on": "eval:doc.cc_enable_credit_control==1",
            "description": "e.g. 'Branch Manager, Credit Controller'",
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_require_supervisor_approval",
            "label": "Require Supervisor Approval",
            "fieldtype": "Check",
            "insert_after": "cc_override_roles",
            "depends_on": "eval:doc.cc_enable_credit_control==1",
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_remarks",
            "label": "Credit Control Remarks",
            "fieldtype": "Small Text",
            "insert_after": "cc_require_supervisor_approval",
            "depends_on": "eval:doc.cc_enable_credit_control==1",
            "module": "Credit Control",
        },
    ],

    # ── Sales Invoice ─────────────────────────────────────────────────
    "Sales Invoice": [
        {
            "fieldname": "cc_credit_control_status",
            "label": "Credit Control Status",
            "fieldtype": "Select",
            "options": "\nPassed\nWarning\nBlocked\nOverridden\nBypassed\nExempt",
            "insert_after": "is_return",
            "read_only": 1, "no_copy": 1, "print_hide": 1,
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_override_reason",
            "label": "Credit Override Reason",
            "fieldtype": "Small Text",
            "insert_after": "cc_credit_control_status",
            "read_only": 1, "no_copy": 1,
            "depends_on": "eval:doc.cc_credit_control_status=='Overridden'",
            "module": "Credit Control",
        },
    ],

    # ── Sales Order ───────────────────────────────────────────────────
    "Sales Order": [
        {
            "fieldname": "cc_credit_control_status",
            "label": "Credit Control Status",
            "fieldtype": "Select",
            "options": "\nPassed\nWarning\nBlocked\nOverridden\nBypassed\nExempt",
            "insert_after": "order_type",
            "read_only": 1, "no_copy": 1, "print_hide": 1,
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_override_reason",
            "label": "Credit Override Reason",
            "fieldtype": "Small Text",
            "insert_after": "cc_credit_control_status",
            "read_only": 1, "no_copy": 1,
            "depends_on": "eval:doc.cc_credit_control_status=='Overridden'",
            "module": "Credit Control",
        },
    ],

    # ── Delivery Note ─────────────────────────────────────────────────
    "Delivery Note": [
        {
            "fieldname": "cc_credit_control_status",
            "label": "Credit Control Status",
            "fieldtype": "Select",
            "options": "\nPassed\nWarning\nBlocked\nOverridden\nBypassed\nExempt",
            "insert_after": "is_return",
            "read_only": 1, "no_copy": 1, "print_hide": 1,
            "module": "Credit Control",
        },
        {
            "fieldname": "cc_override_reason",
            "label": "Credit Override Reason",
            "fieldtype": "Small Text",
            "insert_after": "cc_credit_control_status",
            "read_only": 1, "no_copy": 1,
            "depends_on": "eval:doc.cc_credit_control_status=='Overridden'",
            "module": "Credit Control",
        },
    ],
}


def after_install():
    _force_reload_doctypes()
    _create_custom_fields()
    _seed_default_settings()
    frappe.db.commit()
    frappe.msgprint("Credit Control app installed successfully.", alert=True)


def after_migrate():
    _force_reload_doctypes()
    _create_custom_fields()
    frappe.db.commit()


def _force_reload_doctypes():
    """Force Frappe to reload all Credit Control doctypes from their JSON files.
    This ensures child tables and all doctypes are registered in the DB."""
    doctype_folders = [
        "credit_control_customer_group_rule",
        "credit_control_territory_rule",
        "credit_control_pos_profile_rule",
        "credit_control_company_rule",
        "credit_control_branch_rule",
        "credit_control_settings",
        "credit_control_log",
        "credit_control_override_request",
    ]
    for dt_folder in doctype_folders:
        try:
            frappe.reload_doc("credit_control", "doctype", dt_folder, force=True)
        except Exception:
            pass

    report_folders = [
        "credit_violations_report",
        "customers_currently_blocked",
        "override_audit_report",
    ]
    for rpt_folder in report_folders:
        try:
            frappe.reload_doc("credit_control", "report", rpt_folder, force=True)
        except Exception:
            pass


def _create_custom_fields():
    create_custom_fields(CUSTOM_FIELDS, update=True)
    frappe.clear_cache()


def _seed_default_settings():
    if not frappe.db.exists("Credit Control Settings", "Credit Control Settings"):
        doc = frappe.new_doc("Credit Control Settings")
        doc.enabled = 0
        doc.default_ageing_days = 60
        doc.enforce_on_sales_invoice = 1
        doc.enforce_on_sales_order = 1
        doc.enforce_on_delivery_note = 1
        doc.enforce_on_pos = 1
        doc.include_unpaid = 1
        doc.include_partly_paid = 1
        doc.ignore_zero_outstanding = 1
        doc.only_submitted_invoices = 1
        doc.require_override_reason = 1
        doc.override_duration_hours = 24
        doc.log_blocked_attempts = 1
        doc.log_overrides = 1
        doc.strict_pos_control = 1
        doc.default_action = "Hard Block"
        doc.insert(ignore_permissions=True)
