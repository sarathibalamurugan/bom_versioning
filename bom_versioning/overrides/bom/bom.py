import base64
import json
from io import BytesIO

import frappe
import openpyxl
from erpnext.manufacturing.doctype.bom.bom import BOM
from frappe import _
from frappe.utils import flt, get_link_to_form, now
from openpyxl.styles import Alignment, Border, Font, Side

from bom_versioning.bom_exporter import export_boms


class CustomBOM(BOM):
	def validate(self):
		self.calculate_custom_costs()
		super().validate()

	def on_submit(self):
		if self.custom_type == "Version" and not self.custom_template:
			frappe.throw(_("Set the Template value"))
		self.update_quotation_rate()
		self.check_version()
		self.create_subassembly_boms()
		super().on_submit()

	def calculate_cost(self, save_updates=False, update_hour_rate=False):
		"""Calculate bom totals"""
		self.calculate_op_cost(update_hour_rate)
		self.calculate_rm_cost(save=save_updates)
		self.calculate_secondary_items_costs(save=save_updates)
		if save_updates:
			# not via doc event, table is not regenerated and needs updation
			self.calculate_exploded_cost()

		old_cost = self.total_cost

		self.total_cost = (
			self.custom_total_custom_cost
			+ self.operating_cost
			+ self.raw_material_cost
			- self.secondary_items_cost
		)
		self.base_total_cost = (
			self.custom_total_custom_cost
			+ self.base_operating_cost
			+ self.base_raw_material_cost
			- self.base_secondary_items_cost
		)

		if self.total_cost != old_cost:
			self.flags.cost_updated = True

	def calculate_rm_cost(self, save=False):
		"""Fetch RM rate as per today's valuation rate and calculate totals"""
		total_rm_cost = 0
		base_total_rm_cost = 0
		for d in self.get("items"):
			old_rate = d.rate
			if not self.bom_creator and (d.is_stock_item or d.is_phantom_item):
				if self.rm_cost_as_per == "Custom Cost":
					d.rate = old_rate
				else:
					d.rate = self.get_rm_rate(
						{
							"company": self.company,
							"item_code": d.item_code,
							"bom_no": d.bom_no,
							"qty": d.qty,
							"uom": d.uom,
							"stock_uom": d.stock_uom,
							"conversion_factor": d.conversion_factor,
							"sourced_by_supplier": d.sourced_by_supplier,
							"is_phantom_item": d.is_phantom_item,
						},
						notify=False,
					)
			d.base_rate = flt(d.rate) * flt(self.conversion_rate)
			d.amount = flt(
				flt(d.rate, d.precision("rate")) * flt(d.qty, d.precision("qty")), d.precision("amount")
			)
			d.base_amount = d.amount * flt(self.conversion_rate)
			d.qty_consumed_per_unit = flt(d.stock_qty, d.precision("stock_qty")) / flt(
				self.quantity, self.precision("quantity")
			)
			total_rm_cost += d.amount
			base_total_rm_cost += d.base_amount
			if save and (old_rate != d.rate):
				d.db_update()
		self.raw_material_cost = total_rm_cost
		self.base_raw_material_cost = base_total_rm_cost

	@frappe.whitelist()
	def get_bom_material_detail(self, args=None):
		if self.rm_cost_as_per == "Custom Cost":
			args["fetch_rate"] = False
		return super().get_bom_material_detail(args)

	def calculate_custom_costs(self):
		self.custom_total_molding_cost = self.custom_molding_units * self.custom_molding_charge_per_unit
		self.custom_total_assembly_and_packaging = (
			self.custom_assembly_and_packaging_units * self.custom_assembly_and_packaging_cost__unit
		)

		if self.custom_costing_type == "By Percentage":
			self.custom_transport_cost = (self.custom_transport_cost_percentage / 100) * self.total_cost
			self.custom_rejection_cost = (self.custom_rejection_cost_percentage / 100) * self.total_cost
			self.custom_administrative_expense = (
				self.custom_administrative_expense_percentage / 100
			) * self.total_cost
			self.custom_total_custom_cost = (
				self.custom_transport_cost
				+ self.custom_rejection_cost
				+ self.custom_administrative_expense
				+ self.custom_total_molding_cost
				+ self.custom_total_assembly_and_packaging
			)
		else:
			self.custom_total_custom_cost = (
				self.custom_transport_cost
				+ self.custom_rejection_cost
				+ self.custom_administrative_expense
				+ self.custom_total_molding_cost
				+ self.custom_total_assembly_and_packaging
			)

	def update_quotation_rate(self):
		if self.custom_type == "Version":
			quotation_item = frappe.db.get_value(
				"Quotation Item", {"item_code": self.item, "parent": self.custom_quotation}, "name"
			)
			if quotation_item:
				frappe.set_value("Quotation Item", quotation_item, "rate", self.total_cost)

	def check_version(self):
		if self.custom_type == "Version":
			exist_version = frappe.db.exists(
				"BOM", {"custom_quotation": self.custom_quotation, "item": self.item, "docstatus": 1}
			)
			if exist_version and exist_version != self.name:
				frappe.throw(
					_("BOM Version for the same Quotation is active. {0}").format(
						get_link_to_form("BOM", exist_version)
					)
				)

	def create_subassembly_boms(self):
		created = 0
		for item in self.items:
			if item.custom_create_bom_for_item and not item.bom_no:
				frappe.throw(
					_("There is no BOM for the item {0} to create sub-assembly BOM Version").format(
						item.item_code
					)
				)
		for item in self.items:
			if item.bom_no and item.custom_create_bom_for_item:
				create_version(
					doc=item.bom_no,
					customer=self.custom_customer,
					quotation=self.custom_quotation,
					is_subassembly=True,
					parent_bom=self.name,
				)
				created += 1
		if created > 0:
			frappe.msgprint(_("{0} Sub-assembly BOM Versions created").format(created))

	@frappe.whitelist()
	def update_cost(self, update_parent=True, from_child_bom=False, update_hour_rate=True, save=True):
		super().update_cost(
			update_parent=update_parent,
			from_child_bom=from_child_bom,
			update_hour_rate=update_hour_rate,
			save=save,
		)
		if self.custom_type == "Version":
			quotation_item = frappe.db.get_value(
				"Quotation Item", {"item_code": self.item, "parent": self.custom_quotation}, "name"
			)
			if quotation_item:
				frappe.set_value("Quotation Item", quotation_item, "rate", self.total_cost)


