from models.position import Position
from models.dependency import Dependency
from utils.validation import validate_formula, validate_level, validate_position_name
from utils.csv_storage import save_to_csv, load_from_csv
import logging

log = logging.getLogger(__name__)

class SalaryController:
    def __init__(self):
        self.positions = {}
        self.dependencies = []

    def add_position(self, name, base_salary=0, bonus=0):
        if name in self.positions:
            raise ValueError(f"Посада з ім'ям {name} вже існує")
        self.positions[name] = Position(name, base_salary, bonus)
        log.debug(self.positions[name])

    def remove_position(self, name):
        if name in self.positions:
            del self.positions[name]
            # Видалення пов'язаних залежностей
            self.dependencies = [d for d in self.dependencies if d.from_position != name and d.to_position != name]
        else:
            raise ValueError(f"Посада {name} не знайдена")


    def add_dependency(self, from_position, from_level, to_position, to_level, formula_salary, formula_bonus):

        # Перевірка чи посади існують
        if not (from_position in self.positions and to_position in self.positions):
            raise ValueError(f"add_dependency: Одна з посад не існує: {from_position} або {to_position}")

        # Перевірка рівнів
        if not (1 <= from_level <= 4 and 1 <= to_level <= 4):
            raise ValueError(f"add_dependency: Рівні мають бути в межах від 1 до 4. Введено: {from_level}, {to_level}")

        # Валідація формул
        for formula, msg in [(formula_salary, "зарплати"), (formula_bonus, "бонусу")]:
            valid, error_msg = validate_formula(formula)
            if not valid:
                raise ValueError(f"add_dependency: Невірна формула для {msg}: {error_msg}")

        # Шукаємо залежність по тому, КУДИ вона веде (посада + рівень).
        # Раніше шукали по джерелу, і якщо від одного рівня залежали дві різні посади,
        # друга залежність просто перезаписувала першу.
        existing_dependency = next(
            (dep for dep in self.dependencies if dep.to_position == to_position and dep.to_level == to_level),
            None
        )

        if existing_dependency:
            existing_dependency.from_position = from_position
            existing_dependency.from_level = from_level
            existing_dependency.formula_salary = formula_salary
            existing_dependency.formula_bonus = formula_bonus
        else:
            # Додавання нової залежності
            new_dependency = Dependency(from_position, from_level, to_position, to_level, formula_salary, formula_bonus)
            self.dependencies.append(new_dependency)


    def calculate_salaries(self):
        log.debug("Початок розрахунку зарплат...")

        # Цикл для стабілізації розрахунків
        for _ in range(10):
            for dep in self.dependencies:
                try:
                    # Перевірка чи існують посади
                    if dep.from_position not in self.positions or dep.to_position not in self.positions:
                        log.debug(f"Помилка: Посада {dep.from_position} або {dep.to_position} не існує")
                        continue

                    from_data = self.positions[dep.from_position].get_salary_data(dep.from_level - 1)
                    to_data = self.positions[dep.to_position].get_salary_data(dep.to_level - 1)


                    salary_data = {
                        'S': from_data['base_salary'],
                        'B': from_data['bonus']
                    }


                    # Обчислення зарплати та бонусу з обробкою помилок
                    try:
                        new_salary = eval(dep.formula_salary, {}, salary_data)
                        new_bonus = eval(dep.formula_bonus, {}, salary_data)
                    except Exception as e:
                        log.debug(f"Помилка при обчисленні формули: {e}")
                        new_salary = 0
                        new_bonus = 0


                    # Оновлення значень поточної посади.
                    # Округлюю до копійок, щоб у таблиці не було 24200.000000000004
                    to_data['base_salary'] = round(new_salary, 2)
                    to_data['bonus'] = round(new_bonus, 2)
                except Exception as e:
                    log.debug(f"Помилка при розрахунку для {dep.to_position} (Рівень {dep.to_level}): {e}")

        # Оновлення таблиці в головному вікні
        if hasattr(self, 'main_view'):
            self.main_view.update_tree()

    def remove_dependency(self, to_position, to_level):
        """Прибирає залежність рівня (коли в редакторі поставили '-')."""
        self.dependencies = [
            d for d in self.dependencies
            if not (d.to_position == to_position and d.to_level == to_level)
        ]

    def save_to_csv(self, path):
        save_to_csv(path, self.positions, self.dependencies)

    def load_from_csv(self, path):
        levels, dependencies = load_from_csv(path)

        # Спочатку збираємо все в нові об'єкти, і тільки якщо файл прочитався без помилок,
        # підміняємо поточні дані. Так зламаний файл не зітре те, що вже є на екрані.
        positions = {}
        for name, level_list in levels.items():
            position = Position(name)
            position.levels = level_list
            positions[name] = position

        new_dependencies = []
        for d in dependencies:
            if d["from_position"] not in positions or d["to_position"] not in positions:
                raise ValueError(f"Залежність посилається на посаду, якої немає у файлі: {d['from_position']} -> {d['to_position']}")
            new_dependencies.append(Dependency(**d))

        self.positions = positions
        self.dependencies = new_dependencies

        if hasattr(self, 'main_view'):
            self.main_view.update_tree()

    def get_position_data(self, name):
        if name not in self.positions:
            raise ValueError(f"Посада {name} не знайдена")
        return self.positions[name]

    def __repr__(self):
        return f"SalaryController(Positions: {list(self.positions.keys())}, Dependencies: {len(self.dependencies)})"
