# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt


import frappe
from frappe import _
from frappe.utils import flt, getdate

from erpnext.accounts.doctype.financial_report_template.financial_report_engine import (
	FinancialReportEngine,
	get_xlsx_styles,  #! DO NOT REMOVE - hook for styling
)
from erpnext.accounts.report.financial_statements import (
	accumulate_values_into_parents,
	add_total_row,
	calculate_values,
	compute_growth_view_data,
	compute_margin_view_data,
	filter_accounts,
	filter_out_zero_value_rows,
	get_accounts,
	get_appropriate_currency,
	get_columns,
	get_data,
	get_filtered_list_for_consolidated_report,
	get_period_list,
	prepare_data,
)


def execute(filters=None):
	if filters and filters.report_template:
		return FinancialReportEngine().execute(filters)

	period_list = get_period_list(
		filters.from_fiscal_year,
		filters.to_fiscal_year,
		filters.period_start_date,
		filters.period_end_date,
		filters.filter_based_on,
		filters.periodicity,
		company=filters.company,
	)

	income = get_data(
		filters.company,
		"Income",
		"Credit",
		period_list,
		filters=filters,
		accumulated_values=filters.accumulated_values,
		ignore_closing_entries=True,
	)

	expense = get_data(
		filters.company,
		"Expense",
		"Debit",
		period_list,
		filters=filters,
		accumulated_values=filters.accumulated_values,
		ignore_closing_entries=True,
	)

	company_currency = filters.presentation_currency or frappe.get_cached_value(
		"Company", filters.company, "default_currency"
	)

	# Purchase price (qty * custom_purchase_price) and commission are booked on the
	# Sales Invoice itself, not in the GL. Add the purchase price as "Cost of Goods
	# Sold" into the Expense section so that Profit accounts for it.
	purchase_by_period, commission_by_period = get_purchase_and_commission_by_period(
		period_list, filters.company, filters.accumulated_values
	)

	# The GL already contains the purchase cost (COGS booked by the SI at valuation
	# rate + Stock Adjustment from the auto Material Receipt SE). Since the purchase
	# price is added separately below, exclude the Stock Expenses subtree so it is
	# not counted twice.
	expense = exclude_stock_expense_accounts(expense, filters.company)

	expense = add_cogs_to_expenses(expense, period_list, purchase_by_period, company_currency)

	# Profit = Sales Value - (all expenses + total purchase price)
	profit = get_net_profit_loss(
		income, expense, period_list, filters.company, filters.presentation_currency
	)

	# Net Profit = Profit - Commission - Transport Bill
	commission_row = get_commission_row(period_list, commission_by_period, company_currency)
	transport_bill_row = get_transport_bill_row(
		period_list, filters.get("transport_bill_amount"), company_currency
	)
	net_profit = get_net_profit_analysis(
		profit, period_list, commission_by_period, filters.get("transport_bill_amount"), company_currency
	)

	data = []
	data.extend(income or [])
	data.extend(expense or [])
	if profit:
		data.append(profit)
	if commission_row:
		data.append(commission_row)
	if transport_bill_row:
		data.append(transport_bill_row)
	if net_profit:
		data.append(net_profit)

	columns = get_columns(filters.periodicity, period_list, filters.accumulated_values, filters.company)

	currency = filters.presentation_currency or frappe.get_cached_value(
		"Company", filters.company, "default_currency"
	)
	chart = get_chart_data(
		filters, period_list, income, expense, profit, currency=currency, net_profit_analysis=net_profit
	)

	report_summary, primitive_summary = get_report_summary(
		period_list,
		filters.periodicity,
		income,
		expense,
		profit,
		currency,
		filters,
		net_profit_analysis=net_profit,
	)

	if filters.get("selected_view") == "Growth":
		compute_growth_view_data(data, period_list)

	if filters.get("selected_view") == "Margin":
		compute_margin_view_data(data, period_list, filters.accumulated_values)

	return columns, data, None, chart, report_summary, primitive_summary


