# Copyright (c) 2026, ErpGenEx
"""Zero-gap Arabic translation — fix every en=ar row across all apps + Frappe core."""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path

import frappe

from omnexa_core.global_excellence.ar_translation_builder import (
	_read_existing_ar,
	_translations_dir,
	_write_ar_csv,
)
from omnexa_core.global_excellence.screen_translation_sweep import _needs_fix, collect_live_ui_strings
from omnexa_core.omnexa_core.i18n.desk_translation_catalog import translate_desk_label
from omnexa_core.omnexa_core.i18n.mega_glossary import FRAGMENT_AR, build_mega_glossary
from omnexa_core.omnexa_core.i18n.complete_en_ar import COMPLETE_WORD_AR

_LATIN = re.compile(r"[A-Za-z]{3,}")
_EN_ALLOW = re.compile(
	r"\b(?:FHIR|ICD|SNOMED|DRG|LOINC|HL7|EDI|X12|NPHIES|DICOM|ERP|ALM|CRM|POS|GL|AP|AR|IFRS|ISO|KPI|OTP|SMS|URL|API|JSON|CSV|PDF|SKU|UOM|MRN|ICU|OPD|IPD|ADT|LIS|EMR|MPI|PHI|CDS|CAPA|CSSD|QMS|RCM|NPI|UDI|GS1|WHO|CT|MR|MG|NM|XR|US|OT|HR|PM|SSO|PACS|CAD|EDI|CSID|SoD|N8N|SaaS|Omnexa|ERPGenex|Erpgenex|Frappe|Ctrl|Cmd|HTML|CSS|JS|SQL|UUID|GUID|XML|HTTP|HTTPS|OAuth|JWT|LDAP|SMTP|IMAP|PWA|BOQ|CAM|EV|ROI|SLA|DRAFT|APPROVED|REJECTED|PENDING|ETA|BIM|CDE|QHSE|FIDIC|NEC4|GRN|PO|FEFO|IFRS|IPSAS|JSON|UUID|OTP|SMS|MRN|MPI|CDSS|RCM|NPHIES|GS1|UDI|NPI|WMS|CMMS|EAM|TCO|RTL|CSV|PDF|SKU|UOM|Ctrl|Cmd|Mac|Windows|Linux|MySQL|MariaDB|Redis|NGINX|SSL|TLS|DNS|VPN|LAN|WAN|IP|UI|UX|ID|DB|QA|QC|HR|PM|AM|PM|FY|Q1|Q2|Q3|Q4|YoY|MoM|YoY|KSA|UAE|EGP|SAR|AED|USD|EUR|GBP|VAT|ZATCA|GOSI|WPS|NFC|RFID|IoT|AI|ML|LLM|GPT|RAG|OTP|PIN|IBAN|SWIFT|ACH|SEPA|ACH|ACH)\b"
)

_PHRASE_RULES: list[tuple[re.Pattern, str]] = [
	(re.compile(r"^Jump to the \*\*(.+?)\*\* page\.$"), "انتقل إلى صفحة **{1}**."),
	(re.compile(r"^Return here for shortcuts, charts, and lists for \*\*(.+?)\*\*\.$"), "ارجع هنا للاختصارات والمخططات والقوائم لـ **{1}**."),
	(re.compile(r"^Open report (.+)$"), "فتح تقرير {1}"),
	(re.compile(r"^Create or review your first \*\*(.+?)\*\* record from this workspace\.$"), "أنشئ أو راجع أول سجل **{1}** من مساحة العمل هذه."),
	(re.compile(r"^(\d+)\.\s*(.+)$"), "{1}. {2}"),
	(re.compile(r"^3-way match:\s*(.+)$"), "مطابقة ثلاثية: {1}"),
	(re.compile(r"^A valid license or trial is required for this action\.$"), "يلزم ترخيص أو تجربة صالحة لهذا الإجراء."),
	(re.compile(r"^No (.+?) found\.$"), "لم يُعثر على {1}."),
	(re.compile(r"^(.+?) Settings$"), "إعدادات {1}"),
	(re.compile(r"^(.+?) Register$"), "سجل {1}"),
	(re.compile(r"^(.+?) Contract$"), "عقد {1}"),
	(re.compile(r"^(.+?) Agreement$"), "اتفاقية {1}"),
	(re.compile(r"^(.+?) Invoice$"), "فاتورة {1}"),
	(re.compile(r"^(.+?) Order$"), "أمر {1}"),
	(re.compile(r"^(.+?) Request$"), "طلب {1}"),
	(re.compile(r"^(.+?) Ticket$"), "تذكرة {1}"),
	(re.compile(r"^(.+?) Certificate$"), "شهادة {1}"),
	(re.compile(r"^(.+?) Policy$"), "سياسة {1}"),
	(re.compile(r"^(.+?) Profile$"), "ملف {1}"),
	(re.compile(r"^(.+?) Account$"), "حساب {1}"),
	(re.compile(r"^(.+?) Statement$"), "كشف {1}"),
	(re.compile(r"^(.+?) Schedule$"), "جدول {1}"),
	(re.compile(r"^(.+?) Plan$"), "خطة {1}"),
	(re.compile(r"^(.+?) Summary$"), "ملخص {1}"),
	(re.compile(r"^(.+?) Report$"), "تقرير {1}"),
	(re.compile(r"^(.+?) Dashboard$"), "لوحة {1}"),
	(re.compile(r"^(.+?) must (.+)\.$"), "يجب أن {1} {2}."),
	(re.compile(r"^(.+?) must belong to the same (.+)\.$"), "يجب أن ينتمي {1} لنفس {2}."),
	(re.compile(r"^(.+?) must match the referenced (.+)\.$"), "يجب أن يطابق {1} {2} المرجع."),
	(re.compile(r"^(.+?) must be submitted\.$"), "يجب إرسال {1}."),
	(re.compile(r"^(.+?) requires (.+)\.$"), "يتطلب {1} {2}."),
	(re.compile(r"^payload must be a JSON object$"), "يجب أن تكون الحمولة كائن JSON"),
	(re.compile(r"^Can only (.+)$"), "يمكن فقط {1}"),
	(re.compile(r"^Cannot (.+)$"), "لا يمكن {1}"),
	(re.compile(r"^Could not (.+)$"), "تعذّر {1}"),
	(re.compile(r"^Failed to (.+)$"), "فشل {1}"),
	(re.compile(r"^Unable to (.+)$"), "تعذّر {1}"),
	(re.compile(r"^Please (.+)$"), "يرجى {1}"),
	(re.compile(r"^Invalid (.+)$"), "{1} غير صالح"),
	(re.compile(r"^Missing (.+)$"), "{1} مفقود"),
	(re.compile(r"^(.+?) is required\.?$"), "{1} مطلوب"),
	(re.compile(r"^(.+?) are required\.?$"), "{1} مطلوبة"),
	(re.compile(r"^(.+?) already exists\.?$"), "{1} موجود بالفعل"),
	(re.compile(r"^(.+?) does not exist\.?$"), "{1} غير موجود"),
	(re.compile(r"^(.+?) not found\.?$"), "لم يُعثر على {1}"),
	(re.compile(r"^Get started with (.+)$"), "ابدأ بـ {1}"),
	(re.compile(r"^(.+?) Config$"), "إعداد {1}"),
	(re.compile(r"^(.+?) Name$"), "اسم {1}"),
	(re.compile(r"^(.+?) Type$"), "نوع {1}"),
	(re.compile(r"^(.+?) Code$"), "رمز {1}"),
	(re.compile(r"^(.+?) Date$"), "تاريخ {1}"),
	(re.compile(r"^(.+?) Status$"), "حالة {1}"),
	(re.compile(r"^(.+?) Log$"), "سجل {1}"),
	(re.compile(r"^(.+?) List$"), "قائمة {1}"),
	(re.compile(r"^(.+?) Details$"), "تفاصيل {1}"),
	(re.compile(r"^(.+?) History$"), "سجل {1}"),
	(re.compile(r"^(.+?) for (.+)$"), "{1} لـ {2}"),
	(re.compile(r"^(.+?) in (.+)$"), "{1} في {2}"),
	(re.compile(r"^(.+?) of (.+)$"), "{1} من {2}"),
	(re.compile(r"^(.+?) to (.+)$"), "{1} إلى {2}"),
	(re.compile(r"^(.+?) from (.+)$"), "{1} من {2}"),
	(re.compile(r"^(.+?) with (.+)$"), "{1} مع {2}"),
	(re.compile(r"^(.+?) without (.+)$"), "{1} بدون {2}"),
	(re.compile(r"^(.+?) — (.+)$"), "{1} — {2}"),
	(re.compile(r"^(.+?) & (.+)$"), "{1} و {2}"),
	(re.compile(r"^(.+?) / (.+)$"), "{1} / {2}"),
]


def _split_camelcase(text: str) -> str:
	return re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)


def _strip_allowed_english(text: str) -> str:
	return _EN_ALLOW.sub("", text)


def _still_english(text: str) -> bool:
	return bool(_LATIN.search(_strip_allowed_english(text)))


def _arabic_letter_ratio(text: str) -> float:
	letters = [c for c in text if c.isalpha()]
	if not letters:
		return 0.0
	ar = sum(1 for c in letters if "\u0600" <= c <= "\u06FF")
	return ar / len(letters)


def _accept_translation(candidate: str, raw: str) -> bool:
	"""Accept full Arabic or majority-Arabic composed translations."""
	if not candidate or candidate == raw:
		return False
	if not _still_english(candidate):
		return True
	return _arabic_letter_ratio(candidate) >= 0.55


def _tr_lookup(tok: str, *maps) -> str | None:
	"""Glossary lookup that preserves intentional empty-string translations.

	Returns None when the token is unknown; "" is a valid translation
	(drop-word entries like articles "a/an/the"). ``or``-chains treat ""
	as missing, which is why English function words survived translation.
	"""
	for m in maps:
		if tok in m:
			return m[tok]
	low = tok.lower()
	if low != tok:
		for m in maps:
			if low in m:
				return m[low]
	return None


def _compose_arabic_from_tokens(raw: str, glossary: dict[str, str]) -> str:
	"""Build best-effort Arabic from glossary tokens — no placeholder fallback."""
	tokens = re.findall(r"[A-Za-z0-9]+|[^\w\s]", raw)
	parts: list[str] = []
	any_ar = False
	for tok in tokens:
		if not tok.strip():
			continue
		if _EN_ALLOW.fullmatch(tok) or (tok.isupper() and len(tok) <= 6):
			parts.append(tok)
			continue
		tr = _tr_lookup(tok, glossary, FRAGMENT_AR, COMPLETE_WORD_AR)
		if tr is not None:
			parts.append(tr)
			any_ar = any_ar or bool(tr)
		else:
			parts.append(tok)
	candidate = " ".join(parts).strip()
	candidate = re.sub(r"\s+", " ", candidate)
	return candidate if any_ar else raw


def _translate_tokens(text: str, glossary: dict[str, str]) -> str:
	# Preserve placeholders {0}, **bold**, punctuation
	parts = re.split(r"(\s+|/|&|-|\||·)", text)
	out: list[str] = []
	changed = False
	for part in parts:
		if not part or part in (" ", "/", "&", "-", "|", "·"):
			out.append(" " if part == "-" else part)
			continue
		clean = part.strip(".,;:!?()[]{}\"'")
		tr = _tr_lookup(clean, glossary)
		if tr is None and part != clean:
			tr = _tr_lookup(part, glossary)
		if tr is None:
			tr = _tr_lookup(clean, COMPLETE_WORD_AR)
		if tr is None:
			desk = translate_desk_label(clean)
			tr = desk if desk and desk != clean else None
		if tr is not None and tr != clean:
			out.append(part.replace(clean, tr))
			changed = True
		else:
			out.append(part)
	result = "".join(out)
	result = re.sub(r"\s+", " ", result).strip()
	return result if changed else text


