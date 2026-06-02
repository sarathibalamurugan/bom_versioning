// Copyright (c) 2026, Tridots Tech and contributors
// For license information, please see license.txt

frappe.query_reports["BOM Cost Track"] = {
	onload: function (report) {
		report.page.add_action_item(
			__("Create CostSheet"),
			function () {
				// let filters = report.get_values();
				let data = report.data.map((row) => row.name);
				open_url_post("/api/method/bom_versioning.bom_exporter.export_boms", {
					boms: data,
				});
			},
			__("Actions")
		);
	},
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			reqd: 1,
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
			reqd: 1,
		},
	],
};