def get_report_summary(
	period_list,
	periodicity,
	income,
	expense,
	net_profit_loss,
	currency,
	filters,
	net_profit_analysis=None,
	consolidated=False,
):
	net_income, net_expense, net_profit, net_profit_final = 0.0, 0.0, 0.0, 0.0

	# from consolidated financial statement
	if filters.get("accumulated_in_group_company"):
		period_list = get_filtered_list_for_consolidated_report(filters, period_list)

	if filters.accumulated_values:
		# when 'accumulated_values' is enabled, periods have running balance.
		# so, last period will have the net amount.
		key = period_list[-1].key
		if income:
			net_income = income[-2].get(key)
		if expense:
			net_expense = expense[-2].get(key)
		if net_profit_loss:
			net_profit = net_profit_loss.get(key)
	else:
		for period in period_list:
			key = period if consolidated else period.key
			if income:
				net_income += income[-2].get(key)
			if expense:
				net_expense += expense[-2].get(key)
			if net_profit_loss:
				net_profit += net_profit_loss.get(key)

	# Net Profit deducts the transport bill, which is applied only to the "total"
	# column -> take the final figure straight from the total.
	if net_profit_analysis:
		net_profit_final = flt(net_profit_analysis.get("total"))

	if len(period_list) == 1 and periodicity == "Yearly":
		profit_label = _("Profit This Year")
		net_profit_label = _("Net Profit This Year")
		income_label = _("Total Income This Year")
		expense_label = _("Total Expense This Year")
	else:
		profit_label = _("Profit")
		net_profit_label = _("Net Profit")
		income_label = _("Total Income")
		expense_label = _("Total Expense")

	return [
		{"value": net_income, "label": income_label, "datatype": "Currency", "currency": currency},
		{"value": net_expense, "label": expense_label, "datatype": "Currency", "currency": currency},
		{
			"value": net_profit,
			"indicator": "Green" if net_profit > 0 else "Red",
			"label": profit_label,
			"datatype": "Currency",
			"currency": currency,
		},
		{
			"value": net_profit_final,
			"indicator": "Green" if net_profit_final > 0 else "Red",
			"label": net_profit_label,
			"datatype": "Currency",
			"currency": currency,
		},
	], net_profit_final


def get_net_profit_loss(income, expense, period_list, company, currency=None, consolidated=False):
	total = 0
	net_profit_loss = {
		"account_name": "'" + _("Profit") + "'",
		"account": "'" + _("Profit") + "'",
		"warn_if_negative": True,
		"currency": currency or frappe.get_cached_value("Company", company, "default_currency"),
	}

	has_value = False

	for period in period_list:
		key = period if consolidated else period.key
		total_income = flt(income[-2][key], 3) if income else 0
		total_expense = flt(expense[-2][key], 3) if expense else 0

		net_profit_loss[key] = total_income - total_expense

		if net_profit_loss[key]:
			has_value = True

		total += flt(net_profit_loss[key])
		net_profit_loss["total"] = total

	if has_value:
		return net_profit_loss


def get_purchase_and_commission_by_period(period_list, company, accumulated_values=False):
	"""Purchase price (qty * custom_purchase_price) and commission are captured per
	Sales Invoice Item. Return {period.key: amount} for both, bucketed by posting date."""
	year_start_date = period_list[0].year_start_date
	year_end_date = period_list[-1].year_end_date

	rows = frappe.db.sql(
		"""
		SELECT si.posting_date,
		       COALESCE(SUM(sii.qty * COALESCE(sii.custom_purchase_price, 0)), 0) AS purchase_total,
		       COALESCE(SUM(COALESCE(sii.custom_commission_amount, 0)), 0) AS commission_total
		FROM `tabSales Invoice` si
		JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
		WHERE si.docstatus = 1
		  AND si.company = %s
		  AND si.posting_date >= %s
		  AND si.posting_date <= %s
		GROUP BY si.posting_date
		""",
		(company, year_start_date, year_end_date),
		as_dict=True,
	)

	purchase_by_period = {period.key: 0.0 for period in period_list}
	commission_by_period = {period.key: 0.0 for period in period_list}

	for row in rows:
		posting_date = getdate(row.posting_date)
		for period in period_list:
			if period.from_date <= posting_date <= period.to_date:
				purchase_by_period[period.key] += flt(row.purchase_total)
				commission_by_period[period.key] += flt(row.commission_total)
				break

	if accumulated_values:
		running_purchase = 0.0
		running_commission = 0.0
		for period in period_list:
			running_purchase += purchase_by_period[period.key]
			running_commission += commission_by_period[period.key]
			purchase_by_period[period.key] = running_purchase
			commission_by_period[period.key] = running_commission

	return purchase_by_period, commission_by_period


