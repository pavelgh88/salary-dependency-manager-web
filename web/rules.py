"""
Логіка редактора правил, яка в десктоп-версії жила прямо у вікні (views/rule_editor.py).
Тут вона окремо, щоб веб-сторінка і тести могли її викликати.
"""
from utils.validation import validate_formula

LEVELS = range(1, 5)


def rules_for_form(controller, position_name):
    """Що показати у формі редагування. Ті самі значення за замовчуванням, що й у десктопі:
    рівень 1 ні від кого не залежить, рівні 2-4 - від попереднього рівня цієї ж посади."""
    position = controller.get_position_data(position_name)
    rows = []
    for level in LEVELS:
        data = position.get_salary_data(level - 1)
        if data["from_position"] is not None:
            from_position, from_level = data["from_position"], data["from_level"]
        elif level == 1:
            from_position, from_level = None, None
        else:
            from_position, from_level = position_name, level - 1
        rows.append({
            "level": level,
            "from_position": from_position,
            "from_level": from_level,
            "formula_salary": data["formula_salary"] or "S",
            "formula_bonus": data["formula_bonus"] or "B",
        })
    return rows


def save_rules(controller, position_name, rows):
    """rows - список з 4 dict: level, from_position (None = ні від кого), from_level, формули.
    Спочатку все перевіряю, і тільки потім змінюю дані, щоб не зберегти половину."""
    position = controller.get_position_data(position_name)

    for row in rows:
        for key, title in (("formula_salary", "ЗП"), ("formula_bonus", "бонусу")):
            ok, msg = validate_formula(row[key])
            if not ok:
                raise ValueError(f"Рівень {row['level']}, формула {title}: {msg}")
        if row["from_position"]:
            if row["from_position"] not in controller.positions:
                raise ValueError(f"Рівень {row['level']}: посади '{row['from_position']}' немає")
            if row["from_level"] not in LEVELS:
                raise ValueError(f"Рівень {row['level']}: вкажіть рівень, від якого він залежить")
            if row["from_position"] == position_name and row["from_level"] == row["level"]:
                raise ValueError(f"Рівень {row['level']} не може залежати сам від себе")

    for row in rows:
        level = row["level"]
        from_position = row["from_position"] or None
        from_level = row["from_level"] if from_position else None
        position.set_dependency(level, from_position, from_level, row["formula_salary"], row["formula_bonus"])

        if from_position:
            controller.add_dependency(from_position, from_level, position_name, level,
                                      row["formula_salary"], row["formula_bonus"])
        else:
            # ручне введення: "30000" у формулі ЗП. S і B - поточні значення рівня
            controller.remove_dependency(position_name, level)
            current = position.get_salary_data(level - 1)
            own = {"S": current["base_salary"], "B": current["bonus"]}
            position.set_base_salary(level - 1, eval(row["formula_salary"], {}, own))
            position.set_bonus(level - 1, eval(row["formula_bonus"], {}, own))

    controller.calculate_salaries()