@frappe.whitelist()
def create_bom_version(items=None, customer=None, quotation=None, method=None):
	# frappe.msgprint(items)
	items = json.loads(items)
	# frappe.msgprint(str(items))
	for item in items:
		# frappe.msgprint(item.get("item_code"))
		if not frappe.db.exists(
			"BOM", {"item": item.get("item_code"), "custom_type": "Template", "is_active": 1, "docstatus": 1}
		):
			frappe.throw(_(f"No Template BOM for item {item.get('item_code')}"))
		exist_version = frappe.db.exists(
			"BOM",
			{
				"item": item.get("item_code"),
				"custom_type": "Version",
				"custom_quotation": quotation,
				"docstatus": 1,
			},
		)
		if exist_version:
			frappe.throw(
				_(
					"BOM Version created for this Quotation {0} for item {1} was already created. The Version is {2}"
				).format(quotation, item.get("item_code"), get_link_to_form("BOM", exist_version))
			)

	for item in items:
		bom_name = frappe.db.exists(
			"BOM", {"item": item.get("item_code"), "custom_type": "Template", "is_active": 1, "docstatus": 1}
		)
		if bom_name:
			create_version(doc=bom_name, customer=customer, quotation=quotation)

	return True


@frappe.whitelist()
def create_bom_version_lifo(items=None, quotation=None, customer=None, method=None):
	items = json.loads(items)
	for item in items:
		exist = frappe.db.get_value(
			"BOM", {"item": item.get("item_code"), "custom_type": "Version", "is_active": 1, "docstatus": 1}
		)
		if not exist:
			frappe.throw(
				_("There is no previous BOM Version For the item {0}").format(
					get_link_to_form(item.get("item_code"))
				)
			)
		previous_quotation = frappe.db.get_value("BOM", exist, "custom_quotation")
		if quotation == previous_quotation:
			frappe.throw(
				_("BOM Version for the same Quotation is active. {0}").format(get_link_to_form("BOM", exist))
			)

	for item in items:
		previous = frappe.db.get_value(
			"BOM", {"item": item.get("item_code"), "custom_type": "Version", "is_active": 1, "docstatus": 1}
		)
		previous_quotation = frappe.db.get_value("BOM", previous, "custom_quotation")
		if previous:
			create_version(doc=previous, customer=customer, quotation=quotation)
	return True