def exclude_stock_expense_accounts(expense, company):
	"""Remove the 'Stock Expenses' subtree (COGS / Stock Adjustment) from the GL
	expense data and subtract its values from the ancestor groups and the total row.

	The purchase cost is already added separately as 'Cost of Goods Sold'
	(qty * custom_purchase_price). Keeping the GL stock accounts as well would
	count the purchase price twice."""
	if not expense:
		return expense

	root = frappe.db.get_value(
		"Account",
		{"company": company, "account_name": "Stock Expenses", "is_group": 1},
		"name",
	)
	if not root:
		return expense

	has_blank_last = bool(expense and expense[-1] == {})
	total_row = expense[-2] if has_blank_last else None

	rows_by_name = {
		row.get("account"): row for row in expense if isinstance(row, dict) and row.get("account")
	}
	if root not in rows_by_name:
		return expense

	# collect the whole subtree under the Stock Expenses group
	subtree = {root}
	changed = True
	while changed:
		changed = False
		for row in expense:
			if (
				isinstance(row, dict)
				and row.get("parent_account") in subtree
				and row.get("account") not in subtree
			):
				subtree.add(row["account"])
				changed = True

	# all numeric keys carried by the subtree rows (periods, total, opening_balance)
	numeric_keys = {
		key
		for name in subtree
		for key in (rows_by_name.get(name) or {})
		if key
		not in (
			"account",
			"account_name",
			"parent_account",
			"currency",
			"indent",
			"is_group",
			"has_value",
			"warn_if_negative",
			"bold",
		)
	}

	# Only leaf (non-group) rows carry real GL values; group rows are sums of
	# their children, so subtracting them too would over-subtract.
	for name in subtree:
		row = rows_by_name.get(name)
		if not row or row.get("is_group"):
			continue

		parent = row.get("parent_account")
		while parent:
			parent_row = rows_by_name.get(parent)
			if not parent_row:
				break
			if parent_row.get("account") not in subtree:
				for key in numeric_keys:
					parent_row[key] = flt(parent_row.get(key, 0.0)) - flt(row.get(key, 0.0))
			parent = parent_row.get("parent_account")

		if total_row is not None:
			for key in numeric_keys:
				total_row[key] = flt(total_row.get(key, 0.0)) - flt(row.get(key, 0.0))

	return [
		row
		for row in expense
		if not (isinstance(row, dict) and row.get("account") in subtree)
	]


def add_cogs_to_expenses(expense, period_list, purchase_by_period, company_currency):
	"""Insert 'Cost of Goods Sold' (total purchase price) into the Expense section and
	include it in the 'Total Expense' row."""
	if not expense:
		return expense

	if not any(flt(value) for value in purchase_by_period.values()):
		return expense

	# add_total_row appends the total row followed by a blank row
	has_blank_last = bool(expense and expense[-1] == {})
	total_row = expense[-2] if has_blank_last else None

	cogs_row = frappe._dict(
		{
			"account": _("Cost of Goods Sold"),
			"account_name": _("Cost of Goods Sold"),
			"currency": company_currency,
			"opening_balance": 0.0,
			"indent": 0,
			"is_group": 0,
			"has_value": True,
			"total": sum(flt(value) for value in purchase_by_period.values()),
		}
	)
	for period in period_list:
		cogs_row[period.key] = flt(purchase_by_period.get(period.key, 0.0), 3)

	if total_row is not None:
		for period in period_list:
			total_row[period.key] = flt(total_row.get(period.key, 0.0)) + flt(cogs_row[period.key])
		total_row["total"] = flt(total_row.get("total", 0.0)) + flt(cogs_row["total"])
		total_row["opening_balance"] = flt(total_row.get("opening_balance", 0.0)) + flt(
			cogs_row.get("opening_balance", 0.0)
		)
		expense.insert(-2, cogs_row)
	else:
		expense.append(cogs_row)

	return expense


