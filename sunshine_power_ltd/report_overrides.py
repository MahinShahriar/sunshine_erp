import frappe
from frappe.desk.query_report import run as _run

from sunshine_power_ltd.permissions import (
	get_assigned_customers,
	is_customer_restricted,
)

# Party (Customer) based reports that must be limited to a Salesman's own
# customers. These are Script Reports on Payment Ledger Entry, so they do not
# honour the Customer permission_query_conditions on their own — we filter the
# returned rows instead.
RESTRICTED_RECEIVABLE_REPORTS = frozenset({
	"Accounts Receivable",
	"Accounts Receivable Summary",
})


@frappe.whitelist()
def run(
	report_name,
	filters=None,
	user=None,
	ignore_prepared_report=False,
	custom_columns=None,
	is_tree=False,
	parent_field=None,
	are_default_filters=True,
	js_filters=None,
):
	"""Wrapper around frappe.desk.query_report.run that restricts party-based
	receivable reports to the customers assigned to the current user."""
	result = _run(
		report_name,
		filters=filters,
		user=user,
		ignore_prepared_report=ignore_prepared_report,
		custom_columns=custom_columns,
		is_tree=is_tree,
		parent_field=parent_field,
		are_default_filters=are_default_filters,
		js_filters=js_filters,
	)

	if report_name in RESTRICTED_RECEIVABLE_REPORTS:
		effective_user = user or frappe.session.user
		if is_customer_restricted(effective_user):
			_filter_customer_rows(result, effective_user)

	return result


def _filter_customer_rows(result, user):
	"""Drop rows whose Customer is not assigned to `user`. Non-customer rows
	(and rows without a party) are kept so totals/labels stay intact; the
	client re-computes the total row from the remaining data."""
	if not isinstance(result, dict):
		return

	rows = result.get("result")
	if not rows:
		return

	allowed = set(get_assigned_customers(user))

	filtered = []
	for row in rows:
		party_type = row.get("party_type") if isinstance(row, dict) else None
		party = row.get("party") if isinstance(row, dict) else None
		if party_type == "Customer" and party and party not in allowed:
			continue
		filtered.append(row)

	result["result"] = filtered
