import os
from werkzeug.utils import secure_filename
from flask import Flask, request, render_template, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from datetime import datetime
import random

app = Flask(__name__)
import secrets
from flask import session

app.secret_key = 'chave_super_secreta_ifpi_central_demandas'

@app.before_request
def gerar_codigo_secreto():
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(16)


# 1. Conexão com o banco central_demandas
def conectar_banco():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="biancaaraujo",
        database="central_demandas"
    )

# Garante que existe um usuário com senha criptografada (Hash) para login
def inicializar_usuario_padrao():
    try:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        senha_segura = generate_password_hash("123456")
        sql = """
            INSERT IGNORE INTO usuarios (nome, matricula, senha_hash, tipo_usuario)
            VALUES ('Bianca Araujo', '2025120IIPI0047', %s, 'aluno')
        """
        cursor.execute(sql, (senha_segura,))
        conexao.commit()
        cursor.close()
        conexao.close()
    except Exception:
        pass

@app.route('/listar-solicitacoes', methods=['GET'])
def listar_solicitacoes():
    id_coord = request.args.get('id_coordenador', '').strip()
    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)

        id_curso_coord = None
        nome_curso_coord = None

        # Descobre qual curso o coordenador logado coordena
        if id_coord:
            cursor.execute("""
                SELECT u.id_curso, c.nome_curso
                FROM usuarios u
                LEFT JOIN cursos c ON u.id_curso = c.id_curso
                WHERE u.id_usuario = %s
            """, (id_coord,))
            dados_coord = cursor.fetchone()
            if dados_coord and dados_coord['id_curso']:
                id_curso_coord = dados_coord['id_curso']
                nome_curso_coord = dados_coord['nome_curso']

        sql = """
            SELECT s.protocolo, s.titulo, s.prioridade, s.coletiva,
                   COALESCE(u.nome, 'Usuário') AS nome_usuario,
                   COALESCE(u.turma, '') AS turma,
                   COALESCE(cur.nome_curso, 'Não informado') AS nome_curso,
                   COALESCE(c.nome, 'Geral') AS nome_categoria,
                   COALESCE(st.nome, 'Recebido') AS nome_status,
                   COALESCE(coord.nome, 'Coordenação Geral') AS nome_coordenador
            FROM solicitacoes s
            LEFT JOIN usuarios u ON s.id_usuario = u.id_usuario
            LEFT JOIN cursos cur ON u.id_curso = cur.id_curso
            LEFT JOIN usuarios coord ON s.id_coordenador = coord.id_usuario
            LEFT JOIN categorias c ON s.id_categoria = c.id_categoria
            LEFT JOIN status_solicitacao st ON s.id_status = st.id_status
        """
        params = []
        if id_coord and id_curso_coord:
            # Filtra demandas do curso do coordenador OU enviadas diretamente para ele
            sql += " WHERE (u.id_curso = %s OR s.id_coordenador = %s)"
            params.extend([id_curso_coord, id_coord])
        elif id_coord:
            # Se ainda não definiu curso no perfil, mostra as direcionadas a ele ou gerais
            sql += " WHERE (s.id_coordenador = %s OR s.id_coordenador IS NULL)"
            params.append(id_coord)

        sql += " ORDER BY s.id_solicitacao DESC"
        cursor.execute(sql, tuple(params))
        lista = cursor.fetchall()
        cursor.close()
        conexao.close()
        return jsonify(lista)
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao listar: {erro}"}), 500





@app.route('/listar-coordenadores', methods=['GET'])
def listar_coordenadores():
    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)
        cursor.execute("""
            SELECT u.id_usuario, u.nome,
                   COALESCE(u.coordenacao, 'Coordenação de Curso') AS coordenacao,
                   COALESCE(c.nome_curso, 'Geral / Campus') AS nome_curso,
                   COALESCE(u.foto_perfil, '') AS foto_perfil
            FROM usuarios u
            LEFT JOIN cursos c ON u.id_curso = c.id_curso
            WHERE u.tipo_usuario = 'coordenador'
            ORDER BY u.nome ASC
        """)
        lista = cursor.fetchall()
        cursor.close()
        conexao.close()
        return jsonify(lista)
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao listar coordenadores: {erro}"}), 500