def get_commission_row(period_list, commission_by_period, currency):
	row = frappe._dict(
		{
			"account": "'" + _("Less: Commission") + "'",
			"account_name": "'" + _("Less: Commission") + "'",
			"currency": currency,
		}
	)
	total = 0.0
	has_value = False

	for period in period_list:
		value = flt(commission_by_period.get(period.key, 0.0))
		row[period.key] = value
		total += value
		if value:
			has_value = True

	row["total"] = total

	if has_value:
		return row


def get_transport_bill_row(period_list, transport_bill_amount, currency):
	amount = flt(transport_bill_amount)
	if not amount:
		return None

	# single manual figure for the whole range; shown only in the Total column
	row = frappe._dict(
		{
			"account": "'" + _("Less: Transport Bill") + "'",
			"account_name": "'" + _("Less: Transport Bill") + "'",
			"currency": currency,
			"total": amount,
		}
	)
	for period in period_list:
		row[period.key] = 0.0

	return row


def get_net_profit_analysis(profit_row, period_list, commission_by_period, transport_bill_amount, currency):
	"""Net Profit = Profit - Commission - Transport Bill"""
	net_profit_loss = frappe._dict(
		{
			"account_name": "'" + _("Net Profit") + "'",
			"account": "'" + _("Net Profit") + "'",
			"warn_if_negative": True,
			"currency": currency,
		}
	)

	total_profit = flt(profit_row.get("total")) if profit_row else 0
	total_commission = sum(flt(value) for value in commission_by_period.values())
	has_value = False

	for period in period_list:
		profit = flt(profit_row.get(period.key)) if profit_row else 0
		commission = flt(commission_by_period.get(period.key, 0.0))

		net_profit_loss[period.key] = profit - commission

		if net_profit_loss[period.key]:
			has_value = True

	# transport bill is a single figure for the whole range -> deducted from the total only
	net_profit_loss["total"] = total_profit - total_commission - flt(transport_bill_amount)
	if net_profit_loss["total"]:
		has_value = True

	if has_value:
		return net_profit_loss


def get_chart_data(filters, chart_columns, income, expense, net_profit_loss, currency, net_profit_analysis=None):
	labels = [col.get("label") for col in chart_columns]

	income_data, expense_data, net_profit, net_profit_final = [], [], [], []

	for col in chart_columns:
		key = col.get("key") or col.get("fieldname")
		if income:
			income_data.append(income[-2].get(key))
		if expense:
			expense_data.append(expense[-2].get(key))
		if net_profit_loss:
			net_profit.append(net_profit_loss.get(key))
		if net_profit_analysis:
			net_profit_final.append(net_profit_analysis.get(key))

	datasets = []
	if income_data:
		datasets.append({"name": _("Income"), "values": income_data})
	if expense_data:
		datasets.append({"name": _("Expense"), "values": expense_data})
	if net_profit:
		datasets.append({"name": _("Profit"), "values": net_profit})
	if net_profit_final:
		datasets.append({"name": _("Net Profit"), "values": net_profit_final})

	chart = {"data": {"labels": labels, "datasets": datasets}}

	if not filters.accumulated_values:
		chart["type"] = "bar"
	else:
		chart["type"] = "line"

	chart["fieldtype"] = "Currency"
	chart["options"] = "currency"
	chart["currency"] = currency

	return chart


