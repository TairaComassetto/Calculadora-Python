"""Armazenamento do histórico de cálculos, com persistência em JSON."""

import json
import math
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Callable, Mapping
from contextlib import suppress
from copy import deepcopy
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Any, TypedDict, TypeVar

T = TypeVar('T')

NOME_DA_PASTA = 'Calculadora'
VARIAVEL_PASTA_DE_DADOS = 'CALCULADORA_DADOS'

# Falhas passageiras de acesso (ver _com_novas_tentativas).
TENTATIVAS_DE_ACESSO = 8
INTERVALO_DE_ACESSO = 0.05


def pasta_de_dados(
    plataforma: str | None = None,
    ambiente: Mapping[str, str] | None = None,
    casa: Path | None = None,
) -> Path:
    """Devolve a pasta onde o programa guarda os dados do usuário.

    Gravar junto ao código falha quando o programa fica numa pasta protegida
    (como Arquivos de Programas). Cada sistema tem um lugar próprio para
    dados de aplicativos:

    - Windows: %APPDATA%\\Calculadora
    - macOS:   ~/Library/Application Support/Calculadora
    - Linux:   $XDG_DATA_HOME/Calculadora (ou ~/.local/share/Calculadora)

    A variável de ambiente CALCULADORA_DADOS, se existir, escolhe outra pasta
    (útil para uma instalação portátil e para os testes).

    Só calcula o caminho: nada é criado antes de realmente gravar.
    """
    plataforma = sys.platform if plataforma is None else plataforma
    ambiente = os.environ if ambiente is None else ambiente
    casa = Path.home() if casa is None else casa

    escolhida = ambiente.get(VARIAVEL_PASTA_DE_DADOS)
    if escolhida:
        return Path(escolhida)

    if plataforma == 'win32':
        base = Path(ambiente.get('APPDATA') or casa / 'AppData' / 'Roaming')
    elif plataforma == 'darwin':
        base = casa / 'Library' / 'Application Support'
    else:
        base = Path(ambiente.get('XDG_DATA_HOME') or casa / '.local' / 'share')

    return base / NOME_DA_PASTA


ARQUIVO_HISTORICO = pasta_de_dados() / 'historico.json'

class _RegistroBasico(TypedDict):
    expressao: str
    resultado: float


class Registro(_RegistroBasico, total=False):
    """Um cálculo do histórico: a expressão como exibida e o resultado.

    `calculo` é opcional: a conta EXATA que foi calculada, quando o texto
    exibido daria um resultado diferente. Acontece ao continuar um resultado
    arredondado pela tela (1/3 aparece como 0.3333333333, mas a conta seguinte
    usa o valor completo). Quem reutiliza a conta deve preferir `calculo`.
    """

    calculo: str


def _com_novas_tentativas(
    operacao: Callable[[], T],
    erros: tuple[type[BaseException], ...] = (PermissionError,),
) -> T:
    """Executa `operacao()`, repetindo-a algumas vezes se der um dos `erros`.

    No Windows, um arquivo que outro programa está usando naquele instante
    recusa a troca, a leitura ou a remoção com PermissionError -- e isso
    costuma passar em milésimos de segundo. Insistir um pouco evita perder
    um registro por um tropeço; se o erro persistir, ele sobe normalmente.
    Qualquer outro erro sobe na hora, sem repetir.
    """
    for _ in range(TENTATIVAS_DE_ACESSO - 1):
        try:
            return operacao()
        except erros:
            time.sleep(INTERVALO_DE_ACESSO)
    return operacao()   # última tentativa: se falhar, o erro sobe


class _Leitura(Enum):
    """Como foi a leitura do arquivo do histórico (ver Historico._carregar)."""

    OK = auto()            # leu tudo (ou o arquivo não existe, ou está vazio)
    COM_PERDAS = auto()    # o arquivo existe, mas parte (ou todo) o conteúdo não pôde ser aproveitado
    INACESSIVEL = auto()   # o arquivo existe, mas não foi possível lê-lo agora


