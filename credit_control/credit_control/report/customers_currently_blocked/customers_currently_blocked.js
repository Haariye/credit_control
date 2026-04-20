frappe.query_reports["Customers Currently Blocked"] = {
    filters: [
        {fieldname:"company",label:__("Company"),fieldtype:"Link",options:"Company"},
        {fieldname:"customer",label:__("Customer"),fieldtype:"Link",options:"Customer"},
        {fieldname:"customer_group",label:__("Customer Group"),fieldtype:"Link",options:"Customer Group"},
        {fieldname:"territory",label:__("Territory"),fieldtype:"Link",options:"Territory"},
    ],
};