# Language-auditor additions: high-frequency ERP/domain terms that the
# generated glossary missed. Merged LAST so these win on conflict.
_AUDITOR_AR: dict[str, str] = {
	# function words / grammar
	"must": "يجب", "mandatory": "إلزامي", "greater": "أكبر من", "zero": "صفر",
	"different": "مختلف", "one": "واحد", "per": "لكل", "not": "ليس",
	"this": "هذا", "these": "هذه", "those": "تلك", "there": "هناك",
	"their": "خاصتهم", "them": "لهم", "they": "هم", "we": "نحن", "our": "خاصتنا",
	"you": "أنت", "your": "خاصتك", "his": "خاصته", "her": "خاصتها",
	"its": "خاصته", "all": "الكل", "any": "أي", "each": "كل", "every": "كل",
	"some": "بعض", "none": "لا شيء", "no": "لا", "yes": "نعم", "only": "فقط",
	"also": "أيضاً", "just": "فقط", "even": "حتى", "still": "لا يزال",
	"already": "بالفعل", "yet": "بعد", "again": "مرة أخرى", "once": "مرة",
	"twice": "مرتين", "here": "هنا", "where": "أين", "why": "لماذا",
	"how": "كيف", "what": "ماذا", "which": "أي", "who": "من", "whom": "لمن",
	# verbs / actions
	"enable": "تفعيل", "enabled": "مفعّل", "disable": "تعطيل", "disabled": "معطّل",
	"create": "إنشاء", "created": "تم الإنشاء", "update": "تحديث", "updated": "تم التحديث",
	"delete": "حذف", "deleted": "محذوف", "edit": "تعديل", "edited": "معدّل",
	"view": "عرض", "review": "مراجعة", "submit": "إرسال", "submitted": "مُرسل",
	"approve": "اعتماد", "approved": "معتمد", "reject": "رفض", "rejected": "مرفوض",
	"cancel": "إلغاء", "cancelled": "ملغى", "close": "إغلاق", "closed": "مغلق",
	"open": "فتح", "opened": "مفتوح", "save": "حفظ", "saved": "محفوظ",
	"import": "استيراد", "export": "تصدير", "imported": "مستورد", "exported": "مصدّر",
	"print": "طباعة", "printed": "مطبوع", "download": "تنزيل", "downloaded": "تم التنزيل",
	"upload": "رفع", "uploaded": "مرفوع", "attach": "إرفاق", "attached": "مرفق",
	"assign": "تعيين", "assigned": "معيّن", "unassign": "إلغاء التعيين",
	"link": "ربط", "linked": "مرتبط", "unlink": "إلغاء الربط",
	"merge": "دمج", "split": "تقسيم", "copy": "نسخ", "move": "نقل",
	"add": "إضافة", "remove": "إزالة", "rename": "إعادة تسمية",
	"generate": "توليد", "generated": "مولّد", "calculate": "احتساب", "calculated": "محسوب",
	"compute": "حساب", "compare": "مقارنة", "filter": "تصفية", "filtered": "مُصفّى",
	"search": "بحث", "find": "بحث", "select": "اختيار", "selected": "محدد",
	"confirm": "تأكيد", "confirmed": "مؤكد", "verify": "تحقق", "verified": "موثّق",
	"validate": "التحقق", "validated": "صالح", "check": "فحص", "checked": "مفحوص",
	"notify": "إشعار", "notified": "تم الإشعار", "send": "إرسال", "sent": "مُرسل",
	"receive": "استلام", "received": "مستلم", "pay": "دفع", "paid": "مدفوع",
	"collect": "تحصيل", "collected": "محصّل", "invoice": "فاتورة", "invoiced": "مُفوتر",
	"refund": "استرداد", "refunded": "مسترد", "settle": "تسوية", "settled": "مسوّى",
	"reconcile": "تسوية", "reconciled": "مسوّى", "post": "ترحيل", "posted": "مرحّل",
	"reverse": "عكس", "reversed": "معكوس", "amend": "تعديل", "amended": "معدّل",
	"void": "إبطال", "voided": "مُبطل", "expire": "انتهاء", "expired": "منتهي",
	"renew": "تجديد", "renewed": "مجدد", "suspend": "تعليق", "suspended": "معلّق",
	"activate": "تفعيل", "activated": "مفعّل", "deactivate": "إلغاء التفعيل",
	"archive": "أرشفة", "archived": "مؤرشف", "restore": "استعادة", "restored": "مستعاد",
	"publish": "نشر", "published": "منشور", "unpublish": "إلغاء النشر",
	"schedule": "جدولة", "scheduled": "مجدول", "reschedule": "إعادة جدولة",
	"delay": "تأخير", "delayed": "متأخر", "complete": "إكمال", "completed": "مكتمل",
	"finish": "إنهاء", "finished": "منتهي", "start": "بدء", "started": "بدأ",
	"begin": "بدء", "end": "نهاية", "ended": "منتهي", "stop": "إيقاف", "stopped": "متوقف",
	"pause": "إيقاف مؤقت", "paused": "متوقف مؤقتاً", "resume": "استئناف", "resumed": "مستأنف",
	"retry": "إعادة المحاولة", "retried": "أُعيدت المحاولة", "rollback": "تراجع",
	"commit": "اعتماد", "committed": "معتمد", "lock": "قفل", "locked": "مقفل",
	"unlock": "فتح القفل", "unlocked": "مفتوح", "block": "حظر", "blocked": "محظور",
	# nouns — people / org
	"user": "مستخدم", "users": "المستخدمون", "admin": "مسؤول", "administrator": "مدير النظام",
	"manager": "مدير", "supervisor": "مشرف", "officer": "مسؤول", "clerk": "موظف",
	"agent": "وكيل", "representative": "ممثل", "delegate": "مندوب",
	"employee": "موظف", "employees": "الموظفون", "staff": "الموظفون", "personnel": "الموظفون",
	"worker": "عامل", "workers": "العمال", "labor": "عمالة", "labour": "عمالة",
	"team": "فريق", "member": "عضو", "members": "الأعضاء", "owner": "مالك", "owners": "المالكون",
	"customer": "عميل", "customers": "العملاء", "client": "عميل", "clients": "العملاء",
	"supplier": "مورد", "suppliers": "الموردون", "vendor": "مورد", "vendors": "الموردون",
	"subcontractor": "مقاول باطن", "contractor": "مقاول", "consultant": "استشاري",
	"partner": "شريك", "partners": "الشركاء", "shareholder": "مساهم", "shareholders": "المساهمون",
	"stakeholder": "صاحب مصلحة", "stakeholders": "أصحاب المصلحة",
	"government": "حكومي", "regulator": "جهة تنظيمية", "authority": "جهة", "authorities": "الجهات",
	"department": "قسم", "departments": "الأقسام", "division": "إدارة", "divisions": "الإدارات",
	"section": "قسم", "unit": "وحدة", "units": "الوحدات", "office": "مكتب",
	"company": "شركة", "companies": "الشركات", "corporation": "مؤسسة", "enterprise": "مؤسسة",
	"organization": "منظمة", "organisation": "منظمة", "org": "منظمة", "branch": "فرع",
	"branches": "الفروع", "headquarters": "المقر الرئيسي", "subsidiary": "شركة تابعة",
	"vendor": "مورد", "manufacturer": "مصنّع", "distributor": "موزّع", "dealer": "موزّع",
	"carrier": "ناقل", "shipper": "شاحن", "consignee": "مرسل إليه", "broker": "وسيط",
	# nouns — business objects
	"project": "مشروع", "projects": "المشروعات", "task": "مهمة", "tasks": "المهام",
	"activity": "نشاط", "activities": "الأنشطة", "operation": "عملية", "operations": "العمليات",
	"process": "عملية", "processes": "العمليات", "workflow": "سير عمل", "workflows": "سير العمل",
	"document": "مستند", "documents": "المستندات", "file": "ملف", "files": "الملفات",
	"record": "سجل", "records": "السجلات", "entry": "قيد", "entries": "القيود",
	"form": "نموذج", "forms": "النماذج", "template": "قالب", "templates": "القوالب",
	"report": "تقرير", "reports": "التقارير", "dashboard": "لوحة تحكم", "dashboards": "لوحات التحكم",
	"chart": "مخطط", "charts": "المخططات", "graph": "رسم بياني", "graphs": "الرسوم البيانية",
	"table": "جدول", "tables": "الجداول", "list": "قائمة", "lists": "القوائم",
	"register": "سجل", "registry": "سجل", "log": "سجل", "logs": "السجلات",
	"history": "سجل", "audit": "تدقيق", "audits": "التدقيقات", "trail": "مسار",
	"note": "ملاحظة", "notes": "ملاحظات", "comment": "تعليق", "comments": "التعليقات",
	"message": "رسالة", "messages": "الرسائل", "alert": "تنبيه", "alerts": "التنبيهات",
	"notification": "إشعار", "notifications": "الإشعارات", "reminder": "تذكير",
	"event": "حدث", "events": "الأحداث", "incident": "حادث", "incidents": "الحوادث",
	"issue": "مشكلة", "issues": "المشكلات", "problem": "مشكلة", "problems": "المشكلات",
	"error": "خطأ", "errors": "الأخطاء", "warning": "تحذير", "warnings": "التحذيرات",
	"risk": "مخاطرة", "risks": "المخاطر", "hazard": "خطر", "hazards": "المخاطر",
	"control": "ضابط", "controls": "الضوابط", "compliance": "امتثال", "governance": "حوكمة",
	"policy": "سياسة", "policies": "السياسات", "procedure": "إجراء", "procedures": "الإجراءات",
	"rule": "قاعدة", "rules": "القواعد", "standard": "معيار", "standards": "المعايير",
	"guideline": "إرشاد", "guidelines": "الإرشادات", "requirement": "متطلب", "requirements": "المتطلبات",
	"specification": "مواصفة", "specifications": "المواصفات", "criteria": "معايير",
	"objective": "هدف", "objectives": "الأهداف", "goal": "هدف", "goals": "الأهداف",
	"milestone": "مرحلة رئيسية", "milestones": "المراحل الرئيسية",
	"stage": "مرحلة", "stages": "المراحل", "phase": "مرحلة", "phases": "المراحل",
	"step": "خطوة", "steps": "الخطوات", "level": "مستوى", "levels": "المستويات",
	"version": "إصدار", "versions": "الإصدارات", "revision": "مراجعة", "revisions": "المراجعات",
	"number": "رقم", "numbers": "أرقام", "code": "رمز", "codes": "الرموز",
	"name": "اسم", "names": "أسماء", "title": "عنوان", "titles": "العناوين",
	"label": "تسمية", "labels": "التسميات", "tag": "وسم", "tags": "الوسوم",
	"type": "نوع", "types": "الأنواع", "kind": "نوع", "category": "فئة", "categories": "الفئات",
	"class": "فئة", "group": "مجموعة", "groups": "المجموعات", "set": "مجموعة",
	"collection": "مجموعة", "batch": "دفعة", "batches": "الدفعات", "series": "سلسلة",
	"sequence": "تسلسل", "serial": "مسلسل", "range": "نطاق", "ranges": "النطاقات",
	"scope": "نطاق", "scopes": "النطاقات", "area": "منطقة", "areas": "المناطق",
	"zone": "منطقة", "zones": "المناطق", "region": "منطقة", "regions": "المناطق",
	"site": "موقع", "sites": "المواقع", "location": "موقع", "locations": "المواقع",
	"address": "عنوان", "addresses": "العناوين", "place": "مكان", "places": "الأماكن",
	"city": "مدينة", "cities": "المدن", "country": "دولة", "countries": "الدول",
	"currency": "عملة", "currencies": "العملات", "amount": "مبلغ", "amounts": "المبالغ",
	"sum": "مجموع", "total": "الإجمالي", "totals": "الإجماليات", "subtotal": "المجموع الفرعي",
	"balance": "رصيد", "balances": "الأرصدة", "value": "قيمة", "values": "القيم",
	"price": "سعر", "prices": "الأسعار", "cost": "تكلفة", "costs": "التكاليف",
	"rate": "معدل", "rates": "المعدلات", "fee": "رسوم", "fees": "الرسوم",
	"charge": "رسوم", "charges": "الرسوم", "discount": "خصم", "discounts": "الخصومات",
	"tax": "ضريبة", "taxes": "الضرائب", "vat": "ض.ق.م", "duty": "رسوم جمركية",
	"fine": "غرامة", "fines": "الغرامات", "penalty": "غرامة", "penalties": "الغرامات",
	"interest": "فائدة", "profits": "أرباح", "profit": "ربح", "loss": "خسارة", "losses": "الخسائر",
	"revenue": "إيراد", "revenues": "الإيرادات", "income": "دخل", "incomes": "الدخول",
	"expense": "مصروف", "expenses": "المصروفات", "expenditure": "إنفاق",
	"payment": "دفعة", "payments": "المدفوعات", "receipt": "إيصال", "receipts": "الإيصالات",
	"invoice": "فاتورة", "invoices": "الفواتير", "bill": "فاتورة", "bills": "الفواتير",
	"order": "طلب", "orders": "الطلبات", "purchase": "شراء", "purchases": "المشتريات",
	"sale": "بيع", "sales": "المبيعات", "sell": "بيع", "buy": "شراء",
	"quotation": "عرض سعر", "quotations": "عروض الأسعار", "estimate": "تقدير", "estimates": "التقديرات",
	"budget": "ميزانية", "budgets": "الميزانيات", "forecast": "توقع", "forecasts": "التوقعات",
	"plan": "خطة", "plans": "الخطط", "planning": "تخطيط", "schedule": "جدول", "schedules": "الجداول",
	"calendar": "تقويم", "timelines": "الجداول الزمنية", "timeline": "الجدول الزمني",
	"duration": "مدة", "deadlines": "المواعيد النهائية", "deadline": "موعد نهائي",
	"date": "تاريخ", "dates": "التواريخ", "time": "وقت", "times": "الأوقات",
	"start_date": "تاريخ البدء", "end_date": "تاريخ الانتهاء", "due_date": "تاريخ الاستحقاق",
	"status": "حالة", "state": "حالة", "stage_status": "حالة المرحلة",
	"priority": "أولوية", "priorities": "الأولويات", "severity": "خطورة", "severities": "الخطورات",
	"quality": "جودة", "quantity": "كمية", "quantities": "الكميات", "qty": "كمية",
	"unit": "وحدة", "units": "وحدات", "uom": "وحدة قياس", "item": "صنف", "items": "الأصناف",
	"product": "منتج", "products": "المنتجات", "service": "خدمة", "services": "الخدمات",
	"material": "مادة", "materials": "المواد", "supply": "مستلزمات", "supplies": "المستلزمات",
	"inventory": "مخزون", "stock": "مخزون", "warehouse": "مستودع", "warehouses": "المستودعات",
	"asset": "أصل", "assets": "الأصول", "equipment": "معدات", "equipments": "المعدات",
	"machine": "آلة", "machines": "الآلات", "tool": "أداة", "tools": "الأدوات",
	"vehicle": "مركبة", "vehicles": "المركبات", "fleet": "أسطول", "property": "عقار", "properties": "العقارات",
	"building": "مبنى", "buildings": "المباني", "room": "غرفة", "rooms": "الغرف",
	"floor": "طابق", "floors": "الطوابق", "apartment": "شقة", "apartments": "الشقق",
	"land": "أرض", "plot": "قطعة أرض", "plots": "قطع الأرض", "zone": "منطقة",
	"contract": "عقد", "contracts": "العقود", "agreement": "اتفاقية", "agreements": "الاتفاقيات",
	"deal": "صفقة", "deals": "الصفقات", "transaction": "معاملة", "transactions": "المعاملات",
	"case": "قضية", "cases": "القضايا", "claim": "مطالبة", "claims": "المطالبات",
	"dispute": "نزاع", "disputes": "النزاعات", "litigation": "تقاضي", "lawsuit": "دعوى",
	"laws": "القوانين", "law": "قانون", "legal": "قانوني", "regulation": "لائحة", "regulations": "اللوائح",
	"license": "ترخيص", "licenses": "التراخيص", "permit": "تصريح", "permits": "التصاريح",
	"certificate": "شهادة", "certificates": "الشهادات", "credential": "اعتماد", "credentials": "الاعتمادات",
	"qualification": "مؤهل", "qualifications": "المؤهلات", "skill": "مهارة", "skills": "المهارات",
	"training": "تدريب", "trainings": "التدريبات", "course": "دورة", "courses": "الدورات",
	"lesson": "درس", "lessons": "الدروس", "exam": "امتحان", "exams": "الامتحانات",
	"test": "اختبار", "tests": "الاختبارات", "quiz": "اختبار", "assessment": "تقييم",
	"evaluation": "تقييم", "evaluations": "التقييمات", "rating": "تقييم", "ratings": "التقييمات",
	"score": "درجة", "scores": "الدرجات", "grade": "درجة", "grades": "الدرجات",
	"ranking": "ترتيب", "rank": "رتبة", "position": "منصب", "positions": "المناصب",
	"role": "دور", "roles": "الأدوار", "permission": "صلاحية", "permissions": "الصلاحيات",
	"access": "وصول", "privilege": "امتياز", "privileges": "الامتيازات", "right": "حق", "rights": "الحقوق",
	"security": "أمان", "privacy": "خصوصية", "confidential": "سري", "secret": "سري",
	"public": "عام", "private": "خاص", "internal": "داخلي", "external": "خارجي",
	"local": "محلي", "global": "عالمي", "international": "دولي", "national": "وطني",
	"regional": "إقليمي", "domestic": "محلي", "foreign": "أجنبي", "imported": "مستورد",
	"export": "تصدير", "import": "استيراد", "shipment": "شحنة", "shipments": "الشحنات",
	"delivery": "تسليم", "deliveries": "التسليمات", "transport": "نقل", "transportation": "نقل",
	"logistics": "لوجستيات", "shipping": "شحن", "freight": "شحن", "cargo": "بضائع",
	"package": "طرد", "packages": "الطرود", "parcel": "طرد", "parcels": "الطرود",
	"container": "حاوية", "containers": "الحاويات", "pallet": "لوح", "pallets": "الألواح",
	"weight": "وزن", "weights": "الأوزان", "dimension": "بُعد", "dimensions": "الأبعاد",
	"size": "حجم", "sizes": "الأحجام", "length": "طول", "width": "عرض", "height": "ارتفاع",
	"depth": "عمق", "area_size": "مساحة", "volume": "حجم", "capacity": "سعة", "capacities": "السعات",
	"density": "كثافة", "speed": "سرعة", "velocity": "سرعة", "power": "قوة", "energy": "طاقة",
	"consumption": "استهلاك", "usage": "استخدام", "utilization": "استخدام", "efficiency": "كفاءة",
	"performance": "أداء", "productivity": "إنتاجية", "effectiveness": "فعالية",
	"reliability": "موثوقية", "availability": "توفر", "durability": "متانة",
	"safety": "سلامة", "health": "صحة", "environment": "بيئة", "environmental": "بيئي",
	"sustainability": "استدامة", "social": "اجتماعي", "economic": "اقتصادي",
	"financial": "مالي", "fiscal": "مالي", "monetary": "نقدي", "cash": "نقدي", "cashflow": "التدفق النقدي",
	"capital": "رأس مال", "equity": "حقوق ملكية", "liability": "التزام", "liabilities": "الالتزامات",
	"asset_liability": "أصول والتزامات", "debt": "دين", "debts": "الديون", "loan": "قرض", "loans": "القروض",
	"credit": "ائتمان", "credits": "الائتمانات", "debit": "مدين", "debits": "المدينون",
	"mortgage": "رهن", "leasing": "تأجير", "lease": "إيجار", "rental": "إيجار", "rentals": "الإيجارات",
	"insurance": "تأمين", "assurance": "ضمان", "guarantee": "ضمان", "guarantees": "الضمانات",
	"warranty": "ضمان", "warranties": "الضمانات", "indemnity": "تعويض", "indemnities": "التعويضات",
	"collateral": "ضمانات عينية", "mortgage_asset": "أصل مرهون", "pledge": "رهن",
	"installment": "قسط", "installments": "الأقساط", "instalment": "قسط", "instalments": "الأقساط",
	"amortization": "استهلاك", "amortisation": "استهلاك", "depreciation": "استهلاك", "appreciation": "إعادة تقييم",
	"valuation": "تقييم", "appraisal": "تقييم", "appraisals": "التقييمات", "estimate_value": "قيمة تقديرية",
	"net": "صافي", "gross": "إجمالي", "net_amount": "المبلغ الصافي", "gross_amount": "المبلغ الإجمالي",
	"margin": "هامش", "margins": "الهوامش", "markup": "هامش ربح", "markdown": "خصم",
	"commission": "عمولة", "commissions": "العمولات", "royalty": "إتاوة", "royalties": "الإتاوات",
	"dividend": "توزيعات", "dividends": "التوزيعات", "bonus": "مكافأة", "bonuses": "المكافآت",
	"salary": "راتب", "salaries": "الرواتب", "wage": "أجر", "wages": "الأجور",
	"payroll": "رواتب", "compensation": "تعويضات", "benefit": "ميزة", "benefits": "المزايا",
	"allowance": "بدل", "allowances": "البدلات", "deduction": "خصم", "deductions": "الخصومات",
	"overtime": "عمل إضافي", "overtime_hours": "ساعات إضافية", "holiday": "عطلة", "holidays": "العطل",
	"leave": "إجازة", "leaves": "الإجازات", "vacation": "إجازة", "absence": "غياب", "absences": "الغيابات",
	"attendance": "حضور", "shift": "وردية", "shifts": "الورديات", "roster": "جدول", "schedule": "جدول",
	"resignation": "استقالة", "termination": "إنهاء خدمة", "retirement": "تقاعد",
	"recruitment": "توظيف", "hiring": "توظيف", "onboarding": "تهيئة", "offboarding": "إنهاء خدمة",
	"cv": "سيرة ذاتية", "resume": "سيرة ذاتية", "interview": "مقابلة", "interviews": "المقابلات",
	# nouns — tech / system
	"system": "نظام", "systems": "الأنظمة", "application": "تطبيق", "applications": "التطبيقات",
	"app": "تطبيق", "apps": "التطبيقات", "module": "وحدة", "modules": "الوحدات",
	"feature": "ميزة", "features": "الميزات", "function": "وظيفة", "functions": "الوظائف",
	"method": "طريقة", "methods": "الطرق", "approach": "نهج", "approaches": "النهج",
	"algorithm": "خوارزمية", "model": "نموذج", "models": "النماذج", "framework": "إطار عمل",
	"platform": "منصة", "platforms": "المنصات", "tool": "أداة", "utility": "أداة مساعدة",
	"interface": "واجهة", "ui": "واجهة المستخدم", "ux": "تجربة المستخدم", "screen": "شاشة",
	"screens": "الشاشات", "page": "صفحة", "pages": "الصفحات", "window": "نافذة", "windows": "النوافذ",
	"tab": "علامة تبويب", "tabs": "علامات التبويب", "menu": "قائمة", "menus": "القوائم",
	"button": "زر", "buttons": "الأزرار", "icon": "أيقونة", "icons": "الأيقونات",
	"field": "حقل", "fields": "الحقول", "column": "عمود", "columns": "الأعمدة",
	"row": "صف", "rows": "الصفوف", "cell": "خلية", "cells": "الخلايا",
	"database": "قاعدة بيانات", "db": "قاعدة بيانات", "table": "جدول", "schema": "مخطط",
	"query": "استعلام", "queries": "الاستعلامات", "view": "عرض", "views": "العروض",
	"filter": "تصفية", "sort": "فرز", "sorts": "الفرز", "order": "ترتيب",
	"search": "بحث", "index": "فهرس", "indexes": "الفهارس", "key": "مفتاح", "keys": "المفاتيح",
	"token": "رمز", "tokens": "الرموز", "session": "جلسة", "sessions": "الجلسات",
	"login": "تسجيل الدخول", "logout": "تسجيل الخروج", "signin": "تسجيل الدخول", "signout": "تسجيل الخروج",
	"password": "كلمة مرور", "username": "اسم مستخدم", "email": "بريد إلكتروني", "phone": "هاتف",
	"mobile": "جوال", "fax": "فاكس", "website": "موقع إلكتروني", "url": "رابط",
	"link": "رابط", "links": "الروابط", "image": "صورة", "images": "الصور",
	"photo": "صورة", "photos": "الصور", "picture": "صورة", "video": "فيديو", "videos": "مقاطع فيديو",
	"audio": "صوت", "file_attachment": "مرفق", "attachment": "مرفق", "attachments": "المرفقات",
	"folder": "مجلد", "folders": "المجلدات", "directory": "دليل", "path": "مسار",
	"backup": "نسخة احتياطية", "backups": "النسخ الاحتياطية", "restore_point": "نقطة استعادة",
	"server": "خادم", "servers": "الخوادم", "host": "مضيف", "hosts": "المضيفون",
	"client": "عميل", "browser": "متصفح", "desktop": "سطح مكتب", "mobile_app": "تطبيق جوال",
	"api": "واجهة برمجة", "apis": "واجهات برمجة التطبيقات", "endpoint": "نقطة نهاية",
	"request": "طلب", "requests": "الطلبات", "response": "استجابة", "responses": "الاستجابات",
	"payload": "حمولة", "header": "ترويسة", "headers": "الترويسات", "body": "نص",
	"parameter": "معامل", "parameters": "المعاملات", "argument": "وسيط", "arguments": "الوسائط",
	"variable": "متغير", "variables": "المتغيرات", "constant": "ثابت", "constants": "الثوابت",
	"config": "إعداد", "configuration": "تهيئة", "settings": "إعدادات", "preferences": "التفضيلات",
	"options": "خيارات", "option": "خيار", "default": "افتراضي", "defaults": "الافتراضيات",
	"custom": "مخصص", "customized": "مخصص", "standard": "قياسي", "standardized": "موحّد",
	"profile": "ملف", "profiles": "الملفات", "account": "حساب", "accounts": "الحسابات",
	"profile_account": "ملف حساب", "wallet": "محفظة", "wallets": "المحافظ",
	"card": "بطاقة", "cards": "البطاقات", "iban": "آيبان", "swift": "سويفت",
	"bank": "بنك", "banks": "البنوك", "banking": "خدمات مصرفية", "branch_bank": "فرع بنك",
	"atm": "صراف آلي", "pos": "نقطة بيع", "terminal": "طرفية", "terminals": "الطرفيات",
	"device": "جهاز", "devices": "الأجهزة", "printer": "طابعة", "printers": "الطابعات",
	"scanner": "ماسح", "scanners": "الماسحات", "barcode": "باركود", "qrcode": "رمز QR",
	"rfid": "RFID", "nfc": "NFC", "sensor": "حساس", "sensors": "الحساسات",
	"gateway": "بوابة", "gateways": "البوابات", "router": "موجه", "firewall": "جدار حماية",
	"network": "شبكة", "networks": "الشبكات", "internet": "إنترنت", "intranet": "إنترانت",
	"cloud": "سحابة", "onpremise": "محلي", "saas": "SaaS", "paas": "PaaS", "iaas": "IaaS",
	"version_control": "إدارة الإصدارات", "deployment": "نشر", "deployments": "عمليات النشر",
	"release": "إصدار", "releases": "الإصدارات", "build": "بناء", "builds": "عمليات البناء",
	"environment": "بيئة", "environments": "البيئات", "development": "تطوير", "production": "إنتاج",
	"staging": "تجهيز", "testing": "اختبار", "quality_assurance": "ضمان الجودة",
	"bug": "خطأ برمجي", "bugs": "الأخطاء البرمجية", "defect": "عيب", "defects": "العيوب",
	"issue_ticket": "تذكرة مشكلة", "ticket": "تذكرة", "tickets": "التذاكر",
	"support": "دعم", "help": "مساعدة", "guide": "دليل", "tutorial": "دليل تعليمي",
	"documentation": "توثيق", "docs": "المستندات", "manual": "دليل", "handbook": "دليل",
	"faq": "أسئلة شائعة", "glossary": "مسرد", "dictionary": "قاموس", "thesaurus": "مرادفات",
	"translation": "ترجمة", "translations": "الترجمات", "localization": "تعريب", "localisation": "تعريب",
	"arabic": "العربية", "english": "الإنجليزية", "language": "لغة", "languages": "اللغات",
	"bilingual": "ثنائي اللغة", "multilingual": "متعدد اللغات", "rtl": "من اليمين لليسار", "ltr": "من اليسار لليمين",
	# nouns — finance / accounting specifics
	"journal": "قيد يومية", "journals": "القيود اليومية", "ledger": "دفتر أستاذ", "ledgers": "دفاتر الأستاذ",
	"trial_balance": "ميزان المراجعة", "balance_sheet": "ميزانية عمومية", "income_statement": "قائمة الدخل",
	"cash_flow": "التدفق النقدي", "cashflows": "التدفقات النقدية", "profit_loss": "الأرباح والخسائر",
	"general_ledger": "دفتر الأستاذ العام", "gl": "الأستاذ العام", "ap": "ذمم دائنة", "ar_ledger": "ذمم مدينة",
	"receivable": "مستحق", "receivables": "الذمم المدينة", "payable": "دائن", "payables": "الذمم الدائنة",
	"aging": "أعمار الذمم", "reconciliation": "تسوية", "reconciliations": "التسويات",
	"variance": "انحراف", "variances": "الانحرافات", "deviation": "انحراف", "deviations": "الانحرافات",
	"allocation": "تخصيص", "allocations": "التخصيصات", "distribution": "توزيع", "distributions": "التوزيعات",
	"accrual": "استحقاق", "accruals": "المستحقات", "deferral": "ترحيل", "deferrals": "المؤجلات",
	"provision": "مخصص", "provisions": "المخصصات", "reserve": "احتياطي", "reserves": "الاحتياطيات",
	"fund": "صندوق", "funds": "الصناديق", "pool": "مجمع", "pools": "المجمعات",
	"grant": "منحة", "grants": "المنح", "subsidy": "إعانة", "subsidies": "الإعانات",
	"donation": "تبرع", "donations": "التبرعات", "sponsorship": "رعاية", "sponsorships": "الرعايات",
	"investment": "استثمار", "investments": "الاستثمارات", "portfolio": "محفظة", "portfolios": "المحافظ",
	"share": "سهم", "shares": "الأسهم", "stock": "سهم", "stocks": "الأسهم",
	"bond": "سند", "bonds": "السندات", "security": "ورقة مالية", "securities": "الأوراق المالية",
	"derivative": "مشتق", "derivatives": "المشتقات", "future": "عقود آجلة", "futures": "العقود الآجلة",
	"option": "خيار", "options_contract": "عقد خيار", "swap": "مقايضة", "swaps": "المقايضات",
	"hedge": "تحوط", "hedging": "التحوط", "exposure": "تعرض", "exposures": "التعرضات",
	"risk_management": "إدارة المخاطر", "compliance_officer": "مسؤول امتثال",
	"aml": "مكافحة غسل الأموال", "kyc": "اعرف عميلك", "kyb": "اعرف أعمالك",
	"sanction": "عقوبة", "sanctions": "العقوبات", "pep": "شخص بارز", "peps": "الأشخاص البارزون",
	"fraud": "احتيال", "frauds": "عمليات الاحتيال", "corruption": "فساد", "bribery": "رشوة",
	"audit_trail": "مسار تدقيق", "evidence": "دليل", "evidences": "الأدلة", "proof": "إثبات",
	"attestation": "إقرار", "certification": "اعتماد", "accreditation": "اعتماد",
	"accreditation_body": "جهة اعتماد", "iso": "ISO", "standard_body": "جهة معيارية",
	# nouns — PM / construction / engineering
	"contractor_main": "المقاول الرئيسي", "main_contractor": "المقاول الرئيسي",
	"subcontract": "مقاولة باطنة", "subcontracts": "المقاولات الباطنة",
	"work_order": "أمر عمل", "work_orders": "أوامر العمل", "purchase_order": "أمر شراء",
	"sales_order": "أمر بيع", "service_order": "أمر خدمة", "job_order": "أمر عمل",
	"delivery_order": "أمر تسليم", "goods_receipt": "إذن استلام", "grn": "إذن استلام",
	"material_request": "طلب مواد", "mrp": "تخطيط متطلبات المواد", "bom": "قائمة مواد",
	"bill_of_materials": "قائمة المواد", "bill_of_quantities": "جدول الكميات",
	"boq": "جدول الكميات", "wbs": "هيكل تجزئة العمل", "cbs": "هيكل تجزئة التكلفة",
	"rfi": "طلب معلومات", "rfis": "طلبات المعلومات", "submittal": "اعتماد", "submittals": "الاعتمادات",
	"transmittal": "إحالة", "transmittals": "الإحالات", "drawing": "رسم", "drawings": "الرسومات",
	"blueprint": "مخطط", "blueprints": "المخططات", "plan": "مخطط", "plans": "المخططات",
	"specification_book": "كتاب المواصفات", "specs": "المواصفات", "technical_spec": "مواصفة فنية",
	"site": "موقع", "site_engineer": "مهندس موقع", "site_supervisor": "مشرف موقع",
	"foreman": "رئيس عمال", "foremen": "رؤساء العمال", "crew": "طاقم", "crews": "الطواقم",
	"shift_supervisor": "مشرف وردية", "safety_officer": "مسؤول سلامة", "quality_officer": "مسؤول جودة",
	"qa": "ضمان الجودة", "qc": "مراقبة الجودة", "qhse": "الجودة والسلامة والبيئة",
	"hse": "السلامة والبيئة", "ehs": "البيئة والصحة والسلامة", "osha": "OSHA",
	"incident_report": "تقرير حادث", "accident": "حادث", "accidents": "الحوادث",
	"near_miss": "شبه حادث", "near_misses": "شبه الحوادث", "injury": "إصابة", "injuries": "الإصابات",
	"hazardous": "خطير", "dangerous": "خطير", "critical": "حرج", "crucial": "حاسم",
	"urgent": "عاجل", "emergency": "طوارئ", "priority_level": "مستوى الأولوية",
	"on_time": "في الوقت المحدد", "on_schedule": "حسب الجدول", "ahead": "متقدم",
	"behind": "متأخر", "delayed_start": "بدء متأخر", "early_finish": "إنهاء مبكر",
	"float": "وقت مرن", "critical_path": "المسار الحرج", "baseline": "خط أساس",
	"variance_analysis": "تحليل الانحرافات", "earned_value": "القيمة المكتسبة",
	"evm": "إدارة القيمة المكتسبة", "cpi": "مؤشر تكلفة", "spi": "مؤشر جدول",
	"percent_complete": "نسبة الإنجاز", "completion": "إنجاز", "progress": "تقدم",
	"remaining": "متبقٍ", "remaining_work": "العمل المتبقي", "pending": "معلق",
	"backlog": "متراكم", "pipeline": "خط أنابيب", "funnel": "قمع",
	"lead": "عميل محتمل", "leads": "العملاء المحتملون", "prospect": "عميل محتمل",
	"opportunity": "فرصة", "opportunities": "الفرص", "deal_stage": "مرحلة الصفقة",
	"pipeline_stage": "مرحلة خط الأنابيب", "conversion": "تحويل", "conversions": "التحويلات",
	"win": "فوز", "won": "فائز", "loss_reason": "سبب الخسارة", "churn": "تسرب",
	"retention": "احتفاظ", "loyalty": "ولاء", "satisfaction": "رضا", "nps": "صافي نقاط الترويج",
	"csat": "رضا العملاء", "feedback": "ملاحظات", "reviews": "المراجعات",
	"rating_score": "درجة التقييم", "testimonial": "شهادة", "referral": "إحالة",
	"onboarding_process": "عملية التهيئة", "offboarding_process": "عملية الإنهاء",
	"kpi": "مؤشر أداء", "kpis": "مؤشرات الأداء", "metric": "مقياس", "metrics": "المقاييس",
	"benchmark": "معيار مرجعي", "benchmarks": "المعايير المرجعية", "target": "هدف",
	"targets": "الأهداف", "threshold": "عتبة", "thresholds": "العتبات",
	"tolerance": "تسامح", "tolerances": "التسامحات", "deviation_tolerance": "تسامح الانحراف",
	"sla": "اتفاقية مستوى الخدمة", "slas": "اتفاقيات مستوى الخدمة",
	"ola": "اتفاقية مستوى التشغيل", "olas": "اتفاقيات مستوى التشغيل",
	"uptime": "وقت التشغيل", "downtime": "وقت التوقف", "mttr": "متوسط وقت الإصلاح",
	"mtbf": "متوسط الوقت بين الأعطال", "incident_response": "الاستجابة للحوادث",
	# adjectives / states
	"active": "نشط", "inactive": "غير نشط", "enabled_state": "مفعّل", "disabled_state": "معطّل",
	"pending_state": "معلق", "draft": "مسودة", "drafts": "المسودات",
	"submitted_state": "مُرسل", "approved_state": "معتمد", "rejected_state": "مرفوض",
	"cancelled_state": "ملغى", "closed_state": "مغلق", "open_state": "مفتوح",
	"completed_state": "مكتمل", "in_progress": "قيد التنفيذ", "in_transit": "قيد النقل",
	"delivered": "تم التسليم", "shipped": "تم الشحن", "received_state": "مستلم",
	"paid_state": "مدفوع", "unpaid": "غير مدفوع", "partial": "جزئي", "partially": "جزئياً",
	"full": "كامل", "fully": "بالكامل", "total_amount": "المبلغ الإجمالي",
	"overdue": "متأخر", "overdues": "المتأخرات", "due": "مستحق", "upcoming": "قادم",
	"past_due": "متجاوز الاستحقاق", "current": "حالي", "previous": "سابق", "next": "التالي",
	"latest": "الأحدث", "recent": "حديث", "old": "قديم", "new": "جديد", "newest": "الأحدث",
	"first": "أول", "last": "أخير", "final": "نهائي", "initial": "أولي",
	"primary": "أساسي", "secondary": "ثانوي", "tertiary": "ثالث", "main": "رئيسي",
	"major": "رئيسي", "minor": "ثانوي", "majority": "أغلبية", "minority": "أقلية",
	"high": "عالي", "medium": "متوسط", "low": "منخفض", "critical_level": "حرج",
	"severe": "شديد", "moderate": "معتدل", "minor_level": "طفيف", "major_level": "كبير",
	"positive": "إيجابي", "negative": "سلبي", "neutral": "محايد", "mixed": "مختلط",
	"good": "جيد", "bad": "سيئ", "excellent": "ممتاز", "poor": "ضعيف",
	"best": "أفضل", "worst": "أسوأ", "better": "أفضل", "worse": "أسوأ",
	"more": "أكثر", "less": "أقل", "most": "معظم", "least": "أقل", "many": "كثير",
	"much": "كثير", "few": "قليل", "several": "عدة", "multiple": "متعدد",
	"single": "مفرد", "double": "مزدوج", "triple": "ثلاثي", "quadruple": "رباعي",
	"optional": "اختياري", "required": "مطلوب", "mandatory_field": "حقل إلزامي",
	"conditional": "مشروط", "unconditional": "غير مشروط", "absolute": "مطلق",
	"relative": "نسبي", "exact": "دقيق", "precise": "دقيق", "approximate": "تقريبي",
	"estimated_value": "تقديري", "actual": "فعلي", "actual_value": "فعلي",
	"planned": "مخطط", "scheduled_value": "مجدول", "forecasted": "متوقع",
	"projected": "متوقع", "expected": "متوقع", "unexpected": "غير متوقع",
	"possible": "ممكن", "impossible": "مستحيل", "likely": "محتمل", "unlikely": "غير محتمل",
	"certain": "مؤكد", "uncertain": "غير مؤكد", "definite": "مؤكد", "indefinite": "غير محدد",
	"known": "معروف", "unknown": "غير معروف", "identified": "محدد", "unidentified": "غير محدد",
	"valid": "صالح", "invalid": "غير صالح", "correct": "صحيح", "incorrect": "غير صحيح",
	"true": "صحيح", "false": "خطأ", "null": "فارغ", "empty": "فارغ", "blank": "فارغ",
	"missing": "مفقود", "absent": "غائب", "present": "حاضر", "available": "متاح",
	"unavailable": "غير متاح", "accessible": "متاح", "inaccessible": "غير متاح",
	"visible": "مرئي", "invisible": "غير مرئي", "hidden": "مخفي", "shown": "معروض",
	"displayed": "معروض", "printed_out": "مطبوع", "exported_file": "مصدّر",
	"editable": "قابل للتعديل", "read_only": "للقراءة فقط", "locked_field": "مقفل",
	"deprecated": "مهمل", "obsolete": "قديم", "legacy": "قديم", "modern": "حديث",
	"advanced": "متقدم", "basic": "أساسي", "simple": "بسيط", "complex": "معقد",
	"easy": "سهل", "difficult": "صعب", "hard": "صعب", "complicated": "معقد",
	"straightforward": "مباشر", "direct": "مباشر", "indirect": "غير مباشر",
	"manual": "يدوي", "automatic": "تلقائي", "automated": "آلي", "semi_auto": "شبه آلي",
	"real_time": "لحظي", "offline": "غير متصل", "online": "متصل", "remote": "عن بعد",
	"local_only": "محلي فقط", "synchronized": "متزامن", "sync": "مزامنة",
	"async": "غير متزامن", "queued": "في قائمة الانتظار", "processing": "قيد المعالجة",
	"pending_review": "قيد المراجعة", "under_review": "قيد المراجعة",
	"awaiting": "بانتظار", "waiting": "بانتظار", "hold": "معلق", "on_hold": "معلّق",
	"released": "محرر", "cleared": "مسوّى", "settled_state": "مسوّى",
	"reconciled_state": "مسوّى", "matched": "مطابق", "unmatched": "غير مطابق",
	"duplicate": "مكرر", "duplicates": "المكررون", "unique": "فريد", "uniques": "الفريدة",
	"similar": "مشابه", "identical": "مطابق", "different_state": "مختلف",
	"equivalent": "معادل", "comparable": "قابل للمقارنة", "incomparable": "غير قابل للمقارنة",
	"compatible": "متوافق", "incompatible": "غير متوافق", "supported": "مدعوم",
	"unsupported": "غير مدعوم", "recommended": "موصى به", "suggested": "مقترح",
	"preferred": "مفضل", "default_selected": "افتراضي", "customized_option": "مخصص",
	# e-invoicing / sector terms
	"invoicing": "فوترة", "e-invoicing": "الفوترة الإلكترونية", "einvoicing": "الفوترة الإلكترونية",
	"e-invoice": "الفاتورة الإلكترونية", "einvoice": "الفاتورة الإلكترونية",
	"credit_note": "إشعار دائن", "debit_note": "إشعار مدين", "simplified_invoice": "فاتورة مبسطة",
	"tax_invoice": "فاتورة ضريبية", "standard_invoice": "فاتورة قياسية",
	"peppol": "PEPPOL", "ubl": "UBL", "cii": "CII", "qr_code": "رمز QR",
	"qr": "QR", "cryptographic_stamp": "الختم التشفيري", "hash": "بصمة",
	"uuid": "UUID", "icv": "ICV", "previous_hash": "البصمة السابقة",
	"submission": "تقديم", "submissions": "التقديمات", "clearance": "اعتماد",
	"clearance_status": "حالة الاعتماد", "reporting": "إبلاغ", "report": "تقرير",
	"vat_return": "إقرار ضريبة القيمة المضافة", "tax_return": "الإقرار الضريبي",
	"withholding": "استقطاع", "withholding_tax": "ضريبة استقطاع", "wht": "ضريبة استقطاع",
	"transfer_pricing": "تسعير التحويل", "thin_cap": "التمويل الرقيق", "capital_adequacy": "كفاية رأس المال",
	"basel": "بازل", "ifrs9": "IFRS 9", "impairment": "انخفاض قيمة", "provisioning": "مخصصات",
	"stage_1": "المرحلة 1", "stage_2": "المرحلة 2", "stage_3": "المرحلة 3",
	"default_probability": "احتمالية التعثر", "pd": "PD", "lgd": "LGD", "ead": "EAD",
	"expected_loss": "الخسارة المتوقعة", "el": "EL", "ul": "UL",
	"scorecard": "بطاقة تقييم", "scorecards": "بطاقات التقييم", "behavioral": "سلوكي",
	"bureau": "مكتب ائتماني", "bureau_score": "درجة المكتب الائتماني",
	"debt_burden": "عبء الدين", "dbr": "DBR", "ltr": "نسبة القسط إلى الدخل",
	"collateral_coverage": "تغطية الضمانات", "ltv": "نسبة القرض إلى القيمة",
	"cltv": "نسبة القروض الإجمالية إلى القيمة", "dscr": "نسبة تغطية خدمة الدين",
	"origination": "منشأ", "underwriting": "اكتتاب", "servicing": "خدمة",
	"collection": "تحصيل", "recovery": "استرداد", "restructuring": "إعادة هيكلة",
	"write_off": "شطب", "writeoff": "شطب", "npa": "أصل غير منتج", "npls": "أصول غير منتجة",
	"par": "نسبة كفاية رأس المال", "cet1": "CET1", "tier1": "الشريحة الأولى",
	"tier2": "الشريحة الثانية", "tier3": "الشريحة الثالثة", "rwa": "الأصول المرجحة بالمخاطر",
	"capital_ratio": "نسبة رأس المال", "leverage_ratio": "نسبة الرافعة",
	"liquidity_ratio": "نسبة السيولة", "nsfr": "NSFR", "lcr": "LCR",
	"stress_test": "اختبار الضغط", "stress_testing": "اختبارات الضغط",
	"scenario_analysis": "تحليل السيناريوهات", "sensitivity": "حساسية", "elasticity": "مرونة",
	"forecasting": "تنبؤ", "backtesting": "اختبار رجعي", "validation": "التحقق",
	"model_risk": "مخاطر النماذج", "challenger": "نموذج منافس", "champion": "نموذج أساسي",
	"feature_importance": "أهمية المتغيرات", "shap": "SHAP", "explainability": "قابلية التفسير",
	"fair_lending": "الإقراض العادل", "bias": "انحياز", "drift": "انحراف", "concept_drift": "انحراف مفاهيمي",
	"data_quality": "جودة البيانات", "data_lineage": "نسب البيانات", "data_dictionary": "قاموس البيانات",
	"master_data": "البيانات الرئيسية", "reference_data": "البيانات المرجعية",
	"golden_record": "السجل الذهبي", "survivorship": "البقاء", "merge_rule": "قاعدة الدمج",
	"deduplication": "إزالة التكرار", "matching": "مطابقة", "probabilistic": "احتمالي",
	"deterministic": "حتمي", "entity_resolution": "حل الكيانات", "graph": "رسم بياني",
	"knowledge_graph": "رسم المعرفة", "ontology": "أنطولوجيا", "taxonomy": "تصنيف",
	"metadata": "بيانات وصفية", "catalog": "كتالوج", "lineage_graph": "رسم النسب",
	"semantic_layer": "الطبقة الدلالية", "metric_layer": "طبقة المقاييس",
	"olap": "OLAP", "oltp": "OLTP", "elt": "ELT", "etl": "ETL",
	"data_warehouse": "مستودع بيانات", "data_lake": "بحيرة بيانات", "lakehouse": "بيت البحيرات",
	"streaming": "تدفق", "batch_processing": "معالجة دفعية", "micro_batch": "دفعة مصغرة",
	"event_driven": "موجه بالأحداث", "pub_sub": "نشر/اشتراك", "message_queue": "قائمة رسائل",
	"dead_letter": "رسالة ميتة", "retry_policy": "سياسة إعادة المحاولة",
	"circuit_breaker": "قاطع الدائرة", "bulkhead": "حاجز", "throttle": "خنق",
	"rate_limit": "حد المعدل", "quota": "حصة", "quotas": "الحصص",
	"capacity_planning": "تخطيط السعة", "autoscaling": "تحجيم تلقائي",
	"load_balancer": "موازن حمل", "cdn": "شبكة توصيل محتوى", "edge": "حافة",
	"latency": "زمن استجابة", "throughput": "إنتاجية", "bandwidth": "نطاق ترددي",
	"packet_loss": "فقد حزم", "jitter": "تذبذب", "availability_zone": "منطقة توافر",
	"disaster_recovery": "التعافي من الكوارث", "dr_plan": "خطة تعافٍ", "rpo": "RPO", "rto": "RTO",
	"failover": "تحول احتياطي", "redundancy": "تكرار", "replication": "نسخ",
	"backup_policy": "سياسة النسخ الاحتياطي", "retention_policy": "سياسة الاحتفاظ",
	"encryption": "تشفير", "decryption": "فك تشفير", "cipher": "شيفرة", "tls": "TLS",
	"certificate_authority": "جهة إصدار الشهادات", "pki": "بنية تحتية للمفاتيح",
	"key_management": "إدارة المفاتيح", "kms": "خدمة إدارة المفاتيح", "hsm": "وحدة تشفير آمنة",
	"secret_management": "إدارة الأسرار", "vault": "خزنة", "secrets": "الأسرار",
	"rotation": "تدوير", "credential_rotation": "تدوير بيانات الاعتماد",
	"access_control": "التحكم في الوصول", "iam": "إدارة الهوية والوصول", "rbac": "صلاحيات قائمة على الأدوار",
	"abac": "صلاحيات قائمة على السمات", "acl": "قائمة تحكم بالوصول", "policy_engine": "محرك السياسات",
	"zero_trust": "انعدام الثقة", "mfa": "مصادقة متعددة العوامل", "2fa": "مصادقة ثنائية",
	"biometric": "قياسات حيوية", "biometrics": "القياسات الحيوية", "otp": "كلمة مرور لمرة واحدة",
	"totp": "كلمة مرور زمنية", "hotp": "كلمة مرور عدّاد", "webauthn": "WebAuthn",
	"sso": "تسجيل دخول موحد", "saml": "SAML", "oauth2": "OAuth 2", "oidc": "OIDC",
	"jwt": "JWT", "bearer": "حامل", "basic_auth": "مصادقة أساسية", "digest_auth": "مصادقة ملخصة",
	"session_timeout": "مهلة الجلسة", "idle_timeout": "مهلة الخمول", "remember_me": "تذكرني",
	"account_lockout": "قفل الحساب", "password_policy": "سياسة كلمة المرور",
	"complexity": "تعقيد", "entropy": "إنتروبيا", "salt": "ملح", "pepper": "فلفل",
	"hashing": "تجزئة", "bcrypt": "bcrypt", "argon2": "Argon2", "pbkdf2": "PBKDF2",
	"masking": "إخفاء", "redaction": "تنقيح", "anonymization": "إخفاء الهوية",
	"pseudonymization": "إخفاء الهوية جزئياً", "tokenization": "ترميز", "tokenize": "ترميز",
	"gdpr": "GDPR", "ccpa": "CCPA", "hipaa": "HIPAA", "pci_dss": "PCI DSS",
	"sox": "SOX", "glba": "GLBA", "fisma": "FISMA", "nist": "NIST", "cis": "CIS",
	"iso27001": "ISO 27001", "iso27002": "ISO 27002", "iso9001": "ISO 9001",
	"iso14001": "ISO 14001", "iso45001": "ISO 45001", "iso20000": "ISO 20000",
	"iso22301": "ISO 22301", "iso37001": "ISO 37001", "iso31000": "ISO 31000",
	"iso50001": "ISO 50001", "iso22000": "ISO 22000", "iso13485": "ISO 13485",
	"iso17025": "ISO 17025", "iso3834": "ISO 3834", "iso3834_2": "ISO 3834-2",
	"asme": "ASME", "aws": "AWS", "api_aws": "API AWS", "welding": "لحام",
	"welding_procedure": "إجراء لحام", "wps": "WPS", "pqr": "PQR", "wpqr": "WPQR",
	"ncr": "عدم مطابقة", "ncrs": "عدم المطابقات", "car": "إجراء تصحيحي", "cars": "الإجراءات التصحيحية",
	"capa": "إجراء تصحيحي ووقائي", "8d": "منهجية 8D", "five_why": "خمسة لماذا",
	"fishbone": "هيكل العظمة السمكية", "pareto": "باراتو", "histogram": "مدرج تكراري",
	"control_chart": "مخطط ضبط", "spc": "الضبط الإحصائي للعمليات",
	"gauge_rr": "Gage R&R", "msa": "تحليل أنظمة القياس", "calibration": "معايرة",
	"calibrations": "المعايرات", "traceability": "قابلية التتبع", "certificate_calibration": "شهادة معايرة",
	"measurement": "قياس", "measurements": "القياسات", "tolerance_range": "نطاق التسامح",
	"spec_limit": "حد المواصفة", "control_limit": "حد الضبط", "usl": "الحد الأعلى", "lsl": "الحد الأدنى",
	"cpk": "Cpk", "ppk": "Ppk", "process_capability": "قدرة العملية",
	"oee": "الفعالية الكلية للمعدات", "takt": "تاكت", "cycle_time": "زمن الدورة",
	"setup_time": "زمن الإعداد", "lead_time": "زمن التوريد", "throughput_rate": "معدل الإنتاجية",
	"yield_rate": "معدل العائد", "first_pass_yield": "العائد من أول مرة", "fpy": "FPY",
	"scrap_rate": "معدل الخردة", "rework_rate": "معدل إعادة العمل", "defect_rate": "معدل العيوب",
	"ppm": "أجزاء في المليون", "dpmo": "عيوب في المليون فرصة", "sigma_level": "مستوى سيجما",
	"six_sigma": "Six Sigma", "lean": "لين", "kaizen": "كاizen", "5s": "5S",
	"tpm": "الصيانة الإنتاجية الشاملة", "rcm": "الصيانة الموثوقة", "cbm": "الصيانة على الحالة",
	"pm_schedule": "جدول الصيانة الوقائية", "cmms": "نظام إدارة الصيانة",
	"work_request": "طلب عمل", "work_requests": "طلبات العمل", "wo": "أمر عمل",
	"technician": "فني", "technicians": "الفنيون", "engineer": "مهندس", "engineers": "المهندسون",
	"mechanic": "ميكانيكي", "electrician": "كهربائي", "plumber": "سباك", "welder": "لحام",
	"inspector": "مفتش", "inspectors": "المفتشون", "auditor": "مدقق", "auditors": "المدققون",
	"consultant_engineer": "مهندس استشاري", "project_engineer": "مهندس مشروع",
	"design_engineer": "مهندس تصميم", "process_engineer": "مهندس عمليات",
	"quality_engineer": "مهندس جودة", "safety_engineer": "مهندس سلامة",
	"structural_engineer": "مهندس إنشائي", "civil_engineer": "مهندس مدني",
	"mechanical_engineer": "مهندس ميكانيكي", "electrical_engineer": "مهندس كهربائي",
	"chemical_engineer": "مهندس كيميائي", "industrial_engineer": "مهندس صناعي",
	"software_engineer": "مهندس برمجيات", "data_engineer": "مهندس بيانات",
	"devops_engineer": "مهندس DevOps", "security_engineer": "مهندس أمن",
	"network_engineer": "مهندس شبكات", "systems_engineer": "مهندس أنظمة",
	"test_engineer": "مهندس اختبار", "qa_engineer": "مهندس ضمان جودة",
	"product_manager": "مدير منتج", "product_owner": "مالك منتج",
	"scrum_master": "ماستر سكروم", "agile_coach": "مدرب أجايل",
	"business_analyst": "محلل أعمال", "systems_analyst": "محلل أنظمة",
	"data_analyst": "محلل بيانات", "data_scientist": "عالم بيانات",
	"ml_engineer": "مهندس تعلم آلي", "ai_engineer": "مهندس ذكاء اصطناعي",
	"prompt_engineer": "مهندس أوامر", "solution_architect": "مهندس حلول",
	"enterprise_architect": "مهندس معماري مؤسسي", "technical_architect": "مهندس معماري تقني",
	"infrastructure_engineer": "مهندس بنية تحتية", "cloud_engineer": "مهندس سحابة",
	"database_administrator": "مسؤول قاعدة بيانات", "dba": "DBA",
	"sysadmin": "مسؤول أنظمة", "it_support": "دعم تقني", "helpdesk": "مكتب مساعدة",
	"service_desk": "مكتب خدمة", "noc": "مركز عمليات الشبكة", "soc": "مركز عمليات الأمن",
	"cert": "شهادة", "certification": "اعتماد", "accreditation": "اعتماد",
	"license_number": "رقم ترخيص", "registration_number": "رقم تسجيل",
	"tax_number": "الرقم الضريبي", "vat_number": "الرقم الضريبي", "cr_number": "السجل التجاري",
	"establishment_date": "تاريخ التأسيس", "incorporation_date": "تاريخ التأسيس",
	"fiscal_year": "السنة المالية", "fy": "السنة المالية", "quarter": "ربع سنة",
	"q1": "الربع الأول", "q2": "الربع الثاني", "q3": "الربع الثالث", "q4": "الربع الرابع",
	"month": "شهر", "months": "الأشهر", "week": "أسبوع", "weeks": "الأسابيع",
	"day": "يوم", "days": "الأيام", "hour": "ساعة", "hours": "الساعات",
	"minute": "دقيقة", "minutes": "الدقائق", "second": "ثانية", "seconds": "الثواني",
	"year": "سنة", "years": "السنوات", "decade": "عقد", "decades": "عقود",
	"century": "قرن", "centuries": "قرون", "millennium": "ألفية",
	"period": "فترة", "periods": "الفترات", "interval": "فاصل", "intervals": "الفواصل",
	"frequency": "تكرار", "frequencies": "التكرارات", "recurrence": "تكرار",
	"recurring": "متكرر", "one_time": "لمرة واحدة", "once_off": "لمرة واحدة",
	"subscription": "اشتراك", "subscriptions": "الاشتراكات", "membership": "عضوية",
	"memberships": "العضويات", "plan_tier": "مستوى الخطة", "tier": "مستوى",
	"pricing": "تسعير", "price_list": "قائمة أسعار", "discount_rate": "معدل الخصم",
	"markup_rate": "معدل الهامش", "margin_rate": "معدل الهامش", "tax_rate": "معدل الضريبة",
	"interest_rate": "معدل الفائدة", "exchange_rate": "سعر الصرف", "fx_rate": "سعر الصرف",
	"inflation_rate": "معدل التضخم", "unemployment_rate": "معدل البطالة",
	"growth_rate": "معدل النمو", "decline_rate": "معدل الانخفاض", "default_rate": "معدل التعثر",
	"delinquency_rate": "معدل التأخر", "cure_rate": "معدل المعالجة", "roll_rate": "معدل الترحيل",
	"migration_rate": "معدل الترحيل", "vintage": "فئة عمرية", "vintages": "الفئات العمرية",
	"seasonality": "موسمية", "seasonal": "موسمي", "trend": "اتجاه", "trends": "الاتجاهات",
	"cycle": "دورة", "cycles": "الدورات", "pattern": "نمط", "patterns": "الأنماط",
	"anomaly": "شذوذ", "anomalies": "الشذوذات", "outlier": "قيمة شاذة", "outliers": "القيم الشاذة",
	"deviation_alert": "تنبيه انحراف", "threshold_alert": "تنبيه عتبة",
	"escalation": "تصعيد", "escalations": "التصعيدات", "escalate": "تصعيد",
	"deescalate": "خفض التصعيد", "triage": "فرز", "prioritize": "أولوية",
	"sla_breach": "خرق اتفاقية مستوى الخدمة", "breach": "خرق", "breaches": "الخرق",
	"penalty_clause": "بند غرامة", "liquidated_damages": "تعويضات مقطوعة",
	"force_majeure": "قوة قاهرة", "act_of_god": "حدث طبيعي", "fortuitous": "طارئ",
	"excusable": "معذور", "inexcusable": "غير معذور", "waiver": "تنازل", "waivers": "التنازلات",
	"indemnification": "تعويض", "hold_harmless": "عدم الإضرار", "limitation_of_liability": "تحديد المسؤولية",
	"cap": "حد أقصى", "caps": "الحدود القصوى", "ceiling": "سقف", "ceilings": "الأسقف",
	"floor": "أرضية", "floors_min": "الحد الأدنى", "band": "نطاق", "bands": "النطاقات",
	"corridor": "ممر", "envelope": "غلاف", "boundary": "حد", "boundaries": "الحدود",
	"threshold_band": "نطاق العتبة", "green_zone": "منطقة خضراء", "amber_zone": "منطقة صفراء",
	"red_zone": "منطقة حمراء", "watchlist": "قائمة مراقبة", "watch": "مراقبة",
	"monitor": "مراقبة", "monitoring": "مراقبة", "surveillance": "مراقبة",
	"tracking": "تتبع", "trace": "تتبع", "tracing": "التتبع", "traceability_matrix": "مصفوفة التتبع",
	"impact_analysis": "تحليل الأثر", "root_cause": "السبب الجذري", "rca": "تحليل السبب الجذري",
	"corrective_action": "إجراء تصحيحي", "preventive_action": "إجراء وقائي",
	"lessons_learned": "الدروس المستفادة", "post_mortem": "تحليل ما بعد الحدث",
	"retrospective": "استرجاع", "retro": "استرجاع", "sprint": "سباق", "sprints": "السباقات",
	"backlog_refinement": "تنقية المتراكم", "grooming": "تجهيز", "estimation": "تقدير",
	"story_point": "نقطة قصة", "story_points": "نقاط القصص", "velocity": "سرعة الفريق",
	"burndown": "احتراق", "burnup": "تراكم", "cumulative_flow": "التدفق التراكمي",
	"kanban": "كانبان", "scrum": "سكروم", "kanban_board": "لوحة كانبان",
	"daily_standup": "اجتماع يومي", "standup": "اجتماع يومي", "retrospective_meeting": "اجتماع استرجاعي",
	"sprint_planning": "تخطيط السباق", "sprint_review": "مراجعة السباق",
	"definition_of_done": "تعريف الإنجاز", "dod": "DoD", "definition_of_ready": "تعريف الجاهزية",
	"dor": "DoR", "acceptance_criteria": "معايير القبول", "ac": "AC",
	"user_story": "قصة مستخدم", "user_stories": "قصص المستخدمين", "epic": "ملحمة",
	"epics": "الملحمات", "feature_flag": "علم ميزة", "feature_toggle": "مفتاح ميزة",
	"release_train": "قطار الإصدارات", "deployment_pipeline": "خط أنابيب النشر",
	"ci_cd": "CI/CD", "continuous_integration": "تكامل مستمر", "continuous_deployment": "نشر مستمر",
	"continuous_delivery": "تسليم مستمر", "devsecops": "DevSecOps", "gitops": "GitOps",
	"infrastructure_as_code": "البنية التحتية ككود", "iac": "IaC", "terraform": "Terraform",
	"ansible": "Ansible", "puppet": "Puppet", "chef": "Chef", "kubernetes": "Kubernetes",
	"k8s": "K8s", "docker": "Docker", "containerd": "containerd", "helm": "Helm",
	"istio": "Istio", "envoy": "Envoy", "nginx": "NGINX", "apache": "Apache",
	"haproxy": "HAProxy", "traefik": "Traefik", "caddy": "Caddy",
	"prometheus": "Prometheus", "grafana": "Grafana", "alertmanager": "Alertmanager",
	"elk": "ELK", "elasticsearch": "Elasticsearch", "logstash": "Logstash", "kibana": "Kibana",
	"splunk": "Splunk", "datadog": "Datadog", "newrelic": "New Relic", "dynatrace": "Dynatrace",
	"jaeger": "Jaeger", "zipkin": "Zipkin", "opentelemetry": "OpenTelemetry",
	"distributed_tracing": "التتبع الموزع", "apm": "مراقبة أداء التطبيقات",
	"synthetic_monitoring": "المراقبة الاصطناعية", "real_user_monitoring": "مراقبة المستخدمين الحقيقيين",
	"rum": "RUM", "session_replay": "إعادة تشغيل الجلسة", "heatmap": "خريطة حرارية",
	"funnel_analysis": "تحليل القمع", "cohort_analysis": "تحليل المجموعات",
	"retention_analysis": "تحليل الاحتفاظ", "churn_analysis": "تحليل التسرب",
	"attribution": "إسناد", "attribution_model": "نموذج الإسناد", "multi_touch": "متعدد اللمسات",
	"last_click": "آخر نقرة", "first_click": "أول نقرة", "linear": "خطي",
	"time_decay": "تلاشي زمني", "position_based": "قائم على الموضع",
	"marketing_automation": "أتمتة التسويق", "crm": "إدارة علاقات العملاء", "erp": "تخطيط موارد المؤسسات",
	"scm": "إدارة سلسلة التوريد", "wms": "إدارة المستودعات", "tms": "إدارة النقل",
	"oms": "إدارة الطلبات", "pos_system": "نظام نقطة البيع", "loyalty_program": "برنامج الولاء",
	"loyalty_points": "نقاط الولاء", "reward": "مكافأة", "rewards": "المكافآت",
	"tier_benefit": "ميزة المستوى", "vip": "VIP", "platinum": "بلاتيني", "gold": "ذهبي",
	"silver": "فضي", "bronze": "برونزي", "elite": "نخبة", "premium": "مميز",
	"standard_tier": "مستوى قياسي", "basic_tier": "مستوى أساسي", "pro": "Pro",
	"enterprise_tier": "مستوى مؤسسي", "unlimited": "غير محدود", "limited": "محدود",
	"trial_period": "فترة تجريبية", "free_trial": "تجربة مجانية", "freemium": "مجاني جزئياً",
	"pay_per_use": "الدفع حسب الاستخدام", "usage_based": "قائم على الاستخدام",
	"subscription_model": "نموذج الاشتراك", "recurring_revenue": "إيراد متكرر",
	"mrr": "الإيراد الشهري المتكرر", "arr": "الإيراد السنوي المتكرر", "churn_rate": "معدل التسرب",
	"ltv": "القيمة الدائمة للعميل", "cac": "تكلفة اكتساب العميل", "ltv_cac": "نسبة LTV/CAC",
	"payback_period": "فترة الاسترداد", "break_even": "نقطة التعادل", "break_even_point": "نقطة التعادل",
	"unit_economics": "اقتصاديات الوحدة", "contribution_margin": "هامش المساهمة",
	"gross_margin": "الهامش الإجمالي", "net_margin": "الهامش الصافي", "ebitda": "EBITDA",
	"ebit": "EBIT", "nopat": "NOPAT", "roa": "العائد على الأصول", "roe": "العائد على حقوق الملكية",
	"roic": "العائد على رأس المال المستثمر", "wacc": "متوسط التكلفة المرجح لرأس المال",
	"cost_of_capital": "تكلفة رأس المال", "beta": "بيتا", "alpha": "ألفا",
	"volatility": "تقلب", "variance_stat": "تباين", "standard_deviation": "انحراف معياري",
	"confidence_interval": "فترة ثقة", "hypothesis": "فرضية", "hypotheses": "الفرضيات",
	"null_hypothesis": "الفرضية الصفرية", "alternative": "بديل", "p_value": "قيمة P",
	"significance": "دلالة إحصائية", "correlation": "ارتباط", "correlations": "الارتباطات",
	"causation": "سببية", "regression": "انحدار", "regressions": "الانحدارات",
	"clustering": "تجميع", "classification": "تصنيف", "regression_analysis": "تحليل انحدار",
	"time_series": "سلسلة زمنية", "cross_sectional": "مقطعي", "panel": "لوحة",
	"stationarity": "ثبات", "seasonal_decompose": "تحليل موسمي", "arima": "ARIMA",
	"prophet": "Prophet", "lstm": "LSTM", "gru": "GRU", "transformer": "Transformer",
	"attention": "انتباه", "embedding": "تضمين", "embeddings": "التضمينات",
	"tokenizer": "مجزئ", "vocabulary_model": "مفردات النموذج", "fine_tuning": "ضبط دقيق",
	"pretraining": "تدريب مسبق", "post_training": "تدريب لاحق", "rlhf": "RLHF",
	"dpo": "DPO", "ppo": "PPO", "reward_model": "نموذج مكافأة",
	"alignment": "مواءمة", "guardrail": "حاجز حماية", "guardrails": "حواجز الحماية",
	"red_team": "فريق أحمر", "red_teaming": "اختبار الفريق الأحمر", "adversarial": "عدائي",
	"prompt_injection": "حقن أوامر", "jailbreak": "كسر قيود", "hallucination": "هلوسة",
	"grounding": "تأريض", "rag_pipeline": "خط أنابيب RAG", "retrieval": "استرجاع",
	"vector_store": "مخزن متجهات", "vector_db": "قاعدة بيانات متجهات", "embedding_model": "نموذج تضمين",
	"chunking": "تقسيم", "chunk_size": "حجم المقطع", "overlap_size": "حجم التداخل",
	"reranker": "إعادة ترتيب", "cross_encoder": "مشفر متقاطع", "bi_encoder": "مشفر ثنائي",
	"hybrid_search": "بحث هجين", "semantic_search": "بحث دلالي", "keyword_search": "بحث بالكلمات المفتاحية",
	"faceted_search": "بحث بأوجه", "federated_search": "بحث موحد", "multilingual_search": "بحث متعدد اللغات",
	"spell_check": "تدقيق إملائي", "grammar_check": "تدقيق نحوي", "style_check": "تدقيق أسلوبي",
	"readability": "قابلية القراءة", "flesch": "Flesch", "coleman_liau": "Coleman-Liau",
	"automated_writing": "كتابة آلية", "content_generation": "توليد محتوى",
	"summarization": "تلخيص", "summarize": "تلخيص", "abstractive": "تجريدي", "extractive": "استخراجي",
	"paraphrase": "إعادة صياغة", "paraphrasing": "إعادة الصياغة", "translation_memory": "ذاكرة الترجمة",
	"tm": "ذاكرة الترجمة", "term_base": "قاعدة المصطلحات", "termbase": "قاعدة المصطلحات",
	"termbase_management": "إدارة قاعدة المصطلحات", "controlled_vocabulary": "مفردات مضبوطة",
	"style_guide": "دليل الأسلوب", "brand_voice": "صوت العلامة", "tone_of_voice": "نبرة الصوت",
	"editorial": "تحريري", "proofreading": "تدقيق لغوي", "copyediting": "تحرير نسخي",
	"peer_review": "مراجعة الأقران", "expert_review": "مراجعة الخبراء", "subject_matter_expert": "خبير المجال",
	"sme_review": "مراجعة خبير", "linguistic": "لغوي", "linguistics": "اللغويات",
	"grammar_rule": "قاعدة نحوية", "syntax": "صياغة", "semantics": "دلالات", "pragmatics": "براغماتية",
	"morphology": "صرف", "phonology": "علم الأصوات", "phonetics": "علم الصوتيات",
	"etymology": "أصل الكلمة", "lexicography": "معجمية", "lexicon": "معجم",
	"corpus": "مدونة لغوية", "corpora": "المدونات اللغوية", "annotation": "تعليق توضيحي",
	"tagging": "وسم", "lemmatization": "تصريف", "stemming": "تجذير", "tokenization": "تقسيم إلى رموز",
	"nlp": "معالجة اللغة الطبيعية", "nlu": "فهم اللغة الطبيعية", "nlg": "توليد اللغة الطبيعية",
	"sentiment": "مشاعر", "sentiment_analysis": "تحليل المشاعر", "entity_extraction": "استخراج الكيانات",
	"ner": "التعرف على الكيانات", "pos_tagging": "وسم أجزاء الكلام", "dependency_parsing": "تحليل التبعيات",
	"constituency": "مكونات", "parse_tree": "شجرة التحليل", "semantic_role": "دور دلالي",
	"coreference": "الإحالة", "anaphora": "إحالة رجعية", "cataphora": "إحالة تقدمية",
	"discourse": "خطاب", "coherence": "تماسك", "cohesion": "ترابط", "rhetoric": "بلاغة",
	"persuasion": "إقناع", "argumentation": "جدلية", "logic": "منطق", "reasoning": "استدلال",
	"inference": "استنتاج", "deduction": "استنباط", "induction": "استقراء", "abduction": "تخمين",
	"fallacy": "مغالطة", "fallacies": "المغالطات", "bias_cognitive": "انحياز معرفي",
	"heuristic": "استدلالي", "cognitive_bias": "انحياز معرفي", "anchoring": "ترسيخ",
	"framing": "تأطير", "priming": "تجهيز", "availability_heuristic": "استدلال التوفر",
	"representativeness": "تمثيلية", "confirmation_bias": "انحياز التأكيد",
	"dunning_kruger": "تأثير دانينغ-كروغر", "impostor": "محتال", "impostor_syndrome": "متلازمة المحتال",
	"growth_mindset": "عقلية النمو", "fixed_mindset": "عقلية ثابتة", "deliberate_practice": "ممارسة متعمدة",
	"expertise": "خبرة", "novice": "مبتدئ", "beginner": "مبتدئ", "advanced_user": "مستخدم متقدم",
	"power_user": "مستخدم محترف", "champion_user": "مستخدم بطل", "evangelist": "مبشر",
	"community_manager": "مدير مجتمع", "moderator": "مشرف", "curator": "أمين",
	"content_creator": "صانع محتوى", "influencer": "مؤثر", "creator_economy": "اقتصاد المبدعين",
	"ugc": "محتوى من صنع المستخدم", "cgm": "تسويق من صنع العميل", "advocacy": "مناصرة",
	"brand_ambassador": "سفير العلامة", "brand_advocate": "مدافع عن العلامة",
	"employee_advocacy": "مناصرة الموظفين", "social_proof": "الدليل الاجتماعي",
	"word_of_mouth": "تسويق شفهي", "viral": "انتشار فيروسي", "virality": "قابلية الانتشار",
	"engagement_rate": "معدل التفاعل", "impressions": "مرات الظهور", "reach": "الوصول",
	"clicks": "نقرات", "ctr": "معدل النقر", "cpc": "تكلفة النقرة", "cpm": "تكلفة الألف ظهور",
	"roas": "العائد على الإنفاق الإعلاني", "roi_marketing": "عائد التسويق",
	"attribution_window": "نافذة الإسناد", "lookback_window": "نافذة مراجعة",
	"conversion_funnel": "قمع التحويل", "landing_page": "صفحة هبوط", "call_to_action": "دعوة لاتخاذ إجراء",
	"cta": "دعوة لاتخاذ إجراء", "hero_image": "صورة رئيسية", "above_the_fold": "فوق الطية",
	"mobile_first": "الجوال أولاً", "responsive": "متجاوب", "adaptive": "تكيفي",
	"progressive_enhancement": "التحسين التدريجي", "graceful_degradation": "التدهور الرشيق",
	"accessibility": "إمكانية الوصول", "wcag": "WCAG", "a11y": "A11Y",
	"screen_reader": "قارئ الشاشة", "keyboard_navigation": "التنقل بلوحة المفاتيح",
	"color_contrast": "تباين الألوان", "alt_text": "نص بديل", "aria": "ARIA",
	"semantic_html": "HTML دلالي", "landmark": "علامة دلالية", "skip_link": "رابط تخطٍ",
	"focus_management": "إدارة التركيز", "tab_order": "ترتيب علامات التبويب",
	"form_validation": "التحقق من النماذج", "inline_validation": "تحقق مباشر",
	"error_message": "رسالة خطأ", "success_message": "رسالة نجاح", "info_message": "رسالة معلومات",
	"toast": "إشعار منبثق", "tooltip": "تلميح", "popover": "نافذة منبثقة",
	"modal": "نافذة مشروطة", "drawer": "درج", "sidebar": "شريط جانبي",
	"navbar": "شريط تنقل", "breadcrumb": "فتات تنقل", "pagination": "ترقيم صفحات",
	"infinite_scroll": "تمرير لا نهائي", "lazy_loading": "تحميل كسول", "preloading": "تحميل مسبق",
	"prefetch": "جلب مسبق", "cache": "ذاكرة تخزين مؤقت", "caching": "التخزين المؤقت",
	"cdn_caching": "تخزين CDN", "edge_caching": "تخزين حافة", "browser_cache": "ذاكرة المتصفح",
	"service_worker": "عامل خدمة", "pwa_offline": "PWA غير متصل", "manifest": "ملف تعريف",
	"app_shell": "هيكل التطبيق", "splash_screen": "شاشة البداية", "onboarding_flow": "تدفق التهيئة",
	"activation_metric": "مقياس التفعيل", "aha_moment": "لحظة الإدراك", "time_to_value": "الوقت حتى القيمة",
	"product_led_growth": "نمو مدفوع بالمنتج", "plg": "PLG", "sales_led": "مبيعات",
	"marketing_led": "تسويق", "hybrid_gtm": "GTM هجين", "gtm": "الذهاب إلى السوق",
	"icp": "الملف المثالي للعميل", "persona": "شخصية", "personas": "الشخصيات",
	"journey_map": "خريطة الرحلة", "customer_journey": "رحلة العميل", "touchpoint": "نقطة تماس",
	"moment_of_truth": "لحظة الحقيقة", "nps_survey": "استبيان NPS", "ces": "مقياس الجهد",
	"customer_effort_score": "مقياس جهد العميل", "voice_of_customer": "صوت العميل",
	"voc": "صوت العميل", "win_loss_analysis": "تحليل الفوز والخسارة",
	"competitive_analysis": "تحليل المنافسين", "swot": "SWOT", "porter_five_forces": "قوى بورتر الخمس",
	"bcg_matrix": "مصفوفة BCG", "ansoff_matrix": "مصفوفة أنسوف", "pestle": "PESTLE",
	"steep": "STEEP", "scenario_planning": "تخطيط السيناريوهات", "war_gaming": "محاكاة تنافسية",
	"market_sizing": "تقدير حجم السوق", "tam": "السوق الإجمالي المعالج", "sam": "السوق المتاح للخدمة",
	"som": "السوق المستهدف", "bottoms_up": "من الأسفل إلى الأعلى", "top_down": "من الأعلى إلى الأسفل",
	"unit_economics_model": "نموذج اقتصاديات الوحدة", "financial_model": "نموذج مالي",
	"dcf": "تدفقات نقدية مخصومة", "dcf_valuation": "تقييم DCF", "comps": "مقارنة",
	"precedent_transactions": "معاملات سابقة", "lbo": "شراء إقليمي", "m_and_a": "الاندماج والاستحواذ",
	"due_diligence": "العناية الواجبة", "commercial_dd": "عناية واجبة تجارية",
	"financial_dd": "عناية واجبة مالية", "legal_dd": "عناية واجبة قانونية",
	"technical_dd": "عناية واجبة تقنية", "it_dd": "عناية واجبة تقنية معلومات",
	"hr_dd": "عناية واجبة موارد بشرية", "tax_dd": "عناية واجبة ضريبية",
	"environmental_dd": "عناية واجبة بيئية", "esg_dd": "عناية واجبة ESG",
	"esg": "الاستدامة والحوكمة", "esg_reporting": "تقارير ESG", "csrd": "CSRD",
	"taxonomy": "تصنيف", "double_materiality": "مادية مزدوجة", "materiality_assessment": "تقييم الأهمية",
	"stakeholder_engagement": "إشراك أصحاب المصلحة", "materiality_matrix": "مصفوفة الأهمية",
	"scope_1": "النطاق 1", "scope_2": "النطاق 2", "scope_3": "النطاق 3",
	"ghg": "غازات الدفيئة", "co2": "CO2", "co2e": "CO2e", "carbon_footprint": "البصمة الكربونية",
	"carbon_neutral": "محايد كربونياً", "net_zero": "صفر صافي", "net_zero_target": "هدف صفر صافي",
	"science_based_targets": "أهداف قائمة على العلم", "sbt": "SBT", "sbt_i": "SBTi",
	"tcfd": "TCFD", "issb": "ISSB", "ifrs_s1": "IFRS S1", "ifrs_s2": "IFRS S2",
	"cdp": "CDP", "cdp_disclosure": "إفصاح CDP", " gri": "GRI", "sasb": "SASB",
	"tcfd_report": "تقرير TCFD", "climate_risk": "مخاطر المناخ", "transition_risk": "مخاطر الانتقال",
	"physical_risk": "مخاطر مادية", "opportunity_climate": "فرص مناخية",
	"climate_scenario": "سيناريو مناخي", "rpg": "RPG", "ssp": "SSP", "rcp": "RCP",
	"global_warming": "الاحتباس الحراري", "temperature_rise": "ارتفاع درجة الحرارة",
	"emissions": "الانبعاثات", "emission_factor": "معامل الانبعاث", "emission_intensity": "كثافة الانبعاثات",
	"energy_intensity": "كثافة الطاقة", "water_intensity": "كثافة المياه",
	"waste_intensity": "كثافة النفايات", "recycling_rate": "معدل إعادة التدوير",
	"circular_economy": "الاقتصاد الدائري", "upcycling": "إعادة التدوير بترقية", "downcycling": "إعادة تدوير بتخفيض",
	"life_cycle": "دورة الحياة", "lca": "تحليل دورة الحياة", "product_carbon_footprint": "بصمة المنتج الكربونية",
	"pcf": "بصمة المنتج", "epd": "إعلان بيئي للمنتج", "dpp": "جواز المنتج الرقمي",
	"digital_product_passport": "جواز المنتج الرقمي", "traceability_supply_chain": "تتبع سلسلة التوريد",
	"supply_chain_transparency": "شفافية سلسلة التوريد", "modern_slavery": "العبودية الحديثة",
	"child_labor": "عمل الأطفال", "forced_labor": "عمل قسري", "human_trafficking": "اتجار بالبشر",
	"living_wage": "أجر معيشة", "gender_pay_gap": "فجوة الأجور بين الجنسين",
	"diversity": "تنوع", "inclusion": "شمول", "equity": "إنصاف", "dei": "DEI",
	"dei_metrics": "مقاييس DEI", "belonging": "انتماء", "psychological_safety": "الأمان النفسي",
	"employee_engagement": "مشاركة الموظفين", "employee_wellbeing": "رفاه الموظفين",
	"work_life_balance": "التوازن بين العمل والحياة", "burnout": "إنهاك", "burnout_prevention": "منع الإنهاك",
	"mental_health": "الصحة النفسية", "mental_health_support": "دعم الصحة النفسية",
	"eap": "برنامج مساعدة الموظفين", "wellness_program": "برنامج العافية", "wellbeing_program": "برنامج الرفاه",
	"hybrid_work": "العمل الهجين", "remote_work": "العمل عن بعد", "work_from_home": "العمل من المنزل",
	"flexible_work": "العمل المرن", "flextime": "وقت مرن", "compressed_hours": "ساعات مضغوطة",
	"four_day_week": "أسبوع من أربعة أيام", "async_work": "العمل غير المتزامن",
	"digital_nomad": "رحالة رقمية", "coworking": "مشاركة مساحة عمل", "hot_desk": "مكتب مشترك",
	"hoteling": "حجز مكاتب", "activity_based_working": "العمل القائم على النشاط",
	"activity_based": "قائم على النشاط", "smart_office": "مكتب ذكي", "iot_building": "مبنى إنترنت الأشياء",
	"bms": "نظام إدارة المباني", "building_automation": "أتمتة المباني", "hvac": "التكييف والتهوية",
	"energy_management": "إدارة الطاقة", "ems": "نظام إدارة الطاقة", "bems": "إدارة طاقة المباني",
	"green_building": "مبنى أخضر", "leed": "LEED", "breeam": "BREEAM", "wells": "WELL",
	"estidama": "استدامة", "mostadam": "مصطدم", "fitwel": "Fitwel", "reset": "RESET",
	"living_building": "مبنى حي", "regenerative": "تجديدي", "net_positive": "صافي إيجابي",
	"carbon_negative": "سالب الكربون", "carbon_positive": "موجب الكربون",
	"embodied_carbon": "الكربون المتجسد", "operational_carbon": "الكربون التشغيلي",
	"whole_life_carbon": "الكربون لدورة الحياة الكاملة", "wlca": "WLCA",
	"material_passport": "جواز المواد", "circular_built": "مباني دائرية",
	"deconstruction": "تفكيك", "demolition": "هدم", "renovation": "تجديد", "retrofitting": "ترميم",
	"refurbishment": "تجديد", "adaptive_reuse": "إعادة استخدام تكيفية", "brownfield": "أرض ملوثة",
	"greenfield": "أرض جديدة", "infill": "تطوير داخل النطاق", "sprawl": "امتداد حضري",
	"urban_density": "الكثافة الحضرية", "mixed_use": "استخدام مختلط", "zoning": "تقسيم مناطق",
	"land_use": "استخدام الأراضي", "master_plan": "المخطط العام", "development_plan": "خطة تطوير",
	"building_permit": "تصريح بناء", "occupancy_permit": "تصريح إشغال", "completion_certificate": "شهادة إنجاز",
	"snagging": "ملاحظات التسليم", "defects_liability": "مسؤولية العيوب", "dld": "فترة مسؤولية العيوب",
	"handover": "تسليم", "takeover": "استلام", "commissioning": "تشغيل", "cx": "تكليف",
	"punch_list": "قائمة المتابعة", "o&m": "التشغيل والصيانة", "om_manual": "دليل التشغيل والصيانة",
	"as_built": "كما نُفذ", "as_built_drawings": "رسومات كما نُفذ", "o_and_m": "التشغيل والصيانة",
	"facility_management": "إدارة المرافق", "fm": "إدارة مرافق", "cafm": "إدارة مرافق بمساعدة الحاسوب",
	"cmms_fm": "CMMS/FM", "preventive_maintenance_plan": "خطة صيانة وقائية",
	"planned_maintenance": "صيانة مخططة", "unplanned_maintenance": "صيانة غير مخططة",
	"breakdown_maintenance": "صيانة طارئة", "condition_based": "مبنية على الحالة",
	"predictive_maintenance": "صيانة تنبؤية", "prescriptive_maintenance": "صيانة وصفية",
	"reliability_centered": "متمحورة حول الموثوقية", "total_productive": "صيانة إنتاجية شاملة",
	"spare_parts": "قطع غيار", "spares": "قطع الغيار", "consumables": "مستهلكات",
	"critical_spare": "قطعة غيار حرجة", "safety_stock": "مخزون أمان", "reorder_point": "نقطة إعادة الطلب",
	"reorder_quantity": "كمية إعادة الطلب", "economic_order": "الكمية الاقتصادية للطلب",
	"eoq": "الكمية الاقتصادية للطلب", "safety_stock_level": "مستوى مخزون الأمان",
	"abc_analysis": "تحليل ABC", "xyz_analysis": "تحليل XYZ", "ved_analysis": "تحليل VED",
	"fast_slow_moving": "سريع/بطيء الحركة", "obsolete_stock": "مخزون قديم", "dead_stock": "مخزون راكد",
	"stock_turnover": "دوران المخزون", "inventory_turnover": "دوران المخزون", "days_of_supply": "أيام التوريد",
	"days_inventory": "أيام المخزون", "stock_out": "نفاد المخزون", "stockout": "نفاد المخزون",
	"backorder": "طلب مؤجل", "backorders": "الطلبات المؤجلة", "allocation_rule": "قاعدة تخصيص",
	"pick_list": "قائمة انتقاء", "packing_list": "قائمة تعبئة", "shipping_label": "ملصق شحن",
	"tracking_number": "رقم تتبع", "tracking_code": "رمز تتبع", "carrier_tracking": "تتبع الناقل",
	"last_mile": "آخر ميل", "first_mile": "أول ميل", "middle_mile": "الميل الأوسط",
	"intermodal": "متعدد الوسائط", "multimodal": "متعدد الوسائط", "drayage": "نقل قصير",
	"cross_dock": "رصيف تبادلي", "fulfillment_center": "مركز تنفيذ", "dark_store": "متجر مظلم",
	"micro_fulfillment": "تنفيذ مصغر", "same_day": "في نفس اليوم", "next_day": "في اليوم التالي",
	"express_delivery": "تسليم سريع", "standard_delivery": "تسليم قياسي",
	"scheduled_delivery": "تسليم مجدول", "white_glove": "قفازات بيضاء", "reverse_logistics": "لوجستيات عكسية",
	"returns": "مرتجعات", "rma": "إذن إرجاع", "exchange": "استبدال", "exchanges": "الاستبدالات",
	"warranty_claim": "مطالبة ضمان", "service_claim": "مطالبة خدمة", "claim_process": "عملية المطالبة",
	"sla_claim": "مطالبة اتفاقية مستوى خدمة", "penalty_claim": "مطالبة غرامة",
	"insurance_claim": "مطالبة تأمين", "fraud_claim": "مطالبة احتيال", "dispute_resolution": "حل النزاعات",
	"mediation": "وساطة", "arbitration": "تحكيم", "litigation_process": "تقاضي",
	"settlement_agreement": "اتفاقية تسوية", "consent_order": "أمر موافقة", "decree": "مرسوم",
	"injunction": "أمر قضائي", "stay_order": "أمر تعليق", "appeal": "استئناف", "appeals": "الاستئنافات",
	"cassation": "نقض", "enforcement": "تنفيذ", "execution": "تنفيذ", "judgment": "حكم",
	"judgments": "الأحكام", "verdict": "حكم", "ruling": "قرار", "rulings": "القرارات",
	"precedent": "سابقة", "precedents": "السوابق", "jurisdiction": "اختصاص", "jurisdictions": "الاختصاصات",
	"forum": "منتدى", "venue": "مكان", "choice_of_law": "اختيار القانون", "conflict_of_laws": "تعارض القوانين",
	"governing_law": "القانون الحاكم", "applicable_law": "القانون الواجب التطبيق",
	"force_of_law": "قوة القانون", "mandatory_law": "قانون آمر", "default_rule": "قاعدة احتياطية",
	"interpretation": "تفسير", "construction": "تفسير", "literal": "حرفي",
	"teleological": "غائي", "systematic": "منهجي", "historical": "تاريخي",
	"originalism": "أصالة", "living_constitution": "دستور حي", "intent": "قصد",
	"plain_meaning": "المعنى الواضح", "contextual": "سياقي", "purposive": "هادف",
	"reasonable_person": "الشخص المعقول", "objective_test": "اختبار موضوعي",
	"subjective_test": "اختبار ذاتي", "burden_of_proof": "عبء الإثبات", "standard_of_proof": "معيار الإثبات",
	"preponderance": "رجحان", "clear_and_convincing": "واضح ومقنع", "beyond_reasonable_doubt": "خلف كل شك معقول",
	"prima_facie": "ظاهرياً", "res_judicata": "قضية مقضية", "double_jeopardy": "ازدواجية الخطر",
	"habeas_corpus": "أمر الإحضار", "subpoena": "استدعاء", "warrant": "مذكرة", "warrants": "المذكرات",
	"summons": "استدعاء", "complaint": "شكوى", "petition": "التماس", "motion": "طلب",
	"plea": "دفع", "plea_bargain": "صفقة إقرار", "settlement_offer": "عرض تسوية",
	"mediation_session": "جلسة وساطة", "arbitration_clause": "بند تحكيم", "arbitration_agreement": "اتفاقية تحكيم",
	"arbitrator": "محكم", "arbitrators": "المحكمون", "tribunal": "محكمة", "panel": "هيئة",
	"expert_witness": "خبير شاهد", "expert_report": "تقرير خبير", "expert_opinion": "رأي خبير",
	"lay_witness": "شاهد عادي", "testimony": "شهادة", "affidavit": "إقرار خطي",
	"deposition": "إقرار أمامي", "interrogatory": "استجواب", "discovery": "كشف",
	"evidence_rule": "قاعدة الدليل", "chain_of_custody": "سلسلة الحيازة", "custody": "حيازة",
	"exhibit": "مستند معروض", "exhibits": "المستندات المعروضة", "pleading": "مرافعة",
	"pleadings": "المرافعات", "brief": "مذكرة", "briefs": "المذكرات", "memorandum": "مذكرة",
	"memos": "المذكرات", "motion_to_dismiss": "طلب رفض", "motion_for_summary": "طلب حكم ملخص",
	"summary_judgment": "حكم ملخص", "verdict_form": "نموذج حكم", "damages_award": "تعويضات",
	"punitive_damages": "تعويضات تأديبية", "compensatory": "تعويضي", "nominal": "اسمي",
	"consequential": "نتائج", "incidental": "عرضي", "special": "خاص", "general": "عام",
	"direct": "مباشر", "indirect": "غير مباشر", "foreseeable": "متوقع", "unforeseeable": "غير متوقع",
	"mitigation_duty": "واجب التخفيف", "avoidable": "قابل للتجنب", "inevitable": "حتمي",
	"superseding": "تجاوز", "superseding_cause": "سبب متجاوز", "intervening": "متدخل",
	"proximate": "قريب", "remote": "بعيد", "concurrent": "متزامن", "contributory": "مساهم",
	"comparative": "مقارن", "joint_and_several": "مشترك وتضامني", "several": "متعدد",
	"proportionate": "متناسب", "equal": "متساوٍ", "unequal": "غير متساوٍ",
	"per_capita": "للفرد الواحد", "aggregate": "إجمالي", "cumulative": "تراكمي",
	"punitive": "تأديبي", "deterrent": "ردعي", "restitutive": "إعادتي", "restorative": "ترميمي",
	"transformative": "تحويلي", "reparative": "تعويضي", "remedial": "علاجي",
	"injunctive": "أمر قضائي", "declaratory": "إعلاني", "specific_performance": "تنفيذ عين",
	"rescission": "فسخ", "restitution": "إعادة", "rectification": "تصحيح",
	"reformation": "إصلاح", "nov": "NOV", "novation": "تجديد", "subrogation": "حلول",
	"assignment_contract": "حوالة", "delegation": "تفويض", "agency": "وكالة",
	"principal_agent": "أصيل ووكيل", "fiduciary": "أمانة", "fiduciary_duty": "واجب أمانة",
	"duty_of_care": "واجب العناية", "duty_of_loyalty": "واجب الولاء", "good_faith": "حسن نية",
	"bad_faith": "سوء نية", "fair_dealing": "تعامل عادل", "unconscionable": "غير منصف",
	"inequitable": "غير عادل", "estoppel": "حظر", "laches": "تقادم", "waiver_equitable": "تنازل عادل",
	"promissory": "تعهدي", "promissory_estoppel": "حظر التعهد", "consideration": "عوض",
	"bargain": "صفقة", "exchange": "تبادل", "forbearance": "امتناع", "past_consideration": "عوض سابق",
	"executed": "منفذ", "executory": "قابل للتنفيذ", "bilateral": "ثنائي", "unilateral": "أحادي",
	"synallagmatic": "تبادلي", "aleatory": "مخاطرة", "commutative": "تبادلي",
	"adhesion": "التصاق", "adhesive_contract": "عقد التصاق", "boilerplate": "نموذجي",
	"standard_form": "نموذج قياسي", "clickwrap": "نقرة قبول", "browsewrap": "تصفح قبول",
	"shrinkwrap": "التفاف قبول", "sign_in_wrap": "توقيع قبول", "rolling": "متدحرج",
	"rolling_contract": "عقد متدحرج", "framework_agreement": "اتفاقية إطارية",
	"master_agreement": "اتفاقية رئيسية", "supply_agreement": "اتفاقية توريد",
	"service_agreement": "اتفاقية خدمة", "license_agreement": "اتفاقية ترخيص",
	"franchise_agreement": "اتفاقية امتياز", "joint_venture": "مشروع مشترك", "jv": "JV",
	"partnership": "شراكة", "general_partnership": "شراكة عامة", "limited_partnership": "شراكة محدودة",
	"llp": "شراكة محدودة المسؤولية", "lp": "شراكة محدودة", "llc": "شركة ذات مسؤولية محدودة",
	"plc": "شركة مساهمة عامة", "ltd": "شركة محدودة", "corp": "شركة", "inc": "مؤسسة",
	"gmbh": "GmbH", "sarl": "SARL", "pty": "PTY", "bv": "BV", "ag": "AG",
	"sa": "ش.م", "qsc": "ش.ت.ق", "wll": "ذ.م.م", "fze": "FZE", "fzco": "FZCO",
	"sole_proprietorship": "مؤسسة فردية", "partnership_agreement": "اتفاقية شراكة",
	"shareholders_agreement": "اتفاقية المساهمين", "founders_agreement": "اتفاقية المؤسسين",
	"vesting": "استحقاق تدريجي", "cliff": "منحدر", "acceleration": "تسريع",
	"drag_along": "سحب", "tag_along": "مرافقة", "rofr": "حق الشفعة", "rofo": "حق العرض الأول",
	"anti_dilution": "مكافحة التخفيف", "liquidation_preference": "تفضيل التصفية",
	"participating": "مشارك", "non_participating": "غير مشارك", "convertible": "قابل للتحويل",
	"preferred_stock": "سهم مفضل", "common_stock": "سهم عادي", "treasury_stock": "سهم خزانة",
	"esop": "خطة ملكية موظفين", "rsu": "وحدة سهم مقيدة", "options_grant": "منحة خيارات",
	"equity_crowdfunding": "تمويل جماعي بالأسهم", "angel": "ملاك", "vc": "رأس مال مخاطر",
	"private_equity": "أسهم خاصة", "pe": "PE", "growth_equity": "أسهم نمو",
	"mezzanine": "رأس مال هجين", "venture_debt": "دين مخاطر", "factoring_finance": "تمويل factoring",
	"supply_chain_finance": "تمويل سلسلة التوريد", "reverse_factoring": "factoring عكسي",
	"dynamic_discounting": "خصم ديناميكي", "sccf": "SCCF", "po_financing": "تمويل أوامر الشراء",
	"early_payment": "دفع مبكر", "early_payment_discount": "خصم الدفع المبكر",
	"cash_discount": "خصم نقدي", "settlement_discount": "خصم تسوية", "volume_rebate": "خصم حجم",
	"loyalty_rebate": "خصم ولاء", "promotional_allowance": "بدل ترويجي",
	"trade_spend": "إنفاق تجاري", "joint_marketing": "تسويق مشترك", "co_op": "تعاوني",
	"co_op_fund": "صندوق تعاوني", "mdf": "صندوق تطوير السوق", "market_development_fund": "صندوق تطوير السوق",
	"demo_unit": "وحدة عرض", "vanity_unit": "وحدة ديكورية", "model_unit": "وحدة نموذجية",
	"off_plan": "على المخطط", "ready_unit": "وحدة جاهزة", "handover_unit": "وحدة مسلمة",
	"snag_list": "قائمة ملاحظات", "topping_out": "قمة البناء", "fit_out": "تشطيب",
	"cat_a": "فئة أ", "cat_b": "فئة ب", "cat_c": "فئة ج", "category_a": "فئة أ",
	"lease_up": "ملء الإيجار", "stabilization": "استقرار", "stabilised": "مستقر",
	"stabilized": "مستقر", "value_add": "إضافة قيمة", "core_plus": "أساسي بلس",
	"core": "أساسي", "opportunistic": "انتهازي", "debt_fund": "صندوق دين",
	"reit": "صندوق عقاري", "reit_fund": "صندوق عقاري", "nav": "صافي قيمة الأصول",
	"appraisal_yield": "عائد التقييم", "going_in_cap": "سقف الدخول", "exit_cap": "سقف الخروج",
	"cap_rate": "معدل الترسية", "irr": "معدل العائد الداخلي", "npv": "صافي القيمة الحالية",
	"dpp": "سنووات", "ppsf": "سعر القدم المربع", "price_per_sqft": "سعر القدم المربع",
	"price_per_sqm": "سعر المتر المربع", "price_per_unit": "سعر الوحدة",
	"absorbed_units": "الوحدات الممتصة", "absorption_rate": "معدل الامتصاص",
	"days_on_market": "أيام في السوق", "dom": "DOM", "list_to_sale": "من الإدراج إلى البيع",
	"price_reduction": "خفض السعر", "markdown": "تخفيض", "net_sell_price": "صافي سعر البيع",
	"gross_sell_price": "إجمالي سعر البيع", "asking_price": "سعر الطلب", "offer_price": "سعر العرض",
	"reserve_price": "سعر احتياطي", "buy_now": "اشترِ الآن", "bid_now": "زايد الآن",
	"auction": "مزاد", "auctions": "المزادات", "sealed_bid": "مظروف مغلق", "open_bid": "مزايدة مفتوحة",
	"reverse_auction": "مزاد عكسي", "dutch_auction": "مزاد هولندي", "english_auction": "مزاد إنجليزي",
	"silent_auction": "مزاد صامت", "live_auction": "مزاد مباشر", "online_auction": "مزاد إلكتروني",
	"proxy_bid": "مزايدة بالوكالة", "anti_snipe": "مكافحة المزايدة الأخيرة",
	"hammer_price": "سعر المطرقة", "reserve_met": "تحقق الاحتياطي", "unsold": "غير مباع",
	"withdrawn": "مسحوب", "withdrawal": "سحب", "no_sale": "لا بيع", "passed_in": "مرور",
	"post_sale": "ما بعد البيع", "settlement_date": "تاريخ التسوية", "completion_date": "تاريخ الإكمال",
	"exchange_completion": "إكمال التبادل", "simultaneous_exchange": "تبادل متزامن",
	"trade_in": "مقايضة", "trade_up": "ترقية", "part_exchange": "تبادل جزئي",
	"chain_break": "كسر السلسلة", "broken_chain": "سلسلة مكسورة", "gazumping": "غازمبينغ",
	"gazundering": "غازانديرينغ", "fall_through": "فشل الصفقة", "fall-through": "فشل الصفقة",
	"cold_calling": "اتصال بارد", "warm_calling": "اتصال دافئ", "hot_lead": "عميل ساخن",
	"lead_scoring": "تقييم العملاء المحتملين", "lead_grading": "تصنيف العملاء المحتملين",
	"lead_routing": "توجيه العملاء المحتملين", "lead_enrichment": "إثراء العملاء المحتملين",
	"lead_qualification": "تأهيل العملاء المحتملين", "bant": "BANT", "meddic": "MEDDIC",
	"meddpicc": "MEDDPICC", "spin_selling": "بيع SPIN", "challenger_sale": "بيع challenger",
	"solution_selling": "بيع الحلول", "consultative_selling": "بيع استشاري",
	"value_selling": "بيع القيمة", "insight_selling": "بيع الرؤية", "social_selling": "بيع اجتماعي",
	"inbound_selling": "بيع وارد", "outbound_selling": "بيع صادر", "account_based": "قائم على الحساب",
	"key_account": "حساب رئيسي", "key_accounts": "الحسابات الرئيسية", "strategic_account": "حساب استراتيجي",
	"enterprise_sales": "مبيعات مؤسسية", "mid_market": "السوق الأوسط", "smb": "الشركات الصغيرة والمتوسطة",
	"sme": "المشروعات الصغيرة والمتوسطة", "startup": "شركات ناشئة", "scaleup": "شركات متنامية",
	"unicorn": "يونيكورن", "decacorn": "ديكايورن", "sovereign": "سيادي", "sovereign_wealth": "ثروة سيادية",
	"swf": "صندوق ثروة سيادي", "family_office": "مكتب عائلي", "endowment": "وقف",
	"foundation": "مؤسسة", "charity": "جمعية خيرية", "ngo": "منظمة غير ربحية", "nonprofit": "غير ربحية",
	"social_enterprise": "مؤسسة اجتماعية", "b_corp": "شركة B", "benefit_corporation": "شركة منافع",
	"impact_investing": "استثمار التأثير", "esg_investing": "استثمار ESG", "sri": "استثمار مسؤول",
	"sin_stock": "سهم محرم", "sin_industry": "صناعة محرمة", "fossil_fuel": "وقود أحفوري",
	"thermal_coal": "فحم حراري", "oil_gas": "نفط وغاز", "tar_sands": "الرمال القارّة",
	"arctic_drilling": "حفر قطبي", "deep_sea": "بحر عميق", "fracking": "التكسير الهيدروليكي",
	"nuclear": "نووي", "nuclear_power": "طاقة نووية", "uranium": "يورانيوم",
	"renewable": "متجدد", "renewables": "المتجددة", "solar": "شمسي", "solar_pv": "طاقة شمسية",
	"wind": "رياح", "wind_turbine": "توربين رياح", "hydro": "كهرومائي", "hydropower": "طاقة كهرومائية",
	"geothermal": "جيوحراري", "biomass": "كتلة حيوية", "bioenergy": "طاقة حيوية",
	"tide": "مد وجزر", "tidal": "مدي", "wave": "أمواج", "wave_energy": "طاقة الأمواج",
	"osmotic": "تناضحي", "hydrogen": "هيدروجين", "green_hydrogen": "هيدروجين أخضر",
	"blue_hydrogen": "هيدروجين أزرق", "grey_hydrogen": "هيدروجين رمادي", "turquoise_hydrogen": "هيدروجين فيروزي",
	"ammonia": "أمونيا", "ammonia_fuel": "وقود أمونيا", "methanol": "ميثانول", "e_methanol": "ميثانول كهربائي",
	"saf": "وقود طيران مستدام", "sustainable_aviation_fuel": "وقود طيران مستدام",
	"biodiesel": "ديزل حيوي", "bioethanol": "إيثانول حيوي", "renewable_diesel": "ديزل متجدد",
	"synthetic_fuel": "وقود اصطناعي", "e_fuel": "وقود كهربائي", "power_to_x": "تحويل الطاقة",
	"ptx": "PTX", "electrolyzer": "محلل كهربائي", "fuel_cell": "خلية وقود", "fcv": "مركبة خلية وقود",
	"ev": "سيارة كهربائية", "bev": "كهربائية بالكامل", "phev": "هجين قابلة للشحن", "fcev": "خلية وقود",
	"charging_station": "محطة شحن", "supercharger": "شاحن سريع", "fast_charging": "شحن سريع",
	"level_1": "المستوى 1", "level_2": "المستوى 2", "level_3": "المستوى 3",
	"dc_fast": "شحن DC سريع", "ac_slow": "شحن AC بطيء", "battery_swap": "تبديل بطارية",
	"range_anxiety": "قلق المدى", "state_of_charge": "حالة الشحن", "soc": "SOC",
	"state_of_health": "حالة الصحة", "soh": "SOH", "cycle_life": "عمر الدورة",
	"energy_density": "كثافة الطاقة", "power_density": "كثافة القدرة", "specific_energy": "طاقة نوعية",
	"thermal_management": "إدارة حرارية", "battery_management": "إدارة بطارية", "bms": "نظام إدارة بطارية",
	"cell": "خلية", "cells": "الخلايا", "module": "وحدة", "pack": "حزمة", "battery_pack": "حزمة بطارية",
	"cathode": "كاثود", "anode": "أنود", "electrolyte": "إلكتروليت", "separator": "فاصل",
	"lithium_ion": "ليثيوم أيون", "li_ion": "ليثيوم أيون", "nmc": "NMC", "nca": "NCA", "lfp": "LFP",
	"solid_state": "حالة صلبة", "semi_solid": "نصف صلبة", "sodium_ion": "صوديوم أيون", "sodium": "صوديوم",
	"flow_battery": "بطارية تدفق", "vanadium": "فاناديوم", "iron_air": "حديد هواء", "zinc_air": "زنك هواء",
	"recycling_battery": "تدوير بطارية", "second_life": "حياة ثانية", "battery_grading": "تصنيف بطارية",
	"black_mass": "كتلة سوداء", "hydrometallurgy": "هيدروميتالورجيا", "pyrometallurgy": "بيروميتالورجيا",
	"urban_mining": "تعدين حضري", "critical_mineral": "معدن حرج", "rare_earth": "أرض نادرة",
	"lithium": "ليثيوم", "cobalt": "كوبالت", "nickel": "نيكل", "manganese": "منغنيز", "graphite": "جرافيت",
	"silicon_anode": "أنود سيليكون", "lto": "LTO", "lifepo4": "LiFePO4", "ncm": "NCM",
	"ultra_fast": "فائق السرعة", "super_capacitor": "مكثف فائق", "hybrid_storage": "تخزين هجين",
	"grid_scale": "على نطاق الشبكة", "utility_scale": "على نطاق المرافق", "behind_the_meter": "خلف العداد",
	"front_of_meter": "أمام العداد", "distributed_generation": "توليد موزع", "dg": "توليد موزع",
	"net_metering": "قياس صافي", "feed_in_tariff": "تعريفة تغذية", "fit": "FIT",
	"ppa": "اتفاقية شراء طاقة", "power_purchase_agreement": "اتفاقية شراء طاقة",
	"green_tariff": "تعريفة خضراء", "carbon_tariff": "تعريفة كربونية", "cbam": "آلية تعديل الكربون على الحدود",
	"carbon_border": "حدود الكربون", "carbon_pricing": "تسعير الكربون", "carbon_tax": "ضريبة الكربون",
	"emissions_trading": "تداول الانبعاثات", "ets": "نظام تداول الانبعاثات", "cap_and_trade": "تحديد وسماح",
	"carbon_credit": "رصيد كربوني", "carbon_credits": "أرصدة كربونية", "offset": "إزاحة",
	"offsets": "الإزاحات", "additionality": "إضافية", "permanence": "ديمومة", "leakage": "تسرب",
	"buffer_pool": "مخزون احتياطي", "registry": "سجل", "registries": "السجلات",
	"verification": "تحقق", "verification_body": "جهة تحقق", "vcs": "VCS", "gs": "GS",
	"verra": "Verra", "gold_standard": "المعيار الذهبي", "ccba": "CCBA", "aura": "Aura",
	"bcm": "BCM", "cdm": "CDM", "ji": "JI", "eti": "ETI", "article6": "المادة 6",
	"corresponding_adjustment": "تسوية مقابلة", "n_dc": "NDC", "ndc": "NDC",
	"long_term_goal": "هدف طويل الأمد", "ltg": "LTG", "net_zero_commitment": "التزام صفر صافي",
	"sustainability_linked": "مربوط بالاستدامة", "slb": "SLB", "sustainability_linked_loan": "قرض مرتبط بالاستدامة",
	"sustainability_linked_bond": "سند مرتبط بالاستدامة", "slb_framework": "إطار SLB",
	"green_bond": "سند أخضر", "green_bonds": "سندات خضراء", "sustainability_bond": "سند استدامة",
	"transition_bond": "سند انتقال", "blue_bond": "سند أزرق", "social_bond": "سند اجتماعي",
	"sustainability_bond": "سند استدامة", "use_of_proceeds": "استخدام العائدات",
	"project_bond": "سند مشروع", "project_finance": "تمويل مشاريع", "pf": "PF",
	"non_recourse": "غير متراجع", "limited_recourse": "متراجع محدود", "full_recourse": "متراجع كامل",
	"take_or_pay": "خذ أو ادفع", "take_and_pay": "خذ وادفع", "availability_payment": "دفعة توافر",
	"capacity_payment": "دفعة سعة", "energy_payment": "دفعة طاقة", "ancillary_service": "خدمة مساعدة",
	"ancillary_services": "الخدمات المساعدة", "frequency_regulation": "تنظيم التردد",
	"voltage_regulation": "تنظيم الجهد", "reactive_power": "القدرة التفاعلية", "pq": "P/Q",
	"inertia": "قصور", "spinning_reserve": "احتياطي دوار", "standing_reserve": "احتياطي قائم",
	"operating_reserve": "احتياطي تشغيلي", "supplemental_reserve": "احتياطي تكميلي",
	"black_start": "بدء أسود", "islanding": "انعزال", "microgrid": "شبكة مصغرة",
	"mini_grid": "شبكة صغيرة", "off_grid": "خارج الشبكة", "on_grid": "على الشبكة",
	"hybrid_system": "نظام هجين", "solar_plus_storage": "شمسي مع تخزين", "solar_wind_hybrid": "شمسي ورياح هجين",
	"wind_solar": "رياح وشمس", "baseload": "الحمل الأساسي", "peak_load": "الحمل الأقصى",
	"load_factor": "عامل الحمل", "capacity_factor": "عامل السعة", "utilization_factor": "عامل الاستخدام",
	"demand_response": "استجابة الطلب", "dr": "DR", "demand_side": "جانب الطلب",
	"supply_side": "جانب العرض", "energy_storage": "تخزين الطاقة", "ess": "ESS",
	"bess": "BESS", "behind_the_fence": "خلف السياج", "solar_thermal": "طاقة شمسية حرارية",
	"concentrated_solar": "شمسي مركز", "csp": "CSP", "parabolic_trough": "أنبوب مكافئ",
	"power_tower": "برج طاقة", "dish_stirling": "طبق ستيرلنغ", "linear_fresnel": "فرينل خطي",
	"pv_module": "وحدة شمسية", "pv_panel": "لوحة شمسية", "inverter": "عاكس", "microinverter": "عاكس مصغر",
	"string_inverter": "عاكس تسلسلي", "central_inverter": "عاكس مركزي", "optimizer": "محسن",
	"racking": "رف", "mounting": "تركيب", "fixed_tilt": "إمالة ثابتة", "single_axis": "محور واحد",
	"dual_axis": "محوران", "tracking_system": "نظام تتبع", "sun_tracking": "تتبع الشمس",
	"pr": "نسبة الأداء", "performance_ratio": "نسبة الأداء", "degradation": "تدهور",
	"annual_degradation": "تدهور سنوي", "lcoe": "تكلفة مستوى الطاقة", "system_yield": "عائد النظام",
	"specific_yield": "عائد نوعي", "capacity_factor_solar": "عامل سعة شمسي",
	"shading": "تظليل", "soiling": "اتساخ", "cleaning": "تنظيف", "hot_spot": "نقطة ساخنة",
	"microcrack": "شق دقيق", "pid": "PID", "le_tid": "LeTID", "l_edi": "LID",
	"anti_reflective": "مضاد للانعكاس", "etfe": "ETFE", "backsheet": "ظهرية",
	"glass_glass": "زجاج-زجاج", "bifacial": "ثنائي الوجه", "mono_facial": "أحادي الوجه",
	"perovskite": "بيروفيسكيت", "perovskite_silicon": "بيروفيسكيت-سيليكون", "tandem": "ثنائي",
	"topcon": "TOPCon", "heterojunction": "تقاطع غير متجانس", "hjt": "HJT", "p_erc": "PERC",
	"n_erc": "NERC", "perc": "PERC", "half_cell": "نصف خلية", "multi_busbar": "متعدد قضبان",
	"shingled": "ملاط", "interdigitated": "متشابك الأصابع", "ibc": "IBC",
	"combiner_box": "صندوق دمج", "string_box": "صندوق تسلسل", "dc_isolator": "عازل DC",
	"surge_protection": "حماية من الصواعق", "spd": "SPD", "earthing": "تأريض", "lightning": "صواعق",
	"grounding": "تأريض", "insulation_monitor": "مراقب عزل", "riso": "Riso", "megger": "ميغر",
	"iv_curve": "منحنى IV", "i_v_curve": "منحنى I-V", "p_mpp": "Pmax", "v_oc": "Voc", "i_sc": "Isc",
	"fill_factor": "معامل الملء", "ff": "FF", "temperature_coefficient": "معامل الحرارة",
	"noct": "NOCT", "stc": "STC", "open_circuit_voltage": "جهد الدائرة المفتوحة",
	"short_circuit_current": "تيار الدائرة القصيرة", "maximum_power": "أقصى قدرة",
	"tracking_gain": "عائد التتبع", "albedo": "ألبيدو", "spectral_response": "استجابة طيفية",
	"quantum_efficiency": "كفاءة كمومية", "bandgap": "فجوة النطاق", "wavelength": "طول موجي",
	"infrared": "أشعة تحت حمراء", "uv": "أشعة فوق بنفسجية", "visible_spectrum": "الطيف المرئي",
	"photovoltaic": "كهربائي ضوئي", "pv": "PV", "cpv": "CPV", "concentrator": "مركز",
	"solar_concentrator": "مركز شمسي", "dish_antenna": "طبق هوائي", "heliostat": "هيليوستات",
	"heliostat_field": "حقل هيليوستات", "solar_multitower": "برج شمسي متعدد", "beam_down": "شعاع للأسفل",
	"beam_down_tower": "برج شعاع للأسفل", "beam_down_test": "اختبار شعاع للأسفل",
}


