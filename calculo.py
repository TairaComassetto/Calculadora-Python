import math
import re
from collections.abc import Callable
from dataclasses import dataclass


# Formato aceito (depois de trocar a vírgula por ponto): sinal opcional, dígitos ASCII, ponto
# decimal opcional e expoente opcional. float() sozinho aceitaria também '1_000' e dígitos
# de outros alfabetos ('١٢٣'), o que não é o que ninguém quis digitar.
_FORMATO_NUMERICO = re.compile(r'[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?', re.ASCII)


def validar_numero(texto: str) -> float:
    """Converte um texto em número, validando o formato.

    Aceita ponto ou vírgula como separador decimal ('2.5' e '2,5'). Textos
    que misturam os dois ('1.000,5') ou têm várias vírgulas são recusados,
    porque não dá para saber se é separador decimal ou de milhar.
    """
    texto = texto.strip()

    if not texto:
        raise ValueError('Nenhum valor foi digitado.')

    texto_digitado = texto
    if ',' in texto:
        if '.' in texto or texto.count(',') > 1:
            raise ValueError(
                f'"{texto_digitado}" é ambíguo: use apenas um separador decimal '
                '(vírgula ou ponto), sem separador de milhar.'
            )
        texto = texto.replace(',', '.')

    if not _FORMATO_NUMERICO.fullmatch(texto):
        raise ValueError(f'"{texto_digitado}" não é um número válido.')

    valor = float(texto)

    if math.isnan(valor) or math.isinf(valor):
        raise ValueError('O valor digitado não é um número válido.')

    return valor


def _garantir_resultado_finito(resultado: float) -> float:
    """Devolve o resultado, ou lança ValueError se ele for infinito ou NaN.

    Floats do Python não estouram com erro: 1e308 * 1e308 vira 'inf'
    silenciosamente. Sem esta checagem, esse 'inf' chegaria à interface
    (e ao histórico em disco) e quebraria a formatação.
    """
    if math.isnan(resultado):
        raise ValueError('O resultado não é um número válido.')
    if math.isinf(resultado):
        raise ValueError('O resultado é grande demais para ser calculado.')
    return resultado


# --- Operações ---

def soma(parcela1: float, parcela2: float) -> float:
    """Retorna a soma entre dois números. Lança ValueError se o resultado for grande demais."""
    return _garantir_resultado_finito(parcela1 + parcela2)


def subtracao(minuendo: float, subtraendo: float) -> float:
    """Retorna 'minuendo' menos 'subtraendo'. Lança ValueError se o resultado for grande demais."""
    return _garantir_resultado_finito(minuendo - subtraendo)


def multiplicacao(fator1: float, fator2: float) -> float:
    """Retorna a multiplicação entre dois números. Lança ValueError se o resultado for grande demais."""
    return _garantir_resultado_finito(fator1 * fator2)


def divisao(dividendo: float, divisor: float) -> float:
    """Retorna a divisão entre dois números.

    Lança ZeroDivisionError se o divisor for zero, e ValueError se o
    resultado for grande demais para ser representado.
    """
    if divisor == 0:
        raise ZeroDivisionError('Não é possível dividir por zero.')
    return _garantir_resultado_finito(dividendo / divisor)


def potencia(base: float, expoente: float) -> float:
    """Retorna 'base' elevado a 'expoente'.

    Lança ZeroDivisionError para zero elevado a expoente negativo (seria
    1/0), e ValueError se o resultado não for um número real ou se for
    grande demais para ser representado.
    """
    # Entrada infinita ou NaN não é um número de verdade: recusa já, mesmo nos casos em que
    # a conta "fecha" (inf ** 0, 2 ** -inf...), para não aceitar o que as outras operações recusam.
    if not (math.isfinite(base) and math.isfinite(expoente)):
        raise ValueError('O resultado não é um número válido.')

    if base == 0 and expoente < 0:
        raise ZeroDivisionError('Não é possível elevar zero a um expoente negativo.')

    try:
        if base < 0 and expoente != int(expoente):
            raise ValueError('Não é possível elevar um número negativo a um expoente fracionário.')
        resultado = base ** expoente
    except OverflowError as erro:
        raise ValueError('O resultado é grande demais para ser calculado.') from erro

    return _garantir_resultado_finito(float(resultado))


def raiz_quadrada(numero: float) -> float:
    """Retorna a raiz quadrada de 'número'.

    Lança ValueError se 'número' for negativo, infinito ou NaN.
    """
    if numero < 0:
        raise ValueError('Não é possível calcular a raiz quadrada de um número negativo.')
    return _garantir_resultado_finito(math.sqrt(numero))


def porcentagem(percentual: float, valor: float) -> float:
    """Calcula quanto é 'percentual' por cento de 'valor'. Lança ValueError se o resultado for grande demais."""
    return _garantir_resultado_finito((percentual / 100) * valor)

# --- Catálogo de operações ---

@dataclass(frozen=True)
class Operacao:
    """Descreve uma operação disponível na calculadora."""

    nome: str
    funcao: Callable[..., float]
    simbolo: str
    ariedade: int

OPERACOES: dict[str, Operacao] = {
    '1': Operacao('Somar', soma, '+', 2),
    '2': Operacao('Subtrair', subtracao, '-', 2),
    '3': Operacao('Multiplicar', multiplicacao, 'x', 2),
    '4': Operacao('Dividir', divisao, '/', 2),
    '5': Operacao('Potência', potencia, '^', 2),
    '6': Operacao('Raiz Quadrada', raiz_quadrada, '√', 1),
    '7': Operacao('Porcentagem', porcentagem, '% de', 2),
}
