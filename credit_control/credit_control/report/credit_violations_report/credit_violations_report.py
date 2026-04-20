"""Credit Violations Report — transactions where ageing policy was relevant."""
import frappe
from frappe.utils import getdate


def execute(filters=None):
    return get_columns(), get_data(filters)


def get_columns():
    return [
        {"fieldname":"timestamp","label":"Date/Time","fieldtype":"Datetime","width":160},
        {"fieldname":"customer","label":"Customer","fieldtype":"Link","options":"Customer","width":120},
        {"fieldname":"customer_name","label":"Customer Name","fieldtype":"Data","width":150},
        {"fieldname":"customer_group","label":"Customer Group","fieldtype":"Link","options":"Customer Group","width":120},
        {"fieldname":"territory","label":"Territory","fieldtype":"Link","options":"Territory","width":100},
        {"fieldname":"company","label":"Company","fieldtype":"Link","options":"Company","width":120},
        {"fieldname":"branch","label":"Branch","fieldtype":"Data","width":100},
        {"fieldname":"pos_profile","label":"POS Profile","fieldtype":"Link","options":"POS Profile","width":120},
        {"fieldname":"transaction_doctype","label":"DocType","fieldtype":"Data","width":100},
        {"fieldname":"transaction_name","label":"Transaction","fieldtype":"Dynamic Link","options":"transaction_doctype","width":140},
        {"fieldname":"user","label":"User","fieldtype":"Link","options":"User","width":120},
        {"fieldname":"salesperson","label":"Salesperson/Cashier","fieldtype":"Data","width":120},
        {"fieldname":"overdue_amount","label":"Overdue Amount","fieldtype":"Currency","width":120},
        {"fieldname":"oldest_overdue_invoice","label":"Oldest Invoice","fieldtype":"Link","options":"Sales Invoice","width":130},
        {"fieldname":"actual_overdue_days","label":"Overdue Days","fieldtype":"Int","width":90},
        {"fieldname":"allowed_days","label":"Allowed Days","fieldtype":"Int","width":90},
        {"fieldname":"rule_source","label":"Policy Source","fieldtype":"Data","width":140},
        {"fieldname":"action_type","label":"Action","fieldtype":"Data","width":120},
        {"fieldname":"reason","label":"Override Reason","fieldtype":"Small Text","width":200},
        {"fieldname":"approver","label":"Approved By","fieldtype":"Link","options":"User","width":120},
    ]


def get_data(filters):
    conditions = ["action_type IN %(action_types)s"]
    values = {"action_types": [
        "Blocked","Warning Shown","Override Used","Override Granted",
        "Temporary Bypass Enabled","POS Violation Attempt","Exempt Customer Sale",
    ]}

    if filters:
        if filters.get("from_date"):
            conditions.append("DATE(timestamp) >= %(from_date)s")
            values["from_date"] = getdate(filters["from_date"])
        if filters.get("to_date"):
            conditions.append("DATE(timestamp) <= %(to_date)s")
            values["to_date"] = getdate(filters["to_date"])
        for fld, col in [("company","company"),("customer","customer"),("customer_group","customer_group"),
                         ("territory","territory"),("pos_profile","pos_profile"),("branch","branch"),("user","user")]:
            if filters.get(fld):
                conditions.append(f"{col} = %({fld})s")
                values[fld] = filters[fld]
        if filters.get("action_type"):
            conditions.append("action_type = %(single_action)s")
            values["single_action"] = filters["action_type"]
        if filters.get("only_pos"):
            conditions.append("pos_profile IS NOT NULL AND pos_profile != ''")

    where = " AND ".join(conditions)
    return frappe.db.sql(f"""
        SELECT timestamp,customer,customer_name,customer_group,territory,company,branch,
               pos_profile,transaction_doctype,transaction_name,user,salesperson,
               overdue_amount,oldest_overdue_invoice,actual_overdue_days,allowed_days,
               rule_source,action_type,reason,approver
        FROM `tabCredit Control Log` WHERE {where}
        ORDER BY timestamp DESC LIMIT 2000
    """, values=values, as_dict=True)
