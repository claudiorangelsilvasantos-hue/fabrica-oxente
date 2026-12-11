#!/usr/bin/env python3
"""Rede de segurança do registro (2026-12-11).

Une o posted.json LOCAL com o que já está no GitHub
(origin/main) por CHAVE de evento: o que já está no
GitHub fica como está (inclusive os cliques nos botões
de publicação), e entram só os eventos locais que
ainda faltam lá.

Motivo: em 2026-12-11 00:31 um post entregue (Fachin)
perdeu o registro porque o push do passo do workflow
falhou nas 3 tentativas — duas escritas ao mesmo tempo
no posted.json travavam o `git pull --rebase` em
conflito, e a tentativa repetia o mesmo estado quebrado.
Com a união antes de cada push, o commit nasce sempre
sobre a main atual já contendo os eventos dos dois
lados: sem conflito e sem perder registro de ninguém.

Saída: 0 = união feita (ou nada a unir);
3 = não deu pra LER o posted.json do GitHub — o passo
chamador NÃO deve commitar nada nessa tentativa (o
arquivo local fica intocado)."""
import json
import subprocess
import sys


def main():
    try:
        saida = subprocess.run(
            ["git", "show", "origin/main:posted.json"],
            capture_output=True, text=True, timeout=60)
        if saida.returncode != 0:
            print("[unir_posted] git show do remoto falhou")
            return 3
        remoto = json.loads(saida.stdout or "{}")
        if not isinstance(remoto, dict):
            raise ValueError("posted.json remoto não é um objeto")
    except Exception as erro:
        print(f"[unir_posted] posted.json remoto ilegível: {erro}")
        return 3
    try:
        with open("posted.json", encoding="utf-8") as f:
            local = json.load(f)
    except Exception:
        local = {}
    ev_remoto = remoto.get("eventos") or []
    chaves = {e.get("chave") for e in ev_remoto}
    faltando = [e for e in (local.get("eventos") or [])
                if e.get("chave") not in chaves]
    if not faltando:
        print("[unir_posted] nada a unir — o GitHub já tem tudo")
        return 0
    dados = dict(remoto)
    dados["eventos"] = ev_remoto + faltando
    with open("posted.json", "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    print(f"[unir_posted] +{len(faltando)} evento(s) local(is) "
          "unido(s) ao posted.json do GitHub")
    return 0


if __name__ == "__main__":
    sys.exit(main())
