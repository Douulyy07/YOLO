"""Base SQLite : une ligne par analyse, une ligne par passage de véhicule."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom_fichier TEXT NOT NULL,
    cree_le TEXT NOT NULL,
    fps REAL, images INTEGER, largeur INTEGER, hauteur INTEGER,
    ligne TEXT,
    total INTEGER NOT NULL,
    par_type TEXT NOT NULL,
    duree_s REAL, temps_calcul_s REAL
);
CREATE TABLE IF NOT EXISTS passages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analyse_id INTEGER NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
    t REAL NOT NULL,
    minute INTEGER NOT NULL,
    vehicule_id INTEGER,
    type TEXT NOT NULL,
    sens INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_passages_analyse ON passages(analyse_id);
"""


def connecter(chemin) -> sqlite3.Connection:
    """Ouvre la base (la crée si besoin, avec son dossier)."""
    chemin = Path(chemin)
    if str(chemin) != ":memory:":
        chemin.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(chemin))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def enregistrer(conn, nom_fichier, resultat) -> int:
    """Range une analyse et ses passages. Renvoie l'identifiant de l'analyse."""
    cur = conn.execute(
        "INSERT INTO analyses (nom_fichier, cree_le, fps, images, largeur, hauteur, ligne, total,"
        " par_type, duree_s, temps_calcul_s) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (nom_fichier, datetime.now(timezone.utc).isoformat(timespec="seconds"), resultat["fps"],
         resultat["images"], resultat["largeur"], resultat["hauteur"],
         json.dumps(resultat["ligne"]), resultat["total"], json.dumps(resultat["par_type"]),
         resultat["duree_s"], resultat["temps_calcul_s"]))
    analyse_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO passages (analyse_id, t, minute, vehicule_id, type, sens) VALUES (?,?,?,?,?,?)",
        [(analyse_id, e["t"], int(e["t"] // 60), e["id"], e["type"], e["sens"])
         for e in resultat["events"]])
    conn.commit()
    return analyse_id


def _analyse(ligne) -> dict:
    d = dict(ligne)
    d["par_type"] = json.loads(d["par_type"])
    d["ligne"] = json.loads(d["ligne"]) if d["ligne"] else None
    return d


def lister(conn) -> list:
    return [_analyse(r) for r in conn.execute("SELECT * FROM analyses ORDER BY id DESC")]


def lire(conn, analyse_id):
    """Une analyse, ou None si elle n'existe pas."""
    r = conn.execute("SELECT * FROM analyses WHERE id = ?", (analyse_id,)).fetchone()
    return _analyse(r) if r else None


def passages_par_minute(conn, analyse_id) -> list:
    """Nombre de passages par minute de vidéo et par type."""
    rows = conn.execute(
        "SELECT minute, type, COUNT(*) AS n FROM passages WHERE analyse_id = ?"
        " GROUP BY minute, type ORDER BY minute, type", (analyse_id,))
    return [dict(r) for r in rows]


def passages(conn, analyse_id) -> list:
    rows = conn.execute("SELECT t, vehicule_id, type, sens FROM passages WHERE analyse_id = ?"
                        " ORDER BY t", (analyse_id,))
    return [dict(r) for r in rows]


def statistiques(conn) -> dict:
    """Chiffres de surveillance : combien d'analyses, et à quelle vitesse elles tournent."""
    r = conn.execute("SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS vehicules,"
                     " COALESCE(AVG(temps_calcul_s), 0) AS temps_moyen,"
                     " COALESCE(SUM(images), 0) AS images,"
                     " COALESCE(SUM(temps_calcul_s), 0) AS temps FROM analyses").fetchone()
    return {"analyses": r["n"], "vehicules_comptes": r["vehicules"],
            "temps_calcul_moyen_s": round(r["temps_moyen"], 2),
            "images_par_seconde": round(r["images"] / r["temps"], 1) if r["temps"] else 0.0}
