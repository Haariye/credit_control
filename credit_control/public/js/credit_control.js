/**
 * credit_control.js — Client-side enhancements.
 * - Credit status badges on Customer form
 * - Policy preview button
 * - Override activation/deactivation
 * - Real-time credit check on Sales Invoice / Order / DN
 */

// ── Customer Form ────────────────────────────────────────────────────
frappe.ui.form.on("Customer", {
    refresh(frm) {
        if (!frm.doc.name || frm.is_new()) return;
        _render_credit_badge(frm);

        frm.add_custom_button(__("Credit Policy Preview"), function () {
            _show_policy_preview(frm);
        }, __("Credit Control"));

        frm.add_custom_button(__("Activate Temporary Override"), function () {
            _show_activate_override_dialog(frm);
        }, __("Credit Control"));

        if (frm.doc.temporary_credit_override) {
            frm.add_custom_button(__("Deactivate Override"), function () {
                frappe.confirm(__("Deactivate the temporary credit override?"), function () {
                    frappe.call({
                        method: "credit_control.api.credit_check.deactivate_temporary_override",
                        args: { customer: frm.doc.name },
                        callback(r) {
                            if (r.message && r.message.success) {
                                frappe.show_alert({ message: __("Override deactivated."), indicator: "green" });
                                frm.reload_doc();
                            }
                        },
                    });
                });
            }, __("Credit Control"));
        }
    },
});

function _render_credit_badge(frm) {
    frappe.call({
        method: "credit_control.api.credit_check.check_credit_status",
        args: { customer: frm.doc.name, company: frappe.defaults.get_user_default("company") },
        async: true,
        callback(r) {
            if (!r.message) return;
            const s = r.message;
            const el = frm.fields_dict.credit_control_status_html;
            if (!el || !el.$wrapper) return;

            let color = "green", icon = "\u2713";
            if (s.status === "Blocked")  { color = "red"; icon = "\u2717"; }
            if (s.status === "Warning")  { color = "orange"; icon = "\u26A0"; }
            if (s.status === "Exempt")   { color = "blue"; icon = "\u2605"; }
            if (s.status === "Bypassed") { color = "purple"; icon = "\u21BB"; }

            el.$wrapper.html(`
                <div style="padding:8px 12px;border-radius:6px;border:1px solid var(--border-color);background:var(--card-bg);margin-top:4px;">
                    <span class="indicator-pill ${color}" style="font-weight:600">${icon} ${s.status}</span>
                    <div style="font-size:12px;color:var(--text-muted);margin-top:4px;">${s.message||""}</div>
                </div>`);

            if (s.status === "Blocked") {
                frm.dashboard.set_headline(`<span class="indicator-pill red">Credit Blocked</span>`);
            }
        },
    });
}

function _show_policy_preview(frm) {
    frappe.call({
        method: "credit_control.api.credit_check.get_policy_preview",
        args: { customer: frm.doc.name, company: frappe.defaults.get_user_default("company") },
        callback(r) {
            if (!r.message) return;
            const d = r.message;
            let html = '<div style="padding:10px;">';

            if (d.exempt) html += '<div class="alert alert-info">Customer is <b>exempt</b>.</div>';
            if (d.temporary_override_active) html += '<div class="alert alert-warning"><b>Temporary override</b> is active.</div>';

            if (d.policy) {
                html += `<h5>Active Policy</h5>
                    <table class="table table-bordered table-sm">
                    <tr><td>Source</td><td><b>${d.policy.source}</b></td></tr>
                    <tr><td>Allowed Days</td><td><b>${d.policy.allowed_days}</b></td></tr>
                    <tr><td>Action</td><td><b>${d.policy.action}</b></td></tr>
                    <tr><td>Override Roles</td><td>${(d.policy.override_roles||[]).join(", ")||"\u2014"}</td></tr>
                    </table>`;
            }

            if (d.overdue) {
                html += `<h5>Current Overdue</h5>
                    <table class="table table-bordered table-sm">
                    <tr><td>Has Overdue</td><td><b>${d.overdue.has_overdue?"Yes":"No"}</b></td></tr>
                    <tr><td>Overdue Amount</td><td><b>${format_currency(d.overdue.overdue_amount)}</b></td></tr>
                    <tr><td>Oldest Days</td><td><b>${d.overdue.oldest_overdue_days}</b></td></tr>
                    <tr><td>Oldest Invoice</td><td>${d.overdue.oldest_invoice||"\u2014"}</td></tr>
                    </table>`;
            }

            html += `<div class="alert alert-${d.would_block?"danger":"success"}">
                <b>${d.would_block?"WOULD BE BLOCKED":"WOULD PASS"}</b> \u2014 ${d.reason||""}</div></div>`;

            frappe.msgprint({ title: __("Credit Policy Preview"), message: html, wide: true });
        },
    });
}

function _show_activate_override_dialog(frm) {
    const dlg = new frappe.ui.Dialog({
        title: __("Activate Temporary Override"),
        fields: [
            { fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
            { fieldname: "duration_hours", fieldtype: "Int", label: __("Duration (hours)"), default: 24 },
        ],
        primary_action_label: __("Activate"),
        primary_action(values) {
            frappe.call({
                method: "credit_control.api.credit_check.activate_temporary_override",
                args: { customer: frm.doc.name, reason: values.reason, duration_hours: values.duration_hours },
                callback(r) {
                    if (r.message && r.message.success) {
                        frappe.show_alert({ message: r.message.message, indicator: "green" });
                        dlg.hide();
                        frm.reload_doc();
                    }
                },
            });
        },
    });
    dlg.show();
}

// ── Sales doctype real-time check ────────────────────────────────────
function _check_credit(frm) {
    if (!frm.doc.customer || frm.doc.docstatus >= 1) return;
    frappe.call({
        method: "credit_control.api.credit_check.check_credit_status",
        args: { customer: frm.doc.customer, company: frm.doc.company, pos_profile: frm.doc.pos_profile || null },
        async: true,
        callback(r) {
            if (!r.message) return;
            const s = r.message;
            if (s.blocked) frm.dashboard.set_headline(`<span class="indicator-pill red">\u26A0 Credit Blocked</span>`);
            else if (s.status === "Warning") frm.dashboard.set_headline(`<span class="indicator-pill orange">\u26A0 Credit Warning</span>`);
            else if (s.status === "Bypassed") frm.dashboard.set_headline(`<span class="indicator-pill purple">\u21BB Override Active</span>`);
            else if (s.status === "Exempt") frm.dashboard.set_headline(`<span class="indicator-pill blue">\u2605 Exempt</span>`);
            else frm.dashboard.clear_headline();
        },
    });
}

frappe.ui.form.on("Sales Invoice", { customer: _check_credit, refresh: _check_credit });
frappe.ui.form.on("Sales Order",   { customer: _check_credit, refresh: _check_credit });
frappe.ui.form.on("Delivery Note", { customer: _check_credit, refresh: _check_credit });
