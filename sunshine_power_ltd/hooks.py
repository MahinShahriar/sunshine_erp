app_name = "sunshine_power_ltd"
app_title = "Sunshine Power Ltd"
app_publisher = "tariqul islam"
app_description = "erp"
app_email = "tariqmolla8@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "sunshine_power_ltd",
# 		"logo": "/assets/sunshine_power_ltd/logo.png",
# 		"title": "Sunshine Power Ltd",
# 		"route": "/sunshine_power_ltd",
# 		"has_permission": "sunshine_power_ltd.api.permission.has_app_permission"
# 	}
# ]
fixtures = [
    "Role", "Custom DocPerm"
]
# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/sunshine_power_ltd/css/sunshine_power_ltd.css"
# app_include_js = "/assets/sunshine_power_ltd/js/sunshine_power_ltd.js"

# include js, css files in header of web template
# web_include_css = "/assets/sunshine_power_ltd/css/sunshine_power_ltd.css"
# web_include_js = "/assets/sunshine_power_ltd/js/sunshine_power_ltd.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "sunshine_power_ltd/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {"Sales Invoice": "public/js/sales_invoice.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "sunshine_power_ltd/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "sunshine_power_ltd.utils.jinja_methods",
# 	"filters": "sunshine_power_ltd.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "sunshine_power_ltd.install.before_install"
# after_install = "sunshine_power_ltd.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "sunshine_power_ltd.uninstall.before_uninstall"
# after_uninstall = "sunshine_power_ltd.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "sunshine_power_ltd.utils.before_app_install"
# after_app_install = "sunshine_power_ltd.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "sunshine_power_ltd.utils.before_app_uninstall"
# after_app_uninstall = "sunshine_power_ltd.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "sunshine_power_ltd.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"Sales Invoice": "sunshine_power_ltd.permissions.get_sales_invoice_permission_query_conditions",
    "Customer": "sunshine_power_ltd.permissions.get_customer_permission_query_conditions",
}

has_permission = {
	"Sales Invoice": "sunshine_power_ltd.permissions.has_sales_invoice_permission",
	"Payment Entry": "sunshine_power_ltd.permissions.has_payment_entry_permission",
	"Customer": "sunshine_power_ltd.permissions.has_customer_permission",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Customer": {
		"after_insert": "sunshine_power_ltd.overrides.customer_assign_to_creator",
		"on_update": "sunshine_power_ltd.overrides.customer_create_opening_entry",
	},
	"Payment Entry": {
		"validate": "sunshine_power_ltd.permissions.validate_payment_entry_accountant",
		"before_submit": "sunshine_power_ltd.permissions.before_submit_payment_entry_accountant",
		"on_submit": "sunshine_power_ltd.overrides.payment_entry_on_submit",
	},
	"Sales Invoice": {
		"validate": [
			"sunshine_power_ltd.permissions.validate_sales_invoice_allowed",
			"sunshine_power_ltd.permissions.validate_sales_invoice_sales_user",
			"sunshine_power_ltd.overrides.sync_sales_invoice_item_running_price",
		],
		"before_submit": "sunshine_power_ltd.permissions.before_submit_sales_invoice",
		"on_submit": "sunshine_power_ltd.overrides.sales_invoice_on_submit",
	}
}

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"sunshine_power_ltd.tasks.all"
# 	],
# 	"daily": [
# 		"sunshine_power_ltd.tasks.daily"
# 	],
# 	"hourly": [
# 		"sunshine_power_ltd.tasks.hourly"
# 	],
# 	"weekly": [
# 		"sunshine_power_ltd.tasks.weekly"
# 	],
# 	"monthly": [
# 		"sunshine_power_ltd.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "sunshine_power_ltd.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "sunshine_power_ltd.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
	"frappe.desk.query_report.run": "sunshine_power_ltd.report_overrides.run",
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "sunshine_power_ltd.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["sunshine_power_ltd.utils.before_request"]
# after_request = ["sunshine_power_ltd.utils.after_request"]

# Job Events
# ----------
# before_job = ["sunshine_power_ltd.utils.before_job"]
# after_job = ["sunshine_power_ltd.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"sunshine_power_ltd.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

