import frappe


def execute():
	doc_type = "BOM"
	fieldname = "rm_cost_as_per"
	new_option = "Custom Cost"

	meta = frappe.get_meta(doc_type)
	field = meta.get_field(fieldname)

	existing_options = (field.options or "").split("\n")

	updated_options = [*existing_options, new_option]

	property_setter_filter = {"doc_type": doc_type, "field_name": fieldname, "property": "options"}

	existing_ps = frappe.db.exists("Property Setter", property_setter_filter)

	if existing_ps:
		ps = frappe.get_doc("Property Setter", existing_ps)
		ps.value = "\n".join(updated_options)
		ps.save()

	else:
		frappe.get_doc(
			{
				"doctype": "Property Setter",
				"doctype_or_field": "DocField",
				"doc_type": doc_type,
				"field_name": fieldname,
				"property": "options",
				"property_type": "Text",
				"value": "\n".join(updated_options),
			}
		).insert()
	frappe.clear_cache(doctype=doc_type)
