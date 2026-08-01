import frappe
from frappe import _

SALES_INVOICE_ALLOWED_ROLES = frozenset({
	"Administrator",
	"System Admin",
	"Salesman",
	"Head Office",
})

# Factory User may submit return invoices (warranty claims) only — not regular invoices.
SALES_INVOICE_RETURN_SUBMIT_ROLES = frozenset({
	"Factory User",
})

SALES_INVOICE_READ_ALL_ROLES = frozenset({
	"Administrator",
	"System Admin",
	"Head Office",
	"LPR",
	"Factory User",
})

# Users with these roles can see every Customer, unrestricted.
CUSTOMER_READ_ALL_ROLES = frozenset({
	"System Admin",
	"Head Office",
})

PAYMENT_ENTRY_SUBMIT_ROLES = frozenset({
	"System Admin",
	"Accounts",
	"Head Office",
})

# Salesman (salesperson): create/save drafts only — no submit/cancel/amend.
PAYMENT_ENTRY_DRAFT_ROLES = frozenset({
	"Salesman",
})

PAYMENT_ENTRY_DRAFT_DENIED_PTYPES = frozenset({
	"submit",
	"cancel",
	"amend",
})

ACCOUNTING_RESTRICTED_PTYPES = frozenset({
	"create",
	"write",
	"submit",
	"cancel",
	"amend",
	"delete",
})


def can_read_all_sales_invoices(user: str | None = None) -> bool:
	if not user:
		user = frappe.session.user
	if user == "Administrator":
		return True
	return bool(SALES_INVOICE_READ_ALL_ROLES.intersection(frappe.get_roles(user)))


def _is_sales_invoice_read_only(user: str) -> bool:
	if can_create_sales_invoice(user):
		return False
	return bool(
		{"Head Office", "LPR", "Factory User"}.intersection(frappe.get_roles(user))
	)


def can_create_sales_invoice(user: str | None = None) -> bool:
	if not user:
		user = frappe.session.user
	if user == "Administrator":
		return True
	return bool(SALES_INVOICE_ALLOWED_ROLES.intersection(frappe.get_roles(user)))


def can_submit_sales_invoice(user: str | None = None, doc=None) -> bool:
	if can_create_sales_invoice(user):
		return True
	# Factory User may submit return invoices only
	if doc and doc.get("is_return"):
		if not user:
			user = frappe.session.user
		if SALES_INVOICE_RETURN_SUBMIT_ROLES.intersection(frappe.get_roles(user)):
			return True
	return False


def is_sales_invoice_restricted(user: str | None = None) -> bool:
	if not user:
		user = frappe.session.user
	return not can_read_all_sales_invoices(user)


def _assigned_customers_subquery(user: str) -> str:
	"""SQL selecting the names of Customers assigned to `user`."""
	return (
		f"select name from `tabCustomer` "
		f"where custom_assigned_for = {frappe.db.escape(user)}"
	)


def get_sales_invoice_permission_query_conditions(user: str | None = None) -> str:
	if not user:
		user = frappe.session.user

	if not is_sales_invoice_restricted(user):
		return ""

	# A restricted (Salesman) user may only see invoices for their own customers.
	return f"`tabSales Invoice`.customer in ({_assigned_customers_subquery(user)})"


def is_customer_restricted(user: str | None = None) -> bool:
	"""A Salesman (and no wider role) may only see customers assigned to them."""
	if not user:
		user = frappe.session.user
	if user == "Administrator":
		return False
	roles = frappe.get_roles(user)
	if CUSTOMER_READ_ALL_ROLES.intersection(roles):
		return False
	return "Salesman" in roles


def get_assigned_customers(user: str | None = None) -> list[str]:
	"""Names of the Customers assigned to `user` via custom_assigned_for."""
	if not user:
		user = frappe.session.user
	return frappe.get_all(
		"Customer",
		filters={"custom_assigned_for": user},
		pluck="name",
	)


def get_customer_permission_query_conditions(user: str | None = None) -> str:
	if not user:
		user = frappe.session.user

	if not is_customer_restricted(user):
		return ""

	return f"`tabCustomer`.custom_assigned_for = {frappe.db.escape(user)}"


def has_customer_permission(doc, ptype: str | None = None, user: str | None = None, debug=False):
	if not user:
		user = frappe.session.user

	if not is_customer_restricted(user):
		return True

	if ptype == "create":
		return True

	if not doc:
		return True

	return doc.get("custom_assigned_for") == user


def _is_new_sales_invoice(doc) -> bool:
	if doc.get("__islocal"):
		return True
	if hasattr(doc, "is_new") and doc.is_new():
		return True
	name = doc.name or ""
	return name.startswith("new-sales-invoice")


