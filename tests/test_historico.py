"""Testes do histórico de cálculos (historico.py), incluindo persistência em JSON.

O esquema de cada registro é {'expressao': str, 'resultado': float} --
a expressão já vem pronta para exibição (seja "10 + 5", do terminal, ou
"9+6*2", da GUI). Isso é o que permite terminal e GUI compartilharem o
mesmo arquivo sem que um interprete errado o que o outro gravou.
"""

import json
import tempfile
import threading
from pathlib import Path

import pytest

import historico as modulo
from historico import Historico, pasta_de_dados


class TestHistorico:
    """Testes da classe Historico, usando um arquivo temporário isolado."""

    def test_comeca_vazio(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        assert Historico(arquivo).obter() == []

    def test_adiciona_registro(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('10 + 5', 15)

        registros = historico.obter()
        assert len(registros) == 1
        assert registros[0]['expressao'] == '10 + 5'
        assert registros[0]['resultado'] == 15

    def test_aceita_expressao_de_qualquer_interface(self, tmp_path):
        # O terminal grava "10 + 5" (um por operação); a GUI grava
        # "9+6*2" (expressão livre inteira). Ambas são só texto para
        # o histórico -- ele não distingue de onde vieram.
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('10 + 5', 15)
        historico.adicionar('9+6*2', 21)

        expressoes = [item['expressao'] for item in historico.obter()]
        assert expressoes == ['10 + 5', '9+6*2']

    def test_mantem_a_ordem_de_insercao(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        historico.adicionar('2 x 2', 4)

        expressoes = [item['expressao'] for item in historico.obter()]
        assert expressoes == ['1 + 1', '2 x 2']

    def test_limpar_remove_tudo(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        historico.limpar()

        assert historico.obter() == []

    def test_obter_devolve_copia_independente(self, tmp_path):
        # obter() usa deepcopy, então alterar o resultado não pode afetar
        # o histórico interno.
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)

        copia = historico.obter()
        copia.clear()
        copia.append({'expressao': '9 x 9', 'resultado': 81})

        assert len(historico.obter()) == 1
        assert historico.obter()[0]['expressao'] == '1 + 1'


class TestPersistenciaEmJson:
    """Testes específicos da persistência em disco."""

    def test_adicionar_salva_no_arquivo(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('10 + 5', 15)

        assert arquivo.exists()
        with open(arquivo, encoding='utf-8') as f:
            dados = json.load(f)
        assert dados == [{'expressao': '10 + 5', 'resultado': 15}]

    def test_nova_instancia_carrega_do_arquivo(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        Historico(arquivo).adicionar('2 ^ 3', 8)

        historico_recarregado = Historico(arquivo)
        registros = historico_recarregado.obter()
        assert len(registros) == 1
        assert registros[0]['expressao'] == '2 ^ 3'
        assert registros[0]['resultado'] == 8

    def test_limpar_apaga_conteudo_do_arquivo(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        historico.limpar()

        with open(arquivo, encoding='utf-8') as f:
            dados = json.load(f)
        assert dados == []

    def test_arquivo_inexistente_comeca_vazio_sem_erro(self, tmp_path):
        arquivo = tmp_path / 'nao_existe.json'
        assert Historico(arquivo).obter() == []

    def test_arquivo_corrompido_comeca_vazio_sem_quebrar(self, tmp_path, capsys):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text('{isso não é json válido', encoding='utf-8')

        historico = Historico(arquivo)
        assert historico.obter() == []

        # Confere que um aviso foi exibido, sem travar o programa.
        saida = capsys.readouterr().out
        assert 'histórico' in saida.lower()

    def test_formato_antigo_comeca_vazio_sem_quebrar(self, tmp_path, capsys):
        # Formato usado antes de unificar o esquema entre terminal e GUI
        # (campos 'simbolo' e 'numeros' em vez de 'expressao').
        arquivo = tmp_path / 'historico.json'
        dados_antigos = [{'simbolo': '+', 'numeros': [10, 5], 'resultado': 15}]
        arquivo.write_text(json.dumps(dados_antigos), encoding='utf-8')

        historico = Historico(arquivo)
        assert historico.obter() == []

        saida = capsys.readouterr().out
        assert 'incompatível' in saida.lower()

    def test_json_que_nao_e_uma_lista_comeca_vazio_sem_quebrar(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(json.dumps({'nao': 'e uma lista'}), encoding='utf-8')

        assert Historico(arquivo).obter() == []

    def test_arquivo_compartilhado_entre_duas_instancias(self, tmp_path):
        # Simula terminal e GUI apontando para o mesmo arquivo: uma
        # instância grava, outra (recriada, como aconteceria numa nova
        # execução) precisa enxergar o que a primeira gravou.
        arquivo = tmp_path / 'historico.json'

        historico_1 = Historico(arquivo)
        historico_1.adicionar('10 + 5', 15)  # estilo terminal

        historico_2 = Historico(arquivo)
        historico_2.adicionar('9+6*2', 21)  # estilo GUI

        historico_3 = Historico(arquivo)
        expressoes = [item['expressao'] for item in historico_3.obter()]
        assert expressoes == ['10 + 5', '9+6*2']


class TestValidacaoDosRegistros:
    """Registros com tipos errados são descartados, sem derrubar o resto."""

    VALIDO = {'expressao': '2+3', 'resultado': 5}

    @pytest.mark.parametrize(
        'registro',
        [
            {'expressao': None, 'resultado': 'abc'},
            {'expressao': 5, 'resultado': 3},
            {'expressao': '1+1', 'resultado': '2'},
            {'expressao': '1+1', 'resultado': None},
            {'expressao': '1+1', 'resultado': True},   # bool é subclasse de int
            {'expressao': '1+1', 'resultado': [2]},
            {'expressao': '1+1'},                      # falta o resultado
            'texto solto',
            42,
        ],
    )
    def test_registro_invalido_e_ignorado_e_o_resto_e_mantido(self, tmp_path, capsys, registro):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(json.dumps([self.VALIDO, registro, self.VALIDO]), encoding='utf-8')

        registros = Historico(arquivo).obter()

        assert registros == [self.VALIDO, self.VALIDO]
        assert 'ignorado' in capsys.readouterr().out.lower()

    def test_resultado_infinito_ou_nan_e_ignorado(self, tmp_path):
        # O json do Python grava e lê 'Infinity' e 'NaN', embora não sejam JSON válido.
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(
            '[{"expressao": "a", "resultado": Infinity},'
            ' {"expressao": "b", "resultado": NaN},'
            ' {"expressao": "c", "resultado": 1}]',
            encoding='utf-8',
        )
        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['c']

    def test_inteiro_grande_demais_para_float_e_ignorado(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(
            '[{"expressao": "a", "resultado": 1' + '0' * 400 + '},'
            ' {"expressao": "b", "resultado": 2}]',
            encoding='utf-8',
        )
        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['b']

    def test_inteiros_floats_e_negativos_validos_sao_mantidos(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        registros = [
            {'expressao': 'a', 'resultado': 15},
            {'expressao': 'b', 'resultado': 2.5},
            {'expressao': 'c', 'resultado': -3},
            {'expressao': 'd', 'resultado': 1e-300},
        ]
        arquivo.write_text(json.dumps(registros), encoding='utf-8')
        assert Historico(arquivo).obter() == registros


class TestArquivoIlegivel:
    """Arquivo que não é texto UTF-8 válido não pode derrubar o programa."""

    def test_bytes_invalidos_comecam_do_zero(self, tmp_path, capsys):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_bytes(b'\xff\xfe\x00 isto nao e utf-8')

        assert Historico(arquivo).obter() == []
        assert 'aviso' in capsys.readouterr().out.lower()

    def test_json_corrompido_comeca_do_zero(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text('[{"expressao": "1+1", ', encoding='utf-8')
        assert Historico(arquivo).obter() == []


class TestGravacaoSegura:
    """A gravação usa arquivo temporário, então uma falha não perde o histórico."""

    def test_adicionar_informa_se_conseguiu_salvar(self, tmp_path, monkeypatch):
        historico = Historico(tmp_path / 'historico.json')
        assert historico.adicionar('1 + 1', 2) is True

        def replace_que_falha(self, destino):
            raise OSError('sem permissão')

        monkeypatch.setattr(Path, 'replace', replace_que_falha)
        assert historico.adicionar('2 + 2', 4) is False
        # O registro continua na memória da sessão, só não foi para o disco.
        assert len(historico.obter()) == 2

    def test_limpar_informa_se_conseguiu_salvar(self, tmp_path):
        historico = Historico(tmp_path / 'historico.json')
        historico.adicionar('1 + 1', 2)
        assert historico.limpar() is True
        assert historico.obter() == []

    def test_falha_ao_limpar_mantem_memoria_e_disco_iguais(self, tmp_path, monkeypatch, capsys):
        # Antes: a lista sumia da memória, mas o arquivo antigo continuava no
        # disco, e os registros reapareciam ao reabrir sem nenhum aviso.
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        historico.adicionar('2 + 2', 4)

        def replace_que_falha(self, destino):
            raise OSError('sem permissão')

        monkeypatch.setattr(Path, 'replace', replace_que_falha)

        assert historico.limpar() is False
        assert len(historico.obter()) == 2                # memória intacta
        assert len(Historico(arquivo).obter()) == 2       # disco intacto
        assert 'não foi possível salvar' in capsys.readouterr().out.lower()

    def test_nao_sobra_arquivo_temporario(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        Historico(arquivo).adicionar('1 + 1', 2)
        assert list(tmp_path.iterdir()) == [arquivo]

    def test_falha_no_meio_da_escrita_preserva_o_arquivo_anterior(self, tmp_path, monkeypatch, capsys):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        antes = arquivo.read_text(encoding='utf-8')

        def dump_que_falha_no_meio(dados, f, **kwargs):
            f.write('[{"expressao": "cortad')   # metade do conteúdo...
            raise OSError('disco cheio')        # ...e a escrita falha

        monkeypatch.setattr('historico.json.dump', dump_que_falha_no_meio)
        historico.adicionar('2 + 2', 4)

        assert arquivo.read_text(encoding='utf-8') == antes
        assert list(tmp_path.iterdir()) == [arquivo]   # temporário removido
        assert 'não foi possível salvar' in capsys.readouterr().out.lower()

    def test_falha_ao_substituir_preserva_o_arquivo_anterior(self, tmp_path, monkeypatch, capsys):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        antes = arquivo.read_text(encoding='utf-8')

        def replace_que_falha(self, destino):
            raise OSError('sem permissão')

        monkeypatch.setattr(Path, 'replace', replace_que_falha)
        historico.adicionar('2 + 2', 4)

        assert arquivo.read_text(encoding='utf-8') == antes
        assert list(tmp_path.iterdir()) == [arquivo]
        assert 'não foi possível salvar' in capsys.readouterr().out.lower()



class TestConsultasSemCopiarTudo:
    """quantidade e ultimo() existem para a interface não copiar o histórico inteiro a cada conta."""

    def test_quantidade_e_ultimo(self, tmp_path):
        historico = Historico(tmp_path / 'historico.json')
        assert historico.quantidade == 0
        assert historico.ultimo() is None

        historico.adicionar('1 + 1', 2)
        historico.adicionar('2 + 2', 4, calculo='2.0+2')

        assert historico.quantidade == 2
        assert historico.ultimo() == {'expressao': '2 + 2', 'resultado': 4, 'calculo': '2.0+2'}

    def test_ultimo_devolve_uma_copia(self, tmp_path):
        historico = Historico(tmp_path / 'historico.json')
        historico.adicionar('1 + 1', 2)

        historico.ultimo()['expressao'] = 'alterado por fora'

        assert historico.ultimo()['expressao'] == '1 + 1'

    def test_registros_que_nao_foram_gravados_tambem_contam(self, tmp_path, monkeypatch):
        historico = Historico(tmp_path / 'historico.json')
        historico.adicionar('1 + 1', 2)

        def replace_que_falha(self, destino):
            raise OSError('sem permissão')

        monkeypatch.setattr(Path, 'replace', replace_que_falha)
        historico.adicionar('2 + 2', 4)

        assert historico.quantidade == 2
        assert historico.ultimo()['expressao'] == '2 + 2'

    def test_acompanha_o_que_outra_calculadora_gravou(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        este, outro = Historico(arquivo), Historico(arquivo)
        outro.adicionar('9 + 9', 18)

        este.adicionar('1 + 1', 2)

        assert este.quantidade == 2
        assert este.ultimo()['expressao'] == '1 + 1'


class TestCopiaDoArquivoCorrompido:
    """Um histórico corrompido não é apagado em silêncio: ganha uma cópia antes de ser substituído."""

    TRUNCADO = '[\n {"expressao":"1+1","resultado":2},\n {"expressao":"2+2","resultado":4}\n  ,'

    @staticmethod
    def _copias(pasta):
        return sorted(p for p in pasta.iterdir() if '.corrompido-' in p.name)

    @pytest.mark.parametrize('conteudo', [
        TRUNCADO.encode('utf-8'),                       # JSON cortado no meio
        b'\xff\xfe\x00 isto nao e utf-8',                # bytes que não são texto
        b'{"expressao": "1+1", "resultado": 2}',        # JSON válido, mas não é uma lista
    ], ids=['json_truncado', 'bytes_invalidos', 'formato_incompativel'])
    def test_guarda_uma_copia_identica_antes_de_sobrescrever(self, tmp_path, conteudo, capsys):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_bytes(conteudo)
        historico = Historico(arquivo)

        assert historico.adicionar('9 + 9', 18) is True

        copias = self._copias(tmp_path)
        assert len(copias) == 1
        assert copias[0].read_bytes() == conteudo               # nada do original se perdeu
        assert historico.copia_de_seguranca == copias[0]
        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['9 + 9']
        saida = capsys.readouterr().out.lower()
        assert 'cópia' in saida
        assert saida.count('começando do zero') == 1      # o aviso de leitura aparece uma vez, não a cada gravação

    def test_registros_descartados_por_serem_invalidos_tambem_ficam_na_copia(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        original = json.dumps([{'expressao': '1+1', 'resultado': 2}, {'expressao': 5, 'resultado': 3}])
        arquivo.write_text(original, encoding='utf-8')

        Historico(arquivo).adicionar('9 + 9', 18)

        assert [c.read_text(encoding='utf-8') for c in self._copias(tmp_path)] == [original]

    @pytest.mark.parametrize('conteudo', ['', '[]', '[{"expressao": "1+1", "resultado": 2}]'], ids=['vazio', 'lista_vazia', 'saudavel'])
    def test_arquivo_vazio_ou_saudavel_nao_gera_copia(self, tmp_path, conteudo):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(conteudo, encoding='utf-8')
        historico = Historico(arquivo)

        historico.adicionar('9 + 9', 18)
        historico.adicionar('8 + 8', 16)

        assert self._copias(tmp_path) == []
        assert historico.copia_de_seguranca is None

    def test_arquivo_que_nao_existe_nao_gera_copia(self, tmp_path):
        historico = Historico(tmp_path / 'historico.json')
        historico.adicionar('1 + 1', 2)
        assert self._copias(tmp_path) == []

    def test_corrupcoes_seguidas_nao_sobrescrevem_a_copia_anterior(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)

        for n, ordem in enumerate(['primeira', 'segunda', 'terceira', 'quarta']):
            arquivo.write_text(f'{ordem} corrupção', encoding='utf-8')
            historico.adicionar(f'{n} + {n}', 2 * n)          # todas dentro do mesmo segundo, sem esperar

        copias = self._copias(tmp_path)
        assert len({c.name for c in copias}) == 4
        assert sorted(c.read_text(encoding='utf-8') for c in copias) == [
            'primeira corrupção', 'quarta corrupção', 'segunda corrupção', 'terceira corrupção',
        ]

    def test_se_nao_consegue_guardar_a_copia_nao_sobrescreve(self, tmp_path, monkeypatch, capsys):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(self.TRUNCADO, encoding='utf-8')
        historico = Historico(arquivo)

        def copia_que_falha(origem, destino):
            raise OSError('disco cheio')

        monkeypatch.setattr('historico.shutil.copy2', copia_que_falha)

        assert historico.adicionar('9 + 9', 18) is False
        assert arquivo.read_text(encoding='utf-8') == self.TRUNCADO     # o original continua lá
        assert [r['expressao'] for r in historico.obter()] == ['9 + 9']   # e o registro fica pendente
        assert 'nada foi alterado' in capsys.readouterr().out.lower()

    def test_arquivo_que_existe_mas_nao_pode_ser_lido_nao_e_sobrescrito(self, tmp_path, monkeypatch):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text('[{"expressao": "1+1", "resultado": 2}]', encoding='utf-8')
        historico = Historico(arquivo)

        abrir = open

        def abrir_que_nega_a_leitura(caminho, *args, **kwargs):
            modo = args[0] if args else kwargs.get('mode', 'r')
            if Path(caminho) == arquivo and 'r' in modo:
                raise PermissionError('arquivo em uso')
            return abrir(caminho, *args, **kwargs)

        monkeypatch.setattr('builtins.open', abrir_que_nega_a_leitura)
        assert historico.adicionar('9 + 9', 18) is False
        monkeypatch.undo()

        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['1+1']   # nada foi apagado
        assert self._copias(tmp_path) == []


class TestFalhasPassageirasDeAcesso:
    """No Windows, um arquivo que outro programa está usando recusa a troca/leitura por instantes.

    Isso aparece como PermissionError e costuma passar sozinho: tentar de novo
    evita perder um registro (ou travar a calculadora) por causa de um tropeço.
    """

    @staticmethod
    def _sem_espera(monkeypatch):
        monkeypatch.setattr(modulo, 'INTERVALO_DE_ACESSO', 0)

    def test_troca_do_arquivo_tenta_de_novo_se_ele_estiver_em_uso(self, tmp_path, monkeypatch):
        self._sem_espera(monkeypatch)
        historico = Historico(tmp_path / 'historico.json')
        original = Path.replace
        chamadas = []

        def replace_ocupado_duas_vezes(self, destino):
            chamadas.append(1)
            if len(chamadas) <= 2:
                raise PermissionError('arquivo em uso por outro programa')
            return original(self, destino)

        monkeypatch.setattr(Path, 'replace', replace_ocupado_duas_vezes)

        assert historico.adicionar('1 + 1', 2) is True
        assert len(chamadas) == 3
        assert [r['expressao'] for r in Historico(tmp_path / 'historico.json').obter()] == ['1 + 1']

    def test_troca_que_continua_negada_falha_sem_perder_o_arquivo(self, tmp_path, monkeypatch, capsys):
        self._sem_espera(monkeypatch)
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        antes = arquivo.read_text(encoding='utf-8')
        chamadas = []

        def replace_sempre_ocupado(self, destino):
            chamadas.append(1)
            raise PermissionError('arquivo em uso por outro programa')

        monkeypatch.setattr(Path, 'replace', replace_sempre_ocupado)

        assert historico.adicionar('2 + 2', 4) is False
        assert len(chamadas) == modulo.TENTATIVAS_DE_ACESSO            # insistiu, mas não para sempre
        assert arquivo.read_text(encoding='utf-8') == antes
        assert list(tmp_path.iterdir()) == [arquivo]                   # sem temporário sobrando
        assert 'não foi possível salvar' in capsys.readouterr().out.lower()

    def test_outros_erros_nao_sao_repetidos(self, tmp_path, monkeypatch):
        self._sem_espera(monkeypatch)
        historico = Historico(tmp_path / 'historico.json')
        chamadas = []

        def replace_que_falha(self, destino):
            chamadas.append(1)
            raise OSError('disco cheio')

        monkeypatch.setattr(Path, 'replace', replace_que_falha)
        assert historico.adicionar('1 + 1', 2) is False
        assert len(chamadas) == 1

    def test_leitura_tenta_de_novo_se_o_arquivo_estiver_em_uso(self, tmp_path, monkeypatch, capsys):
        self._sem_espera(monkeypatch)
        arquivo = tmp_path / 'historico.json'
        Historico(arquivo).adicionar('1 + 1', 2)

        abrir = open
        negadas = []

        def abrir_ocupado_duas_vezes(caminho, *args, **kwargs):
            modo = args[0] if args else kwargs.get('mode', 'r')
            if Path(caminho) == arquivo and 'r' in modo and len(negadas) < 2:
                negadas.append(1)
                raise PermissionError('arquivo em uso por outro programa')
            return abrir(caminho, *args, **kwargs)

        monkeypatch.setattr('builtins.open', abrir_ocupado_duas_vezes)
        registros = Historico(arquivo).obter()
        monkeypatch.undo()

        assert [r['expressao'] for r in registros] == ['1 + 1']
        assert len(negadas) == 2
        assert 'aviso' not in capsys.readouterr().out.lower()

    def test_arquivo_que_some_durante_a_leitura_conta_como_inexistente(self, tmp_path, monkeypatch):
        self._sem_espera(monkeypatch)
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text('[]', encoding='utf-8')
        historico = Historico(arquivo)

        abrir = open

        def abrir_arquivo_que_sumiu(caminho, *args, **kwargs):
            modo = args[0] if args else kwargs.get('mode', 'r')
            if Path(caminho) == arquivo and 'r' in modo:
                raise FileNotFoundError('o arquivo foi apagado agora há pouco')
            return abrir(caminho, *args, **kwargs)

        monkeypatch.setattr('builtins.open', abrir_arquivo_que_sumiu)
        assert historico.adicionar('1 + 1', 2) is True       # não trata como "arquivo ilegível"
        monkeypatch.undo()

        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['1 + 1']


class TestPastaDeDados:
    """O histórico fica numa pasta de dados do usuário, não junto ao código."""

    def test_variavel_de_ambiente_tem_prioridade(self, tmp_path):
        ambiente = {'CALCULADORA_DADOS': str(tmp_path), 'APPDATA': 'outro'}
        assert pasta_de_dados(plataforma='win32', ambiente=ambiente) == tmp_path

    def test_variavel_vazia_e_ignorada(self, tmp_path):
        esperado = tmp_path / '.local' / 'share' / 'Calculadora'
        assert pasta_de_dados(plataforma='linux', ambiente={'CALCULADORA_DADOS': ''}, casa=tmp_path) == esperado

    def test_windows_usa_appdata(self, tmp_path):
        assert pasta_de_dados(plataforma='win32', ambiente={'APPDATA': str(tmp_path)}) == tmp_path / 'Calculadora'

    def test_windows_sem_appdata_usa_a_pasta_do_usuario(self, tmp_path):
        esperado = tmp_path / 'AppData' / 'Roaming' / 'Calculadora'
        assert pasta_de_dados(plataforma='win32', ambiente={}, casa=tmp_path) == esperado

    def test_macos(self, tmp_path):
        esperado = tmp_path / 'Library' / 'Application Support' / 'Calculadora'
        assert pasta_de_dados(plataforma='darwin', ambiente={}, casa=tmp_path) == esperado

    def test_linux_usa_xdg_data_home(self, tmp_path):
        assert pasta_de_dados(plataforma='linux', ambiente={'XDG_DATA_HOME': str(tmp_path)}) == tmp_path / 'Calculadora'

    def test_linux_sem_xdg_usa_local_share(self, tmp_path):
        esperado = tmp_path / '.local' / 'share' / 'Calculadora'
        assert pasta_de_dados(plataforma='linux', ambiente={}, casa=tmp_path) == esperado

    def test_arquivo_padrao_nao_fica_junto_ao_codigo(self):
        assert modulo.ARQUIVO_HISTORICO.name == 'historico.json'
        assert modulo.ARQUIVO_HISTORICO.parent != Path(modulo.__file__).parent

    def test_dados_dos_testes_ficam_fora_da_pasta_do_usuario(self):
        # tests/conftest.py troca a pasta por uma temporária: os testes nunca
        # leem nem gravam o histórico real.
        assert Path(tempfile.gettempdir()) in modulo.ARQUIVO_HISTORICO.parents

    def test_exporta_o_caminho_do_arquivo(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        assert Historico(arquivo).arquivo == arquivo


class TestCriacaoDaPasta:
    def test_cria_a_pasta_de_dados_ao_salvar(self, tmp_path):
        arquivo = tmp_path / 'a' / 'b' / 'historico.json'
        assert Historico(arquivo).adicionar('1 + 1', 2) is True
        assert arquivo.exists()

    def test_nao_cria_nada_so_por_abrir(self, tmp_path):
        arquivo = tmp_path / 'a' / 'historico.json'
        Historico(arquivo)
        assert not arquivo.parent.exists()

    def test_pasta_impossivel_de_criar_avisa_sem_quebrar(self, tmp_path, capsys):
        bloqueio = tmp_path / 'arquivo_comum'
        bloqueio.write_text('x', encoding='utf-8')   # uma pasta NÃO pode ser criada dentro de um arquivo
        historico = Historico(bloqueio / 'dados' / 'historico.json')

        assert historico.adicionar('1 + 1', 2) is False
        assert 'não foi possível salvar' in capsys.readouterr().out.lower()
        assert len(historico.obter()) == 1   # continua na sessão


class TestInstanciasSimultaneas:
    """Duas calculadoras abertas ao mesmo tempo não perdem registros uma da outra."""

    def test_duas_instancias_guardam_os_registros_das_duas(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        a, b = Historico(arquivo), Historico(arquivo)

        a.adicionar('1 + 1', 2)
        b.adicionar('2 + 2', 4)   # antes, isto apagava o registro da instância 'a'

        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['1 + 1', '2 + 2']

    def test_a_instancia_passa_a_ver_o_que_a_outra_gravou_ao_adicionar(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        a, b = Historico(arquivo), Historico(arquivo)
        a.adicionar('1 + 1', 2)
        b.adicionar('2 + 2', 4)
        assert [r['expressao'] for r in b.obter()] == ['1 + 1', '2 + 2']

    def test_recarregar_traz_o_que_outra_instancia_gravou(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        a, b = Historico(arquivo), Historico(arquivo)
        b.adicionar('5 + 5', 10)

        assert a.obter() == []
        a.recarregar()
        assert [r['expressao'] for r in a.obter()] == ['5 + 5']

    def test_limpar_numa_instancia_vale_para_a_outra(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        a = Historico(arquivo)
        a.adicionar('1 + 1', 2)
        b = Historico(arquivo)

        a.limpar()
        b.adicionar('7 + 7', 14)

        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['7 + 7']

    def test_gravacoes_simultaneas_nunca_corrompem_o_arquivo(self, tmp_path):
        # Sem trava, duas gravações no mesmo instante podem fazer um registro se perder,
        # mas o arquivo nunca fica quebrado: cada gravação é um temporário próprio,
        # trocado de uma vez pelo original.
        arquivo = tmp_path / 'historico.json'

        def trabalhar(numero: int) -> None:
            historico = Historico(arquivo)
            for i in range(10):
                historico.adicionar(f't{numero}-{i}', i)

        threads = [threading.Thread(target=trabalhar, args=(n,)) for n in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        dados = json.loads(arquivo.read_text(encoding='utf-8'))   # continua sendo um JSON válido
        assert 1 <= len(dados) <= 4 * 10
        assert all(Historico._registro_valido(r) for r in dados)


class TestContaExataNoRegistro:
    """O registro mostra o texto da tela; a conta exata fica à parte, quando difere."""

    def test_sem_conta_exata_o_registro_fica_como_sempre(self, tmp_path):
        historico = Historico(tmp_path / 'historico.json')
        historico.adicionar('2+3', 5)
        assert historico.obter() == [{'expressao': '2+3', 'resultado': 5}]

    def test_guarda_a_conta_exata_quando_ela_e_diferente(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        Historico(arquivo).adicionar('0.3333333333*3', 1.0, calculo='0.3333333333333333*3')

        registro = Historico(arquivo).obter()[0]
        assert registro == {'expressao': '0.3333333333*3', 'resultado': 1.0, 'calculo': '0.3333333333333333*3'}

    def test_conta_exata_igual_ao_texto_nao_e_guardada(self, tmp_path):
        historico = Historico(tmp_path / 'historico.json')
        historico.adicionar('2+3', 5, calculo='2+3')
        assert 'calculo' not in historico.obter()[0]

    def test_conta_exata_vazia_ou_none_nao_e_guardada(self, tmp_path):
        historico = Historico(tmp_path / 'historico.json')
        historico.adicionar('2+3', 5, calculo=None)
        assert historico.obter() == [{'expressao': '2+3', 'resultado': 5}]

    def test_registro_antigo_sem_o_campo_continua_valido(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(json.dumps([{'expressao': '1 + 1', 'resultado': 2}]), encoding='utf-8')
        assert Historico(arquivo).obter() == [{'expressao': '1 + 1', 'resultado': 2}]

    @pytest.mark.parametrize('calculo', [5, None, ['1+1'], {'a': 1}, True])
    def test_conta_exata_que_nao_e_texto_invalida_o_registro(self, tmp_path, capsys, calculo):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(
            json.dumps([{'expressao': '1+1', 'resultado': 2, 'calculo': calculo}, {'expressao': '2+2', 'resultado': 4}]),
            encoding='utf-8',
        )
        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['2+2']
        assert 'ignorado' in capsys.readouterr().out.lower()

    def test_a_conta_exata_sobrevive_a_gravacoes_seguintes(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        a = Historico(arquivo)
        a.adicionar('0.3333333333*3', 1.0, calculo='0.3333333333333333*3')
        Historico(arquivo).adicionar('1+1', 2)       # outra instância regrava o arquivo inteiro
        assert Historico(arquivo).obter()[0]['calculo'] == '0.3333333333333333*3'


class TestLimparProtegeArquivoCorrompido:
    """limpar() passa pela mesma verificação de integridade que adicionar()."""

    TRUNCADO = TestCopiaDoArquivoCorrompido.TRUNCADO

    @staticmethod
    def _copias(pasta):
        return sorted(p for p in pasta.iterdir() if '.corrompido-' in p.name)

    @pytest.mark.parametrize('conteudo', [
        TRUNCADO.encode('utf-8'),                       # JSON cortado no meio
        b'\xff\xfe\x00 isto nao e utf-8',                # bytes que não são texto
        b'{"expressao": "1+1", "resultado": 2}',        # JSON válido, mas não é uma lista
        b'[{"expressao": "1+1", "resultado": 2}, {"expressao": 5, "resultado": 3}]',   # parte inválida
    ], ids=['json_truncado', 'bytes_invalidos', 'formato_incompativel', 'registro_invalido'])
    def test_limpar_guarda_uma_copia_antes_de_apagar(self, tmp_path, conteudo, capsys):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_bytes(conteudo)
        historico = Historico(arquivo)

        assert historico.limpar() is True

        copias = self._copias(tmp_path)
        assert len(copias) == 1
        assert copias[0].read_bytes() == conteudo               # nada do original se perdeu
        assert historico.copia_de_seguranca == copias[0]
        assert Historico(arquivo).obter() == []                 # e o histórico foi mesmo limpo
        assert 'cópia' in capsys.readouterr().out.lower()

    def test_limpar_nao_apaga_se_nao_consegue_guardar_a_copia(self, tmp_path, monkeypatch, capsys):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(self.TRUNCADO, encoding='utf-8')
        historico = Historico(arquivo)

        def copia_que_falha(origem, destino):
            raise OSError('disco cheio')

        monkeypatch.setattr('historico.shutil.copy2', copia_que_falha)

        assert historico.limpar() is False
        assert arquivo.read_text(encoding='utf-8') == self.TRUNCADO     # o original continua lá
        assert 'nada foi alterado' in capsys.readouterr().out.lower()

    def test_limpar_nao_apaga_arquivo_que_existe_mas_nao_pode_ser_lido(self, tmp_path, monkeypatch):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text('[{"expressao": "1+1", "resultado": 2}]', encoding='utf-8')
        historico = Historico(arquivo)

        abrir = open

        def abrir_que_nega_a_leitura(caminho, *args, **kwargs):
            modo = args[0] if args else kwargs.get('mode', 'r')
            if Path(caminho) == arquivo and 'r' in modo:
                raise PermissionError('arquivo em uso')
            return abrir(caminho, *args, **kwargs)

        monkeypatch.setattr('builtins.open', abrir_que_nega_a_leitura)
        assert historico.limpar() is False
        monkeypatch.undo()

        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['1+1']   # nada foi apagado
        assert self._copias(tmp_path) == []

    @pytest.mark.parametrize('conteudo', ['', '[]', '[{"expressao": "1+1", "resultado": 2}]'], ids=['vazio', 'lista_vazia', 'saudavel'])
    def test_limpar_arquivo_vazio_ou_saudavel_nao_gera_copia(self, tmp_path, conteudo):
        arquivo = tmp_path / 'historico.json'
        arquivo.write_text(conteudo, encoding='utf-8')
        historico = Historico(arquivo)

        assert historico.limpar() is True

        assert self._copias(tmp_path) == []
        assert historico.copia_de_seguranca is None
        assert Historico(arquivo).obter() == []


class TestAdicionarValidaOsDados:
    """adicionar() recusa o que o próprio histórico recusaria ao carregar o arquivo."""

    @pytest.mark.parametrize('resultado', [
        float('inf'), float('-inf'), float('nan'), 10 ** 400,
    ], ids=['inf', '-inf', 'nan', 'int_gigante'])
    def test_resultado_nao_finito_e_recusado(self, tmp_path, resultado):
        historico = Historico(tmp_path / 'historico.json')
        with pytest.raises(ValueError, match='resultado'):
            historico.adicionar('5 / 0', resultado)

    @pytest.mark.parametrize('resultado', [True, False, '2', None, [2], 1 + 2j],
                             ids=['True', 'False', 'texto', 'None', 'lista', 'complexo'])
    def test_resultado_que_nao_e_numero_e_recusado(self, tmp_path, resultado):
        historico = Historico(tmp_path / 'historico.json')
        with pytest.raises(TypeError, match='resultado'):
            historico.adicionar('teste', resultado)

    @pytest.mark.parametrize('expressao', [5, None, b'1+1', ['1+1']], ids=['int', 'None', 'bytes', 'lista'])
    def test_expressao_que_nao_e_texto_e_recusada(self, tmp_path, expressao):
        historico = Historico(tmp_path / 'historico.json')
        with pytest.raises(TypeError, match='expressao'):
            historico.adicionar(expressao, 2)

    @pytest.mark.parametrize('calculo', [5, 1.5, b'1+1', ['1+1']], ids=['int', 'float', 'bytes', 'lista'])
    def test_calculo_que_nao_e_texto_e_recusado(self, tmp_path, calculo):
        historico = Historico(tmp_path / 'historico.json')
        with pytest.raises(TypeError, match='calculo'):
            historico.adicionar('1 + 1', 2, calculo=calculo)

    def test_dado_recusado_nao_entra_na_memoria_nem_no_disco(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        antes = arquivo.read_bytes()

        for ruim in (float('inf'), float('nan'), True):
            with pytest.raises((TypeError, ValueError)):
                historico.adicionar('ruim', ruim)

        assert [r['expressao'] for r in historico.obter()] == ['1 + 1']   # nada pendente
        assert historico.quantidade == 1
        assert arquivo.read_bytes() == antes                              # e o arquivo não mudou

    def test_recusar_um_dado_nao_atrapalha_os_proximos(self, tmp_path):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        with pytest.raises(ValueError):
            historico.adicionar('ruim', float('nan'))

        assert historico.adicionar('1 + 1', 2) is True
        assert [r['expressao'] for r in Historico(arquivo).obter()] == ['1 + 1']

    @pytest.mark.parametrize('resultado', [0, -3, 2, 0.5, -1e300, 10 ** 300], ids=repr)
    def test_numeros_finitos_continuam_aceitos(self, tmp_path, resultado):
        historico = Historico(tmp_path / 'historico.json')
        assert historico.adicionar('x', resultado) is True
        assert Historico(tmp_path / 'historico.json').obter()[0]['resultado'] == resultado

    def test_tudo_que_adicionar_aceita_o_carregamento_tambem_aceita(self, tmp_path, capsys):
        arquivo = tmp_path / 'historico.json'
        historico = Historico(arquivo)
        historico.adicionar('1 + 1', 2)
        historico.adicionar('1/3 + 1', 1.3333333333333333, calculo='0.3333333333333333 + 1')
        historico.adicionar('', 0)                                      # vazio é texto, como sempre foi aceito
        capsys.readouterr()

        recarregado = Historico(arquivo)
        assert len(recarregado.obter()) == 3
        assert 'ignorado' not in capsys.readouterr().out.lower()
