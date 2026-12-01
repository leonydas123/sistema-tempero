import sys
from pathlib import Path

# Adiciona a pasta raiz e a pasta src ao caminho do Python
root_path = Path(__file__).parent
sys.path.append(str(root_path))
sys.path.append(str(root_path / "src"))

import streamlit as st
from src import services

st.set_page_config(page_title="Restaurante Temperô", layout="wide")

# Executa a interface principal se existir, ou mostra a página de gestão
if hasattr(services, "main"):
    services.main()
else:
    st.title("Restaurante Temperô")
    st.write("Sistema de Gestão carregado com sucesso!")
