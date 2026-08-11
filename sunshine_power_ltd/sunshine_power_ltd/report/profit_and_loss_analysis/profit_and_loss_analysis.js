// Copyright (c) 2015, Beman Tech Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

const PL_REPORT_NAME = "Profit and Loss Analysis";

// The three FPR users are hard-coded (no dedicated role exists). They may only
// ever see their own base in this report.
const FPR_USERS = [
	"ashekrabbani3065@gmail.com",
	"monirhossaintnm@gmail.com",
	"khademul.sunshinepowerltd@gmail.com",
];

const IS_FPR_USER = FPR_USERS.includes(frappe.session.user);

// System users (System Manager / System Admin / Administrator) may pick any FPR
// user or leave the filter empty for the full company data.
const IS_SYSTEM_USER =
	frappe.session.user === "Administrator" ||
	frappe.user.has_role(["System Manager", "System Admin"]);

frappe.query_reports[PL_REPORT_NAME] = $.extend({}, erpnext.financial_statements);

erpnext.utils.add_dimensions(PL_REPORT_NAME, 10);

frappe.query_reports[PL_REPORT_NAME]["filters"].push(
	{
		fieldname: "selected_view",
		label: __("Select View"),
		fieldtype: "Select",
		options: [
			{ value: "Report", label: __("Report View") },
			{ value: "Growth", label: __("Growth View") },
			{ value: "Margin", label: __("Margin View") },
		],
		default: "Report",
		reqd: 1,
	},
	{
		fieldname: "accumulated_values",
		label: __("Accumulated Values"),
		fieldtype: "Check",
		default: 0,
	},
	{
		fieldname: "include_default_book_entries",
		label: __("Include Default FB Entries"),
		fieldtype: "Check",
		default: 1,
	},
	{
		fieldname: "show_zero_values",
		label: __("Show zero values"),
		fieldtype: "Check",
		default: 0,
	},
	{
		fieldname: "transport_bill_amount",
		label: __("Transport Bill Amount"),
		fieldtype: "Currency",
		default: 0,
		description: __("Total transport bill for the period. Deducted in Net Profit (Total column)."),
	},
	{
		fieldname: "fpr_user",
		label: __("FPR User"),
		fieldtype: "Select",
		options: ["", ...FPR_USERS],
		default: "",
		description: __("Restrict the report to one FPR user's base. Empty = all data."),
	}
);

frappe.query_reports[PL_REPORT_NAME]["export_hidden_cols"] = true;

// The base `erpnext.financial_statements.onload` builds the "Financial Statements"
// dropdown and points "Profit and Loss" at ERPNext's default "Profit and Loss
// Statement" report. Keep the dropdown (except for FPR users, who must not leave
// this report), but rebind that item to open THIS report (Profit and Loss
// Analysis) so the button doesn't jump to the default report.
(function () {
	const original_onload = erpnext.financial_statements.onload;

	frappe.query_reports[PL_REPORT_NAME]["onload"] = function (report) {
		original_onload.call(this, report);

		if (!report.page) return;

		// FPR users stay inside this report: hide the "Financial Statements" dropdown.
		if (IS_FPR_USER) {
			report.page.wrapper.find(".custom-btn-group").each(function () {
				let $label = $(this).find(".custom-btn-group-label");
				if ($label.length && $label.text().trim() === __("Financial Statements")) {
					$(this).hide();
				}
			});
		}

		report.page.wrapper.find(".menu-item-label").each(function () {
			if ($(this).text().trim() !== "Profit and Loss") return;

			let $link = $(this).closest("a");
			$link.off("click").on("click", function (e) {
				if (e.ctrlKey || e.metaKey) {
					frappe.open_in_new_tab = true;
				}
				let filters = report.get_values();
				frappe.set_route("query-report", PL_REPORT_NAME, {
					company: filters.company,
					filter_based_on: filters.filter_based_on,
					period_start_date: filters.period_start_date,
					period_end_date: filters.period_end_date,
					from_fiscal_year: filters.from_fiscal_year,
					to_fiscal_year: filters.to_fiscal_year,
					periodicity: filters.periodicity,
					presentation_currency: filters.presentation_currency,
					cost_center: filters.cost_center,
					project: filters.project,
				});
			});
		});

		// FPR users: force their own user and hide the control (server also enforces).
		// Non-system users: hide the control entirely.
		if (IS_FPR_USER) {
			frappe.query_report.set_filter_value("fpr_user", frappe.session.user);
			frappe.query_report.toggle_filter_display("fpr_user", true);
		} else if (!IS_SYSTEM_USER) {
			frappe.query_report.toggle_filter_display("fpr_user", true);
		}
	};
})();
