"""
Force-sync all Credit Control child table doctypes.

This patch ensures the child table DocTypes are registered in the database
even if bench migrate skipped them due to timestamp issues.
"""

import frappe


def execute():
    child_doctypes = [
        "Credit Control Customer Group Rule",
        "Credit Control Territory Rule",
        "Credit Control POS Profile Rule",
        "Credit Control Company Rule",
        "Credit Control Branch Rule",
    ]

    for dt_name in child_doctypes:
        # Check if the DocType exists in the database
        if not frappe.db.exists("DocType", dt_name):
            frappe.logger("credit_control").info(
                f"Patch: DocType '{dt_name}' not found in DB — forcing reload"
            )
            # Force Frappe to reload from JSON
            try:
                frappe.reload_doctype(dt_name, force=True)
            except Exception:
                # If reload_doctype doesn't work, try reload_doc
                try:
                    frappe.reload_doc(
                        "credit_control",  # module
                        "doctype",
                        dt_name.lower().replace(" ", "_"),
                        force=True,
                    )
                except Exception as e:
                    frappe.logger("credit_control").error(
                        f"Failed to sync {dt_name}: {e}"
                    )
        else:
            # DocType exists but may have stale schema — force reload
            try:
                frappe.reload_doc(
                    "credit_control",
                    "doctype",
                    dt_name.lower().replace(" ", "_"),
                    force=True,
                )
            except Exception:
                pass

    # Also force-reload the main settings doctype
    try:
        frappe.reload_doc(
            "credit_control", "doctype", "credit_control_settings", force=True
        )
    except Exception:
        pass

    # Force-reload log and override request
    for dt_folder in ["credit_control_log", "credit_control_override_request"]:
        try:
            frappe.reload_doc("credit_control", "doctype", dt_folder, force=True)
        except Exception:
            pass

    # Reload reports
    for rpt_folder in [
        "credit_violations_report",
        "customers_currently_blocked",
        "override_audit_report",
    ]:
        try:
            frappe.reload_doc("credit_control", "report", rpt_folder, force=True)
        except Exception:
            pass

    frappe.db.commit()