def create_version(doc=None, customer=None, quotation=None, is_subassembly=False, parent_bom=None):
	bom = frappe.get_doc("BOM", doc)
	new_bom = frappe.copy_doc(bom)
	new_bom.custom_type = "Version"
	new_bom.custom_customer = customer
	new_bom.custom_quotation = quotation

	new_bom.creation = None
	new_bom.modified = None
	new_bom.modified_by = None
	new_bom.owner = None

	meta = frappe.get_meta("BOM")
	for df in meta.fields:
		if df.no_copy:
			new_bom.set(df.fieldname, bom.get(df.fieldname))
	new_bom.insert()

	if is_subassembly:
		frappe.db.set_value(
			"BOM Item", frappe.db.get_value("BOM Item", {"bom_no": bom.name}), "bom_no", new_bom.name
		)


@frappe.whitelist()
def create_template_bom(item_code=None, method=None):
	exist = frappe.db.exists("BOM", {"item": item_code, "custom_type": "Template", "docstatus": 1})
	if exist:
		frappe.throw(
			_("There is already an active Template BOM for item {0}. The Template is {1}.").format(
				item_code, get_link_to_form("BOM", exist)
			)
		)
	return True


# @frappe.whitelist()
# def validate_bom(doc, method=None):


# @frappe.whitelist()
# def export_multiple_boms(bom_list):
# 	import json

# 	bom_list = json.loads(bom_list)

# 	export_boms(boms=bom_list, method=None)

# 	# wb = openpyxl.Workbook()
# 	# ws = wb.active
# 	# ws.title = "All BOMs"

# 	# current_row = 1  # tracks where to start each BOM

# 	# for bom_name in bom_list:
# 	# 	doc = frappe.get_doc("BOM", bom_name)
# 	# 	current_row = write_bom_to_sheet(ws, doc, start_row=current_row)
# 	# 	current_row += 3  # gap between BOMs

# 	# # ✅ Save to memory buffer instead of disk
# 	# buffer = BytesIO()
# 	# wb.save(buffer)
# 	# buffer.seek(0)

# 	# # ✅ Return as base64
# 	# encoded = base64.b64encode(buffer.read()).decode("utf-8")
# 	# return encoded


# def write_bom_to_sheet(ws, doc, start_row=1):
# 	bold = Font(bold=True)

# 	# Title
# 	ws.cell(row=start_row, column=2, value="Bill Of Materials Tool").font = Font(bold=True, size=14)

# 	# Product Info
# 	ws.cell(row=start_row + 2, column=3, value="Product Name")
# 	ws.cell(row=start_row + 2, column=4, value=doc.item_name)

# 	ws.cell(row=start_row + 3, column=3, value="Description")
# 	ws.cell(row=start_row + 3, column=4, value=doc.description or "-")

# 	ws.cell(row=start_row + 4, column=3, value="Item Code")
# 	ws.cell(row=start_row + 4, column=4, value=doc.item)

# 	ws.cell(row=start_row + 5, column=3, value="Item Short Code")
# 	ws.cell(row=start_row + 5, column=4, value=doc.custom_item_short_code or "")

# 	# Column Headers
# 	headers = ["Sr No", "Item Group", "Name", "Description", "Unit", "Quantity", "Cost / Unit", "Amount"]
# 	header_row = start_row + 7
# 	for col, h in enumerate(headers, start=2):
# 		ws.cell(row=header_row, column=col, value=h).font = bold

# 	# BOM Items
# 	row = header_row + 1
# 	for i, item in enumerate(doc.items, start=1):
# 		ws.cell(row=row, column=2, value=i)
# 		ws.cell(row=row, column=3, value=item.item_group)
# 		ws.cell(row=row, column=4, value=item.item_name)
# 		ws.cell(row=row, column=5, value=item.description)
# 		ws.cell(row=row, column=6, value=item.uom)
# 		ws.cell(row=row, column=7, value=item.qty)
# 		ws.cell(row=row, column=8, value=item.rate)
# 		ws.cell(row=row, column=9, value=item.amount)
# 		row += 1

# 	# OH Rows
# 	oh_items = [
# 		("Inward and Outward Transport Charges", doc.custom_transport_cost_percentage),
# 		("Rejection", doc.custom_rejection_percentage),
# 		("Administrative Expenses & Margin", doc.custom_admin_percentage),
# 	]
# 	for label, pct in oh_items:
# 		ws.cell(row=row, column=4, value=label)
# 		ws.cell(row=row, column=9, value=round((pct / 100) * doc.total_cost, 4))
# 		ws.cell(row=row, column=10, value=f"{pct}%")
# 		row += 1

# 	# Total
# 	ws.cell(row=row, column=3, value="Total").font = bold
# 	ws.cell(row=row, column=9, value=doc.total_cost).font = bold
# 	row += 1

# 	return row  # returns next available row for stacking
