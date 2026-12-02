# 🎲 Luderia Dados & Tabuleiros — Sistema de Reservas com Monitoramento e Observabilidade

Sistema web desenvolvido em **Python / Django** para o gerenciamento de aluguel e reserva de jogos de tabuleiro em uma **Luderia**, instrumentado ponta a ponta com **Prometheus**, **Node Exporter** e **Grafana**, orquestrado via **Docker Compose**.

---

## 🏗️ Arquitetura e Tecnologias

| Serviço | Container | Porta | Papel no Ambiente |
| :--- | :--- | :---: | :--- |
| **Aplicação Django** | `luderia-web` | `8000` | Sistema de reservas da Luderia + endpoint `/metrics` + logs estruturados |
| **PostgreSQL 16** | `luderia-db` | `5432` (interna) | Banco de dados relacional com armazenamento persistente (`postgres_data`) |
| **Prometheus** | `luderia-prometheus` | `9090` | Coleta automática de métricas (scrape a cada 5s) e avaliação de regras de alerta |
| **Node Exporter** | `luderia-node-exporter` | `9100` | Coleta de indicadores de infraestrutura da máquina/VM (CPU, RAM, Disco) |
| **Grafana** | `luderia-grafana` | `3000` | Visualização em tempo real com Datasource e Dashboard provisionados automaticamente |

---

## 🚀 Como Executar o Projeto (Localmente)

### Pré-requisitos
- **Docker** e **Docker Compose** instalados.

### Subindo todo o ambiente
Na raiz do projeto, execute:

```bash
docker compose up -d --build
```

Ao iniciar, o container `luderia-web` aguarda o PostgreSQL ficar saudável, aplica automaticamente as migrações, popula o acervo inicial de jogos (*Catan, Ticket to Ride, Dixit, Pandemic, Azul, Terraforming Mars*) e inicia o servidor.

### Acessos Rápidos
- **Sistema da Luderia (Web):** http://localhost:8000
- **Métricas da Aplicação (`/metrics`):** http://localhost:8000/metrics
- **Prometheus (Targets & Alerts):** http://localhost:9090
- **Grafana (Dashboard pré-configurado):** http://localhost:3000
  - **Usuário:** `admin`
  - **Senha:** `admin`

### Verificando os containers e logs
```bash
# Verificar status dos containers
docker compose ps

# Acompanhar os logs estruturados da aplicação em tempo real
docker compose logs -f web
```

---

## ☁️ Execução em VM Linux no Azure

1. Crie uma **VM Ubuntu Server LTS** no Microsoft Azure.
2. No **Network Security Group (NSG)** da VM, libere as portas de entrada TCP:
   - `22` (SSH)
   - `8000` (Aplicação Django - Luderia)
   - `9090` (Prometheus)
   - `3000` (Grafana)
3. Conecte-se via SSH e instale o Docker + Docker Compose Plugin:
   ```bash
   sudo apt-get update
   sudo apt-get install -y ca-certificates curl git
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER
   newgrp docker
   ```
4. Clone o repositório e inicie a stack:
   ```bash
   git clone https://github.com/dornellasz93/luderia.git
   cd luderia
   docker compose up -d --build
   ```
5. Acesse pelo navegador usando `http://<IP_PUBLICO_DA_VM>:8000` e `http://<IP_PUBLICO_DA_VM>:3000`.

---

## 📊 Observabilidade Implementada

### 1. Métricas de Negócio Customizadas (`reservas/metrics.py`)
- `reservas_criadas_total`: Contador total de reservas de jogos criadas com sucesso.
- `reservas_conflitantes_total`: Contador de tentativas barradas por conflito de horário no mesmo exemplar.
- `reservas_canceladas_total`: Contador de reservas canceladas.
- `reservas_concluidas_total`: Contador de aluguéis finalizados (jogos devolvidos ao acervo).
- `jogos_cadastrados_total`: Contador de novos exemplares cadastrados via interface.
- `luderia_reservas_ativas` e `luderia_jogos_disponiveis`: Gauges em tempo real do estado do acervo.

### 2. Métricas Técnicas e de Infraestrutura
- `http_requests_total{method, endpoint, status}`: Volume total de requisições HTTP.
- `aplicacao_erros_total` e `http_errors_by_endpoint_total`: Contagem de falhas HTTP 5xx / exceções.
- `http_request_duration_seconds`: Histograma de tempo de resposta (latência média e percentil p95).
- `up{job="luderia-web"}` e `up{job="node-exporter"}`: Disponibilidade da aplicação e da máquina.
- Métricas do **Node Exporter**: Uso de CPU (`node_cpu_seconds_total`), Memória (`node_memory_*`) e Disco (`node_filesystem_*`).

