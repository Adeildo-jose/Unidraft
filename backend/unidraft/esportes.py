"""Catálogo de esportes oferecidos pela UFRPE."""

ESPORTES_INDIVIDUAIS: tuple[str, ...] = (
    "Atletismo",
    "Atletismo Paralímpico",
    "Judô",
    "Judô Paralímpico",
    "Natação",
    "Natação Paralímpica",
    "Tênis de Mesa",
    "Tênis de Mesa em Cadeira de Rodas",
)

ESPORTES_COLETIVOS: tuple[str, ...] = (
    "Basquete",
    "Basquete de Cadeira de Rodas",
    "Futebol",
    "Futebol de 5",
    "Futsal",
    "Handebol",
    "Vôlei",
    "Vôlei Sentado",
)

TODOS_ESPORTES: frozenset[str] = frozenset(ESPORTES_INDIVIDUAIS + ESPORTES_COLETIVOS)


def esporte_valido(nome: str) -> bool:
    return nome in TODOS_ESPORTES
