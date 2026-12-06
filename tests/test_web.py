import pytest
from fastapi.testclient import TestClient

from controllers.salary_controller import SalaryController
import web.main as web_main


@pytest.fixture
def client(monkeypatch):
    # кожен тест з чистими даними
    monkeypatch.setattr(web_main, "controller", SalaryController())
    return TestClient(web_main.app)


def rules(*rows):
    form = {}
    for level, (from_pos, from_lvl, fs, fb) in enumerate(rows, start=1):
        form[f"from_position_{level}"] = from_pos
        form[f"from_level_{level}"] = from_lvl
        form[f"formula_salary_{level}"] = fs
        form[f"formula_bonus_{level}"] = fb
    return form


def fill_example(client):
    client.post("/positions", data={"name": "Junior"})
    client.post("/positions", data={"name": "Middle"})
    client.post("/positions/Junior/rules", data=rules(
        ("", "", "20000", "1000"),
        ("Junior", "1", "S*1.1", "B+500"),
        ("Junior", "2", "S*1.1", "B+500"),
        ("Junior", "3", "S*1.1", "B+500"),
    ))
    client.post("/positions/Middle/rules", data=rules(
        ("Junior", "4", "S*1.2", "B"),
        ("Middle", "1", "S", "B"),
        ("Middle", "2", "S", "B"),
        ("Middle", "3", "S", "B"),
    ))


def test_salaries_are_calculated(client):
    fill_example(client)
    data = client.get("/api/positions").json()
    assert [lvl["base_salary"] for lvl in data["Junior"]] == [20000, 22000, 24200, 26620]
    assert data["Middle"][0]["base_salary"] == 31944
    assert data["Middle"][0]["from_position"] == "Junior"


def test_save_and_load_keeps_everything(client):
    fill_example(client)
    before = client.get("/api/positions").json()
    csv_bytes = client.get("/export").content

    client.post("/positions/Junior/delete")
    client.post("/positions/Middle/delete")
    assert client.get("/api/positions").json() == {}

    r = client.post("/import", files={"file": ("salary_data.csv", csv_bytes, "text/csv")})
    assert r.status_code == 200
    assert client.get("/api/positions").json() == before

    # після завантаження залежності працюють: міняємо базу Junior - Middle перераховується
    client.post("/positions/Junior/rules", data=rules(
        ("", "", "30000", "B"),
        ("Junior", "1", "S*1.1", "B+500"),
        ("Junior", "2", "S*1.1", "B+500"),
        ("Junior", "3", "S*1.1", "B+500"),
    ))
    assert client.get("/api/positions").json()["Middle"][0]["base_salary"] == 47916


def test_bad_formula_is_rejected(client):
    client.post("/positions", data={"name": "Junior"})
    r = client.post("/positions/Junior/rules", data=rules(
        ("", "", "__import__('os')", "B"), ("", "", "S", "B"), ("", "", "S", "B"), ("", "", "S", "B"),
    ))
    assert "недопустимі символи" in r.text


def test_bad_csv_does_not_wipe_data(client):
    client.post("/positions", data={"name": "Junior"})
    r = client.post("/import", files={"file": ("x.csv", b"a,b\n1,2\n", "text/csv")})
    assert "Не вдалося завантажити" in r.text
    assert "Junior" in client.get("/api/positions").json()


def test_pages_render(client):
    fill_example(client)
    assert "Junior" in client.get("/").text
    page = client.get("/positions/Middle/rules").text
    assert "S*1.2" in page