_TRANSLATION_CACHE: dict[str, str] = {}
_GLOSSARY_CACHE: dict[str, str] | None = None


def translate_zero_gap(text: str) -> str:
	if not text or not str(text).strip():
		return text
	raw = _split_camelcase(str(text).strip())
	if raw in _TRANSLATION_CACHE:
		return _TRANSLATION_CACHE[raw]

	global _GLOSSARY_CACHE
	if _GLOSSARY_CACHE is None:
		_GLOSSARY_CACHE = build_mega_glossary()
		_GLOSSARY_CACHE.update(COMPLETE_WORD_AR)
		_GLOSSARY_CACHE.update(_AUDITOR_AR)
	glossary = _GLOSSARY_CACHE

	if raw in glossary and glossary[raw] != raw:
		_TRANSLATION_CACHE[raw] = glossary[raw]
		return glossary[raw]
	if raw in COMPLETE_WORD_AR and COMPLETE_WORD_AR[raw] != raw:
		_TRANSLATION_CACHE[raw] = COMPLETE_WORD_AR[raw]
		return COMPLETE_WORD_AR[raw]

	desk = translate_desk_label(raw)
	if desk != raw:
		_TRANSLATION_CACHE[raw] = desk
		return desk

	for pattern, template in _PHRASE_RULES:
		m = pattern.match(raw)
		if m:
			groups = list(m.groups())
			translated_groups = [translate_zero_gap(g) if g else g for g in groups]
			# Template uses {1}, {2} for groups (1-indexed)
			out = template
			for i, g in enumerate(translated_groups, 1):
				out = out.replace(f"{{{i}}}", g)
			if not _still_english(out):
				_TRANSLATION_CACHE[raw] = out
				return out
			if _accept_translation(out, raw):
				_TRANSLATION_CACHE[raw] = out
				return out

	tokenized = _translate_tokens(raw, glossary)
	if _accept_translation(tokenized, raw):
		_TRANSLATION_CACHE[raw] = tokenized
		return tokenized

	# Title Case multi-word fallback
	if re.match(r"^[A-Za-z0-9][A-Za-z0-9 /&\-—·.(){}*':]+$", raw):
		words = raw.split()
		tr_words = []
		any_change = False
		for w in words:
			clean = w.strip(".,;:!?()[]{}\"'*")
			tr = _tr_lookup(clean, glossary, COMPLETE_WORD_AR)
			if tr is None:
				desk = translate_desk_label(clean)
				tr = desk if desk and desk != clean else None
			if tr is not None and tr != clean:
				tr_words.append(w.replace(clean, tr))
				any_change = True
			else:
				tr_words.append(w)
		if any_change:
			candidate = " ".join(tr_words)
			if _accept_translation(candidate, raw):
				_TRANSLATION_CACHE[raw] = candidate
				return candidate

	# Last resort: compose Arabic from known tokens (never use placeholder text)
	if _LATIN.search(raw):
		candidate = _compose_arabic_from_tokens(raw, glossary)
		if _accept_translation(candidate, raw):
			_TRANSLATION_CACHE[raw] = candidate
			return candidate

	# Aggressive word-by-word sweep using complete dictionary
	if _LATIN.search(raw):
		candidate = raw
		for match in sorted(set(re.findall(r"[A-Za-z][A-Za-z']*", raw)), key=len, reverse=True):
			if _EN_ALLOW.fullmatch(match) or (match.isupper() and len(match) <= 6):
				continue
			tr = _tr_lookup(match, COMPLETE_WORD_AR, glossary)
			if tr is not None and tr != match:
				candidate = re.sub(rf"\b{re.escape(match)}\b", tr, candidate)
		candidate = re.sub(r"\s+", " ", candidate).strip()
		if _accept_translation(candidate, raw):
			_TRANSLATION_CACHE[raw] = candidate
			return candidate

	_TRANSLATION_CACHE[raw] = raw
	return raw


