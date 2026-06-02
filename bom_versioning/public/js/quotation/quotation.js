frappe.ui.form.on("Quotation", {
	refresh(frm) {
		const is_submitted = frm.doc.docstatus === 1;

		if (is_submitted) {
			frm.add_custom_button(__("Download CostSheet"), function () {
				open_url_post("/api/method/bom_versioning.bom_exporter.download_costsheet", {
					quotation_name: cur_frm.doc.name,
				});
				// frappe.call({
				//     method: "bom_versioning.bom_exporter.download_costsheet",
				//     args: {
				//         quotation_name: cur_frm.doc.name
				//     },
				//     callback(r) {
				//         if (r.message) {
				//             window.location.href = r.message;
				//         }
				//     }
				// })
			});
		}

		if (frm.doc.items && frm.doc.items.length > 0 && frm.doc.quotation_to === "Customer") {
			frm.add_custom_button(__("Craete BOM version from  previous (LIFO)"), function () {
				open_item_dialog("bom_versioning.overrides.bom.bom.create_bom_version_lifo");
			});

			frm.add_custom_button(__("Create BOM Versions"), function () {
				open_item_dialog("bom_versioning.overrides.bom.bom.create_bom_version");
			});

			frm.add_custom_button(__("Create Template BOM"), function () {
				let item_options = [" ", ...frm.doc.items.map((row) => row.item_code)];

				let d = new frappe.ui.Dialog({
					title: __("Select one item at a time to create Template BOM"),
					fields: [
						{
							fieldtype: "Select",
							fieldname: "selected_item",
							label: __("Select Item"),
							options: item_options.join("\n"),
							reqd: 1,
						},
					],
					primary_action_label: __("Create"),
					primary_action: () => {
						let selected_item = d.get_value("selected_item");
						d.hide();
						frappe.call({
							method: "bom_versioning.overrides.bom.bom.create_template_bom",
							args: {
								item_code: selected_item,
							},
							callback: function (r) {
								if (r.message) {
									frappe.new_doc("BOM", {
										item: selected_item,
										custom_type: "Template",
									});
								}
							},
						});
					},
				});
				d.show();
			});
		}

		function open_item_dialog(method_name) {
			let d = new frappe.ui.Dialog({
				title: __("Select one item at a time to create version"),
				fields: [
					{
						fieldtype: "Table",
						fieldname: "selected_item",
						label: __("Select Item"),
						cannot_add_rows: true,
						in_place_edit: false,
						data: frm.doc.items.map((row) => ({ item_code: row.item_code })),
						fields: [
							{
								label: "Item Code",
								fieldname: "item_code",
								filedtype: "Link",
								options: "Items",
								in_list_view: true,
							},
						],
					},
				],
				primary_action_label: __("Create"),
				primary_action: (values) => {
					// for (let item of values.selected_item){
					//     frappe.msgprint(item.item_code)
					// }
					d.hide();

					frappe.call({
						method: method_name,
						args: {
							items: values.selected_item,
							customer: frm.doc.party_name,
							quotation: frm.doc.name,
						},
						callback: (r) => {
							if (r.message) {
								frappe.msgprint("BOM Versions Created");
							}
						},
					});
				},
			});
			d.show();
		}
	},
});
