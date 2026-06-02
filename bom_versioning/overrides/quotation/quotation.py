import frappe
from frappe import _
from frappe.core.doctype.data_import.exporter import Exporter


def validate_items(doc, method=None):
	"""Check all the items have it's own bom version"""

	for item in doc.items:
		if not frappe.db.exists(
			"BOM",
			{"item": item.item_code, "custom_type": "Version", "custom_quotation": doc.name, "docstatus": 1},
		):
			frappe.throw(_(f"There is no BOM Version for {item.item_code} for this Quotation."))


def add_boms(doc, method=None):
	doc.custom_connected_boms = []
	boms = frappe.db.get_values(
		"BOM",
		{"custom_type": "Version", "custom_quotation": doc.name, "docstatus": 1},
		["name", "item"],
		as_dict=True,
	)
	if boms and len(boms) > 0:
		for bom in boms:
			doc.append("custom_connected_boms", {"bom": bom.name, "item": bom.item})


@frappe.whitelist()
def download_costsheet(quotation_name=None, method=None):
	boms = frappe.db.get_list(
		"BOM", filters={"custom_quotation": quotation_name, "docstatus": 1}, pluck="name"
	)

	e = Exporter(
		doctype="BOM",
		export_fields={
			"BOM": ["item", "creation", "raw_material_cost", "operating_cost", "total_cost"],
			"items": ["item_code", "item_name", "description", "qty", "uom", "rate", "amount"],
		},
		export_data=True,
		export_filters=[["BOM", "name", "in", boms]],
		file_type="Excel",
		export_page_length=None,
	)

	e.build_response()