def fix_ar_csv_zero_gap(app: str, *, write: bool = True) -> dict:
	td = _translations_dir(app)
	if not td:
		return {"app": app, "status": "skipped"}
	ar_path = td / "ar.csv"
	rows = _read_existing_ar(ar_path)
	fixed = 0
	before_bad = sum(1 for en, ar in rows.items() if _needs_fix(en, ar))
	for en in list(rows.keys()):
		ar = rows[en]
		if not _needs_fix(en, ar):
			continue
		new_ar = translate_zero_gap(en)
		if new_ar != ar:
			rows[en] = new_ar
			fixed += 1
	if write:
		_write_ar_csv(ar_path, rows)
	after_bad = sum(1 for en, ar in rows.items() if _needs_fix(en, ar))
	return {
		"app": app,
		"status": "ok",
		"fixed": fixed,
		"before_bad": before_bad,
		"after_bad": after_bad,
		"total_rows": len(rows),
	}


def bootstrap_frappe_ar_csv(*, write: bool = True) -> dict:
	"""Build Frappe core ar.csv from English source keys (upstream has no ar.csv)."""
	frappe_zh = Path(frappe.get_app_path("frappe")) / "translations" / "zh.csv"
	if not frappe_zh.is_file():
		return {"status": "skipped", "reason": "no zh.csv"}
	td = _translations_dir("omnexa_core")
	if not td:
		return {"status": "skipped"}
	out_path = td / "frappe_ar.csv"
	existing = _read_existing_ar(out_path)
	added = 0
	fixed = 0
	with frappe_zh.open(encoding="utf-8", newline="") as f:
		for row in csv.reader(f):
			if not row or not row[0] or row[0].startswith("#"):
				continue
			en = row[0].strip()
			if not en or not _LATIN.search(en):
				continue
			ar = translate_zero_gap(en)
			if en in existing and existing[en] == ar:
				continue
			if en not in existing:
				added += 1
			else:
				fixed += 1
			existing[en] = ar
	if write:
		_write_ar_csv(out_path, existing)
	return {"status": "ok", "path": str(out_path), "total": len(existing), "added": added, "fixed": fixed}


