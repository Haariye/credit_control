"""Override Audit Report — all manual and temporary overrides."""
import frappe
from frappe.utils import getdate


def execute(filters=None):
    return get_columns(), get_data(filters)


def get_columns():
    return [
        {"fieldname":"timestamp","label":"Date/Time","fieldtype":"Datetime","width":160},
        {"fieldname":"customer","label":"Customer","fieldtype":"Link","options":"Customer","width":120},
        {"fieldname":"customer_name","label":"Customer Name","fieldtype":"Data","width":150},
        {"fieldname":"action_type","label":"Action","fieldtype":"Data","width":160},
        {"fieldname":"approver","label":"Approved By","fieldtype":"Link","options":"User","width":140},
        {"fieldname":"user","label":"User / Seller","fieldtype":"Link","options":"User","width":140},
        {"fieldname":"reason","label":"Reason","fieldtype":"Small Text","width":220},
        {"fieldname":"override_expiry","label":"Expiry","fieldtype":"Datetime","width":160},
        {"fieldname":"transaction_doctype","label":"DocType","fieldtype":"Data","width":100},
        {"fieldname":"transaction_name","label":"Transaction","fieldtype":"Dynamic Link","options":"transaction_doctype","width":140},
        {"fieldname":"pos_profile","label":"POS Profile","fieldtype":"Link","options":"POS Profile","width":120},
        {"fieldname":"branch","label":"Branch","fieldtype":"Data","width":100},
        {"fieldname":"overdue_amount","label":"Overdue Amount","fieldtype":"Currency","width":120},
        {"fieldname":"actual_overdue_days","label":"Overdue Days","fieldtype":"Int","width":90},
        {"fieldname":"rule_source","label":"Policy Source","fieldtype":"Data","width":140},
        {"fieldname":"company","label":"Company","fieldtype":"Link","options":"Company","width":120},
    ]


def get_data(filters):
    conditions = ["action_type IN %(action_types)s"]
    values = {"action_types": ["Override Granted","Override Used","Temporary Bypass Enabled","Temporary Bypass Expired"]}

    if filters:
        if filters.get("from_date"):
            conditions.append("DATE(timestamp) >= %(from_date)s")
            values["from_date"] = getdate(filters["from_date"])
        if filters.get("to_date"):
            conditions.append("DATE(timestamp) <= %(to_date)s")
            values["to_date"] = getdate(filters["to_date"])
        for fld, col in [("company","company"),("customer","customer"),("pos_profile","pos_profile"),("approver","approver")]:
            if filters.get(fld):
                conditions.append(f"{col} = %({fld})s")
                values[fld] = filters[fld]

    where = " AND ".join(conditions)
    return frappe.db.sql(f"""
        SELECT timestamp,customer,customer_name,action_type,approver,user,reason,override_expiry,
               transaction_doctype,transaction_name,pos_profile,branch,overdue_amount,
               actual_overdue_days,rule_source,company
        FROM `tabCredit Control Log` WHERE {where}
        ORDER BY timestamp DESC LIMIT 2000
    """, values=values, as_dict=True)
