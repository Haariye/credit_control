"""Push credit-control state to the client session on login."""

import frappe


def boot_session(bootinfo):
    try:
        settings = frappe.get_cached_doc("Credit Control Settings")
        bootinfo.credit_control = {
            "enabled": bool(settings.enabled),
            "default_action": settings.default_action or "Hard Block",
            "strict_pos_control": bool(settings.strict_pos_control),
            "enforce_on_pos": bool(settings.enforce_on_pos),
        }
    except Exception:
        bootinfo.credit_control = {"enabled": False}
