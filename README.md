# 🧮 Calculadora Python

Uma calculadora desenvolvida em Python, com duas opções de interface: terminal (CLI) e interface gráfica (GUI) utilizando Tkinter.

O projeto começou como uma calculadora simples de terminal e foi evoluindo para uma aplicação com avaliação de expressões matemáticas, histórico persistente, edição de contas e testes automatizados.

O objetivo também é praticar conceitos importantes de desenvolvimento, como organização de código, separação de responsabilidades, tratamento de erros e testes.

## ✨ Funcionalidades

- **Duas interfaces:** utilização pelo terminal ou por uma interface gráfica.
- **Operações matemáticas:** soma, subtração, multiplicação, divisão, potência, raiz quadrada e porcentagem.
- **Expressões matemáticas:** permite realizar contas completas com operadores e parênteses, respeitando a ordem das operações.
- **Prévia do resultado:** na interface gráfica, o resultado é atualizado conforme a expressão é digitada.
- **Edição de expressões:** permite inserir, apagar, substituir e corrigir partes de uma conta.
- **Histórico persistente:** os cálculos são salvos automaticamente em um arquivo JSON e permanecem disponíveis entre execuções.
- **Reutilização de cálculos:** permite recuperar expressões e resultados anteriores pelo histórico.
- **Validação de entradas:** identifica valores inválidos e trata situações como divisão por zero e raiz de número negativo.
- **Formatação numérica:** aceita vírgula ou ponto como separador decimal e apresenta os resultados de forma organizada.

## 🖥️ Interfaces

O projeto oferece duas formas de utilização.

### Terminal (CLI)

Interface desenvolvida com a biblioteca [Rich](https://github.com/Textualize/rich), que permite apresentar menus, tabelas e mensagens coloridas no terminal.

### Interface gráfica (GUI)

Interface desenvolvida com Tkinter, com tema escuro, teclado de operações, edição de expressões, prévia de resultados e tela de histórico.

## 🛠️ Tecnologias utilizadas

- **Python:** linguagem principal do projeto.
- **Tkinter:** desenvolvimento da interface gráfica.
- **Rich:** apresentação e formatação da interface no terminal.
- **JSON:** armazenamento dos registros do histórico.
- **Pytest:** execução dos testes automatizados.
- **Git e GitHub:** controle de versão e gerenciamento do projeto.

## ⚙️ Instalação

### 1. Clone o repositório

```bash
git clone https://github.com/TairaComassetto/Calculadora-Python.git
cd Calculadora-Python
```

### 2. Crie um ambiente virtual

```bash
python -m venv .venv
```

Ative o ambiente virtual:

**Windows (PowerShell):**

```powershell
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
source .venv/bin/activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

O Tkinter normalmente já acompanha as instalações do Python para Windows e macOS. Em algumas distribuições Linux, pode ser necessário instalá-lo separadamente.

No Ubuntu/Debian:

```bash
sudo apt install python3-tk
```

## ▶️ Como executar

### Abrir o menu de seleção

Para escolher entre a interface de terminal e a interface gráfica:

```bash
python main.py
```

O programa apresentará as opções:

- `1` - Terminal
- `2` - Interface gráfica

### Executar diretamente pelo terminal

Caso queira abrir somente a versão CLI:

```bash
python terminal.py
```

## 🧪 Testes automatizados

O projeto utiliza Pytest para verificar o funcionamento das operações, validações, histórico, edição de expressões, interfaces e outros componentes.

Instale as dependências de desenvolvimento:

```bash
pip install -r requirements-dev.txt
```

Execute todos os testes:

```bash
pytest -v
```

## 📁 Estrutura do projeto

```text
Calculadora-Python/
│
├── interface/
│   ├── __init__.py
│   ├── gui.py
│   ├── historico_view.py
│   ├── tema.py
│   └── dica.py
│
├── tests/
│   ├── gui/
│   │   ├── test_gui_calculo.py
│   │   ├── test_gui_display.py
│   │   ├── test_gui_edicao.py
│   │   ├── test_gui_historico.py
│   │   ├── test_gui_reutilizar.py
│   │   └── test_gui_teclado.py
│   │
│   ├── conftest.py
│   ├── test_calculo.py
│   ├── test_consistencia.py
│   ├── test_editor.py
│   ├── test_expressao.py
│   ├── test_historico.py
│   ├── test_importacao.py
│   ├── test_main.py
│   ├── test_preparo_da_conta.py
│   ├── test_terminal.py
│   └── test_utils.py
│
├── calculo.py
├── editor.py
├── expressao.py
├── historico.py
├── main.py
├── preparo_da_conta.py
├── terminal.py
├── utils.py
│
├── .gitattributes
├── .gitignore
├── LICENSE
├── pytest.ini
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

O arquivo `historico.json` é criado automaticamente para armazenar os cálculos e não precisa ser adicionado ao repositório.

## 🧩 Organização do código

O projeto foi dividido em módulos para manter cada parte responsável por uma função específica.

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | Ponto de entrada e seleção da interface. |
| `terminal.py` | Entrada, saída e funcionamento da calculadora no terminal. |
| `calculo.py` | Operações matemáticas e validação numérica. |
| `expressao.py` | Interpretação e avaliação de expressões matemáticas. |
| `editor.py` | Edição e manipulação das expressões digitadas. |
| `preparo_da_conta.py` | Preparação e tratamento das expressões antes do cálculo. |
| `historico.py` | Gerenciamento e persistência do histórico em JSON. |
| `utils.py` | Funções auxiliares de formatação e organização. |
| `interface/gui.py` | Interface gráfica principal. |
| `interface/historico_view.py` | Exibição e interação com o histórico na interface gráfica. |
| `interface/tema.py` | Definição das cores e fontes da interface. |
| `interface/dica.py` | Componente de dicas flutuantes (tooltips). |

Essa organização permite separar a lógica matemática das interfaces, facilitando a manutenção, os testes e a evolução do projeto.

## 📌 Aprendizados

Durante o desenvolvimento deste projeto, foram trabalhados conceitos como:

- Lógica de programação e operações matemáticas.
- Funções, classes e programação orientada a objetos.
- Organização de módulos e separação de responsabilidades.
- Manipulação de arquivos e persistência de dados com JSON.
- Tratamento de exceções e validação de entradas.
- Desenvolvimento de interfaces com Tkinter.
- Criação e execução de testes automatizados com Pytest.
- Controle de versão utilizando Git e GitHub.

## 🚀 Próximas melhorias

O projeto continua em desenvolvimento. Novas melhorias poderão ser implementadas conforme a evolução dos estudos e a identificação de oportunidades de aprimoramento.

## 📄 Licença

Este projeto está disponível sob a licença MIT. Consulte o arquivo [LICENSE](LICENSE) para mais informações.

---

Desenvolvido por **Tairã Comassetto** como parte dos estudos em Engenharia de Software e desenvolvimento com Python.