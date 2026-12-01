import streamlit as st
import pandas as pd
from datetime import date
import urllib.parse
import sqlite3
import json
import hashlib
import os

# Configuração da página com layout amplo e visual mobile-first
st.set_page_config(
    page_title="App Restaurante - POO & Polimorfismo", 
    page_icon="🍽️", 
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Criar pasta para imagens se não existir
if not os.path.exists("imagens_produtos"):
    os.makedirs("imagens_produtos")

# ==========================================
# CAMADA DE DADOS E PERSISTÊNCIA (POO / ENCAPSULAMENTO)
# ==========================================
DB_FILE = "restaurante.db"

class DatabaseManager:
    """Gerencia a conexão e operações de persistência."""
    def __init__(self, db_file=DB_FILE):
        self.db_file = db_file

    def get_connection(self):
        conn = sqlite3.connect(self.db_file)
        conn.row_factory = sqlite3.Row
        return conn

    def executar_query(self, query, params=()):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        conn.close()

    def ler_tabela(self, query, params=()):
        conn = self.get_connection()
        df = pd.read_sql_query(query, conn, params=params)
        conn.close()
        return df

db = DatabaseManager()

def init_db():
    conn = db.get_connection()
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
            imagem_path TEXT DEFAULT '',
            volume_ml REAL DEFAULT 0.0,
            tipo_recipiente TEXT DEFAULT ''
        )
    """)

    for col, def_sql in [("ordem", "INTEGER DEFAULT 99"), ("imagem_path", "TEXT DEFAULT ''"), 
                         ("volume_ml", "REAL DEFAULT 0.0"), ("tipo_recipiente", "TEXT DEFAULT ''")]:
        try:
            cursor.execute(f"ALTER TABLE estoque ADD COLUMN {col} {def_sql}")
        except sqlite3.OperationalError:
            pass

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
            "Cajá - Copo (300 ml)": 9.00
        }
        cursor.execute("INSERT INTO configuracoes VALUES ('menu_diario', ?)", (json.dumps(menu_padrao),))
        cursor.execute("INSERT INTO configuracoes VALUES ('precos_sucos', ?)", (json.dumps(sucos_padrao),))

    conn.commit()
    conn.close()

init_db()

# ==========================================
# MODELAGEM DE DOMÍNIO (POO: Herança e Polimorfismo)
# ==========================================
class ProdutoEstoque:
    """Classe base (Abstração) para itens do estoque."""
    def __init__(self, id_item, item, categoria, qtd, unidade, preco_unitario, ordem, imagem_path):
        self.id_item = id_item
        self.item = item
        self.categoria = categoria
        self.qtd = float(qtd)
        self.unidade = unidade
        self.preco_unitario = float(preco_unitario)
        self.ordem = int(ordem)
        self.imagem_path = imagem_path

    def esta_esgotado(self):
        return self.qtd <= 0

    # Método polimórfico base
    def calcular_preco_final(self, quantidade):
        return self.preco_unitario * quantidade


class Bebida(ProdutoEstoque):
    """Subclasse especializada em Bebidas (Herança + Regra de Desconto Polimórfica: 10% para 5+ un)."""
    def __init__(self, id_item, item, categoria, qtd, unidade, preco_unitario, ordem, imagem_path, volume_ml=300.0, tipo_recipiente="Lata"):
        super().__init__(id_item, item, categoria, qtd, unidade, preco_unitario, ordem, imagem_path)
        self.volume_ml = float(volume_ml)
        self.tipo_recipiente = tipo_recipiente

    def calcular_preco_final(self, quantidade):
        total_base = self.preco_unitario * quantidade
        if quantidade >= 5:
            return total_base * 0.90  # 10% de desconto
        return total_base


class Refeicao(ProdutoEstoque):
    """Subclasse para Refeições (Regra Polimórfica: 5% para 3+ marmitas)."""
    def calcular_preco_final(self, quantidade):
        total_base = self.preco_unitario * quantidade
        if quantidade >= 3:
            return total_base * 0.95  # 5% de desconto
        return total_base


class Sobremesa(ProdutoEstoque):
    """Subclasse para Sobremesas (Regra Polimórfica: 15% para 2+ unidades)."""
    def calcular_preco_final(self, quantidade):
        total_base = self.preco_unitario * quantidade
        if quantidade >= 2:
            return total_base * 0.85  # 15% de desconto
        return total_base


# ==========================================
# SERVIÇO DE NEGÓCIO E AUXILIARES
# ==========================================
def carregar_config(chave):
    row = db.ler_tabela("SELECT valor FROM configuracoes WHERE chave = ?", (chave,))
    return json.loads(row.iloc[0]["valor"]) if not row.empty else {}

def carregar_estoque_como_objetos():
    df = db.ler_tabela("SELECT * FROM estoque ORDER BY ordem ASC, id DESC")
    produtos = []
    for row in df.to_dict("records"):
        cat = row["categoria"]
        if cat == "Bebidas":
            prod = Bebida(row["id"], row["item"], cat, row["qtd"], row["unidade"], row["preco_unitario"], row["ordem"], row["imagem_path"])
        else:
            prod = ProdutoEstoque(row["id"], row["item"], cat, row["qtd"], row["unidade"], row["preco_unitario"], row["ordem"], row["imagem_path"])
        produtos.append(prod)
    return produtos

def baixar_estoque_item(nome_item, qtd):
    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, qtd FROM estoque WHERE LOWER(item) LIKE ?", (f"%{nome_item.lower()}%",))
    row = cursor.fetchone()
    if row:
        nova_qtd = max(0.0, float(row["qtd"]) - float(qtd))
        cursor.execute("UPDATE estoque SET qtd = ? WHERE id = ?", (nova_qtd, row["id"]))
        conn.commit()
    conn.close()

def salvar_pedido_db(cliente, telefone, horario, pedido_str, total, pagamento):
    db.executar_query("""
        INSERT INTO pedidos (data, cliente, telefone, horario_retirada, pedido, total, pagamento, estado, estoque_baixado)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'Pendente', 1)
    """, (str(date.today()), cliente, telefone, horario, pedido_str, total, pagamento))

menu_diario = carregar_config("menu_diario")
precos_sucos = carregar_config("precos_sucos")

# ==========================================
# INTERFACE STREAMLIT
# ==========================================
st.markdown("""
    <div style='background: linear-gradient(135deg, #059669 0%, #10b981 100%); padding: 20px; border-radius: 16px; color: white; text-align: center;'>
        <h1>🍽️ Restaurante Digital (POO & Polimorfismo)</h1>
        <p>Faça seus pedidos com descontos automáticos inteligentes baseados em POO!</p>
    </div>
