import streamlit as st
from src import services

# Se o services.py tiver uma função principal para correr o app:
if hasattr(services, 'main'):
    services.main()
else:
    st.title("Restaurante Temperô")
    st.write("Sistema carregado a partir da pasta src.")
