frappe.query_reports["Credit Violations Report"] = {
    filters: [
        {fieldname:"from_date",label:__("From Date"),fieldtype:"Date",default:frappe.datetime.add_months(frappe.datetime.get_today(),-1)},
        {fieldname:"to_date",label:__("To Date"),fieldtype:"Date",default:frappe.datetime.get_today()},
        {fieldname:"company",label:__("Company"),fieldtype:"Link",options:"Company"},
        {fieldname:"customer",label:__("Customer"),fieldtype:"Link",options:"Customer"},
        {fieldname:"customer_group",label:__("Customer Group"),fieldtype:"Link",options:"Customer Group"},
        {fieldname:"territory",label:__("Territory"),fieldtype:"Link",options:"Territory"},
        {fieldname:"pos_profile",label:__("POS Profile"),fieldtype:"Link",options:"POS Profile"},
        {fieldname:"branch",label:__("Branch"),fieldtype:"Data"},
        {fieldname:"user",label:__("User"),fieldtype:"Link",options:"User"},
        {fieldname:"action_type",label:__("Action Type"),fieldtype:"Select",
         options:"\nBlocked\nWarning Shown\nOverride Used\nOverride Granted\nTemporary Bypass Enabled\nPOS Violation Attempt\nExempt Customer Sale"},
        {fieldname:"only_pos",label:__("Only POS Transactions"),fieldtype:"Check"},
    ],
};