def has_sales_invoice_permission(doc, ptype: str | None = None, user: str | None = None, debug=False):
	if not user:
		user = frappe.session.user

	if ptype == "create" and not can_create_sales_invoice(user):
		return False

	if ptype == "submit" and not can_submit_sales_invoice(user, doc):
		return False

	if _is_sales_invoice_read_only(user):
		return ptype in ("read", "print", "report", "select", "email", "export")

	if not is_sales_invoice_restricted(user):
		return True

	if ptype == "create":
		return True

	if not doc:
		return True

	# Unsaved invoice (e.g. new-sales-invoice-*) — allow adding items and saving draft
	if _is_new_sales_invoice(doc):
		return True

	customer = doc.get("customer")

	# Draft saved before a customer is chosen — allow the creator
	if doc.docstatus == 0 and not customer:
		return (doc.get("owner") or user) == user

	if not customer:
		return True

	# Only the salesman the customer is assigned to may see the invoice.
	return frappe.db.get_value("Customer", customer, "custom_assigned_for") == user


def before_submit_sales_invoice(doc, method=None):
	if getattr(getattr(doc, "flags", None), "ignore_permissions", False):
		return
	if can_submit_sales_invoice(doc=doc):
		return
	if doc.get("is_return"):
		frappe.throw(
			_("Only Salesman, Head Office, System Admin, Administrator, or Factory User can submit Sales Invoice returns."),
			frappe.PermissionError,
		)
	frappe.throw(
		_("Only Salesman, Head Office, System Admin, or Administrator can submit Sales Invoices."),
		frappe.PermissionError,
	)


def validate_sales_invoice_allowed(doc, method=None):
	if frappe.flags.in_install or frappe.flags.in_patch or frappe.flags.in_migrate:
		return
	if getattr(getattr(doc, "flags", None), "ignore_permissions", False):
		return
	if can_create_sales_invoice():
		return
	frappe.throw(
		_("Only Salesman, Head Office, System Admin, or Administrator can create or save Sales Invoices."),
		frappe.PermissionError,
	)


def can_submit_payment_entry(user: str | None = None) -> bool:
	if not user:
		user = frappe.session.user
	if user == "Administrator":
		return True
	return bool(PAYMENT_ENTRY_SUBMIT_ROLES.intersection(frappe.get_roles(user)))


def can_manage_payment_entry(user: str | None = None) -> bool:
	return can_submit_payment_entry(user)


def is_payment_entry_draft_only_user(user: str | None = None) -> bool:
	if not user:
		user = frappe.session.user
	if can_manage_payment_entry(user):
		return False
	return bool(PAYMENT_ENTRY_DRAFT_ROLES.intersection(frappe.get_roles(user)))


def has_payment_entry_permission(doc, ptype: str | None = None, user: str | None = None, debug=False):
	if not user:
		user = frappe.session.user

	if can_manage_payment_entry(user):
		return True

	if is_payment_entry_draft_only_user(user):
		if ptype == "submit" or ptype in PAYMENT_ENTRY_DRAFT_DENIED_PTYPES:
			return False
		if ptype == "delete":
			if doc and doc.docstatus == 0 and (doc.get("owner") or user) == user:
				return True
			return False
		if ptype in ("create", "write"):
			if doc and doc.docstatus != 0:
				return False
			return True
		return True

	if ptype in ACCOUNTING_RESTRICTED_PTYPES:
		return False

	return True


def _payment_entry_permission_error():
	frappe.throw(
		_("Only Accounts, Head Office, or System Admin can create, save, or submit Payment Entries."),
		frappe.PermissionError,
	)


def _payment_entry_draft_only_error():
	frappe.throw(
		_(
			"Sales users can only save Payment Entries as draft. "
			"Accounts, Head Office, or System Admin must submit."
		),
		frappe.PermissionError,
	)


def validate_payment_entry_accountant(doc, method=None):
	if frappe.flags.in_install or frappe.flags.in_patch or frappe.flags.in_migrate:
		return
	if can_manage_payment_entry():
		return
	if is_payment_entry_draft_only_user() and doc.docstatus == 0:
		return
	if is_payment_entry_draft_only_user():
		_payment_entry_draft_only_error()
	_payment_entry_permission_error()


def before_submit_payment_entry_accountant(doc, method=None):
	if not can_submit_payment_entry():
		if is_payment_entry_draft_only_user():
			_payment_entry_draft_only_error()
		_payment_entry_permission_error()


def validate_sales_invoice_sales_user(doc, method=None):
	"""Keep custom_sales_user aligned with the logged-in restricted user."""
	if not is_sales_invoice_restricted():
		return

	user = frappe.session.user

	if doc.is_new() and not doc.get("custom_sales_user"):
		doc.custom_sales_user = user
		return

	if doc.get("custom_sales_user") and doc.custom_sales_user != user:
		frappe.throw(
			_("You can only work on Sales Invoices assigned to you as Sales User."),
			frappe.PermissionError,
		)
