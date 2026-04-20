"""
Frappe hooks for credit_control app.

Import path convention for Frappe:
    credit_control.<module_folder>.<subpath>
    e.g. credit_control.credit_control.doctype.credit_control_settings.credit_control_settings
    e.g. credit_control.utils.validation
"""

app_name = "credit_control"
app_title = "Credit Control"
app_publisher = "Credit Control Team"
app_description = "Production-grade receivable-ageing-based credit control for ERPNext & POS Awesome"
app_email = "admin@example.com"
app_license = "MIT"
app_version = "1.0.0"

required_apps = ["frappe", "erpnext"]

# ── Document Events ───────────────────────────────────────────────────
doc_events = {
    "Sales Invoice": {
        "validate": "credit_control.utils.validation.validate_credit_control",
        "on_submit": "credit_control.utils.validation.log_on_submit",
    },
    "Sales Order": {
        "validate": "credit_control.utils.validation.validate_credit_control",
        "on_submit": "credit_control.utils.validation.log_on_submit",
    },
    "Delivery Note": {
        "validate": "credit_control.utils.validation.validate_credit_control",
        "on_submit": "credit_control.utils.validation.log_on_submit",
    },
}

# ── Scheduled Tasks ───────────────────────────────────────────────────
scheduler_events = {
    "hourly": [
        "credit_control.utils.scheduler.expire_temporary_overrides",
    ],
    "daily": [
        "credit_control.utils.scheduler.daily_credit_control_digest",
    ],
}

# ── Fixtures (custom fields survive bench migrate) ────────────────────
fixtures = [
    {
        "dt": "Custom Field",
        "filters": [["module", "=", "Credit Control"]],
    },
    {
        "dt": "Property Setter",
        "filters": [["module", "=", "Credit Control"]],
    },
]

# ── Jinja methods ─────────────────────────────────────────────────────
jinja = {
    "methods": [
        "credit_control.utils.policy.get_customer_credit_status_for_jinja",
    ],
}

# ── Boot session ──────────────────────────────────────────────────────
boot_session = "credit_control.utils.boot.boot_session"

# ── App includes ──────────────────────────────────────────────────────
app_include_css = "/assets/credit_control/css/credit_control.css"
app_include_js = "/assets/credit_control/js/credit_control.js"

# ── After install / migrate ───────────────────────────────────────────
after_install = "credit_control.install.after_install"
after_migrate = "credit_control.install.after_migrate"
