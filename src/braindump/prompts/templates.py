"""LLM prompt templates for Brain Dump commands."""

WRAP_PROMPT = """Ban la assistant giup developer tom tat session lam viec.
Du lieu da duoc parse san tu git log va notes:

{context_json}

Tra ve JSON voi cau truc chinh xac nhu sau (khong giai thich, chi JSON):
{{
  "done": ["danh sach nhung gi da hoan thanh"],
  "in_progress": ["danh sach nhung gi dang lam do"],
  "next": ["danh sach buoc tiep theo nen lam"],
  "notes": ["ghi chu quan trong"]
}}

Quy tac:
- Viet ngan gon, tieng Viet khong dau
- Moi item toi da 1 dong
- Neu khong co item nao, de mang rong []
- Chi tra ve JSON, khong markdown, khong giai thich"""

RESUME_SINGLE_PROMPT = """Ban la assistant giup developer quay lai context nhanh.
Day la thong tin project:

{context_json}

Tra ve JSON:
{{
  "summary": "tom tat 1-2 cau ve trang thai project",
  "current_task": "dang lam gi do",
  "next_steps": ["buoc tiep theo"],
  "key_files": ["file quan trong nhat can mo"]
}}

Viet ngan gon, tieng Viet khong dau. Chi tra ve JSON."""