@app.route('/salvar-perfil-coordenador', methods=['POST'])
def salvar_perfil_coordenador():
    id_usuario = request.form.get('id_usuario')
    nome = (request.form.get('nome') or '').strip()
    coordenacao = (request.form.get('coordenacao') or 'Coordenação de Curso').strip()
    nome_curso = (request.form.get('nome_curso') or '').strip()
    foto = request.files.get('foto_perfil')

    if not id_usuario or not nome:
        return jsonify({"erro": "Nome e usuário são obrigatórios."}), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)

        id_curso = None
        if nome_curso:
            cursor.execute("SELECT id_curso FROM cursos WHERE nome_curso = %s", (nome_curso,))
            curso_db = cursor.fetchone()
            if curso_db:
                id_curso = curso_db['id_curso']
            else:
                cursor.execute("INSERT INTO cursos (nome_curso) VALUES (%s)", (nome_curso,))
                id_curso = cursor.lastrowid

        caminho_foto = None
        if foto and foto.filename:
            pasta_perfis = os.path.join('static', 'uploads', 'perfis')
            os.makedirs(pasta_perfis, exist_ok=True)
            nome_seguro = f"coord_{id_usuario}_{secure_filename(foto.filename)}"
            foto.save(os.path.join(pasta_perfis, nome_seguro))
            caminho_foto = f"/static/uploads/perfis/{nome_seguro}"

        if caminho_foto:
            cursor.execute("""
                UPDATE usuarios
                SET nome = %s, coordenacao = %s, id_curso = %s, foto_perfil = %s
                WHERE id_usuario = %s
            """, (nome, coordenacao, id_curso, caminho_foto, id_usuario))
        else:
            cursor.execute("""
                UPDATE usuarios
                SET nome = %s, coordenacao = %s, id_curso = %s
                WHERE id_usuario = %s
            """, (nome, coordenacao, id_curso, id_usuario))

        conexao.commit()
        cursor.close()
        conexao.close()
        return jsonify({"mensagem": "Perfil atualizado com sucesso!", "foto_perfil": caminho_foto})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao atualizar perfil: {erro}"}), 500



@app.route('/minhas-solicitacoes', methods=['GET'])
def minhas_solicitacoes():
    id_usuario = request.args.get('id_usuario', '').strip()
    if not id_usuario:
        return jsonify([])

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)
        sql = """
            SELECT s.protocolo, s.titulo, s.prioridade,
                   DATE_FORMAT(s.data_criacao, '%d/%m/%Y') AS data_criacao,
                   COALESCE(st.nome, 'Recebido') AS nome_status
            FROM solicitacoes s
            LEFT JOIN status_solicitacao st ON s.id_status = st.id_status
            WHERE s.id_usuario = %s
            ORDER BY s.id_solicitacao DESC
        """
        cursor.execute(sql, (id_usuario,))
        lista = cursor.fetchall()
        cursor.close()
        conexao.close()
        return jsonify(lista)
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao buscar suas solicitações: {erro}"}), 500


# ==========================================
# FORMULÁRIO 1: LOGIN COM SEGURANÇA (HASH)
# ==========================================
@app.route('/login', methods=['POST'])
def login():
    dados = request.get_json() or request.form
    matricula = (dados.get('matricula') or '').strip()
    senha = (dados.get('senha') or '').strip()

    if not matricula or not senha:
        return jsonify({"erro": "Preencha matrícula e senha."}), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)
        cursor.execute("SELECT * FROM usuarios WHERE matricula = %s", (matricula,))
        usuario = cursor.fetchone()
        cursor.close()
        conexao.close()

        # Verifica senha com hash (ou texto simples caso seja usuário antigo de teste)
        if usuario and (check_password_hash(usuario['senha_hash'], senha) or usuario['senha_hash'] == senha):
            return jsonify({
                "mensagem": "Login realizado com sucesso!",
                "id_usuario": usuario['id_usuario'],
                "nome": usuario['nome'],
                "tipo_usuario": usuario['tipo_usuario']
            })
        return jsonify({"erro": "Matrícula ou senha incorretas!"}), 401
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro no banco: {erro}"}), 500

import re