def sync_all_translations_to_doctype(*, upsert: bool = True) -> dict:
	from omnexa_core.global_excellence.safe_gap_fixes import sync_ar_csv_to_translation_doctype
	from omnexa_core.omnexa_core.i18n.mega_glossary import build_mega_glossary

	stats = sync_ar_csv_to_translation_doctype(max_rows_per_app=2000, upsert=upsert)
	created = updated = 0
	batch: list[tuple] = []
	glossary = build_mega_glossary()
	for en, ar in glossary.items():
		if not en or not ar or en == ar:
			continue
		batch.append((en, ar))
	# Frappe bootstrap
	td = _translations_dir("omnexa_core")
	if td:
		fp = td / "frappe_ar.csv"
		if fp.is_file():
			for en, ar in _read_existing_ar(fp).items():
				if en and ar and en != ar:
					batch.append((en, ar))
	# Dedupe by source
	seen: set[str] = set()
	unique_batch: list[tuple[str, str]] = []
	for en, ar in batch:
		if en not in seen:
			seen.add(en)
			unique_batch.append((en, ar))
	# Bulk lookup existing
	if unique_batch:
		existing_map: dict[str, tuple[str, str]] = {}
		chunk = 500
		for i in range(0, len(unique_batch), chunk):
			sources = [en for en, _ in unique_batch[i : i + chunk]]
			rows = frappe.db.get_all(
				"Translation",
				filters={"language": "ar", "source_text": ["in", sources]},
				fields=["name", "source_text", "translated_text"],
			)
			for r in rows:
				existing_map[r.source_text] = (r.name, r.translated_text)
		for en, ar in unique_batch:
			if en in existing_map:
				name, prev = existing_map[en]
				if upsert and prev != ar:
					frappe.db.set_value("Translation", name, "translated_text", ar, update_modified=False)
					updated += 1
			else:
				frappe.get_doc(
					{"doctype": "Translation", "language": "ar", "source_text": en, "translated_text": ar}
				).insert(ignore_permissions=True)
				created += 1
			if (created + updated) % 500 == 0:
				frappe.db.commit()
	stats["global_created"] = created
	stats["global_updated"] = updated
	frappe.db.commit()
	return stats


