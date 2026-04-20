from frappe import _

def get_data():
    return [
        {
            "module_name": "Credit Control",
            "type": "module",
            "label": _("Credit Control"),
            "color": "#e74c3c",
            "icon": "octicon octicon-shield",
            "description": "Receivable ageing-based credit governance.",
        }
    ]
