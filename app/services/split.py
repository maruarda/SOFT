"""Rateio igualitário em centavos inteiros (IT03)."""


def dividir_igualmente(total_centavos: int, participantes_ids: list[int]) -> dict[int, int]:
    """Divide o total entre os participantes; a soma das cotas é sempre igual ao total.

    Centavos que sobram vão, um a um, para os participantes de menor ID.
    Ex.: 10000 entre [1, 2, 3] -> {1: 3334, 2: 3333, 3: 3333}.
    """
    if total_centavos <= 0 or not participantes_ids:
        raise ValueError("Valor e participantes são obrigatórios")
    ids = sorted(participantes_ids)
    if len(ids) != len(set(ids)):
        raise ValueError("Participantes duplicados")
    base, sobra = divmod(total_centavos, len(ids))
    return {usuario_id: base + (indice < sobra) for indice, usuario_id in enumerate(ids)}
