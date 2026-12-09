"""Bounded task-only recovery. No credentials, uploads or executable state."""
import json
from hashlib import sha256


def team_context(job, current_role):
    # Only earlier roles belong in a retry's context, never downstream results.
    previous = []
    for role in job["roles"]:
        if role == current_role:
            break
        if role in job["outputs"]:
            previous.append(f"{role}: {job['outputs'][role]}")
    return f"{job['title']}\n\n{job['brief']}" + (
        "\n\nÖnceki ekip çıktıları:\n" + "\n\n".join(previous) if previous else ""
    )


def restore_jobs(raw, bot_roles):
    if len(raw) > 2_000_000:
        raise ValueError("Görev yedeği çok büyük.")
    records = json.loads(raw)
    if not isinstance(records, list) or not 1 <= len(records) <= 20:
        raise ValueError("Geçersiz görev listesi.")
    restored = {}
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Geçersiz görev.")
        title, brief = record.get("title"), record.get("brief")
        roles, outputs = record.get("roles"), record.get("outputs")
        if not isinstance(title, str) or not 0 < len(title.strip()) <= 200:
            raise ValueError("Geçersiz başlık.")
        if not isinstance(brief, str) or not 0 < len(brief.strip()) <= 6000:
            raise ValueError("Geçersiz görev metni.")
        if (not isinstance(roles, list) or not roles or len(roles) > len(bot_roles)
                or any(not isinstance(r, str) or r not in bot_roles for r in roles)
                or len(set(roles)) != len(roles)):
            raise ValueError("Geçersiz roller.")
        roles = [r for r in bot_roles if r in roles]
        if not isinstance(outputs, dict) or any(
            r not in roles or not isinstance(v, str) or not 0 < len(v.strip()) <= 100_000
            for r, v in outputs.items()
        ):
            raise ValueError("Geçersiz sonuçlar.")
        title, brief = title.strip(), brief.strip()
        task_id = sha256(json.dumps([title, brief, roles], ensure_ascii=False).encode()).hexdigest()
        failed = [r for r in roles if r not in outputs]
        restored[task_id] = {
            "title": title, "brief": brief, "roles": roles, "outputs": dict(outputs),
            "failed": failed, "errors": {},
            "status": "Tamamlandı" if not failed else "Kısmen tamamlandı" if outputs else "Bekliyor",
        }
    return restored
