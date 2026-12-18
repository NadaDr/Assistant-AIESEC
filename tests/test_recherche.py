"""Tests de la recherche d'opportunités en direct, avec un faux modèle et une fausse API AIESEC."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
os.environ.setdefault("ACCESS_CODE", "secret")
import main
import pytest
from fastapi.testclient import TestClient

BON = {"x-access-code": main.ACCESS_CODE}
OPPORTUNITE = {"id": "1", "title": "Digital Marketing Intern", "programme": "Global Talent", "country": "Italy",
               "city": "Milan", "organisation": "", "duration": 24, "close": "2027-03-01",
               "url": "https://aiesec.org/opportunity/global-talent/1", "text": "digital marketing intern", "open": True}
recu = {}


def question(texte):
    return {"messages": [{"role": "user", "content": texte}]}


async def faux_flux(messages):
    recu["messages"] = messages
    yield "réponse du modèle de connaissances"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "RECHERCHE", True)
    monkeypatch.setattr(main, "RAG", False)
    monkeypatch.setattr(main, "flux_ollama", faux_flux)
    recu.clear()
    return TestClient(main.app)


def test_question_d_opportunites_repond_avec_les_liens(client, monkeypatch):
    async def criteres(q):
        return {"programme": None, "country": "Italy", "field": "Marketing", "lang": "fr"}
    monkeypatch.setattr(main, "criteres_recherche", criteres)
    monkeypatch.setattr(main.agent, "search", lambda spec: [OPPORTUNITE])
    r = client.post("/api/chat", json=question("Y a-t-il des stages en marketing en Italie ?"), headers=BON)
    assert r.status_code == 200
    assert "https://aiesec.org/opportunity/global-talent/1" in r.text and "Italie" in r.text
    assert json.loads(r.headers["x-recherche"])["country"] == "Italy"
    assert "messages" not in recu                       # le modèle de connaissances n'a pas été appelé


def test_aucune_opportunite(client, monkeypatch):
    async def criteres(q):
        return {"programme": None, "country": "Iceland", "field": None, "lang": "en"}
    monkeypatch.setattr(main, "criteres_recherche", criteres)
    monkeypatch.setattr(main.agent, "search", lambda spec: [])
    r = client.post("/api/chat", json=question("Any internships in Iceland?"), headers=BON)
    assert "no open opportunity" in r.text and "aiesec.org/opportunity" not in r.text


def test_api_indisponible(client, monkeypatch):
    async def criteres(q):
        return {"programme": None, "country": "Italy", "field": None, "lang": "fr"}
    def panne(spec):
        raise RuntimeError("jeton expiré")
    monkeypatch.setattr(main, "criteres_recherche", criteres)
    monkeypatch.setattr(main.agent, "search", panne)
    r = client.post("/api/chat", json=question("Des stages en Italie ?"), headers=BON)
    assert r.status_code == 200 and "indisponible" in r.text


def test_question_de_connaissances_va_au_modele_affine(client, monkeypatch):
    async def interdit(q):
        raise AssertionError("pas de recherche pour cette question")
    monkeypatch.setattr(main, "criteres_recherche", interdit)
    r = client.post("/api/chat", json=question("Depuis quand AIESEC existe en Tunisie ?"), headers=BON)
    assert r.text == "réponse du modèle de connaissances"


def test_pas_de_recherche_si_le_modele_repond_directement(client, monkeypatch):
    async def criteres(q):
        return None
    monkeypatch.setattr(main, "criteres_recherche", criteres)
    r = client.post("/api/chat", json=question("C'est quoi Global Volunteer ?"), headers=BON)
    assert r.text == "réponse du modèle de connaissances"


def test_recherche_desactivee_par_defaut(monkeypatch):
    monkeypatch.setattr(main, "flux_ollama", faux_flux)
    monkeypatch.setattr(main, "RAG", False)
    r = TestClient(main.app).post("/api/chat", json=question("Des stages en Italie ?"), headers=BON)
    assert r.text == "réponse du modèle de connaissances"
