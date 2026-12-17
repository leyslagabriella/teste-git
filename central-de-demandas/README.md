# 📋 Central de Demandas – Setor de Coordenação (IFPI)

Plataforma web desenvolvida para centralizar, organizar e agilizar a comunicação e o atendimento de demandas acadêmicas entre estudantes e coordenadores de curso do **Instituto Federal do Piauí (IFPI) – Campus Paulistana**.

🔗 **Acesse o sistema online:** https://central-demandas-ifpi.onrender.com

---

## 🎯 Problema e Solução
Antes do sistema, as solicitações dos alunos chegavam de forma dispersa por e-mail, mensagens informais ou intermediadas por líderes de turma, dificultando a triagem, a priorização e o acompanhamento dos pedidos.

A **Central de Demandas IFPI** oferece um canal único e acessível (desktop e mobile) onde o aluno registra sua solicitação com nível de urgência, acompanha o andamento em tempo real por protocolo e conversa diretamente com a coordenação.

---

## ✨ Principais Funcionalidades

### 👨‍🎓 Área do Aluno
* **Autenticação e Vínculo Automático por Curso:** Validação no padrão de matrícula institucional do IFPI, identificando automaticamente o curso pela sigla (`IADM` – Administração, `IMIN` – Mineração, `IAGP` – Agropecuária e `IIPI` – Informática).
* **Registro de Solicitações:** Abertura de demandas com título, categoria, descrição, anexo de arquivos, marcação de demanda coletiva e nível de prioridade (`Baixa`, `Média`, `Alta`).
* **Acompanhamento por Protocolo:** Geração automática de código único (`PROT-AAAAMMDD-XXXX`), linha do tempo de status, chat direto com a coordenação, edição/exclusão pelo autor e avaliação de resolução.
* **Mural de Comunicados Segmentado:** Recebimento de avisos publicados pela coordenação, com filtragem automática por curso e turma específica (pelo prefixo da matrícula).
* **Recuperação de Senha:** Redefinição segura via link com token temporário enviado por e-mail.

### 🧑‍💼 Painel da Coordenação
* **Dashboard de Indicadores:** Visão geral das demandas registradas, pendentes e prioridades.
* **Fila Inteligente:** Listagem organizada por urgência com filtros rápidos (`Todas`, `Alta`, `Média`, `Baixa`).
* **Atendimento e Atualização de Status:** Alteração de status (`Recebido`, `Em Análise`, `Respondido`, `Resolvido`) com registro de histórico e resposta direta no chat.
* **Publicação de Comunicados:** Envio de avisos gerais para o curso ou direcionados a uma turma específica (ex: `2025.1`).
* **Gestão de Perfil:** Edição de dados e foto de perfil armazenada em Base64 no banco de dados.

---

## 🛠️ Tecnologias Utilizadas
* **Front-end:** HTML5, CSS3 (Design Responsivo Mobile-First) e JavaScript (Fetch API).
* **Back-end:** Python 3 com Flask (Arquitetura MVC) e Gunicorn.
* **Banco de Dados:** MySQL relacional hospedado na nuvem (**Aiven**), composto por 10 tabelas interligadas por chaves primárias e estrangeiras.
* **Segurança e Integrações:** Criptografia de senhas com hash (`Werkzeug Security`), controle de fuso horário local (`America/Fortaleza / UTC-3`), envio de e-mails transacionais via **EmailJS** e deploy contínuo via **GitHub + Render**.

---

## 🗄️ Estrutura do Banco de Dados
O banco relacional (`defaultdb`) é estruturado nas seguintes tabelas:
* `cursos` e `categorias` (cadastros base do campus)
* `usuarios` (alunos e coordenadores com vínculo de curso e foto em `LONGTEXT`)
* `solicitacoes`, `status_solicitacao` e `historico_status` (ciclo de vida e rastreabilidade dos protocolos)
* `mensagens` e `anexos` (comunicação e arquivos vinculados ao protocolo)
* `avisos_coordenacao` e `notificacoes_coord` (comunicados segmentados e retornos de resolução)

---

## 🚀 Como Executar Localmente

1. **Clone o repositório:**
   ```bash
   git clone https://github.com
   cd central-de-demandas
   ```

2. **Instale as dependências:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure as variáveis de ambiente:**
   Defina `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `SECRET_KEY` e `TZ=America/Fortaleza`.

4. **Inicie o servidor:**
   ```bash
   python app.py
   ```
   Acesse no navegador: `http://127.0.0.1:5000`

