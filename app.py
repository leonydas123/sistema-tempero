import sys
from pathlib import Path

# Garante que o Python encontra a pasta src
root_path = Path(__file__).parent
sys.path.append(str(root_path / "src"))

import streamlit as st
from src import services

st.set_page_config(page_title="Restaurante Temperô", layout="wide")

if hasattr(services, "main"):
    services.main()
else:
    st.title("Restaurante Temperô")
    st.write("Sistema de Gestão carregado com sucesso!")