### 3. Logs Estruturados e Seguros
Os eventos relevantes são registrados no console sem expor senhas, tokens ou dados sensíveis:
- `EVENTO=RESERVA_CRIADA` (`INFO`)
- `EVENTO=RESERVA_CANCELADA` / `EVENTO=RESERVA_CONCLUIDA` (`INFO`)
- `EVENTO=RESERVA_CONFLITANTE` (`WARNING`)
- `EVENTO=OPERACAO_LENTA` (`WARNING`)
- `EVENTO=ERRO_APLICACAO` (`ERROR`)

---

## 🚨 Regras de Alerta e Justificativa

As regras estão configuradas em [`monitoring/prometheus/alert_rules.yml`](monitoring/prometheus/alert_rules.yml) e podem ser acompanhadas em `http://localhost:9090/alerts`:

1. **`TaxaElevadaErrosLuderia` (Regra Principal para Demonstração)**:
   - **Expressão:** `increase(aplicacao_erros_total[2m]) >= 3`
   - **Justificativa:** Em um sistema de reservas de uma Luderia (especialmente em horários de pico como sextas e sábados à noite), a ocorrência de 3 ou mais erros internos (HTTP 500) em uma janela curta de 2 minutos indica degradação funcional imediata (falha de banco, bug em fluxo crítico ou indisponibilidade parcial) que impede clientes de reservarem mesas/jogos. Detectar essa anomalia rapidamente permite que a equipe atue nos logs (`EVENTO=ERRO_APLICACAO`) antes que a operação da loja pare.
2. **Regras adicionais incluídas:**
   - `LuderiaAplicacaoIndisponivel`: Dispara se `up{job="luderia-web"} == 0` por 15s.
   - `LatenciaElevadaLuderia`: Dispara quando o p95 ultrapassa `2.0s`.
   - `ConflitosDeReservaFrequentes`: Alerta de negócio quando há alta disputa pelo mesmo exemplar (`>= 3` conflitos em 5 min), indicando demanda para aquisição de novas cópias do jogo.
   - `UsoElevadoCPUVM`: Dispara quando a CPU da VM supera `90%` por 1 minuto.

---

## 🎬 Roteiro para o Vídeo dos 8 Testes Obrigatórios

1. **Funcionamento:** Na tela inicial (`http://localhost:8000`), selecione *Catan - O Jogo (LUD-001)*, informe o responsável, data e horário (`14:00` às `16:00`) e clique em **Confirmar Reserva de Jogo**. Mostre a reserva salva na tabela.
2. **Métrica de negócio:** Abra `http://localhost:8000/metrics` (e o painel **Quantidade de Reservas Realizadas** no Grafana em `http://localhost:3000`) mostrando `reservas_criadas_total` incrementado.
3. **Conflito:** Tente reservar novamente o mesmo *Catan (LUD-001)* na mesma data das `15:00` às `17:00`. Mostre o bloqueio na tela e o aumento de `reservas_conflitantes_total` no Grafana.
4. **Logs:** No terminal, execute `docker compose logs --tail=30 web` e mostre os registros `EVENTO=RESERVA_CRIADA` e `EVENTO=RESERVA_CONFLITANTE`.
5. **Erro:** Clique no botão vermelho **💥 Provocar Erro 500** no topo da aplicação. Mostre: (a) a tela de erro 500 na aplicação, (b) o log `EVENTO=ERRO_APLICACAO` no terminal, (c) a métrica `aplicacao_erros_total` e (d) o aumento no painel **Quantidade de Erros (HTTP 5xx)** no Grafana.
6. **Latência:** Clique no botão laranja **🐢 Simular Lentidão (~3s)**. Aguarde a resposta de ~3.2s e mostre a elevação no gráfico **Tempo de Resposta da Aplicação (Latência p95 e Média)** no Grafana.
7. **Infraestrutura:** No mesmo dashboard do Grafana, apresente os painéis **Utilização de CPU da VM (%)**, **Utilização de Memória da VM (%)** e **Utilização de Disco da VM (%)** alimentados pelo Node Exporter.
8. **Alerta:** Clique 3 vezes seguidas em **Provocar Erro 500** e abra `http://localhost:9090/alerts` para demonstrar o alerta **`TaxaElevadaErrosLuderia`** mudando para o estado **`FIRING`** (vermelho).
