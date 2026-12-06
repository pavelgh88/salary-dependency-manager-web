"""
Веб-версія Salary Dependency Manager.

Запуск (з папки salary_web):
    uvicorn web.main:app --reload
і відкрити http://127.0.0.1:8000
"""
import os
import tempfile
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Form, Request, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from controllers.salary_controller import SalaryController
from utils.validation import validate_position_name
from web.rules import LEVELS, rules_for_form, save_rules

BASE = Path(__file__).parent

app = FastAPI(title="Salary Dependency Manager")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")

# Дані живуть в пам'яті сервера, як і в десктопі - поки програма запущена.
# Щоб не втратити роботу, є Зберегти/Завантажити (csv).
controller = SalaryController()


def go_home(msg="", error=""):
    url = "/"
    if msg:
        url += "?msg=" + quote(msg)
    elif error:
        url += "?error=" + quote(error)
    return RedirectResponse(url, status_code=303)


def money(value):
    """22000.0 -> '22 000', 41527.2 -> '41 527.2'"""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value:,}".replace(",", " ")


templates.env.filters["money"] = money


@app.get("/", response_class=HTMLResponse)
def index(request: Request, msg: str = "", error: str = ""):
    rows = []
    for name, position in controller.positions.items():
        levels = []
        for level in range(4):
            data = position.get_salary_data(level)
            levels.append({
                "salary": data["base_salary"],
                "bonus": data["bonus"],
                "total": data["base_salary"] + data["bonus"],
            })
        rows.append({"name": name, "levels": levels})
    return templates.TemplateResponse(request, "index.html", {"rows": rows, "msg": msg, "error": error})


@app.post("/positions")
def add_position(name: str = Form("")):
    name = name.strip()
    ok, msg = validate_position_name(name)
    if not ok:
        return go_home(error=msg)
    try:
        controller.add_position(name)
    except ValueError as e:
        return go_home(error=str(e))
    return go_home(msg=f"Посаду '{name}' додано")


@app.post("/positions/{name}/delete")
def delete_position(name: str):
    try:
        controller.remove_position(name)
    except ValueError as e:
        return go_home(error=str(e))
    controller.calculate_salaries()
    return go_home(msg=f"Посаду '{name}' видалено")


@app.get("/positions/{name}/rules", response_class=HTMLResponse)
def edit_rules(request: Request, name: str, error: str = ""):
    if name not in controller.positions:
        return go_home(error=f"Посада {name} не знайдена")
    return templates.TemplateResponse(request, "rules.html", {
        "name": name,
        "rules": rules_for_form(controller, name),
        "positions": list(controller.positions),
        "levels": list(LEVELS),
        "error": error,
    })


@app.post("/positions/{name}/rules")
async def update_rules(request: Request, name: str):
    if name not in controller.positions:
        return go_home(error=f"Посада {name} не знайдена")
    form = await request.form()
    rows = []
    for level in LEVELS:
        from_position = form.get(f"from_position_{level}", "")
        from_level = form.get(f"from_level_{level}", "")
        rows.append({
            "level": level,
            "from_position": from_position or None,
            "from_level": int(from_level) if from_level else None,
            "formula_salary": form.get(f"formula_salary_{level}", "S").strip() or "S",
            "formula_bonus": form.get(f"formula_bonus_{level}", "B").strip() or "B",
        })
    try:
        save_rules(controller, name, rows)
    except ValueError as e:
        return RedirectResponse(f"/positions/{quote(name)}/rules?error={quote(str(e))}", status_code=303)
    return go_home(msg=f"Правила для '{name}' збережено, зарплати перераховано")


@app.get("/export")
def export_csv():
    # save_to_csv пише у файл, тому пишу у тимчасовий і віддаю його вміст
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    try:
        controller.save_to_csv(path)
        content = Path(path).read_bytes()
    finally:
        os.remove(path)
    return Response(content, media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="salary_data.csv"'})


@app.post("/import")
async def import_csv(file: UploadFile = File(...)):
    content = await file.read()
    if not content:
        return go_home(error="Файл порожній або не вибраний")
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    try:
        Path(path).write_bytes(content)
        controller.load_from_csv(path)
    except (ValueError, UnicodeDecodeError) as e:
        return go_home(error=f"Не вдалося завантажити файл: {e}")
    finally:
        os.remove(path)
    return go_home(msg=f"Завантажено посад: {len(controller.positions)}")


@app.get("/api/positions")
def api_positions():
    """Те саме, що в таблиці, але JSON - зручно для перевірки або інтеграцій."""
    return {
        name: position.levels
        for name, position in controller.positions.items()
    }
