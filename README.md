# Invoice Extractor API

An API that takes a Brazilian invoice or other document (PDF, JPG or PNG) and returns its data as JSON, using a multimodal LLM.

- Bring your own AI key. The API stores neither your key nor your document.
- Service invoices (NFS-e) have a fixed schema, with numeric amounts and ISO 8601 dates.
- CPF/CNPJ check digits, service totals and the ISS tax calculation are verified in code, not by the AI.

> Since it targets Brazilian documents, field names, warnings and error messages are in Portuguese.

## How it works

```
PDF / JPG / PNG
      │
      ▼
preprocessing     pypdfium2 + Pillow: each page becomes an image
      │
      ▼
extraction        Gemini, OpenAI or Claude identifies the document type and reads the data
      │
      ▼
normalization     "R$ 1.425,00" → 1425.0   "10/12/2026" → "2026-12-10"
      │
      ▼
validation        CPF/CNPJ check digits, totals, ISS
      │
      ▼
     JSON
```

## Running it

Requires Python 3.11 or newer.

```bash
git clone https://github.com/thuzada/Invoice-Extractor-API.git
cd Invoice-Extractor-API
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt
fastapi dev app/main.py
```

Open http://127.0.0.1:8000 to try it in the browser (or `/docs` for the interactive API reference). You can create a free Gemini key at https://aistudio.google.com/apikey.

### Providers

| Provider | Default model | Notes |
|---|---|---|
| `gemini` | `gemini-3.5-flash-lite`, falls back to `gemini-3.6-flash` | Has a free tier. Tested with real documents |
| `openai` | `gpt-6.1-terra` | Paid API. **Experimental:** covered by simulated tests only so far |
| `anthropic` | `claude-opus-5-5` | Paid API. **Experimental:** covered by simulated tests only so far |

ChatGPT Plus and Claude Pro subscriptions don't include API access. Any model can be forced with `X-LLM-Model`.

## Using it in your project

`POST /extrair`, as `multipart/form-data`.

| Field | Location | Required | Description |
|---|---|---|---|
| `arquivo` | form-data | yes | The file: PDF, JPG or PNG, up to 10 MB and 10 pages |
| `X-LLM-Key` | header | yes | Your AI provider key |
| `X-LLM-Provider` | header | no | `gemini` (default), `openai` or `anthropic` |
| `X-LLM-Model` | header | no | Forces a model. Without it, the API picks one and falls back to another if it is overloaded |

### curl

```bash
curl http://127.0.0.1:8000/extrair \
  -H "X-LLM-Key: $GEMINI_KEY" \
  -F "arquivo=@invoice.pdf"
```

### Python

```python
import os
import requests

with open("invoice.pdf", "rb") as file:
    response = requests.post(
        "http://127.0.0.1:8000/extrair",
        headers={"X-LLM-Key": os.environ["GEMINI_KEY"]},
        files={"arquivo": file},
        timeout=120,
    )

response.raise_for_status()
invoice = response.json()
```

### Node.js

```js
import { readFile } from "node:fs/promises";

const form = new FormData();
form.append("arquivo", new Blob([await readFile("invoice.pdf")]), "invoice.pdf");

const response = await fetch("http://127.0.0.1:8000/extrair", {
  method: "POST",
  headers: { "X-LLM-Key": process.env.GEMINI_KEY },
  body: form,
  signal: AbortSignal.timeout(120_000),
});

if (!response.ok) throw new Error((await response.json()).detail);
const invoice = await response.json();
```

Call the API from your back end. If you call it directly from the browser, your key is visible to every visitor.

## Response

Example for a service invoice (NFS-e):

```json
{
  "arquivo": "invoice.pdf",
  "tipo": "nfse",
  "dados": {
    "numero": "000123",
    "data_emissao": "2026-12-10",
    "data_vencimento": "2026-12-20",
    "municipio": "Cidade Exemplo/EX",
    "prestador": {
      "razao_social": "Padaria de Software Imaginária LTDA",
      "cnpj": "00000000000000",
      "cpf": null,
      "inscricao_municipal": "99999",
      "endereco": "Rua dos Testes, 42 - Centro - Cidade Exemplo/EX",
      "telefone": null,
      "email": null
    },
    "tomador": {
      "razao_social": "Comércio Fantasia de Exemplos ME",
      "cnpj": "11111111111111",
      "cpf": null,
      "inscricao_municipal": null,
      "endereco": null,
      "telefone": null,
      "email": null
    },
    "servicos": [
      {
        "descricao": "Desenvolvimento de API de testes",
        "quantidade": 10,
        "valor_unitario": 120,
        "valor_total": 1200
      },
      {
        "descricao": "Suporte técnico mensal",
        "quantidade": 1,
        "valor_unitario": 300,
        "valor_total": 300
      }
    ],
    "valores": {
      "valor_dos_servicos": 1500,
      "iss": 75,
      "iss_aliquota": 5,
      "valor_liquido": 1425
    },
    "observacoes": "ISS retido pelo tomador. Vencimento em 20/12/2026.",
    "outros": {}
  },
  "avisos": [
    "CNPJ do prestador é inválido: 00000000000000",
    "CNPJ do tomador é inválido: 11111111111111"
  ]
}
```

### Fields

| Field | Meaning |
|---|---|
| `arquivo` | File name |
| `tipo` | Detected document type |
| `dados` | Extracted data. Missing or unreadable fields are `null` |
| `avisos` | Warnings: things a human should double-check |
| `numero` | Invoice number |
| `data_emissao`, `data_vencimento` | Issue date, due date |
| `municipio` | City |
| `prestador`, `tomador` | Service provider, customer |
| `razao_social` | Legal name |
| `cnpj`, `cpf` | Brazilian company and individual tax IDs |
| `inscricao_municipal` | Municipal registration number |
| `endereco`, `telefone` | Address, phone |
| `servicos` | Line items: `descricao` (description), `quantidade` (quantity), `valor_unitario` (unit price), `valor_total` (total) |
| `valores` | Amounts: `valor_dos_servicos` (services subtotal), `iss` (municipal service tax), `iss_aliquota` (tax rate, %), `valor_liquido` (net amount) |
| `observacoes` | Notes |
| `outros` | Anything relevant that has no dedicated field |

Other document types (receipts, payment slips, etc.) are read too, but they don't have a fixed schema yet: the field names inside `dados` may vary.

## Errors

Errors include an explanation in `detail`.

| Status | Reason |
|---|---|
| 400 | Empty file or unknown model |
| 401 | Missing key, or key rejected by the AI provider |
| 413 | File larger than 10 MB |
| 415 | Format other than PDF, JPG or PNG |
| 422 | Unreadable or password-protected file, too many pages, or not a document |
| 429 | Your key's quota or the per-IP rate limit was reached |
| 502 / 504 | The AI provider failed or timed out. Try again |

## Configuration

| Environment variable | Default | Description |
|---|---|---|
| `LIMITE_POR_MINUTO` | `20` | Extractions per minute per IP. `0` disables the limit |

The rate limit is kept in memory, per process. Behind a reverse proxy, run uvicorn with `--proxy-headers` and `--forwarded-allow-ips` so it sees the real client IP.

## Privacy and limitations

- The document is sent to the AI provider. **On Gemini's free tier, Google may use the content to train its models.** For real documents, use a paid key.
- The API **extracts** data, it does **not authenticate** documents. It does not check them against tax authorities (SEFAZ or city halls).
- LLMs make mistakes and can be influenced by text inside a document. Don't automate payments based on the response without human review.

## License

[MIT](LICENSE)
