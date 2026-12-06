"""
Збереження і завантаження стану програми в один csv-файл.

У файлі два види рядків (колонка `type`):
  level      - дані конкретного рівня посади: ЗП, бонус, формули і від чого він залежить
  dependency - залежність з контролера (з якої посади/рівня рахується яка посада/рівень)

Порядок рядків = порядок посад в таблиці, тому після завантаження все виглядає так само.
"""
import csv

FIELDS = [
    "type",
    "position",
    "level",
    "base_salary",
    "bonus",
    "formula_salary",
    "formula_bonus",
    "from_position",
    "from_level",
]


def _num(text):
    """'1500' -> 1500, '1500.0' -> 1500.0, '' -> 0 (тип зберігаємо як був)"""
    text = (text or "").strip()
    if not text:
        return 0
    try:
        return int(text)
    except ValueError:
        return float(text)


def _level(text):
    text = (text or "").strip()
    return int(text) if text else None


def save_to_csv(path, positions, dependencies):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()

        for name, position in positions.items():
            for index, data in enumerate(position.levels):
                writer.writerow({
                    "type": "level",
                    "position": name,
                    "level": index + 1,
                    "base_salary": data["base_salary"],
                    "bonus": data["bonus"],
                    "formula_salary": data["formula_salary"],
                    "formula_bonus": data["formula_bonus"],
                    "from_position": data["from_position"] or "",
                    "from_level": data["from_level"] or "",
                })

        for dep in dependencies:
            writer.writerow({
                "type": "dependency",
                "position": dep.to_position,
                "level": dep.to_level,
                "base_salary": "",
                "bonus": "",
                "formula_salary": dep.formula_salary,
                "formula_bonus": dep.formula_bonus,
                "from_position": dep.from_position,
                "from_level": dep.from_level,
            })


def load_from_csv(path):
    """
    Повертає (levels, dependencies):
      levels       - {назва посади: [dict рівня 1, ..., dict рівня 4]} у порядку з файлу
      dependencies - список dict з полями залежності
    Якщо файл не наш або битий - кидає ValueError з нормальним поясненням.
    """
    levels = {}
    dependencies = []

    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = set(FIELDS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError("Це не файл збереження програми: немає колонок " + ", ".join(sorted(missing)))

        for line_no, row in enumerate(reader, start=2):
            try:
                kind = row["type"].strip()
                name = row["position"].strip()
                level = int(row["level"])
                if not name or not 1 <= level <= 4:
                    raise ValueError("порожня посада або рівень не від 1 до 4")

                if kind == "level":
                    position_levels = levels.setdefault(name, [None] * 4)
                    position_levels[level - 1] = {
                        "base_salary": _num(row["base_salary"]),
                        "bonus": _num(row["bonus"]),
                        "formula_salary": row["formula_salary"],
                        "formula_bonus": row["formula_bonus"],
                        "from_position": row["from_position"].strip() or None,
                        "from_level": _level(row["from_level"]),
                    }
                elif kind == "dependency":
                    dependencies.append({
                        "from_position": row["from_position"].strip(),
                        "from_level": int(row["from_level"]),
                        "to_position": name,
                        "to_level": level,
                        "formula_salary": row["formula_salary"],
                        "formula_bonus": row["formula_bonus"],
                    })
                else:
                    raise ValueError(f"невідомий тип рядка '{kind}'")
            except (ValueError, TypeError, AttributeError) as e:
                raise ValueError(f"Рядок {line_no}: {e}") from None

    for name, position_levels in levels.items():
        if None in position_levels:
            raise ValueError(f"У файлі не всі 4 рівні для посади '{name}'")

    return levels, dependencies
