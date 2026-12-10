# -*- coding: utf-8 -*-
"""
ERPGenex global List View column profiles.

Metadata-driven, module-aware default column configuration for Frappe
List View Settings. DocType names below are verified against the live
site. Column fieldnames are best-effort business fields — the apply engine
validates every fieldname against the DocType meta, drops anything invalid,
and supplements with auto-detected status/context/link/date/amount columns,
so every configured list ends up information-rich and never sparse.

Modules: Accounting/Finance, Sales, Purchasing, Inventory, Projects,
Manufacturing, HR, CRM, Healthcare, Education, Admin/General.
"""

SKIP_FIELDNAMES = {
    "name", "creation", "modified", "modified_by", "owner", "docstatus",
    "idx", "parent", "parenttype", "parentfield", "doctype",
    "_user_tags", "_comments", "_assign", "_liked_by", "amended_from",
}

BAD_FIELD_TYPES = {"Table", "Table MultiSelect", "HTML", "Button", "Fold",
                   "Section Break", "Column Break", "Tab Break", "HTML Editor",
                   "Image", "Attach Image", "Password", "Geolocation",
                   "Code", "JSON", "Dynamic Link", "Text Editor"}

STATUS_CANDIDATES = [
    "workflow_state", "status", "docstatus", "delivery_status",
    "billing_status", "payment_status", "stock_status", "production_status",
    "approval_status", "overall_status", "leave_status", "attendance_status",
]

DATE_CANDIDATES = [
    "posting_date", "transaction_date", "due_date", "date", "start_date",
    "end_date", "from_date", "to_date", "valid_from", "valid_upto",
    "date_of_joining", "expected_start_date", "expected_end_date",
]

LINK_CANDIDATES = [
    "customer", "supplier", "party", "employee", "project", "item_code",
    "company", "branch", "activity", "territory", "sales_person",
    "item_group", "warehouse", "job_card", "work_order", "bom",
    "patient", "student", "course", "program", "department", "designation",
]

AMOUNT_CANDIDATES = [
    "grand_total", "total", "net_total", "base_grand_total", "base_total",
    "base_net_total", "amount", "total_amount", "outstanding_amount",
    "paid_amount", "advance_paid", "base_advance_paid", "total_advance",
    "tax_amount", "total_taxes_and_charges", "base_tax_amount",
    "discount_amount", "base_discount_amount", "gross_profit",
    "base_gross_profit", "price_list_rate", "base_price_list_rate",
    "margin", "base_margin", "exchange_rate", "net_pay", "gross_pay",
    "total_claimed_amount", "total_sanctioned_amount", "advance_amount",
]

CONTEXT_FIELDS = ["company", "branch", "activity"]

MAX_VISIBLE_FIELDS = 10
MIN_VISIBLE_FIELDS = 6