@app.route('/cadastrar-usuario', methods=['POST'])
def cadastrar_usuario():
    dados = request.get_json() or request.form
    nome = (dados.get('nome') or '').strip()
    matricula = (dados.get('matricula') or '').strip().upper()
    senha = (dados.get('senha') or '').strip()

    if not nome or not matricula or not senha:
        return jsonify({"erro": "Preencha nome, matrícula e senha."}), 400

    if len(senha) < 6:
        return jsonify({"erro": "Por segurança, a senha deve ter no mínimo 6 caracteres."}), 400

    # Validação inteligente pelo padrão de matrícula do SUAP (IFPI):
    # Matrícula SIAPE (Servidor/Coordenação): apenas 7 dígitos numéricos (ex: 2044342)
    # Matrícula Aluno: contém letras do curso/campus ou 11+ caracteres (ex: 2025120IIPI0047)
    if re.fullmatch(r'\d{7}', matricula):
        tipo_usuario = 'coordenador'
    elif re.fullmatch(r'[A-Z0-9]{11,16}', matricula) and any(c.isalpha() for c in matricula):
        tipo_usuario = 'aluno'
    else:
        return jsonify({
            "erro": "Matrícula inválida! Use o padrão SUAP: Aluno (ex: 2025120IIPI0047) ou Servidor SIAPE (7 números, ex: 2044342)."
        }), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)

        cursor.execute("SELECT id_usuario FROM usuarios WHERE matricula = %s", (matricula,))
        if cursor.fetchone():
            cursor.close()
            conexao.close()
            return jsonify({"erro": "Esta matrícula já está cadastrada!"}), 409

        senha_criptografada = generate_password_hash(senha)

        cursor.execute("""
            INSERT INTO usuarios (nome, matricula, senha_hash, tipo_usuario)
            VALUES (%s, %s, %s, %s)
        """, (nome, matricula, senha_criptografada, tipo_usuario))

        conexao.commit()
        cursor.close()
        conexao.close()

        perfil_txt = "Coordenação / Servidor" if tipo_usuario == 'coordenador' else "Estudante (Aluno)"
        return jsonify({"mensagem": f"Conta criada com sucesso! Perfil identificado: {perfil_txt}."})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao cadastrar: {erro}"}), 500

 
    

