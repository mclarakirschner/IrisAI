# NEXA AI — Assistente inteligente de manutenção

Chatbot em Python + Streamlit integrado à API Gemini, com Function Calling para executar operações reais em um arquivo CSV.

## Funcionalidades
- Conversa com IA generativa e personalidade própria.
- Registro de solicitações de manutenção.
- Consulta por nome, máquina ou código.
- Listagem de todas as manutenções.
- Cancelamento por código.
- Painel lateral com indicadores e exportação CSV.

## Requisitos
- Python 3.10 ou superior.
- Chave da API Gemini criada no [Google AI Studio](https://aistudio.google.com/app/apikey).

## Instalação no Windows (PowerShell)

```powershell
cd NEXA_AI
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Se o PowerShell bloquear a ativação do ambiente, você pode instalar usando:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Configurar a chave
1. Entre no Google AI Studio e crie uma API key.
2. Na pasta `.streamlit`, copie `secrets.toml.example` e renomeie a cópia para `secrets.toml`.
3. Abra `secrets.toml` e substitua `COLE_SUA_CHAVE_AQUI` pela chave real.
4. Não compartilhe esse arquivo e não envie sua chave ao GitHub.

## Executar

```powershell
streamlit run app.py
```

O navegador abrirá a interface do NEXA AI.

## Exemplos para testar
- "Quero agendar uma manutenção."
- "Meu nome é Ana, a máquina é a impressora 02, está puxando o papel. Para 10/12/2026 às 14:30."
- "Consulte as manutenções da Ana."
- "Liste todas as manutenções."
- "Cancele o agendamento ABC12345."

O código de cancelamento deve ser o código real retornado após um agendamento.

## Onde está o Function Calling?
Em `services/bot_service.py`, as funções Python são passadas em `tools` na configuração do Gemini. Em `services/manage_data.py`, ficam as operações executadas no CSV. O modelo decide quando chamar cada ferramenta de acordo com a solicitação do usuário.

## Estrutura

```text
NEXA_AI/
├── app.py
├── manutencoes.csv
├── requirements.txt
├── README.md
├── .gitignore
├── assets/
│   └── nexa_logo.png
├── services/
│   ├── __init__.py
│   ├── bot_service.py
│   └── manage_data.py
└── .streamlit/
    └── secrets.toml.example
```