DOCTYPES = {
    # ===================== ACCOUNTING & FINANCE =====================
    "Sales Invoice": {"module": "Accounting", "columns": [
        "customer", "posting_date", "due_date", "grand_total",
        "outstanding_amount", "paid_amount", "company", "branch"]},
    "Purchase Invoice": {"module": "Accounting", "columns": [
        "supplier", "posting_date", "due_date", "grand_total",
        "outstanding_amount", "paid_amount", "company", "branch"]},
    "Journal Entry": {"module": "Accounting", "columns": [
        "posting_date", "total_debit", "total_credit", "difference",
        "company", "branch", "voucher_type"]},
    "Payment Entry": {"module": "Accounting", "columns": [
        "party", "party_type", "posting_date", "paid_amount",
        "received_amount", "paid_from", "paid_to", "reference_no",
        "company", "branch"]},
    "Payment Request": {"module": "Accounting", "columns": [
        "party", "party_type", "payment_type", "grand_total",
        "outstanding_amount", "company", "branch"]},
    "Bank Transaction": {"module": "Accounting", "columns": [
        "date", "deposit", "withdrawal", "unallocated_amount",
        "company", "branch"]},
    "Payment Order": {"module": "Accounting", "columns": [
        "posting_date", "company", "branch", "status"]},
    "Bank Clearance": {"module": "Accounting", "columns": [
        "clearance_date", "company", "branch"]},
    "Currency Exchange": {"module": "Accounting", "columns": [
        "date", "from_currency", "to_currency", "exchange_rate", "company"]},
    "Accounting Period": {"module": "Accounting", "columns": [
        "start_date", "end_date", "company"]},
    "Cost Center": {"module": "Accounting", "columns": [
        "company", "parent_cost_center", "is_group"]},
    "Department": {"module": "Accounting", "columns": [
        "company", "parent_department", "is_group"]},
    "Budget": {"module": "Accounting", "columns": [
        "company", "budget_against", "fiscal_year"]},
    "Fiscal Year": {"module": "Accounting", "columns": [
        "year_start_date", "year_end_date", "company"]},
    "Bank Account": {"module": "Accounting", "columns": [
        "account", "bank", "account_type", "is_company_account"]},
    "Mode of Payment": {"module": "Accounting", "columns": [
        "type", "company"]},

    # ===================== SALES =====================
    "Customer": {"module": "Sales", "columns": [
        "customer_name", "customer_code", "customer_type", "status",
        "default_currency", "email", "phone", "payment_terms",
        "credit_rating", "onboarding_date", "company", "branch"]},
    "Supplier": {"module": "Purchasing", "columns": [
        "supplier_name", "supplier_name_ar", "supplier_code",
        "supplier_type", "supplier_category", "status", "default_currency",
        "email", "phone", "payment_terms", "company", "branch"]},
    "Sales Order": {"module": "Sales", "columns": [
        "customer", "transaction_date", "delivery_date", "grand_total",
        "status", "per_delivered", "per_billed", "company", "branch"]},
    "Sales Quotation": {"module": "Sales", "columns": [
        "party_name", "transaction_date", "valid_till", "grand_total",
        "status", "company", "branch"]},
    "Sales Booking": {"module": "Sales", "columns": [
        "customer", "transaction_date", "grand_total", "status",
        "company", "branch"]},
    "Delivery Note": {"module": "Sales", "columns": [
        "customer", "posting_date", "grand_total", "status", "per_billed",
        "company", "branch"]},
    "Purchase Quotation": {"module": "Purchasing", "columns": [
        "supplier", "transaction_date", "valid_till", "grand_total",
        "status", "company", "branch"]},
    "Purchase Order": {"module": "Purchasing", "columns": [
        "supplier", "transaction_date", "schedule_date", "grand_total",
        "status", "per_received", "per_billed", "company", "branch"]},
    "Purchase Receipt": {"module": "Purchasing", "columns": [
        "supplier", "posting_date", "grand_total", "status",
        "company", "branch"]},
    "Purchase Request": {"module": "Purchasing", "columns": [
        "company", "transaction_date", "status", "grand_total"]},
    "Sales Commission Schedule": {"module": "Sales", "columns": [
        "customer", "company", "branch"]},

    # ===================== INVENTORY & WAREHOUSING =====================
    "Item": {"module": "Inventory", "columns": [
        "item_code", "item_name", "item_group", "stock_uom",
        "standard_rate", "is_stock_item", "has_variants", "disabled",
        "company"]},
    "Catalog Item": {"module": "Inventory", "columns": [
        "item_code", "item_name", "item_group", "standard_rate",
        "is_stock_item", "disabled"]},
    "Warehouse": {"module": "Inventory", "columns": [
        "warehouse_name", "warehouse_type", "parent_warehouse",
        "is_group", "company"]},
    "Stock Entry": {"module": "Inventory", "columns": [
        "stock_entry_type", "posting_date", "from_warehouse",
        "to_warehouse", "total_amount", "purpose", "status",
        "company", "branch"]},
    "Stock Reconciliation": {"module": "Inventory", "columns": [
        "purpose", "posting_date", "total_amount", "company", "branch"]},
    "Stock Transfer Request": {"module": "Inventory", "columns": [
        "material_request_type", "company", "status"]},
    "Stock Adjustment Reason": {"module": "Inventory", "columns": [
        "reason", "company"]},
    "Batch": {"module": "Inventory", "columns": [
        "item", "batch_id", "expiry_date", "disabled"]},
    "Serial Number": {"module": "Inventory", "columns": [
        "item_code", "status", "warehouse", "company"]},
    "Pharma Batch": {"module": "Inventory", "columns": [
        "item", "batch_id", "expiry_date", "disabled"]},
    "Landed Cost Voucher": {"module": "Inventory", "columns": [
        "posting_date", "distribute_charges_based_on", "grand_total",
        "company", "branch"]},

    # ===================== PROJECTS & CONTRACTING =====================
    "Project": {"module": "Projects", "columns": [
        "project_name", "status", "project_type", "customer", "company",
        "branch", "expected_start_date", "expected_end_date",
        "percent_complete"]},
    "Project Contract": {"module": "Projects", "columns": [
        "customer", "start_date", "end_date", "status", "grand_total",
        "company", "branch"]},
    "Project Template": {"module": "Projects", "columns": [
        "project_name", "customer", "company", "branch"]},
    "Project Budget": {"module": "Projects", "columns": [
        "project", "company", "branch"]},
    "Project Owner Profile": {"module": "Projects", "columns": [
        "owner_name", "email", "mobile_no"]},
    "Project WIP Snapshot": {"module": "Projects", "columns": [
        "project", "posting_date", "company"]},
    "PM WBS Task": {"module": "Projects", "columns": [
        "subject", "project", "status", "priority", "progress",
        "assigned_to"]},
    "Timesheet Entry": {"module": "Projects", "columns": [
        "employee", "project", "task", "from_time", "to_time",
        "total_hours", "company", "branch"]},
    "Service Timesheet": {"module": "Projects", "columns": [
        "employee", "project", "from_time", "to_time", "total_hours",
        "company", "branch"]},

    # ===================== MANUFACTURING =====================
    "Work Order": {"module": "Manufacturing", "columns": [
        "production_item", "bom_no", "qty", "produced_qty", "status",
        "planned_start_date", "planned_end_date", "company", "branch"]},
    "Manufacturing BOM": {"module": "Manufacturing", "columns": [
        "item", "quantity", "currency", "is_active", "is_default",
        "company"]},
    "Manufacturing Rework Order": {"module": "Manufacturing", "columns": [
        "work_order", "status", "company", "branch"]},
    "Job Card": {"module": "Manufacturing", "columns": [
        "work_order", "production_item", "operation", "for_quantity",
        "total_operating_cost", "status", "company", "branch"]},
    "Production Plan": {"module": "Manufacturing", "columns": [
        "company", "posting_date", "planned_start_date",
        "planned_end_date", "status"]},
    "Production Log": {"module": "Manufacturing", "columns": [
        "work_order", "posting_date", "company", "branch"]},
    "Work Order Cost Entry": {"module": "Manufacturing", "columns": [
        "work_order", "company", "branch"]},
    "Work Order Material Entry": {"module": "Manufacturing", "columns": [
        "work_order", "company", "branch"]},
    "Work Order Scrap Entry": {"module": "Manufacturing", "columns": [
        "work_order", "company", "branch"]},
    "Core Work Order": {"module": "Manufacturing", "columns": [
        "item_code", "qty", "status", "company", "branch"]},
    "Asset Work Order": {"module": "Manufacturing", "columns": [
        "asset", "status", "company", "branch"]},
    "Subcontract Work Order": {"module": "Manufacturing", "columns": [
        "supplier", "status", "company", "branch"]},
    "Maintenance Work Order": {"module": "Manufacturing", "columns": [
        "asset", "status", "company", "branch"]},

    # ===================== HUMAN RESOURCES =====================
    "Employee": {"module": "HR", "columns": [
        "employee_name", "employee_number", "department", "designation",
        "company", "branch", "date_of_joining", "status", "gender",
        "cell_number"]},
    "HR Department": {"module": "HR", "columns": [
        "department_name", "company", "parent_department", "is_group"]},
    "HR Leave Application": {"module": "HR", "columns": [
        "employee", "leave_type", "from_date", "to_date",
        "total_leave_days", "status", "company", "branch"]},
    "HR Leave Type": {"module": "HR", "columns": [
        "leave_type_name", "max_leaves_allowed", "is_lwp", "company"]},
    "HR Leave Balance": {"module": "HR", "columns": [
        "employee", "leave_type", "leave_period", "total_leaves_allocated",
        "total_leaves_taken", "company"]},
    "HR Salary Slip": {"module": "HR", "columns": [
        "employee", "posting_date", "start_date", "end_date", "gross_pay",
        "net_pay", "status", "company", "branch"]},
    "HR Salary Advance": {"module": "HR", "columns": [
        "employee", "posting_date", "advance_amount", "paid_amount",
        "status", "company", "branch"]},
    "HR Payroll Entry": {"module": "HR", "columns": [
        "posting_date", "start_date", "end_date", "company", "branch",
        "docstatus"]},
    "HR Payroll Run": {"module": "HR", "columns": [
        "start_date", "end_date", "status", "company", "branch"]},
    "HR Expense Claim": {"module": "HR", "columns": [
        "employee", "posting_date", "total_claimed_amount",
        "total_sanctioned_amount", "status", "company", "branch"]},
    "HR Attendance": {"module": "HR", "columns": [
        "employee", "attendance_date", "status", "in_time", "out_time",
        "company", "branch"]},
    "HR Employee Appraisal": {"module": "HR", "columns": [
        "employee", "appraisal_date", "status", "company", "branch"]},
    "HR Job Applicant": {"module": "HR", "columns": [
        "job_title", "applicant_name", "email_id", "status",
        "company", "branch"]},
    "HR Recruitment Request": {"module": "HR", "columns": [
        "job_title", "status", "company", "branch"]},
    "HR Interview": {"module": "HR", "columns": [
        "job_applicant", "interview_date", "status", "company", "branch"]},
    "HR Shift Type": {"module": "HR", "columns": [
        "name", "start_time", "end_time", "company"]},
    "HR End of Service Settlement": {"module": "HR", "columns": [
        "employee", "posting_date", "status", "company", "branch"]},
    "HR Training Record": {"module": "HR", "columns": [
        "employee", "training_date", "status", "company", "branch"]},
    "HR Biometric Punch Log": {"module": "HR", "columns": [
        "employee", "time", "log_type", "device_id", "company"]},

    # ===================== CRM =====================
    "CRM Lead": {"module": "CRM", "columns": [
        "lead_name", "company_name", "status", "email_id", "mobile_no",
        "territory", "source"]},
    "CRM Opportunity": {"module": "CRM", "columns": [
        "opportunity_from", "party_name", "sales_stage", "probability",
        "expected_closing", "opportunity_amount", "company", "branch"]},
    "CRM Campaign": {"module": "CRM", "columns": [
        "campaign_name", "start_date", "end_date", "campaign_type",
        "status", "cost"]},
    "CRM Case Ticket": {"module": "CRM", "columns": [
        "subject", "customer", "status", "priority", "raised_by",
        "company", "branch"]},
    "CRM Interaction Log": {"module": "CRM", "columns": [
        "communication_medium", "communication_date", "subject",
        "reference_doctype", "reference_name"]},
    "CRM Activity": {"module": "CRM", "columns": [
        "subject", "status", "assigned_to", "due_date", "reference_type",
        "reference_name"]},
    "Contact": {"module": "CRM", "columns": [
        "first_name", "last_name", "email_id", "mobile_no",
        "company_name", "designation"]},

    # ===================== HEALTHCARE =====================
    "Healthcare Patient": {"module": "Healthcare", "columns": [
        "full_name", "gender", "birth_date", "blood_group", "nationality",
        "marital_status", "registration_status", "managing_facility",
        "billing_customer", "party", "company", "branch"]},
    "Healthcare Appointment": {"module": "Healthcare", "columns": [
        "patient", "practitioner", "appointment_date", "appointment_time",
        "status", "company", "branch"]},
    "Healthcare Encounter": {"module": "Healthcare", "columns": [
        "patient", "practitioner", "encounter_date", "status",
        "company", "branch"]},
    "Healthcare Lab Test Panel": {"module": "Healthcare", "columns": [
        "patient", "test_date", "lab_test_name", "status",
        "company", "branch"]},
    "Healthcare Admission": {"module": "Healthcare", "columns": [
        "patient", "practitioner", "admission_date", "status",
        "company", "branch"]},
    "Healthcare Diagnostic Report": {"module": "Healthcare", "columns": [
        "patient", "report_date", "status", "company", "branch"]},
    "Healthcare Discharge Summary": {"module": "Healthcare", "columns": [
        "patient", "admission", "discharge_date", "status",
        "company", "branch"]},
    "Healthcare In Basket Item": {"module": "Healthcare", "columns": [
        "patient", "status", "priority", "company", "branch"]},
    "Healthcare Patient Coverage": {"module": "Healthcare", "columns": [
        "patient", "insurer", "coverage_type", "status"]},
    "Healthcare Patient Consent": {"module": "Healthcare", "columns": [
        "patient", "consent_type", "status", "company", "branch"]},
    "Healthcare Medical Device": {"module": "Healthcare", "columns": [
        "device_name", "device_type", "status", "company", "branch"]},
    "Healthcare Bed": {"module": "Healthcare", "columns": [
        "bed_name", "ward", "status", "company", "branch"]},
    "Healthcare Blood Unit": {"module": "Healthcare", "columns": [
        "blood_group", "unit_number", "status", "expiry_date"]},
    "Healthcare Cpt Code": {"module": "Healthcare", "columns": [
        "code", "description", "category"]},
    "Healthcare Drg Code": {"module": "Healthcare", "columns": [
        "code", "description", "category"]},

    # ===================== EDUCATION =====================
    "Education Student": {"module": "Education", "columns": [
        "student_name", "student_code", "grade_level", "section",
        "institution", "campus", "admission_date", "status",
        "guardian_name", "guardian_phone", "customer", "party",
        "company", "branch"]},
    "Nursery Student": {"module": "Education", "columns": [
        "full_name_en", "full_name_ar", "student_id", "gender",
        "birth_date", "age_group", "class_room", "joining_date",
        "status", "blood_group", "customer", "party", "company", "branch"]},
    "Education Student Enrollment": {"module": "Education", "columns": [
        "student", "program", "academic_year", "status", "company",
        "branch"]},
    "Education Course": {"module": "Education", "columns": [
        "course_name", "course_code", "credits", "department",
        "is_active"]},
    "Education Program": {"module": "Education", "columns": [
        "program_name", "degree", "duration", "department", "is_active"]},
    "Education Teacher": {"module": "Education", "columns": [
        "teacher_name", "employee", "department", "email", "mobile_no"]},
    "Education Academic Year": {"module": "Education", "columns": [
        "academic_year_name", "year_start_date", "year_end_date"]},
    "Education Attendance Record": {"module": "Education", "columns": [
        "student", "course", "date", "status", "company", "branch"]},
    "Education Report Card": {"module": "Education", "columns": [
        "student", "academic_year", "term", "status", "company",
        "branch"]},
    "Education Fee Plan": {"module": "Education", "columns": [
        "fee_plan_name", "program", "total_amount", "is_active"]},
    "Education Billing Invoice": {"module": "Education", "columns": [
        "student", "posting_date", "grand_total", "status",
        "company", "branch"]},
    "Education Admission Application": {"module": "Education", "columns": [
        "applicant_name", "program", "status", "email", "mobile_no"]},
    "Education Section": {"module": "Education", "columns": [
        "section_name", "course", "teacher", "capacity", "is_active"]},
    "Education Subject": {"module": "Education", "columns": [
        "subject_name", "subject_code", "credits", "department"]},
    "Education Term": {"module": "Education", "columns": [
        "term_name", "academic_year", "start_date", "end_date"]},
    "Education Institution": {"module": "Education", "columns": [
        "institution_name", "campus", "is_active"]},
    "Education Campus": {"module": "Education", "columns": [
        "campus_name", "location", "is_active"]},
    "Education Department": {"module": "Education", "columns": [
        "department_name", "head", "is_active"]},
    "Education Grade Level": {"module": "Education", "columns": [
        "grade_level_name", "sequence_id", "is_active"]},
    "Education Student Consent": {"module": "Education", "columns": [
        "student", "consent_type", "status", "company", "branch"]},
    "Education Scholarship": {"module": "Education", "columns": [
        "scholarship_name", "amount", "is_active"]},
    "Education Scholarship Award": {"module": "Education", "columns": [
        "student", "scholarship", "amount", "status", "company",
        "branch"]},
    "Education Alumni Record": {"module": "Education", "columns": [
        "student", "graduation_date", "status"]},

    # ===================== ADMIN / GENERAL / SHARED =====================
    "User": {"module": "Admin", "columns": [
        "full_name", "email", "enabled", "user_type",
        "role_profile_name", "module_profile"]},
    "Role": {"module": "Admin", "columns": [
        "role_name", "desk_access", "disabled"]},
    "Role Profile": {"module": "Admin", "columns": [
        "role_profile", "roles"]},
    "Custom Field": {"module": "Admin", "columns": [
        "dt", "fieldname", "label", "fieldtype", "insert_after"]},
    "Property Setter": {"module": "Admin", "columns": [
        "doc_type", "field_name", "property", "value", "property_type"]},
    "Print Format": {"module": "Admin", "columns": [
        "name", "doc_type", "standard", "disabled", "module"]},
    "Workflow": {"module": "Admin", "columns": [
        "workflow_name", "document_type", "is_active",
        "workflow_state_field"]},
    "Notification": {"module": "Admin", "columns": [
        "subject", "document_type", "event", "enabled"]},
    "File": {"module": "Admin", "columns": [
        "file_name", "file_url", "attached_to_doctype",
        "attached_to_name", "is_private"]},
    "Comment": {"module": "Admin", "columns": [
        "comment_type", "reference_doctype", "reference_name",
        "content", "owner"]},
    "Communication": {"module": "Admin", "columns": [
        "subject", "communication_date", "communication_medium",
        "sent_or_received", "reference_doctype", "reference_name"]},
    "ToDo": {"module": "Admin", "columns": [
        "description", "allocated_to", "assigned_by", "date", "status",
        "reference_type", "reference_name"]},
    "Activity Log": {"module": "Admin", "columns": [
        "subject", "operation", "user", "creation"]},
    "Version": {"module": "Admin", "columns": [
        "ref_doctype", "docname", "data"]},
    "Tag": {"module": "Admin", "columns": [
        "name", "color"]},
    "Dashboard": {"module": "Admin", "columns": [
        "dashboard_name", "is_default", "for_user"]},
    "Workspace": {"module": "Admin", "columns": [
        "title", "module", "public", "parent_page"]},
    "DocType": {"module": "Admin", "columns": [
        "name", "module", "custom", "istable", "issingle", "in_create"]},
    "Module Def": {"module": "Admin", "columns": [
        "module_name", "app_name", "custom"]},
    "Page": {"module": "Admin", "columns": [
        "name", "title", "module", "standard"]},
    "Report": {"module": "Admin", "columns": [
        "name", "report_type", "ref_doctype", "module", "disabled"]},
    "Web Form": {"module": "Admin", "columns": [
        "title", "doc_type", "published", "login_required"]},
    "Party": {"module": "Admin", "columns": [
        "display_name", "party_name_en", "party_name_ar", "status",
        "party_type", "primary_mobile", "email", "customer", "supplier",
        "company", "branch", "activity"]},
    "Company Partner": {"module": "Admin", "columns": [
        "partner_name", "partner_type", "role", "status", "id_number",
        "id_expiry", "company", "branch", "activity", "party"]},
    "Address": {"module": "Admin", "columns": [
        "address_title", "address_type", "city", "state", "country",
        "pincode"]},

    # ===================== PARTY INDUSTRY PROFILES =====================
    "Contractor Profile": {"module": "Projects", "columns": [
        "party", "contractor_grade", "main_trade", "cr_number",
        "trade_license_no", "insurance_policy_no", "approval_status",
        "last_performance_rating", "contact_name", "contact_phone",
        "company", "branch", "activity"]},
    "Subcontractor Profile": {"module": "Projects", "columns": [
        "party", "trade_specialty", "main_trade", "cr_number",
        "trade_license_no", "insurance_policy_no", "approval_status",
        "last_performance_rating", "contact_name", "contact_phone",
        "company", "branch", "activity"]},
    "Consultant Profile": {"module": "Projects", "columns": [
        "party", "consultancy_grade", "specialization",
        "engineering_license_no", "professional_indemnity_no",
        "approval_status", "status", "last_performance_rating",
        "contact_name", "contact_phone", "company", "branch", "activity"]},
}

def get_profile(doctype):
    return DOCTYPES.get(doctype)

def all_profile_doctypes():
    return set(DOCTYPES.keys())