class Historico:
    """Armazena e organiza as operações realizadas na calculadora.

    Cada registro guarda a expressão já formatada, pronta para exibição
    (como "10 + 5" ou "9+6*2"), e o resultado. Isso é o que permite que
    terminal e GUI leiam e gravem no mesmo arquivo sem conflito: nenhuma
    das duas precisa saber como a outra representa uma operação por
    dentro -- cada uma só entrega o texto já pronto.

    O histórico é salvo automaticamente em disco a cada alteração
    (adicionar ou limpar), e é carregado do disco ao ser criado.

    Várias calculadoras abertas ao mesmo tempo (terminal e janela, ou duas
    janelas) compartilham o mesmo arquivo: cada alteração relê o arquivo
    antes de gravar, e não grava sobre uma lista antiga mantida na memória.
    Não há trava entre elas: se duas gravarem no mesmíssimo instante, o
    registro de uma delas pode se perder -- mas o arquivo nunca fica
    quebrado, porque cada gravação é completa e trocada de uma vez. Para
    uma calculadora, esse risco foi considerado desprezível.

    Um registro que não pôde ser gravado (disco cheio, sem permissão) fica
    "pendente" na sessão e é gravado junto com o próximo que der certo.

    Um arquivo corrompido (ou com registros inválidos) não é apagado em
    silêncio: antes de ser substituído, uma cópia dele é guardada ao lado,
    como 'historico.json.corrompido-AAAAMMDD-HHMMSS', para ser recuperada
    à mão. Se a cópia não puder ser feita, nada é substituído.
    """

    def __init__(self, arquivo: Path = ARQUIVO_HISTORICO) -> None:
        self._arquivo: Path = arquivo
        self._pendentes: list[Registro] = []
        # Caminho da última cópia de um arquivo corrompido feita nesta sessão (ou None).
        self.copia_de_seguranca: Path | None = None
        self._historico: list[Registro] = self._carregar(self._arquivo)[0]

    @property
    def arquivo(self) -> Path:
        """Caminho do arquivo onde o histórico é salvo."""
        return self._arquivo

    # --- Leitura ---

    @staticmethod
    def _carregar(arquivo: Path, avisar: bool = True) -> tuple[list[Registro], _Leitura]:
        """Lê um arquivo de histórico, se existir e estiver no formato esperado.

        Retorna uma lista vazia se o arquivo não existir, estiver
        corrompido, ou estiver num formato antigo/incompatível (por
        exemplo, de uma versão anterior do projeto) -- um histórico
        salvo é conveniência, não algo essencial ao funcionamento do
        programa.

        Registros individuais com tipos errados (uma expressão que não é
        texto, um resultado que não é número finito) são ignorados com um
        aviso, e os demais são mantidos.

        O segundo valor devolvido diz se algo do arquivo ficou de fora
        (COM_PERDAS) ou se ele nem pôde ser lido (INACESSIVEL): é com isso
        que a gravação decide se precisa guardar uma cópia antes de
        substituir o arquivo (ver _liberar_para_gravar).
        """
        def aviso(mensagem: str) -> None:
            if avisar:
                print(mensagem)

        if not arquivo.exists():
            return [], _Leitura.OK

        def ler() -> Any:
            with open(arquivo, encoding='utf-8') as f:
                return json.load(f)

        try:
            dados = _com_novas_tentativas(ler, (PermissionError, FileNotFoundError))
        except FileNotFoundError:
            return [], _Leitura.OK   # existia há pouco e sumiu (apagado agora): não há o que ler
        except OSError:
            aviso('[Aviso] Não foi possível carregar o histórico salvo. Começando do zero.')
            return [], _Leitura.INACESSIVEL
        except ValueError:
            # ValueError cobre JSON malformado (JSONDecodeError) e bytes que
            # não são UTF-8 válido (UnicodeDecodeError): ambos herdam dele.
            aviso('[Aviso] Não foi possível carregar o histórico salvo. Começando do zero.')
            vazio = arquivo.stat().st_size == 0   # um arquivo vazio não tem nada a perder
            return [], _Leitura.OK if vazio else _Leitura.COM_PERDAS

        if not isinstance(dados, list):
            aviso('[Aviso] O histórico salvo está em um formato incompatível. Começando do zero.')
            return [], _Leitura.COM_PERDAS

        validos = [item for item in dados if Historico._registro_valido(item)]
        descartados = len(dados) - len(validos)

        if descartados and not validos:
            aviso('[Aviso] O histórico salvo está em um formato incompatível. Começando do zero.')
        elif descartados:
            aviso(f'[Aviso] {descartados} registro(s) inválido(s) do histórico foram ignorados.')

        return validos, _Leitura.COM_PERDAS if descartados else _Leitura.OK

    @staticmethod
    def _erro_do_registro(item: object) -> Exception | None:
        """Diz por que um registro não tem o esquema atual, ou None se ele é válido.

        Esquema: expressao (texto) + resultado (número finito) + calculo opcional (texto).
        É a única definição de "registro válido": o carregamento a usa para descartar
        o que está no arquivo e o adicionar() a usa para recusar o que ainda vai entrar,
        então o programa nunca grava algo que ele mesmo trataria como inválido depois.
        """
        if not isinstance(item, dict):
            return TypeError('o registro deve ser um dicionário')

        expressao = item.get('expressao')
        resultado = item.get('resultado')

        if not isinstance(expressao, str):
            return TypeError(f'expressao deve ser texto, não {type(expressao).__name__}')
        if 'calculo' in item and not isinstance(item['calculo'], str):
            return TypeError(f"calculo deve ser texto, não {type(item['calculo']).__name__}")
        # bool é subclasse de int em Python, mas True/False não são resultados.
        if isinstance(resultado, bool) or not isinstance(resultado, (int, float)):
            return TypeError(f'resultado deve ser um número, não {type(resultado).__name__}')

        try:
            finito = math.isfinite(float(resultado))   # exclui inf, NaN e ints gigantes
        except OverflowError:
            finito = False
        if not finito:
            return ValueError('resultado deve ser um número finito (sem inf, NaN nem inteiros gigantes)')
        return None

    @staticmethod
    def _registro_valido(item: object) -> bool:
        """Confere se um registro tem o esquema atual (ver _erro_do_registro)."""
        return Historico._erro_do_registro(item) is None

    # --- Gravação ---

    def _salvar(self, registros: list[Registro]) -> bool:
        """Grava a lista em disco, sem risco de perder o que já estava salvo.
        Devolve True se gravou e False se falhou (o aviso também é impresso).

        Escreve primeiro num arquivo temporário (com nome único, para duas
        calculadoras não escreverem no mesmo) e só depois o troca pelo
        original. Se a escrita falhar no meio (disco cheio, queda de
        energia...), o arquivo antigo continua intacto -- gravar direto
        apagaria o conteúdo antes de escrever o novo. O fsync força o
        conteúdo a chegar ao disco antes da troca.
        """
        temporario: Path | None = None
        try:
            descritor, nome = tempfile.mkstemp(
                dir=self._arquivo.parent, prefix=self._arquivo.name + '.', suffix='.tmp',
            )
            pronto = temporario = Path(nome)
            with os.fdopen(descritor, 'w', encoding='utf-8') as f:
                json.dump(registros, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            _com_novas_tentativas(lambda: pronto.replace(self._arquivo))
        except OSError:
            print('[Aviso] Não foi possível salvar o histórico em disco.')
            if temporario is not None:
                with suppress(OSError):
                    temporario.unlink(missing_ok=True)
            return False
        return True

    def _liberar_para_gravar(self, leitura: _Leitura) -> bool:
        """Decide se o arquivo atual pode ser substituído sem perder nada que se recupere.

        Se ele tinha conteúdo que não foi aproveitado, guarda uma cópia antes.
        Se não deu nem para lê-lo, ou a cópia falhou, não substitui: a gravação
        é adiada (o registro fica pendente) em vez de apagar o que existe.
        """
        if leitura is _Leitura.OK:
            return True

        if leitura is _Leitura.INACESSIVEL:
            print('[Aviso] Não foi possível ler o histórico salvo, então ele não foi alterado.')
            return False

        copia = self._caminho_da_copia()
        try:
            shutil.copy2(self._arquivo, copia)
        except OSError:
            print('[Aviso] O histórico salvo está corrompido e não foi possível guardar uma cópia '
                  'dele: nada foi alterado.')
            return False

        self.copia_de_seguranca = copia
        print(f'[Aviso] O histórico salvo estava corrompido. Uma cópia foi guardada em: {copia}')
        return True

    def _caminho_da_copia(self) -> Path:
        """historico.json.corrompido-AAAAMMDD-HHMMSS (com -2, -3... se já existir)."""
        base = f'{self._arquivo.name}.corrompido-{datetime.now():%Y%m%d-%H%M%S}'
        caminho = self._arquivo.with_name(base)
        numero = 2
        while caminho.exists():
            caminho = self._arquivo.with_name(f'{base}-{numero}')
            numero += 1
        return caminho

    def _alterar(self, novos: list[Registro] | None) -> bool:
        """Grava os registros pendentes (ou uma lista nova, se `novos` for dada).

        Relê o arquivo antes de gravar, para não apagar o que outra
        calculadora gravou desde que esta foi aberta -- e para conferir se
        ele pode ser substituído: se estiver corrompido, uma cópia é guardada
        antes (ou nada é alterado, se a cópia falhar). Essa conferência vale
        também para uma lista nova (limpar): substituir o arquivo por uma
        lista vazia apagaria o conteúdo corrompido tanto quanto gravar sobre ele.
        """
        try:
            self._arquivo.parent.mkdir(parents=True, exist_ok=True)
            registros, leitura = self._carregar(self._arquivo, avisar=False)
            if not self._liberar_para_gravar(leitura):
                return False
            resultado = [*registros, *self._pendentes] if novos is None else novos
            if not self._salvar(resultado):
                return False
        except OSError:
            print('[Aviso] Não foi possível salvar o histórico em disco.')
            return False

        self._historico = resultado
        self._pendentes = []
        return True

    # --- Uso ---

    def adicionar(self, expressao: str, resultado: float, calculo: str | None = None) -> bool:
        """Adiciona um cálculo ao histórico: a expressão já formatada e o resultado.

        `calculo` é a conta exata, para quando ela difere do texto exibido
        (ver Registro); só é guardada se for realmente diferente.

        O registro sempre entra na memória da sessão. Devolve True se também
        foi gravado em disco, e False se a gravação falhou -- para a
        interface poder avisar o usuário. Nesse caso ele fica pendente e é
        gravado com o próximo que der certo.

        Os dados são conferidos antes de qualquer coisa (as anotações de tipo
        não impedem nada em tempo de execução). Levanta TypeError se
        `expressao` ou `calculo` não forem texto, ou se `resultado` não for
        número (bool não conta); e ValueError se `resultado` não for finito
        (inf, NaN). Nesse caso nada é guardado, nem em memória nem em disco.
        """
        candidato: dict[str, Any] = {'expressao': expressao, 'resultado': resultado}
        if calculo is not None:
            candidato['calculo'] = calculo
        erro = self._erro_do_registro(candidato)
        if erro is not None:
            raise erro

        registro: Registro = {'expressao': expressao, 'resultado': resultado}
        if calculo and calculo != expressao:
            registro['calculo'] = calculo
        self._pendentes.append(registro)
        return self._alterar(None)

    @property
    def quantidade(self) -> int:
        """Quantos registros há (os gravados mais os pendentes), sem copiar a lista."""
        return len(self._historico) + len(self._pendentes)

    def ultimo(self) -> Registro | None:
        """Uma cópia do registro mais recente, ou None se o histórico estiver vazio."""
        origem = self._pendentes or self._historico
        return deepcopy(origem[-1]) if origem else None

    def obter(self) -> list[Registro]:
        """Retorna uma cópia do histórico (o gravado mais os pendentes desta sessão)."""
        return deepcopy([*self._historico, *self._pendentes])

    def recarregar(self) -> None:
        """Relê o arquivo, para mostrar o que outra calculadora aberta gravou."""
        self._historico = self._carregar(self._arquivo, avisar=False)[0]

    def limpar(self) -> bool:
        """Remove todas as operações do histórico, em memória e em disco.

        Devolve True se a limpeza foi gravada. Se a gravação falhar, o
        histórico em memória é mantido e devolve False: assim memória e
        disco continuam iguais, em vez de os registros reaparecerem ao
        reabrir o programa.

        Se o arquivo estiver corrompido (ou tiver registros inválidos), uma
        cópia dele é guardada antes de ser esvaziado; se a cópia falhar, ou se
        o arquivo não puder ser lido agora, nada é apagado e devolve False.
        """
        return self._alterar([])


def historico_padrao() -> Historico:
    """O histórico usado pelo programa: na pasta de dados do usuário."""
    return Historico(ARQUIVO_HISTORICO)