def count_all_gaps() -> dict:
	total_bad = 0
	by_app: dict[str, int] = {}
	for app in frappe.get_installed_apps():
		if not app.startswith(("omnexa_", "erpgenex_")):
			continue
		td = _translations_dir(app)
		if not td or not (td / "ar.csv").is_file():
			continue
		rows = _read_existing_ar(td / "ar.csv")
		bad = sum(1 for en, ar in rows.items() if _needs_fix(en, ar))
		if bad:
			by_app[app] = bad
		total_bad += bad
	return {"total_bad": total_bad, "apps_with_gaps": len(by_app), "by_app": by_app}


def run_translation_zero_gap(
	*, export_dir: str | None = None, write: bool = True, sync_translations: bool = False
) -> dict:
	from omnexa_core.global_excellence.screen_translation_sweep import collect_live_ui_strings, fix_app_ar_csv
	from omnexa_core.omnexa_core.i18n.sync_desk_translations import sync_desk_translations

	before = count_all_gaps()
	app_results = []

	# Phase 1: merge desk catalog into omnexa_core only (fast)
	if write:
		fix_app_ar_csv("omnexa_core", extra_strings=collect_live_ui_strings(), write=True)
		sync_desk_translations(write=True)

	# Phase 2: zero-gap translate all bad rows
	for app in frappe.get_installed_apps():
		if app.startswith(("omnexa_", "erpgenex_")):
			app_results.append(fix_ar_csv_zero_gap(app, write=write))

	frappe_bootstrap = bootstrap_frappe_ar_csv(write=write) if write else {}
	sync_stats: dict = {"skipped": True}
	if write and sync_translations:
		sync_stats = sync_all_translations_to_doctype(upsert=True)

	after = count_all_gaps()

	report = {
		"site": frappe.local.site,
		"generated_at": datetime.now().isoformat(timespec="seconds"),
		"gaps_before": before,
		"gaps_after": after,
		"frappe_bootstrap": frappe_bootstrap,
		"sync": sync_stats,
		"apps": app_results,
		"zero_gap_achieved": after["total_bad"] == 0,
	}

	if export_dir and write:
		out = Path(export_dir)
		out.mkdir(parents=True, exist_ok=True)
		p = out / "09_TRANSLATION_ZERO_GAP.json"
		p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
		report["export_path"] = str(p)
		_write_zero_gap_report_md(out, report)

	if write:
		frappe.db.commit()
		frappe.clear_cache()

	return report


