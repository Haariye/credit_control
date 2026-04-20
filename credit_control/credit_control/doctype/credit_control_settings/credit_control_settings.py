import frappe
from frappe.model.document import Document


class CreditControlSettings(Document):
    def validate(self):
        if self.default_ageing_days is not None and self.default_ageing_days < 0:
            frappe.throw("Default Allowed Ageing Days cannot be negative.")
        if (self.override_duration_hours or 0) < 1:
            self.override_duration_hours = 24
        if not self.rule_priority_order:
            self.rule_priority_order = (
                "Customer, POS Profile, Branch, Customer Group, Territory, Company, Global"
            )

    @staticmethod
    def is_enabled():
        try:
            return bool(frappe.db.get_single_value("Credit Control Settings", "enabled"))
        except Exception:
            return False

    @staticmethod
    def get_settings():
        return frappe.get_cached_doc("Credit Control Settings")