def execute_snapshot_report(filters):
	from frappe.database.duckdb.database import get_latest_sync

	if not (conn := get_latest_sync("GL Entry")):
		frappe.throw(
			_("Profit and Loss Analysis requires {0} to be synced to DuckDB").format(frappe.bold("GL Entry"))
		)

	period_list = get_period_list(
		filters.from_fiscal_year,
		filters.to_fiscal_year,
		filters.period_start_date,
		filters.period_end_date,
		filters.filter_based_on,
		filters.periodicity,
		company=filters.company,
	)

	income = _get_data_duckdb(conn, filters, "Income", "Credit", period_list)
	expense = _get_data_duckdb(conn, filters, "Expense", "Debit", period_list)

	company_currency = filters.presentation_currency or frappe.get_cached_value(
		"Company", filters.company, "default_currency"
	)

	# same customization as execute(): purchase price -> COGS, commission + transport
	# deducted from profit to arrive at Net Profit
	purchase_by_period, commission_by_period = get_purchase_and_commission_by_period(
		period_list, filters.company, filters.accumulated_values
	)

	expense = exclude_stock_expense_accounts(expense, filters.company)

	expense = add_cogs_to_expenses(expense, period_list, purchase_by_period, company_currency)

	net_profit_loss = get_net_profit_loss(
		income, expense, period_list, filters.company, filters.presentation_currency
	)

	commission_row = get_commission_row(period_list, commission_by_period, company_currency)
	transport_bill_row = get_transport_bill_row(
		period_list, filters.get("transport_bill_amount"), company_currency
	)
	net_profit_analysis = get_net_profit_analysis(
		net_profit_loss,
		period_list,
		commission_by_period,
		filters.get("transport_bill_amount"),
		company_currency,
	)

	data = []
	data.extend(income or [])
	data.extend(expense or [])
	if net_profit_loss:
		data.append(net_profit_loss)
	if commission_row:
		data.append(commission_row)
	if transport_bill_row:
		data.append(transport_bill_row)
	if net_profit_analysis:
		data.append(net_profit_analysis)

	columns = get_columns(filters.periodicity, period_list, filters.accumulated_values, filters.company)

	currency = filters.presentation_currency or frappe.get_cached_value(
		"Company", filters.company, "default_currency"
	)
	chart = get_chart_data(
		filters,
		period_list,
		income,
		expense,
		net_profit_loss,
		currency=currency,
		net_profit_analysis=net_profit_analysis,
	)

	report_summary, primitive_summary = get_report_summary(
		period_list,
		filters.periodicity,
		income,
		expense,
		net_profit_loss,
		currency,
		filters,
		net_profit_analysis=net_profit_analysis,
	)

	if filters.get("selected_view") == "Growth":
		compute_growth_view_data(data, period_list)

	if filters.get("selected_view") == "Margin":
		compute_margin_view_data(data, period_list, filters.accumulated_values)

	return columns, data, None, chart, report_summary, primitive_summary


def _get_data_duckdb(conn, filters, root_type, balance_must_be, period_list):
	accounts = get_accounts(filters.company, root_type)
	if not accounts:
		return None

	accounts, accounts_by_name, parent_children_map = filter_accounts(accounts)
	company_currency = get_appropriate_currency(filters.company, filters)

	gl_entries_by_account = {}
	_load_gl_entries_duckdb(conn, filters, period_list, accounts, gl_entries_by_account)

	calculate_values(
		accounts_by_name,
		gl_entries_by_account,
		period_list,
		filters.accumulated_values,
		False,
	)
	accumulate_values_into_parents(accounts, accounts_by_name, period_list)

	out = prepare_data(
		accounts,
		balance_must_be,
		period_list,
		company_currency,
		accumulated_values=filters.accumulated_values,
	)
	out = filter_out_zero_value_rows(out, parent_children_map, filters.show_zero_values)

	if out:
		add_total_row(out, root_type, balance_must_be, period_list, company_currency)

	return out


def _load_gl_entries_duckdb(conn, filters, period_list, accounts, gl_entries_by_account):
	from erpnext.accounts.report.trial_balance.trial_balance import (
		_extra_gl_conditions,
		_fetch_gl_rows_duckdb,
	)
	from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency

	company = filters.company
	leaf_accounts = [acc.name for acc in accounts if not acc.is_group]
	if not leaf_accounts:
		return

	extra_cond, extra_params = _extra_gl_conditions(filters)
	account_placeholders = ", ".join(["?"] * len(leaf_accounts))
	base_conds = [
		"company = ?",
		"is_cancelled = 0",
		f"account IN ({account_placeholders})",
		"voucher_type != 'Period Closing Voucher'",
	]
	base_params = [company, *leaf_accounts]
	base_conds.extend(extra_cond)
	base_params.extend(extra_params)

	for period in period_list:
		period_conds = [*base_conds, "posting_date >= ?", "posting_date <= ?"]
		period_params = [*base_params, period.from_date, period.to_date]

		period_entries = _fetch_gl_rows_duckdb(conn, period_conds, period_params)
		if filters.get("presentation_currency"):
			convert_to_presentation_currency(period_entries, get_currency(filters))
		for entry in period_entries:
			entry.posting_date = period.to_date
			gl_entries_by_account.setdefault(entry.account, []).append(entry)
