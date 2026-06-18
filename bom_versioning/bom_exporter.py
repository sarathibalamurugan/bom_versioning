import json
from io import BytesIO

import frappe
import openpyxl
from frappe import _
from frappe.core.doctype.data_import.exporter import Exporter
from frappe.utils.xlsxutils import build_xlsx_response
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


class BOMExporter(Exporter):
	def __init__(self, bom_list):
		"""
		Custom BOM Exporter — bypasses standard flat export
		and builds a styled Excel based on your BOM template.
		"""
		self.bom_list = bom_list
		self.wb = openpyxl.Workbook()
		self.wb.remove(self.wb.active)  # remove default sheet

	def export(self):
		ws = self.wb.create_sheet(title="Cost Sheet")
		current_row = 1
		for bom_name in self.bom_list:
			doc = frappe.get_doc("BOM", bom_name)
			current_row = self.write_bom_to_sheet(ws, doc, start_row=current_row)
			current_row += 5

		return self.build_response()

	def write_bom_to_sheet(self, ws, doc, start_row=1):
		bold = Font(bold=True)
		bold_large = Font(bold=True, size=14)
		center = Alignment(horizontal="center")

		# ── Title
		ws.merge_cells(start_row=start_row, start_column=2, end_row=start_row, end_column=9)
		title_cell = ws.cell(row=start_row, column=2, value="Bill Of Materials Tool")
		title_cell.font = bold_large
		title_cell.alignment = center

		# ── Product Info
		info = [
			("Product Name", doc.item_name),
			("Description", frappe.utils.strip_html(doc.description or "") or "-"),
			("Item Code", doc.item),
			("Item Short Code", getattr(doc, "custom_item_short_code", "")),
			("Date", doc.custom_quotationed_date),  # quotationed date
		]
		for offset, (label, value) in enumerate(info, start=2):
			ws.cell(row=start_row + offset, column=3, value=label).font = bold
			ws.cell(row=start_row + offset, column=4, value=value)

		# ── Column Headers
		headers = ["Sr No", "Item Group", "Name", "Description", "Unit", "Quantity", "Cost / Unit", "Amount"]
		header_row = start_row + 7

		thin = Side(style="thin")
		border = Border(left=thin, right=thin, top=thin, bottom=thin)
		header_fill = PatternFill("solid", fgColor="D9D9D9")

		for col, h in enumerate(headers, start=2):
			cell = ws.cell(row=header_row, column=col, value=h)
			cell.font = bold
			cell.border = border
			cell.fill = header_fill
			cell.alignment = Alignment(horizontal="center")

		# ── BOM Items
		row = header_row + 1
		for i, item in enumerate(doc.items, start=1):
			item.item_group = frappe.db.get_value("Item", {"item_code": item.item_code}, "item_group")
			values = [
				i,
				item.item_group,
				item.item_name,
				frappe.utils.strip_html(item.description),
				item.uom,
				item.qty,
				item.rate,
				item.amount,
			]
			for col, val in enumerate(values, start=2):
				cell = ws.cell(row=row, column=col, value=val)
				cell.border = border
			row += 1

		# ── OH Rows
		oh_items = [
			(
				"Molding Charges",
				doc.custom_total_molding_cost,
				None,
				doc.custom_molding_units,
				doc.custom_molding_charge_per_unit,
			),
			(
				"Assembly and Packaging",
				doc.custom_total_assembly_and_packaging,
				None,
				doc.custom_assembly_and_packaging_units,
				doc.custom_assembly_and_packaging_cost__unit,
			),
			(
				"Inward and Outward Transport Charges",
				doc.custom_transport_cost,
				doc.custom_transport_cost_percentage,
				None,
				None,
			),
			("Rejection", doc.custom_rejection_cost, doc.custom_rejection_cost_percentage, None, None),
			(
				"Administrative Expenses & Margin",
				doc.custom_administrative_expense,
				doc.custom_administrative_expense_percentage,
				None,
				None,
			),
		]
		for label, amount, percent, qty, rate in oh_items:
			ws.cell(row=row, column=4, value=label).font = Font(italic=True)
			ws.cell(row=row, column=7, value=qty)
			ws.cell(row=row, column=8, value=rate)
			ws.cell(row=row, column=9, value=amount)

			if doc.custom_costing_type == "Enter Manually":
				percent = None
			if percent:
				ws.cell(row=row, column=10, value=str(percent) + " %")
			row += 1

		# ── Total Row
		ws.cell(row=row, column=3, value="Total").font = bold
		total_cell = ws.cell(row=row, column=9, value=doc.total_cost)
		total_cell.font = bold

		# ── Column Widths
		col_widths = [6, 15, 40, 35, 8, 10, 12, 12, 10]
		for col, width in enumerate(col_widths, start=2):
			ws.column_dimensions[get_column_letter(col)].width = width

		return row

	def build_response(self):
		"""Save to buffer and return as Frappe File for download"""
		buffer = BytesIO()
		self.wb.save(buffer)
		buffer.seek(0)

		frappe.response["type"] = "binary"
		frappe.response["filecontent"] = buffer.read()
		frappe.response["filename"] = "Cost_Sheet.xlsx"

		# build_xlsx_response(buffer.read(), _("Cost_Sheet"), styles=None)

		# file_doc = frappe.get_doc({
		#     "doctype": "File",
		#     "file_name": "BOM_Export.xlsx",
		#     "is_private": 0,
		#     "content": buffer.read(),
		# })
		# file_doc.save(ignore_permissions=True)
		# frappe.db.commit()

		# return file_doc.file_url


@frappe.whitelist()
def export_boms(boms=None, method=None):
	boms = json.loads(boms)

	exporter = BOMExporter(boms)
	return exporter.export()


@frappe.whitelist()
def download_costsheet(quotation_name=None, method=None):
	boms = frappe.db.get_list(
		"BOM", filters={"custom_quotation": quotation_name, "docstatus": 1}, pluck="name"
	)
	if len(boms) == 0:
		frappe.throw(_("There is no BOM Versions created for this Quotation"))
	export_boms(json.dumps(boms))
