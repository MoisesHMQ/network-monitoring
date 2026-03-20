# Network Monitoring

Projeto para monitorar recursos AWS com foco em:
- performance
- falhas de servico
- custos
- comportamento anormal de infraestrutura

## Sprint 1 - Integracao AWS (Assume Role)

Objetivo: conectar a AWS do cliente com seguranca e validar a listagem de instancias EC2.

### Stack do backend
- FastAPI
- SQLAlchemy
- Boto3
- SQLite (local para desenvolvimento)

### Endpoint implementado
- `POST /accounts/connect`

Request de exemplo:

```json
{
  "account_name": "cliente-x",
  "role_arn": "arn:aws:iam::123456789012:role/network-monitoring-role",
  "external_id": "external-id-opcional",
  "region": "us-east-1"
}
```

Response de exemplo:

```json
{
  "account_id": 1,
  "account_name": "cliente-x",
  "role_arn": "arn:aws:iam::123456789012:role/network-monitoring-role",
  "region": "us-east-1",
  "created_at": "2026-03-19T23:59:59.000000",
  "instances": [
    {
      "instance_id": "i-0123456789abcdef0",
      "instance_type": "t3.micro",
      "state": "running",
      "availability_zone": "us-east-1a"
    }
  ]
}
```

## Como executar

1. Criar ambiente virtual e instalar dependencias:
   - `cd backend`
   - `python -m venv .venv`
   - `.venv\\Scripts\\activate`
   - `pip install -r requirements.txt`
2. Garantir credenciais AWS locais para chamada STS (`aws configure` ou variaveis `AWS_ACCESS_KEY_ID` e `AWS_SECRET_ACCESS_KEY`).
3. Subir API:
   - `uvicorn app.main:app --reload`
4. Testar:
   - `POST http://127.0.0.1:8000/accounts/connect`
   - Swagger: `http://127.0.0.1:8000/docs`

## Banco de dados

Tabela `accounts`:
- `id`
- `account_name`
- `role_arn`
- `external_id`
- `created_at`

## Sprint 2 - Metricas (Batch)

Objetivo: coletar metricas basicas em lote com CloudWatch e exibir em dashboard.

### O que foi implementado
- Integracao com CloudWatch (`AWS/EC2` e `AWS/ApiGateway`)
- Coleta de metricas:
  - CPU (`CPUUtilization`)
  - Rede (`NetworkIn`, `NetworkOut`)
  - APIs (`Count`, `4XXError`, `5XXError`, `Latency`)
- Job automatico em background com intervalo entre 5 e 10 minutos
- Persistencia no banco da tabela `metrics`
- Dashboard via API e via HTML

### Endpoints de metricas
- `POST /metrics/collect`:
  - dispara coleta manual imediata
  - query params:
    - `window_minutes` (5-10, default 10)
    - `region` (default `us-east-1`)
- `GET /metrics`:
  - lista metricas salvas com filtros (`account_id`, `service`, `metric_name`, `minutes`, `limit`)
- `GET /metrics/dashboard`:
  - retorna dados agregados para dashboard (JSON)
- `GET /metrics/dashboard/view`:
  - dashboard HTML simples com ultimas metricas

### Configuracao do job batch
- `METRICS_COLLECTION_INTERVAL_MINUTES`:
  - intervalo do coletor automatico (clamp 5-10)
  - default: `5`
- `METRICS_AWS_REGION`:
  - regiao usada pelo coletor automatico
  - default: `us-east-1`

### Banco de dados

Tabela `metrics`:
- `id`
- `account_id`
- `service`
- `metric_name`
- `value`
- `timestamp`

## Sprint 3 - Tempo Real (Eventos)

Objetivo: receber alertas automaticamente em tempo real.

### O que foi implementado
- Tabela `alerts` para persistencia dos eventos recebidos
- Webhook `POST /alerts/webhook` para receber payloads de alerta
- Setup AWS para criar:
  - alarmes CloudWatch (CPU alta por instancia EC2)
  - regra EventBridge para eventos de mudanca de estado dos alarmes
  - alvo Lambda na regra EventBridge
- Dashboard de alertas em JSON e HTML

### Endpoints de alertas
- `POST /alerts/webhook`:
  - recebe payload de alerta (custom ou evento EventBridge/CloudWatch)
  - salva em `alerts`
- `POST /alerts/setup`:
  - cria infra de alerta em AWS para uma conta onboarded
  - query params:
    - `account_id` (obrigatorio)
    - `lambda_arn` (obrigatorio)
    - `region` (default `us-east-1`)
    - `cpu_threshold` (default `80.0`)
- `GET /alerts`:
  - lista alertas com filtros (`account_id`, `severity`, `minutes`, `limit`)