""", unsafe_allow_html=True)

if "carrinho_obj" not in st.session_state:
    st.session_state.carrinho_obj = []

col_cli1, col_cli2 = st.columns(2)
with col_cli1:
    nome_cliente = st.text_input("Seu Nome:")
with col_cli2:
    telefone_cliente = st.text_input("Seu Telefone / WhatsApp:")

horario_retirada = st.text_input("Horário de Retirada:", value="12:00")

st.divider()
st.markdown("### 🍱 1️⃣ Marmita Executiva (Desconto de 5% a partir de 3 unidades)")
col_m1, col_m2 = st.columns([1, 3])
with col_m1:
    qtd_marmita = st.number_input("Qtd Marmitas:", min_value=0, value=0, step=1, key="qtd_marm")
with col_m2:
    carne_marmita = st.selectbox("Escolha a Carne:", menu_diario.get("carnes", ["Costela"]))

if st.button("➕ Adicionar Marmita ao Carrinho"):
    if not nome_cliente or not telefone_cliente:
        st.error("Preencha seu Nome e Telefone.")
    elif qtd_marmita <= 0:
        st.error("Selecione quantidade maior que 0.")
    else:
        preco_base = float(menu_diario.get("preco_marmita", 20.00))
        marmita_obj = Refeicao(0, f"Marmita de {carne_marmita}", "Refeição", 100, "UN", preco_base, 1, "")
        
        st.session_state.carrinho_obj.append({
            "objeto": marmita_obj,
            "quantidade": qtd_marmita,
            "descricao": f"{qtd_marmita}x Marmita de {carne_marmita}"
        })
        st.success("Refeição adicionada!")
        st.rerun()

st.divider()
st.markdown("### 🥤 2️⃣ Bebidas (Desconto de 10% a partir de 5 unidades)")
produtos_estoque = carregar_estoque_como_objetos()
bebidas = [p for p in produtos_estoque if isinstance(p, Bebida)]

if not bebidas:
    st.info("Nenhuma bebida cadastrada.")
else:
    cols_b = st.columns(3)
    for idx, beb in enumerate(bebidas):
        with cols_b[idx % 3]:
            st.markdown(f"**{beb.item}**")
            st.write(f"R$ {beb.preco_unitario:.2f} | Estoque: {int(beb.qtd)}")
            qtd_b = st.number_input("Qtd:", min_value=0, max_value=int(beb.qtd), value=0, key=f"beb_qtd_{beb.id_item}")
            if st.button("Adicionar Bebida", key=f"btn_beb_{beb.id_item}"):
                if not nome_cliente or not telefone_cliente:
                    st.error("Preencha seu Nome e Telefone.")
                elif qtd_b <= 0:
                    st.error("Selecione quantidade maior que 0.")
                else:
                    baixar_estoque_item(beb.item, qtd_b)
                    st.session_state.carrinho_obj.append({
                        "objeto": beb,
                        "quantidade": qtd_b,
                        "descricao": f"{qtd_b}x {beb.item}",
                        "item_estoque_nome": beb.item
                    })
                    st.success(f"Adicionado {qtd_b}x {beb.item}!")
                    st.rerun()

st.divider()
st.markdown("### 🛒 Resumo do Pedido (Polimorfismo em Ação)")
if not st.session_state.carrinho_obj:
    st.info("Carrinho vazio.")
else:
    total_geral = 0.0
    linhas_pedido = []

    for i, item in enumerate(st.session_state.carrinho_obj):
        prod_obj = item["objeto"]
        qtd = item["quantidade"]
        
        # POLIMORFISMO: Chamada unificada do método calculate_preco_final
        subtotal = prod_obj.calcular_preco_final(qtd)
        total_geral += subtotal
        
        col_c1, col_c2, col_c3 = st.columns([3, 1, 1])
        with col_c1:
            st.write(f"• **{item['descricao']}**")
        with col_c2:
            st.write(f"R$ {subtotal:.2f}")
        with col_c3:
            if st.button("Remover", key=f"rem_{i}"):
                st.session_state.carrinho_obj.pop(i)
                st.rerun()
                
        linhas_pedido.append(f"{item['descricao']} - R$ {subtotal:.2f}")

    st.markdown(f"### 💰 **Total com Descontos Aplicados: R$ {total_geral:.2f}**")
    
    forma_pagamento = st.selectbox("Forma de Pagamento:", ["Pix", "Dinheiro", "Cartão"])

    if st.button("🚀 Finalizar Pedido via WhatsApp", type="primary"):
        if not nome_cliente or not telefone_cliente:
            st.error("Informe seu Nome e Telefone.")
        else:
            pedido_str = " | ".join(linhas_pedido)
            salvar_pedido_db(nome_cliente, telefone_cliente, horario_retirada, pedido_str, total_geral, forma_pagamento)
            
            link_wa = f"https://wa.me/5599981370792?text=" + urllib.parse.quote(f"NOVO PEDIDO:\nCliente: {nome_cliente}\nRetirada: {horario_retirada}\n\n{pedido_str}\n\nTotal: R$ {total_geral:.2f}")
            st.session_state.carrinho_obj = []
            st.success("Pedido finalizado com sucesso!")
            st.markdown(f"### 👉 [Clique aqui para abrir o WhatsApp]({link_wa})", unsafe_allow_html=True)
