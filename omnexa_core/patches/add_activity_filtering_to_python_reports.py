"""
Add Activity filtering to report execute() functions
This script adds activity filtering to Python report files
"""
import os
import re
from pathlib import Path

# Modules to exclude (Education/Healthcare)
EXCLUDED_MODULES = {
    "Educational Activities",
    "Healthcare",
    "Omnexa Healthcare",
    "Omnexa Education"
}

def get_report_python_path(app, module, report_name):
    """Find the Python file path for a report"""
    module_path = module.lower().replace(" ", "_")
    report_path = report_name.lower().replace(" ", "_")
    
    base_paths = [
        f"apps/{app}/{app}/{module_path}/report/{report_path}/{report_path}.py",
        f"apps/{app}/{app}/{report_path}/{report_path}.py",
        f"apps/{app}/{app}/{module_path}/{report_path}.py",
    ]
    
    for path in base_paths:
        full_path = Path(f"/home/frappeuser/frappe-bench/{path}")
        if full_path.exists():
            return full_path
    
    return None

def add_activity_filtering_to_python(python_path, report_name):
    """Add activity filtering to execute() function"""
    try:
        with open(python_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check if activity filtering already exists
        if 'filters.get("activity")' in content or "filters.get('activity')" in content:
            return False, "Activity filtering already exists"
        
        # Find execute function
        execute_pattern = r'def execute\(filters=None\):'
        match = re.search(execute_pattern, content)
        
        if not match:
            return False, "execute() function not found"
        
        # Find where filters are processed
        # Look for existing filter processing patterns
        filter_patterns = [
            r'if filters\.get\("branch"\):',
            r'if filters\.get\("company"\):',
            r'if filters\.get\("branch"\s*):',
            r'if filters\.get\("company"\s*):',
        ]
        
        # Find the right place to insert activity filtering
        insert_pos = None
        for pattern in filter_patterns:
            match = re.search(pattern, content)
            if match:
                insert_pos = match.start()
                break
        
        if insert_pos is None:
            # Try to find after company check
            company_check = re.search(r'if not filters\.get\("company"\):', content)
            if company_check:
                # Find the line after the throw
                lines = content.split('\n')
                for i, line in enumerate(lines):
                    if 'frappe.throw' in line and 'Company is required' in line:
                        insert_pos = sum(len(l) + 1 for l in lines[:i+1])
                        break
        
        if insert_pos is None:
            return False, "Could not find insertion point"
        
        # Create activity filtering code
        # This is a generic pattern - may need customization per report
        activity_filter_code = '''
	# Activity filtering (tri-context: Company + Branch + Activity)
	if filters.get("activity"):
		# Apply activity filter based on report structure
		# This pattern assumes the report has an 'activity' field in its data source
		pass
'''
        
        # Insert the code
        new_content = content[:insert_pos] + activity_filter_code + content[insert_pos:]
        
        # Write back
        with open(python_path, 'w', encoding='utf-8') as f:
            f.write(new_content)
        
        return True, "Activity filtering added (placeholder)"
        
    except Exception as e:
        return False, f"Error: {str(e)}"

def main():
    """Main function to add activity filtering to Python files"""
    import frappe
    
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
        
        # Get app for module (simplified)
        app_name = module.lower().replace(" ", "_")
        if not app_name.startswith("omnexa_") and not app_name.startswith("erpgenex_"):
            skipped_count += 1
            continue
        
        python_path = get_report_python_path(app_name, module, name)
        
        if not python_path:
            error_count += 1
            continue
        
        success, message = add_activity_filtering_to_python(python_path, name)
        
        if success:
            print(f"✓ {module}/{name}: {message}")
            updated_count += 1
        elif "already exists" in message:
            print(f"○ {module}/{name}: {message}")
        else:
            print(f"✗ {module}/{name}: {message}")
            error_count += 1
    
    print(f"\n=== Summary ===")
    print(f"Total reports: {len(reports)}")
    print(f"Excluded: {skipped_count}")
    print(f"Updated: {updated_count}")
    print(f"Errors: {error_count}")
    
    return updated_count

if __name__ == "__main__":
    main()
