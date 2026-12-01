import sqlite3
import pandas as pd
import json
from datetime import date

DB_FILE = "restaurante.db"

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS configuracoes (
            chave TEXT PRIMARY KEY,
            valor TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS estoque (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item TEXT,
            categoria TEXT,
            subcategoria TEXT DEFAULT 'Refrigerante',
            qtd REAL,
            unidade TEXT,
            preco_unitario REAL DEFAULT 5.00,
            consumo_por_marmita REAL,
            data TEXT,
            ordem INTEGER DEFAULT 99,
            imagem_path TEXT DEFAULT ''
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rendimento_carnes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_carne TEXT,
            quilos_preparados REAL,
            gramas_por_porcao REAL,
            rendimento_total_marmitas INTEGER,
            qtd_atual_disponivel REAL,
            data TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cupons_gastos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT,
            produto TEXT,
            quantidade REAL,
            preco REAL,
            uso_pessoal INTEGER DEFAULT 0,
            hash_cupom TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fornecedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT,
            telefone TEXT,
            categoria TEXT,
            observacao TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS donos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT,
            cargo TEXT,
            contato TEXT,
            observacoes TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT,
            cliente TEXT,
            telefone TEXT,
            horario_retirada TEXT,
            pedido TEXT,
            total REAL,
            pagamento TEXT,
            nota_info TEXT,
            estado TEXT,
            estoque_baixado INTEGER DEFAULT 1
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM configuracoes")
    if cursor.fetchone()[0] == 0:
        menu_padrao = {
            "carnes": ["Panelada", "Assado de Panela", "Costela", "Chambaril", "Frango Grelhado", "Peixe Frito"],
            "tipos_arroz": ["Arroz com feijão de caldo", "Arroz misturado / arroz baião", "Sem feijão"],
            "acompanhamentos_padrao": ["Salada", "Macarrão", "Farofa"],
            "preco_marmita": 20.00
        }
        sucos_padrao = {
            "Acerola - Copo (300 ml)": 7.00,
            "Acerola - Jarra (1 L)": 14.00,
            "Cajá - Copo (300 ml)": 9.00,
            "Cajá - Jarra (1 L)": 18.00,
            "Maracujá - Copo (300 ml)": 10.00,
            "Maracujá - Jarra (1 L)": 20.00
        }
        cursor.execute("INSERT INTO configuracoes VALUES ('menu_diario', ?)", (json.dumps(menu_padrao),))
        cursor.execute("INSERT INTO configuracoes VALUES ('precos_sucos', ?)", (json.dumps(sucos_padrao),))

    conn.commit()
    conn.close()

def carregar_config(chave):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT valor FROM configuracoes WHERE chave = ?", (chave,))
    row = cursor.fetchone()
    conn.close()
    return json.loads(row["valor"]) if row else {}

def salvar_config(chave, dados):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO configuracoes (chave, valor) VALUES (?, ?)", (chave, json.dumps(dados)))
    conn.commit()
    conn.close()

def carregar_estoque():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM estoque ORDER BY ordem ASC, id DESC", conn)
    conn.close()
    return df.to_dict("records")

def salvar_item_estoque(item, categoria, subcategoria, qtd, unidade, preco_unit, consumo, data_ent, ordem, imagem_path):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO estoque (item, categoria, subcategoria, qtd, unidade, preco_unitario, consumo_por_marmita, data, ordem, imagem_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (item, categoria, subcategoria, qtd, unidade, preco_unit, consumo, str(data_ent), ordem, imagem_path))
    conn.commit()
    conn.close()

def atualizar_item_estoque(id_item, campo, valor):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f"UPDATE estoque SET {campo} = ? WHERE id = ?", (valor, id_item))
    conn.commit()
    conn.close()

def deletar_item_estoque(id_item):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM estoque WHERE id = ?", (id_item,))
    conn.commit()
    conn.close()

def baixar_estoque_item(nome_item_procurado, qtd_a_baixar):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, qtd FROM estoque WHERE LOWER(item) LIKE ?", (f"%{nome_item_procurado.lower()}%",))
    row = cursor.fetchone()
    if row:
        item_id = row["id"]
        qtd_atual = float(row["qtd"])
        nova_qtd = max(0.0, qtd_atual - float(qtd_a_baixar))
        cursor.execute("UPDATE estoque SET qtd = ? WHERE id = ?", (nova_qtd, item_id))
        conn.commit()
    conn.close()

def estornar_estoque_item(nome_item_procurado, qtd_a_estornar):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, qtd FROM estoque WHERE LOWER(item) LIKE ?", (f"%{nome_item_procurado.lower()}%",))
    row = cursor.fetchone()
    if row:
        item_id = row["id"]
        qtd_atual = float(row["qtd"])
        nova_qtd = qtd_atual + float(qtd_a_estornar)
        cursor.execute("UPDATE estoque SET qtd = ? WHERE id = ?", (nova_qtd, item_id))
        conn.commit()
    conn.close()

def carregar_carnes_rendimento():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM rendimento_carnes ORDER BY id DESC", conn)
    conn.close()
    return df.to_dict("records")

def salvar_carne_rendimento(nome_carne, quilos, gramas_porc, data_reg):
    quilos_g = float(quilos) * 1000.0
    rendimento = int(quilos_g / float(gramas_porc)) if float(gramas_porc) > 0 else 0
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO rendimento_carnes (nome_carne, quilos_preparados, gramas_por_porcao, rendimento_total_marmitas, qtd_atual_disponivel, data) VALUES (?, ?, ?, ?, ?, ?)",
                   (nome_carne, float(quilos), float(gramas_porc), rendimento, float(rendimento), str(data_reg)))
    conn.commit()
    conn.close()

def carregar_cupons():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM cupons_gastos ORDER BY id DESC", conn)
    conn.close()
    return df.to_dict("records")

def carregar_fornecedores():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM fornecedores ORDER BY id DESC", conn)
    conn.close()
    return df.to_dict("records")

def carregar_donos():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM donos ORDER BY id DESC", conn)
    conn.close()
    return df.to_dict("records")

def carregar_pedidos():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM pedidos ORDER BY id DESC", conn)
    conn.close()
    return df.to_dict("records")

def salvar_pedido(data_ped, cliente, telefone, horario, pedido_str, total, pagamento, nota_info):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO pedidos (data, cliente, telefone, horario_retirada, pedido, total, pagamento, nota_info, estado, estoque_baixado)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pendente', 1)
    """, (str(data_ped), str(cliente), str(telefone), str(horario), str(pedido_str), float(total), str(pagamento), str(nota_info)))
    conn.commit()
    conn.close()

def atualizar_status_pedido(id_ped, novo_estado):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE pedidos SET estado = ? WHERE id = ?", (novo_estado, id_ped))
    conn.commit()
    conn.close()
