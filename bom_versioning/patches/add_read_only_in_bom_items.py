import frappe


def execute():
	doc_type = "BOM Item"
	fieldname = "rate"
	property_name = "read_only_depends_on"

	existing_value = (
		frappe.db.get_value(
			"Property Setter",
			{"doc_type": doc_type, "field_name": fieldname, "property": property_name},
			"value",
		)
		or "eval:doc.is_stock_item"
	)

	parent_condition = (
		'locals["BOM"][doc.parent] && locals["BOM"][doc.parent].rm_cost_as_per != "Custom Cost"'
	)
	new_value = f"{existing_value} && {parent_condition}"

	existing_ps = frappe.db.exists(
		"Property Setter", {"doc_type": doc_type, "field_name": fieldname, "property": property_name}
	)

	if existing_ps:
		ps = frappe.get_doc("Property Setter", existing_ps)
		ps.value = new_value
		ps.save(ignore_permissions=True)
	else:
		frappe.get_doc(
			{
				"doctype": "Property Setter",
				"doctype_or_field": "DocField",
				"doc_type": doc_type,
				"field_name": fieldname,
				"property": property_name,
				"property_type": "Code",
				"value": new_value,
			}
		).insert(ignore_permissions=True)

	frappe.db.commit()
	frappe.clear_cache(doctype=doc_type)