# ==========================================
# TABELA 1 (SOLICITACOES): CADASTRAR, CONSULTAR, EDITAR E EXCLUIR
# ==========================================
@app.route('/salvar-solicitacao', methods=['POST'])
def salvar_solicitacao():
    token_enviado = request.form.get('csrf_token')
    if not token_enviado or token_enviado != session.get('csrf_token'):
     return "Erro de segurança: Código secreto do formulário inválido!", 403

    nome = (request.form.get('nome') or '').strip()
    matricula = (request.form.get('matricula') or '').strip()
    curso = (request.form.get('curso') or '').strip()
    turma = (request.form.get('turma') or '').strip()
    nome_categoria = (request.form.get('nome_categoria') or 'Geral').strip()

    titulo = (request.form.get('titulo') or '').strip()
    descricao = (request.form.get('descricao') or '').strip()
    prazo = request.form.get('prazo') or None
    prioridade = request.form.get('prioridade') or 'Baixa'
    coletiva = 1 if request.form.get('coletiva') == '1' else 0

    id_coordenador = request.form.get('id_coordenador') or None

    if not titulo or not descricao:
        return "Erro de validação: Título e descrição são obrigatórios.", 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)

        # 1. Busca ou cria o Curso
        id_curso = None
        if curso:
            cursor.execute("SELECT id_curso FROM cursos WHERE nome_curso = %s", (curso,))
            res_curso = cursor.fetchone()
            if res_curso:
                id_curso = res_curso['id_curso']
            else:
                cursor.execute("INSERT INTO cursos (nome_curso) VALUES (%s)", (curso,))
                id_curso = cursor.lastrowid

        # 2. Busca ou cria o Usuário pela matrícula digitada
        id_usuario = 1
        if matricula and nome:
            cursor.execute("SELECT id_usuario FROM usuarios WHERE matricula = %s", (matricula,))
            res_user = cursor.fetchone()
            if res_user:
                id_usuario = res_user['id_usuario']
                cursor.execute("UPDATE usuarios SET nome = %s, id_curso = %s, turma = %s WHERE id_usuario = %s",
                               (nome, id_curso, turma, id_usuario))
            else:
                senha_padrao = generate_password_hash("123456")
                cursor.execute("""
                    INSERT INTO usuarios (nome, matricula, senha_hash, tipo_usuario, id_curso, turma)
                    VALUES (%s, %s, %s, 'aluno', %s, %s)
                """, (nome, matricula, senha_padrao, id_curso, turma))
                id_usuario = cursor.lastrowid

        # 3. Busca ou cria a Categoria clicada no chip
        cursor.execute("SELECT id_categoria FROM categorias WHERE nome = %s", (nome_categoria,))
        res_cat = cursor.fetchone()
        if res_cat:
            id_categoria = res_cat['id_categoria']
        else:
            cursor.execute("INSERT INTO categorias (nome, descricao) VALUES (%s, %s)",
                           (nome_categoria, f"Demandas de {nome_categoria}"))
            id_categoria = cursor.lastrowid

        # 4. Salva a Solicitação vinculada aos IDs reais
        protocolo = f"PROT-{datetime.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"
        data_criacao = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        id_status = 1

        sql = """
            INSERT INTO solicitacoes (
                protocolo, titulo, descricao, data_criacao, prazo,
                prioridade, coletiva, id_usuario, id_categoria, id_status, id_coordenador)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        valores = (protocolo, titulo, descricao, data_criacao, prazo, prioridade, coletiva, id_usuario, id_categoria, id_status, id_coordenador)
        cursor.execute(sql, valores)

        id_solicitacao_gerado = cursor.lastrowid

        # 5. Verifica se o aluno enviou algum anexo (PDF ou Foto)
        arquivo = request.files.get('anexo')
        if arquivo and arquivo.filename != '':
            nome_seguro = secure_filename(arquivo.filename)
            pasta_uploads = os.path.join(app.root_path, 'static', 'uploads')
            os.makedirs(pasta_uploads, exist_ok=True)
            caminho_completo = os.path.join(pasta_uploads, f"{protocolo}_{nome_seguro}")
            arquivo.save(caminho_completo)

            caminho_relativo = f"static/uploads/{protocolo}_{nome_seguro}"
            cursor.execute("""
                INSERT INTO anexos (nome_arquivo, caminho_arquivo, data_envio, id_solicitacao, id_usuario)
                VALUES (%s, %s, %s, %s, %s)
            """, (nome_seguro, caminho_relativo, data_criacao, id_solicitacao_gerado, id_usuario))


        conexao.commit()
        cursor.close()
        conexao.close()
        return f"Solicitação registrada com sucesso! Protocolo: {protocolo}"
    except mysql.connector.Error as erro:
        return f"Erro ao salvar no banco: {erro}", 500

@app.route('/buscar-protocolo', methods=['GET'])
def buscar_protocolo():
    protocolo = request.args.get('protocolo', '').strip()
    if not protocolo:
        return jsonify({"erro": "Digite um protocolo válido."}), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)
        sql = """
            SELECT s.id_solicitacao, s.protocolo, s.titulo, s.descricao, s.prioridade, s.coletiva,
                   DATE_FORMAT(s.data_criacao, '%d/%m/%Y %H:%i') AS data_criacao,
                   COALESCE(u.nome, 'Usuário') AS nome_usuario,
                   COALESCE(c.nome_curso, 'Curso não informado') AS nome_curso,
                   COALESCE(u.turma, '') AS turma,
                   COALESCE(st.nome, 'Aberta') AS nome_status
            FROM solicitacoes s
            LEFT JOIN usuarios u ON s.id_usuario = u.id_usuario
            LEFT JOIN cursos c ON u.id_curso = c.id_curso
            LEFT JOIN status_solicitacao st ON s.id_status = st.id_status
            WHERE s.protocolo = %s
        """

        cursor.execute(sql, (protocolo,))
        resultado = cursor.fetchone()

        if not resultado:
            cursor.close()
            conexao.close()
            return jsonify({"erro": "Protocolo não encontrado no banco."}), 404

        cursor.execute("""
            SELECT m.id_mensagem, m.conteudo,
                   DATE_FORMAT(m.data_envio, '%H:%i') AS hora,
                   COALESCE(u.nome, 'Usuário') AS nome
            FROM mensagens m
            LEFT JOIN usuarios u ON m.id_usuario = u.id_usuario
            WHERE m.id_solicitacao = %s
            ORDER BY m.id_mensagem ASC
        """, (resultado['id_solicitacao'],))
        resultado['mensagens'] = cursor.fetchall()

                # Consulta também os anexos reais vinculados a essa solicitação
        cursor.execute("""
            SELECT id_anexo, nome_arquivo, caminho_arquivo
            FROM anexos
            WHERE id_solicitacao = %s
            ORDER BY id_anexo ASC
        """, (resultado['id_solicitacao'],))
        resultado['anexos'] = cursor.fetchall()

        # Busca as datas das etapas na tabela historico_status
        cursor.execute("""
            SELECT s.nome AS status_nome,
                   DATE_FORMAT(h.data_alteracao, '%d/%m/%Y %H:%i') AS data_fmt
            FROM historico_status h
            JOIN status_solicitacao s ON h.id_status = s.id_status
            WHERE h.id_solicitacao = %s
            ORDER BY h.id_historico ASC
        """, (resultado['id_solicitacao'],))
        resultado['historico'] = cursor.fetchall()

        cursor.close()
        conexao.close()
        return jsonify(resultado)
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro no banco: {erro}"}), 500

@app.route('/editar-solicitacao', methods=['POST'])
def editar_solicitacao():
    dados = request.get_json()
    protocolo = (dados.get('protocolo') or '').strip()
    nova_descricao = (dados.get('descricao') or '').strip()

    if not protocolo or not nova_descricao:
        return jsonify({"erro": "Preencha a nova descrição."}), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("UPDATE solicitacoes SET descricao = %s WHERE protocolo = %s", (nova_descricao, protocolo))
        conexao.commit()
        cursor.close()
        conexao.close()
        return jsonify({"mensagem": "Solicitação atualizada com sucesso!"})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao editar: {erro}"}), 500

@app.route('/excluir-solicitacao', methods=['POST'])
def excluir_solicitacao():
    dados = request.get_json()
    protocolo = (dados.get('protocolo') or '').strip()

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)

        cursor.execute("SELECT id_solicitacao FROM solicitacoes WHERE protocolo = %s", (protocolo,))
        sol = cursor.fetchone()
        if not sol:
            return jsonify({"erro": "Solicitação não encontrada."}), 404

        id_sol = sol['id_solicitacao']

        # Apaga primeiro o que está ligado a ela (anexos, mensagens e histórico)
        cursor.execute("DELETE FROM anexos WHERE id_solicitacao = %s", (id_sol,))
        cursor.execute("DELETE FROM mensagens WHERE id_solicitacao = %s", (id_sol,))
        cursor.execute("DELETE FROM historico_status WHERE id_solicitacao = %s", (id_sol,))

        # Agora apaga a solicitação
        cursor.execute("DELETE FROM solicitacoes WHERE id_solicitacao = %s", (id_sol,))

        conexao.commit()
        cursor.close()
        conexao.close()
        return jsonify({"mensagem": "Solicitação excluída com sucesso!"})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao excluir: {erro}"}), 500


@app.route('/atualizar-status', methods=['POST'])
def atualizar_status():
    dados = request.get_json()
    protocolo = (dados.get('protocolo') or '').strip()
    novo_status = (dados.get('status') or '').strip()

    if not protocolo or not novo_status:
        return jsonify({"erro": "Dados inválidos."}), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)

        # Busca o ID da solicitação
        cursor.execute("SELECT id_solicitacao, id_usuario FROM solicitacoes WHERE protocolo = %s", (protocolo,))
        sol = cursor.fetchone()
        if not sol:
            return jsonify({"erro": "Solicitação não encontrada."}), 404

        # Busca ou cria o ID do status na tabela status_solicitacao
        cursor.execute("SELECT id_status FROM status_solicitacao WHERE nome = %s", (novo_status,))
        st = cursor.fetchone()
        if st:
            id_status = st['id_status']
        else:
            cursor.execute("INSERT INTO status_solicitacao (nome) VALUES (%s)", (novo_status,))
            id_status = cursor.lastrowid

        # Atualiza o status da solicitação e grava data/hora no historico_status
        agora = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute("UPDATE solicitacoes SET id_status = %s WHERE id_solicitacao = %s", (id_status, sol['id_solicitacao']))
        cursor.execute("""
            INSERT INTO historico_status (id_solicitacao, id_status, data_alteracao, id_usuario)
            VALUES (%s, %s, %s, %s)
        """, (sol['id_solicitacao'], id_status, agora, sol['id_usuario']))

        conexao.commit()
        cursor.close()
        conexao.close()
        return jsonify({"mensagem": "Status atualizado com sucesso!"})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao atualizar status: {erro}"}), 500


# ==========================================
# TABELA 2 (MENSAGENS): CADASTRAR, EDITAR E EXCLUIR
# ==========================================
@app.route('/mensagens', methods=['POST'])
def criar_mensagem():
    dados = request.get_json()
    id_solicitacao = dados.get('id_solicitacao')
    conteudo = (dados.get('conteudo') or '').strip()
    id_usuario = dados.get('id_usuario') or 1

    if not id_solicitacao or not conteudo:
        return jsonify({"erro": "Escreva uma mensagem antes de enviar."}), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("INSERT INTO mensagens (conteudo, id_usuario, id_solicitacao) VALUES (%s, %s, %s)", (conteudo, id_usuario, id_solicitacao))
        conexao.commit()
        cursor.close()
        conexao.close()
        return jsonify({"mensagem": "Mensagem enviada!"})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao enviar mensagem: {erro}"}), 500

@app.route('/mensagens/editar', methods=['POST'])
def editar_mensagem():
    dados = request.get_json()
    id_mensagem = dados.get('id_mensagem')
    conteudo = (dados.get('conteudo') or '').strip()

    if not conteudo:
        return jsonify({"erro": "A mensagem não pode ficar vazia."}), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("UPDATE mensagens SET conteudo = %s WHERE id_mensagem = %s", (conteudo, id_mensagem))
        conexao.commit()
        cursor.close()
        conexao.close()
        return jsonify({"mensagem": "Mensagem editada!"})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao editar mensagem: {erro}"}), 500

@app.route('/mensagens/excluir', methods=['POST'])
def excluir_mensagem():
    dados = request.get_json()
    id_mensagem = dados.get('id_mensagem')

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("DELETE FROM mensagens WHERE id_mensagem = %s", (id_mensagem,))
        conexao.commit()
        cursor.close()
        conexao.close()
        return jsonify({"mensagem": "Mensagem excluída!"})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao excluir mensagem: {erro}"}), 500

@app.route('/publicar-aviso', methods=['POST'])
def publicar_aviso():
    dados = request.get_json()
    titulo = (dados.get('titulo') or '').strip()
    mensagem = (dados.get('mensagem') or '').strip()
    id_coord = dados.get('id_coordenador') or None

    if not titulo or not mensagem:
        return jsonify({"erro": "Preencha título e mensagem do aviso."}), 400

    try:
        conexao = conectar_banco()
        cursor = conexao.cursor()
        cursor.execute("""
            INSERT INTO avisos_coordenacao (titulo, mensagem, id_coordenador)
            VALUES (%s, %s, %s)
        """, (titulo, mensagem, id_coord))
        conexao.commit()
        cursor.close()
        conexao.close()
        return jsonify({"mensagem": "Aviso publicado para os alunos!"})
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao publicar aviso: {erro}"}), 500

@app.route('/listar-avisos', methods=['GET'])
def listar_avisos():
    id_usuario = request.args.get('id_usuario', '').strip()
    try:
        conexao = conectar_banco()
        cursor = conexao.cursor(dictionary=True)

        tipo_user = None
        id_curso_aluno = None

        if id_usuario:
            cursor.execute("SELECT tipo_usuario, id_curso FROM usuarios WHERE id_usuario = %s", (id_usuario,))
            user_info = cursor.fetchone()
            if user_info:
                tipo_user = user_info['tipo_usuario']
                id_curso_aluno = user_info['id_curso']

        sql = """
            SELECT a.id_aviso, a.titulo, a.mensagem,
                   DATE_FORMAT(a.data_publicacao, '%d/%m %H:%i') AS data_pub,
                   COALESCE(u.nome, 'Coordenação') AS autor,
                   COALESCE(c.nome_curso, 'Geral') AS curso
            FROM avisos_coordenacao a
            LEFT JOIN usuarios u ON a.id_coordenador = u.id_usuario
            LEFT JOIN cursos c ON u.id_curso = c.id_curso
        """
        params = []

        if tipo_user == 'coordenador' and id_usuario:
            # Coordenador vê apenas os próprios comunicados
            sql += " WHERE a.id_coordenador = %s"
            params.append(id_usuario)
        elif tipo_user == 'aluno' and id_curso_aluno:
            # Aluno vê apenas comunicados do coordenador do seu curso (ou gerais)
            sql += " WHERE (u.id_curso = %s OR u.id_curso IS NULL)"
            params.append(id_curso_aluno)

        sql += " ORDER BY a.id_aviso DESC LIMIT 5"
        cursor.execute(sql, tuple(params))
        lista = cursor.fetchall()
        cursor.close()
        conexao.close()
        return jsonify(lista)
    except mysql.connector.Error as erro:
        return jsonify({"erro": f"Erro ao buscar avisos: {erro}"}), 500

 

@app.route('/')
def index():
    return render_template('index.html', csrf_token=session.get('csrf_token'))


if __name__ == '__main__':
    inicializar_usuario_padrao()
    app.run(debug=True)


