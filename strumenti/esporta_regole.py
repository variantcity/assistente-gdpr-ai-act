"""Porta nell'estensione le regole del semaforo, così restano scritte in un posto solo.

Uso: python strumenti/esporta_regole.py
"""
import json
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from assistente import semaforo  # noqa: E402


def contenuto():
    voci = [{"id": v.id, "nome": v.nome, "art13": v.art13, "segnali": v.segnali, "completa": v.completa,
             "manca": v.manca, "obbligo": v.obbligo} for v in semaforo.VOCI if v.art13]
    dati = json.dumps({"voci": voci, "diritti": semaforo.DIRITTI}, ensure_ascii=False, indent=1)
    return ("// File generato da strumenti/esporta_regole.py: non modificarlo a mano.\n"
            f"globalThis.REGOLE_INFORMATIVA = {dati};\n")


if __name__ == "__main__":
    (RADICE / "estensione" / "regole.js").write_text(contenuto(), encoding="utf-8")
    print("estensione/regole.js aggiornato")