- `GET /alerts/dashboard`:
  - retorna dashboard de alertas (JSON)
- `GET /alerts/dashboard/view`:
  - dashboard HTML de alertas

### Banco de dados

Tabela `alerts`:
- `id`
- `account_id`
- `type`
- `severity`
- `message`
- `created_at`

## Sprint 4 - Inteligencia (Insights Automaticos)

Objetivo: gerar insights automaticos com base nas metricas e custos da conta.

### O que foi implementado
- Tabela `insights` para persistir recomendacoes automaticas
- Regras de analise:
  - `cpu_low`: CPU media de EC2 baixa no periodo (oportunidade de right-sizing)
  - `latency_high`: latencia de API alta no periodo
  - `cost_high`: custo diario alto ou pico de custo vs media dos ultimos 7 dias
- Worker em background para gerar insights automaticamente
  - intervalo configuravel entre 10 e 30 minutos
  - deduplicacao para evitar repeticao excessiva do mesmo tipo de insight
- Endpoint para forcar geracao manual e endpoint para consulta

### Endpoints de insights
- `POST /insights/generate`:
  - dispara geracao imediata
  - query params:
    - `lookback_minutes` (10-240, default 60)
- `GET /insights`:
  - lista insights salvos com filtros (`account_id`, `insight_type`, `impact`, `minutes`, `limit`)

### Configuracao do job de insights
- `INSIGHTS_INTERVAL_MINUTES`:
  - intervalo do worker automatico (clamp 10-30)
  - default: `15`
- `INSIGHTS_LOOKBACK_MINUTES`:
  - janela de analise de metricas (clamp 10-240)
  - default: `60`
- `INSIGHT_CPU_LOW_THRESHOLD`:
  - limiar de CPU media baixa (default `20.0`)
- `INSIGHT_LATENCY_HIGH_THRESHOLD_MS`:
  - limiar de latencia alta em ms (default `300.0`)
- `INSIGHT_DAILY_COST_THRESHOLD_USD`:
  - limiar absoluto de custo diario (default `50.0`)
- `INSIGHT_COST_SPIKE_MULTIPLIER`:
  - fator de pico vs media de custo (default `1.5`)
- `INSIGHT_DEDUP_MINUTES`:
  - janela para nao repetir o mesmo tipo de insight por conta (default `120`)

### Banco de dados

Tabela `insights`:
- `id`
- `account_id`
- `type`
- `description`
- `impact`
- `created_at`

## Sprint 5 - Custos

Objetivo: monitorar gastos com coleta diaria e dashboard de custos.

### O que foi implementado
- Integracao com AWS Cost Explorer por conta onboarded
- Coleta de custo diario por servico (`UnblendedCost`) com persistencia em banco
- Job automatico em background para atualizar custos periodicamente
- Dashboard de custos em JSON e HTML

### Endpoints de custos
- `POST /costs/collect`:
  - dispara coleta manual imediata
  - query params:
    - `lookback_days` (1-30, default 2)
- `GET /costs`:
  - lista custos salvos com filtros (`account_id`, `service`, `days`, `limit`)
- `GET /costs/dashboard`:
  - retorna dashboard de custos (JSON)
- `GET /costs/dashboard/view`:
  - dashboard HTML com top servicos e totais diarios

### Configuracao do job de custos
- `COST_COLLECTION_INTERVAL_MINUTES`:
  - intervalo do worker de custos (clamp 30-720)
  - default: `60`
- `COST_COLLECTION_LOOKBACK_DAYS`:
  - quantidade de dias consultados no Cost Explorer a cada execucao (clamp 1-30)
  - default: `2`

### Banco de dados

Tabela `costs`:
- `id`
- `account_id`
- `service`
- `amount`
- `date`

## Sprint 6 - Logs Sob Demanda

Objetivo: buscar logs apenas quando necessario, sem coleta em background.

### O que foi implementado
- Integracao com CloudWatch Logs usando Assume Role da conta onboarded
- Busca de logs sob demanda por servico (e opcionalmente por log group)
- Endpoint de busca que consulta diretamente na AWS no momento da requisicao

### Endpoint de logs
- `GET /logs`:
  - parametros:
    - `service` (obrigatorio) -> exemplo: `GET /logs?service=lambda`
    - `account_id` (opcional, obrigatorio quando houver mais de 1 conta)
    - `region` (default `us-east-1`)
    - `minutes` (janela de tempo, default `60`)
    - `limit` (maximo de eventos, default `200`)
    - `query` (opcional, filtro CloudWatch Logs)
    - `log_group` (opcional, busca direta em um grupo especifico)

### Definition of Done
- Logs carregados sob demanda via endpoint `GET /logs?service=X`
