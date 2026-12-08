"""
Add Company, Branch, Activity filters to all reports except Education/Healthcare
"""
import frappe
import json
from pathlib import Path

# Modules to exclude (Education/Healthcare don't use Activity system)
EXCLUDED_MODULES = {
    "Educational Activities",
    "Healthcare",
    "Omnexa Healthcare",
    "Omnexa Education"
}

# Standard filter definitions
def get_standard_filters():
    return [
        {
            "fieldname": "company",
            "fieldtype": "Link",
            "label": "Company",
            "options": "Company",
            "reqd": 0,
            "width": "180px"
        },
        {
            "fieldname": "branch",
            "fieldtype": "Link",
            "label": "Branch",
            "options": "Branch",
            "reqd": 0,
            "width": "180px"
        },
        {
            "fieldname": "activity",
            "fieldtype": "Link",
            "label": "Activity",
            "options": "Activity",
            "reqd": 0,
            "width": "180px"
        }
    ]

def has_filter(filters, fieldname):
    """Check if filter exists"""
    return any(f.get("fieldname") == fieldname for f in filters)

def get_app_for_module(module):
    """Map module name to app name"""
    # Common mappings
    module_to_app = {
        "Omnexa Projects PM": "omnexa_projects_pm",
        "Omnexa Accounting": "omnexa_accounting",
        "Omnexa Construction": "omnexa_construction",
        "Omnexa Fixed Assets": "omnexa_fixed_assets",
        "Omnexa Hr": "omnexa_hr",
        "Omnexa Manufacturing": "omnexa_manufacturing",
        "Omnexa Services": "omnexa_services",
        "Omnexa Restaurant": "omnexa_restaurant",
        "Omnexa Tourism": "omnexa_tourism",
        "Omnexa Trading": "omnexa_trading",
        "Omnexa Core": "omnexa_core",
        "Omnexa Customer Core": "omnexa_customer_core",
        "Omnexa Einvoice": "omnexa_einvoice",
        "Omnexa Experience": "omnexa_experience",
        "Omnexa Backup": "omnexa_backup",
        "Omnexa AI Employee": "omnexa_ai_employee",
        "Omnexa ALM": "omnexa_alm",
        "Omnexa Agriculture": "omnexa_agriculture",
        "Omnexa Car Rental": "omnexa_car_rental",
        "Omnexa Consumer Finance": "omnexa_consumer_finance",
        "Omnexa Credit Engine": "omnexa_credit_engine",
        "Omnexa Credit Risk": "omnexa_credit_risk",
        "Omnexa Eng Document Control": "omnexa_eng_document_control",
        "Omnexa Engineering Consulting": "omnexa_engineering_consulting",
        "Omnexa Factoring": "omnexa_factoring",
        "Omnexa Finance Engine": "omnexa_finance_engine",
        "Omnexa Intelligence Core": "omnexa_intelligence_core",
        "Omnexa Leasing Finance": "omnexa_leasing_finance",
        "Omnexa Mortgage Finance": "omnexa_mortgage_finance",
        "Omnexa N8N Bridge": "omnexa_n8n_bridge",
        "Omnexa Operational Risk": "omnexa_operational_risk",
        "Omnexa SME Microfinance": "omnexa_sme_microfinance",
        "Omnexa SME Retail Finance": "omnexa_sme_retail_finance",
        "Omnexa Setup Intelligence": "omnexa_setup_intelligence",
        "Omnexa Statutory Audit": "omnexa_statutory_audit",
        "Omnexa User Academy": "omnexa_user_academy",
        "Omnexa Vehicle Finance": "omnexa_vehicle_finance",
        "ERPGenEx Maintenance Core": "erpgenex_maintenance_core",
        "ERPGenex SaaS": "erpgenex_saas",
        "ErpGenEx Legal": "erpgenex_legal",
        "Erpgenex Property Mgmt": "erpgenex_property_mgmt",
        "Erpgenex Realestate Dev": "erpgenex_realestate_dev",
        "Erpgenex Realestate Sales": "erpgenex_realestate_sales",
        "Reporting Compliance": "omnexa_reporting_compliance",
        "Demo Studio": "erpgenex_demo_studio",
    }
    
    return module_to_app.get(module, module.lower().replace(" ", "_"))

def find_report_json_path(app, module, report_name):
    """Find the JSON file path for a report"""
    # Convert names to paths
    module_path = module.lower().replace(" ", "_")
    report_path = report_name.lower().replace(" ", "_")
    
    # Try common paths
    base_paths = [
        f"apps/{app}/{app}/{module_path}/report/{report_path}/{report_path}.json",
        f"apps/{app}/{app}/{report_path}/{report_path}.json",
        f"apps/{app}/{app}/{module_path}/{report_path}.json",
    ]
    
    for path in base_paths:
        full_path = Path(f"/home/frappeuser/frappe-bench/{path}")
        if full_path.exists():
            return full_path
    
    return None

def add_filters_to_report_json(json_path):
    """Add Company, Branch, Activity filters to report JSON"""
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Get existing filters
        filters = data.get("filters", [])
        if not isinstance(filters, list):
            filters = []
        
        # Check which filters are missing
        has_company = has_filter(filters, "company")
        has_branch = has_filter(filters, "branch")
        has_activity = has_filter(filters, "activity")
        
        if has_company and has_branch and has_activity:
            return False, "All filters already exist"
        
        # Add missing filters
        standard_filters = get_standard_filters()
        added = []
        
        if not has_company:
            filters.insert(0, standard_filters[0])
            added.append("Company")
        
        if not has_branch:
            insert_pos = 1 if has_company else 0
            filters.insert(insert_pos, standard_filters[1])
            added.append("Branch")
        
        if not has_activity:
            insert_pos = 2 if (has_company and has_branch) else (1 if has_company or has_branch else 0)
            filters.insert(insert_pos, standard_filters[2])
            added.append("Activity")
        
        # Update data
        data["filters"] = filters
        data["modified"] = "2026-12-08 00:00:00.000000"
        data["modified_by"] = "Administrator"
        
        # Write back
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        
        return True, f"Added: {', '.join(added)}"
        
    except Exception as e:
        return False, f"Error: {str(e)}"

def main():
    """Main function to add filters to all reports"""
    # Get all reports
    reports = frappe.get_all("Report", 
                            filters={"report_type": ["in", ["Script Report", "Query Report"]]},
                            fields=["name", "module"])
    
    updated_count = 0
    skipped_count = 0
    error_count = 0
    
    for report in reports:
        module = report.get("module")
        name = report.get("name")
        
        # Skip excluded modules
        if module in EXCLUDED_MODULES:
            skipped_count += 1
            continue
        
        # Get app for module
        app_name = get_app_for_module(module)
        
        json_path = find_report_json_path(app_name, module, name)
        
        if not json_path:
            print(f"⚠ JSON not found for: {module}/{name}")
            error_count += 1
            continue
        
        success, message = add_filters_to_report_json(json_path)
        
        if success:
            print(f"✓ {module}/{name}: {message}")
            updated_count += 1
        elif "already exist" in message:
            print(f"○ {module}/{name}: {message}")
        else:
            print(f"✗ {module}/{name}: {message}")
            error_count += 1
    
    print(f"\n=== Summary ===")
    print(f"Total reports: {len(reports)}")
    print(f"Excluded (Education/Healthcare): {skipped_count}")
    print(f"Updated: {updated_count}")
    print(f"Errors: {error_count}")
    
    return updated_count

if __name__ == "__main__":
    main()
