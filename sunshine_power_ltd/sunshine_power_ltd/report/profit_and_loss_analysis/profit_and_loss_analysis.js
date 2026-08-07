// Copyright (c) 2015, Beman Tech Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

const PL_REPORT_NAME = "Profit and Loss Analysis";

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
	}
);

frappe.query_reports[PL_REPORT_NAME]["export_hidden_cols"] = true;

// The base `erpnext.financial_statements.onload` builds the "Financial Statements"
// dropdown and points "Profit and Loss" at ERPNext's default "Profit and Loss
// Statement" report. Keep the dropdown, but rebind that item to open THIS report
// (Profit and Loss Analysis) so the button doesn't jump to the default report.
(function () {
	const original_onload = erpnext.financial_statements.onload;

	frappe.query_reports[PL_REPORT_NAME]["onload"] = function (report) {
		original_onload.call(this, report);

		if (!report.page) return;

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
	};
})();
