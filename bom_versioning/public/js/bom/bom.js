frappe.ui.form.on("BOM", {
	refresh: function (frm) {
		if (frm.doc.item) {
			frm.set_query("custom_template", function () {
				return {
					filters: {
						item: frm.doc.item,
						custom_type: "Template",
						docstatus: 1,
					},
				};
			});
		}
	},
});

cur_frm.cscript.rate = function (doc, cdt, cdn) {
	var d = locals[cdt][cdn];
	const is_secondary_item = cdt == "BOM Secondary Item";

	if (d.bom_no && doc.rm_cost_as_per !== "Custom Cost") {
		frappe.msgprint(__("You cannot change the rate if BOM is mentioned against any Item."));
		get_bom_material_detail(doc, cdt, cdn, is_secondary_item);
	} else {
		erpnext.bom.calculate_rm_cost(doc);
		erpnext.bom.calculate_total(doc);
	}
};
