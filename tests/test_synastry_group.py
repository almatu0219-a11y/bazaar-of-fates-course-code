"""多人合盤（使用者 2027-01-01）：程式比對免費、AI 整體互動選用；人名不送伺服器（用代號）。"""
from fastapi.testclient import TestClient

from fortune.api.main import app
from fortune.bazi.synastry_group import GROUP_SECTIONS, flow_lines, group
from fortune.birth import BirthInput

P = [("成員A", {"birth_date": "1989-12-24", "birth_time": "08:10", "gender": "female"}),
     ("成員B", {"birth_date": "1988-11-03", "birth_time": "08:10", "gender": "male"}),
     ("成員C", {"birth_date": "1990-06-15", "birth_time": "10:00", "gender": "female"}),
     ("成員D", {"birth_date": "1983-02-15", "gender": "male"})]


def test_group_flows_and_pairs():
    g = group([(lb, BirthInput(**b)) for lb, b in P], relation="family")
    assert [m["has_ziwei"] for m in g["members"]] == [True, True, True, False]
    assert len(g["pairs"]) == 6                                   # 4 取 2
    assert len(g["flows"]) == 3 * 2 * 4                           # 有時辰的 3 人互飛，每人四化
    assert all(f["giver"] != "成員D" and f["receiver"] != "成員D" for f in g["flows"])
    assert all(f["trait"] for f in g["flows"] if f["star"] in ("太陰", "武曲"))
    d_pairs = [p for p in g["pairs"] if "成員D" in (p["a"], p["b"])]
    assert all(p["items"] and not p["ziwei_items"] for p in d_pairs)   # 沒時辰：只有八字比對
    assert "飛入成員" in flow_lines(g)[0]


def test_group_api(monkeypatch):
    monkeypatch.setenv("LLM_BACKEND", "mock")
    c = TestClient(app)
    people = [{"label": lb, "birth": b} for lb, b in P]
    r = c.post("/api/synastry/group", json={"people": people, "relation": "family"})
    assert r.status_code == 200 and len(r.json()["pairs"]) == 6
    assert c.post("/api/synastry/group", json={"people": people[:2]}).status_code == 422          # 至少 3 人
    bad = [{"label": "媽媽", "birth": P[0][1]}] + people[1:]
    assert c.post("/api/synastry/group", json={"people": bad}).status_code == 422                 # 只收代號
    r = c.post("/api/synastry/group/ai", json={"people": people, "relation": "family"})
    assert r.status_code == 200 and all(t in r.json()["text"] for t in GROUP_SECTIONS)