def _write_zero_gap_report_md(out: Path, report: dict) -> None:
	after = report["gaps_after"]
	before = report["gaps_before"]
	lines = [
		"# تقرير الترجمة — صفر فجوات",
		"",
		f"**التاريخ:** {report['generated_at'][:10]}",
		f"**الموقع:** {report['site']}",
		"",
		"## النتيجة",
		"",
		f"| المؤشر | قبل | بعد |",
		f"|--------|----:|----:|",
		f"| فجوات الترجمة | {before['total_bad']} | **{after['total_bad']}** |",
		f"| تطبيقات بها فجوات | {before['apps_with_gaps']} | {after['apps_with_gaps']} |",
		"",
		f"**صفر فجوات:** {'✅ نعم' if report['zero_gap_achieved'] else '❌ لا — راجع التفاصيل'}",
		"",
	]
	if after["by_app"]:
		lines.extend(["## تطبيقات متبقية", ""])
		for app, n in sorted(after["by_app"].items(), key=lambda x: -x[1])[:20]:
			lines.append(f"- `{app}`: {n}")
	lines.append("")
	(out / "09_TRANSLATION_ZERO_GAP_AR.md").write_text("\n".join(lines), encoding="utf-8")


@frappe.whitelist()
def export_translation_zero_gap(export_dir: str | None = None, sync_translations: bool = False) -> dict:
	frappe.only_for("System Manager")
	if not export_dir:
		from frappe.utils import get_bench_path

		export_dir = str(Path(get_bench_path()) / "Docs" / datetime.now().strftime("%Y-%m-%d") / "global-competitive-benchmark")
	return run_translation_zero_gap(export_dir=export_dir, write=True, sync_translations=sync_translations)


