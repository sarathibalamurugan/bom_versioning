# Copyright (c) 2026, Tridots Tech and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def execute(filters: dict | None = None):
	"""Return columns and data for the report.

	This is the main entry point for the report. It accepts the filters as a
	dictionary and should return columns and data. It is called by the framework
	every time the report is refreshed or a filter is updated.
	"""
	columns = get_columns()
	data = get_data(filters)

	return columns, data


def get_columns() -> list[dict]:
	"""Return columns for the report.

	One field definition per column, just like a DocType field definition.
	"""
	return [
		{
			"label": _("BOM name"),
			"fieldname": "name",
			"fieldtype": "float",
		},
		{
			"label": _("Date"),
			"fieldname": "date",
			"fieldtype": "Date",
		},
		{
			"label": _("Item Name"),
			"fieldname": "item_name",
			"fieldtype": "Data",
		},
		{
			"label": _("Item Code"),
			"fieldname": "item_code",
			"fieldtype": "Data",
		},
		{
			"label": _("Total Cost"),
			"fieldname": "total_cost",
			"fieldtype": "float",
		},
	]


def get_data(filters) -> list[list]:
	"""Return data for the report.

	The report data is a list of rows, with each row being a list of cell values.
	"""
	# return frappe.db.sql("""
	# 	WITH bom_costs AS (
	# 		SELECT
	# 			b.name,
	# 			b.custom_quotationed_date AS date,
	# 			b.item_name,
	# 			b.item AS item_code,
	# 			b.total_cost,
	# 			LAG(b.total_cost) OVER (
	# 				PARTITION BY b.item
	# 				ORDER BY b.custom_quotationed_date
	# 			) AS previous_cost
	# 		FROM `tabBOM` b
	# 		WHERE b.item = %(item_code)s
	# 			AND b.custom_quotationed_date BETWEEN %(from_date)s AND %(to_date)s
	# 			AND b.docstatus = '1'
	# 	)
	# 	SELECT *
	# 	FROM bom_costs
	# 	WHERE previous_cost IS NULL
	# 	OR total_cost <> previous_cost
	# 	ORDER BY date;
	# 	""",filters)
	return frappe.db.sql(
		"""
		SELECT
			b.name,
			b.custom_quotationed_date as date,
			b.item_name,
			b.item as item_code,
			b.total_cost
		FROM tabBOM as b
		WHERE b.item = %(item_code)s
			AND b.custom_quotationed_date BETWEEN %(from_date)s AND %(to_date)s
			AND b.docstatus = 1
		GROUP BY b.custom_quotationed_date, b.total_cost
	""",
		filters,
	)
