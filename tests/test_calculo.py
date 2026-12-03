"""Testes da lógica matemática (calculo.py)."""

import math

import pytest

from calculo import (
    OPERACOES,
    divisao,
    multiplicacao,
    porcentagem,
    potencia,
    raiz_quadrada,
    soma,
    subtracao,
    validar_numero,
)


class TestValidarNumero:
    """Testes de validar_numero: conversão de texto para número."""

    @pytest.mark.parametrize(
        'texto, esperado',
        [('5', 5.0), ('  7  ', 7.0), ('-3.5', -3.5), ('2e3', 2000.0), ('0', 0.0)],
    )
    def test_converte_textos_validos(self, texto, esperado):
        assert validar_numero(texto) == esperado

    @pytest.mark.parametrize('texto', ['', '   ', 'abc', '1 2', 'nan', 'inf', ',', ',,'])
    def test_rejeita_textos_invalidos(self, texto):
        with pytest.raises(ValueError):
            validar_numero(texto)

    @pytest.mark.parametrize('texto', ['1_000', '1__0', '_1', '١٢٣', '٣,٥', '0x10', '1e', '--5', '5-'])
    def test_rejeita_formatos_que_o_float_do_python_aceitaria(self, texto):
        # float('1_000') vale 1000 e float('١٢٣') vale 123: nenhum dos dois é algo que alguém digita de propósito.
        with pytest.raises(ValueError, match='não é um número válido'):
            validar_numero(texto)

    @pytest.mark.parametrize(
        'texto, esperado',
        [('5,5', 5.5), ('  3,14  ', 3.14), ('-2,5', -2.5), ('0,001', 0.001), ('1,', 1.0), (',5', 0.5)],
    )
    def test_aceita_virgula_como_separador_decimal(self, texto, esperado):
        # Padrão brasileiro: a tecla decimal do teclado numérico gera vírgula.
        assert validar_numero(texto) == esperado

    @pytest.mark.parametrize('texto', ['1.000,5', '1,000.5', '1,000,5', '1,5,', '1,5,5'])
    def test_rejeita_virgula_ambigua_com_mensagem_clara(self, texto):
        # Misturar ponto e vírgula, ou ter várias vírgulas, não permite saber
        # se é separador decimal ou de milhar: melhor recusar do que adivinhar.
        with pytest.raises(ValueError, match='separador decimal'):
            validar_numero(texto)

    def test_rejeita_numero_grande_demais(self):
        # 1e400 é maior que o float máximo representável -> vira infinito
        with pytest.raises(ValueError):
            validar_numero('1e400')


class TestOperacoesBasicas:
    """Testes das quatro operações básicas."""

    def test_soma(self):
        assert soma(2, 3) == 5
        assert soma(-1, 1) == 0
        assert soma(2.5, 2.5) == 5.0

    def test_subtracao_respeita_a_ordem(self):
        # subtracao(a, b) -> a - b. No main.py, a pergunta "De qual número
        # você quer subtrair?" alimenta o 'a', e "Quanto?" alimenta o 'b'.
        assert subtracao(10, 3) == 7
        assert subtracao(3, 10) == -7

    def test_multiplicacao(self):
        assert multiplicacao(4, 2.5) == 10
        assert multiplicacao(7, 0) == 0

    def test_divisao(self):
        assert divisao(10, 4) == 2.5

    def test_divisao_por_zero_levanta_erro(self):
        with pytest.raises(ZeroDivisionError):
            divisao(10, 0)


class TestPotencia:
    """Testes de potencia, incluindo os casos que causavam o bug original."""

    def test_calculo_simples(self):
        assert potencia(2, 3) == 8
        assert potencia(9, 0.5) == 3
        assert potencia(5, 0) == 1

    def test_expoente_negativo(self):
        # Expoente negativo é matematicamente válido (1 / base**|expoente|).
        assert potencia(2, -1) == 0.5
        assert potencia(2, -2) == 0.25

    def test_base_negativa_com_expoente_inteiro_funciona(self):
        assert potencia(-2, 3) == -8
        assert potencia(-2, 2) == 4

    def test_base_negativa_com_expoente_fracionario_levanta_erro(self):
        # Antes da correção, isso retornava um número complexo e quebrava
        # o programa ao tentar formatar o resultado.
        with pytest.raises(ValueError):
            potencia(-8, 0.5)

    def test_resultado_grande_demais_levanta_value_error(self):
        # Antes da correção, isso derrubava o programa com OverflowError
        # não tratado.
        with pytest.raises(ValueError):
            potencia(10.0, 1000)

    def test_zero_com_expoente_negativo_levanta_erro_em_portugues(self):
        # 0^-1 seria 1/0. Antes da correção, a mensagem vinha em inglês
        # direto do Python ("0.0 cannot be raised to a negative power").
        with pytest.raises(ZeroDivisionError, match='zero'):
            potencia(0, -1)

    def test_zero_com_expoente_zero_ou_positivo_funciona(self):
        assert potencia(0, 2) == 0
        assert potencia(0, 0) == 1