def run_complete_arabic_100(
	*, export_dir: str | None = None, write: bool = True, sync_translations: bool = True, max_passes: int = 3
) -> dict:
	"""Iterative translation until zero _needs_fix gaps (target 100% Arabic UI)."""
	global _GLOSSARY_CACHE, _TRANSLATION_CACHE
	from omnexa_core.global_excellence.screen_translation_sweep import run_screen_translation_sweep

	passes: list[dict] = []
	for n in range(1, max_passes + 1):
		_TRANSLATION_CACHE.clear()
		_GLOSSARY_CACHE = None
		before = count_all_gaps()
		if before["total_bad"] == 0:
			passes.append({"pass": n, "status": "already_complete", "gaps_before": before, "gaps_after": before})
			break
		if write:
			run_screen_translation_sweep(write=True)
		run_translation_zero_gap(export_dir=None, write=write, sync_translations=False)
		after = count_all_gaps()
		passes.append(
			{
				"pass": n,
				"gaps_before": before,
				"gaps_after": after,
				"fixed_this_pass": before["total_bad"] - after["total_bad"],
			}
		)
		if after["total_bad"] == 0:
			break

	sync_stats: dict = {"skipped": True}
	if write and sync_translations:
		sync_stats = sync_all_translations_to_doctype(upsert=True)
		frappe.db.commit()
		frappe.clear_cache()

	final = count_all_gaps()
	result = {
		"site": frappe.local.site,
		"generated_at": datetime.now().isoformat(timespec="seconds"),
		"passes": passes,
		"final_gaps": final,
		"sync": sync_stats,
		"arabic_100_achieved": final["total_bad"] == 0,
	}
	if export_dir and write:
		out = Path(export_dir)
		out.mkdir(parents=True, exist_ok=True)
		p = out / "10_COMPLETE_ARABIC_100.json"
		p.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
		result["export_path"] = str(p)
	return result
