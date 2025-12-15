# RAG Fácil 🗃️

Sistema para criar e gerenciar bancos de dados RAG (Retrieval-Augmented Generation) com interface web e API para integração com agentes de IA.

## Funcionalidades

- **Login seguro** via chave de API definida em variáveis de ambiente
- **Criar e gerenciar RAGs** - múltiplos bancos de dados vetoriais
- **Upload de documentos** - suporte a TXT, PDF, DOCX e MD
- **Busca semântica** via API REST para integração com N8N
- **Dashboard intuitivo** com botão "Copiar CURL" para fácil integração
- **Embeddings OpenAI** usando text-embedding-3-small (mais econômico)

## Requisitos

- Python 3.11+
- PostgreSQL com extensão pgvector
- Chave de API da OpenAI

## Instalação Rápida (Docker)

1. Clone o repositório e entre na pasta:
```bash
cd rag-facil
```

2. Crie o arquivo `.env`:
```bash
cp .env.example .env
```

3. Edite o `.env` com suas configurações:
```env
API_KEY=sua-chave-secreta
SECRET_KEY=uma-chave-aleatoria-longa
OPENAI_API_KEY=sk-sua-chave-openai
```

4. Inicie com Docker Compose:
```bash
docker-compose up -d
```

5. Acesse http://localhost:5001

## Instalação Manual

1. Crie um ambiente virtual:
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
```

2. Instale as dependências:
```bash
pip install -r requirements.txt
```

3. Configure o PostgreSQL com pgvector:
```sql
CREATE DATABASE ragfacil;
\c ragfacil
CREATE EXTENSION vector;
```

4. Configure as variáveis de ambiente no `.env`

5. Execute:
```bash
python run.py
```

## Uso da API

### Consultar RAG

```bash
curl -X POST "http://localhost:5001/api/rag/{RAG_ID}/query" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: sua-chave-api" \
  -d '{"query": "sua pergunta aqui", "top_k": 5}'
```

### Resposta

```json
{
  "rag_id": "uuid-do-rag",
  "rag_name": "Nome do RAG",
  "query": "sua pergunta",
  "results": [
    {
      "content": "Trecho relevante do documento...",
      "chunk_index": 0,
      "filename": "documento.pdf",
      "similarity": 0.89
    }
  ]
}
```

### Listar RAGs

```bash
curl -X GET "http://localhost:5001/api/rags" \
  -H "X-API-Key: sua-chave-api"
```

## Integração com N8N

1. No N8N, adicione um nó **HTTP Request**
2. Configure:
   - **Method**: POST
   - **URL**: `http://seu-servidor:5001/api/rag/{RAG_ID}/query`
   - **Headers**: 
     - `Content-Type`: `application/json`
     - `X-API-Key`: `sua-chave-api`
   - **Body**: `{"query": "{{ $json.pergunta }}", "top_k": 5}`

3. Use a resposta no seu agente de IA como contexto adicional

## Estrutura do Projeto

```
rag-facil/
├── app/
│   ├── __init__.py      # Factory da aplicação Flask
│   ├── models.py        # Modelos SQLAlchemy (Rag, Document, Chunk)
│   ├── routes.py        # Rotas web e API
│   ├── services.py      # Lógica de negócio (embeddings, chunking)
│   └── templates/       # Templates HTML
├── config.py            # Configurações
├── run.py               # Ponto de entrada
├── requirements.txt     # Dependências Python
├── Dockerfile           # Build da imagem
└── docker-compose.yml   # Orquestração com PostgreSQL
```

## Variáveis de Ambiente

| Variável | Descrição | Padrão |
|----------|-----------|--------|
| `API_KEY` | Chave para login e autenticação API | `admin` |
| `SECRET_KEY` | Chave secreta do Flask | - |
| `DATABASE_URL` | URL de conexão PostgreSQL | `postgresql://postgres:postgres@localhost:5432/ragfacil` |
| `OPENAI_API_KEY` | Chave da API OpenAI | - |
| `FLASK_HOST` | Host do servidor | `0.0.0.0` |
| `FLASK_PORT` | Porta do servidor | `5000` |

## Licença

MIT