class TestResultadoForaDeFaixa:
    """Resultados infinitos devem virar ValueError, nunca vazar para a interface.

    Antes da correção, algo como 1e308 * 1e308 retornava 'inf', e o
    formatar_numero() quebrava o programa com OverflowError ao tentar
    exibir o resultado. Além disso, 'inf' também não é um valor JSON válido,
    então poderia corromper o histórico salvo em disco.
    """

    @pytest.mark.parametrize(
        'funcao, argumentos',
        [
            (soma, (1e308, 1e308)),
            (subtracao, (-1e308, 1e308)),
            (multiplicacao, (1e200, 1e200)),
            (divisao, (1e308, 1e-308)),
            (porcentagem, (1e308, 1e308)),
        ],
    )
    def test_resultado_infinito_levanta_value_error(self, funcao, argumentos):
        with pytest.raises(ValueError, match='grande demais'):
            funcao(*argumentos)

    def test_valores_grandes_mas_representaveis_continuam_funcionando(self):
        assert soma(1e308, 1) == 1e308
        assert multiplicacao(1e100, 1e100) == 1e200


class TestEntradasNaoFinitas:
    """A interface nunca envia nan/inf (validar_numero os rejeita), mas as funções
    não podem depender disso: devem recusar com ValueError, como as demais operações."""

    NAN = float('nan')
    INF = float('inf')

    @pytest.mark.parametrize(
        'base, expoente',
        [
            (NAN, 2), (2, NAN), (NAN, NAN), (-2, NAN), (0, NAN),
            (2, INF), (INF, 2), (-2, INF), (-2, -INF), (INF, 1), (-INF, 3), (INF, INF),
            # infinito na entrada, mesmo quando a conta "fecharia" em um número finito:
            (INF, 0), (INF, -1), (1, INF), (0.5, INF), (2, -INF), (0, INF), (0, -INF), (-1, INF),
        ],
    )
    def test_potencia_com_nan_ou_infinito_levanta_value_error(self, base, expoente):
        with pytest.raises(ValueError, match='não é um número válido'):
            potencia(base, expoente)

    def test_raiz_de_nan_levanta_value_error(self):
        with pytest.raises(ValueError, match='não é um número válido'):
            raiz_quadrada(self.NAN)

    def test_raiz_de_infinito_levanta_value_error(self):
        with pytest.raises(ValueError, match='grande demais'):
            raiz_quadrada(self.INF)

    def test_casos_normais_continuam_iguais(self):
        assert potencia(2, 10) == 1024
        assert potencia(-2, 3) == -8
        assert potencia(2, -1) == 0.5
        assert raiz_quadrada(2) == pytest.approx(1.4142135623730951)


class TestRaizQuadrada:
    """Testes de raiz_quadrada."""

    def test_calculo_simples(self):
        assert raiz_quadrada(16) == 4
        assert raiz_quadrada(0) == 0

    def test_numero_negativo_levanta_erro(self):
        with pytest.raises(ValueError):
            raiz_quadrada(-9)


class TestPorcentagem:
    """Testes de porcentagem."""

    def test_calculo_simples(self):
        assert porcentagem(10, 200) == 20
        assert porcentagem(50, 80) == 40

    def test_zero_por_cento(self):
        assert porcentagem(0, 500) == 0

    def test_percentual_negativo(self):
        # percentual negativo é matematicamente válido (ex: um desconto
        # invertido, ou uma redução expressa como percentual negativo).
        assert porcentagem(-10, 200) == -20

    def test_percentual_acima_de_cem(self):
        # 150% de 200 é um valor maior que o próprio 'valor' -- comportamento
        # esperado, não deveria ser bloqueado.
        assert porcentagem(150, 200) == 300


class TestCatalogoDeOperacoes:
    """Testes do dicionário OPERACOES e da classe Operacao."""

    def test_todas_as_operacoes_executam_sem_erro(self):
        for operacao in OPERACOES.values():
            argumentos = [4.0] * operacao.ariedade
            resultado = operacao.funcao(*argumentos)
            assert isinstance(resultado, float)
            assert math.isfinite(resultado)

    def test_codigos_do_menu_sao_os_esperados(self):
        assert set(OPERACOES) == {'1', '2', '3', '4', '5', '6', '7'}

    def test_ariedade_bate_com_a_operacao(self):
        # Só a raiz quadrada pede um único número; as demais pedem dois.
        assert OPERACOES['6'].ariedade == 1
        for codigo, operacao in OPERACOES.items():
            if codigo != '6':
                assert operacao.ariedade == 2
