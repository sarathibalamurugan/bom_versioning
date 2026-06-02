import frappe
from frappe import _
from frappe.utils import get_link_to_form


def validate_bom(doc, method=None):
	exist = frappe.db.exists("BOM", {"item": doc.item, "custom_type": "Template", "docstatus": 1})
	if exist and doc.custom_type == "Template":
		frappe.throw(
			_("There is already an active Template BOM for item {0}. The Template is {1}.").format(
				doc.item, get_link_to_form("BOM", exist)
			)
		)
	if not exist and doc.custom_type == "Version":
		frappe.throw(_("There is no Active Template BOM for item {0}").format(doc.item))
