# app.py
import streamlit as st
from chatbot import CoffeeChatbot

st.set_page_config(page_title="CoffeeBot", page_icon="☕")
st.title("☕ CoffeeBot - Rekomendasi Kopi")
st.caption("Didukung oleh AI + Semantic Search")

# Inisialisasi
if "messages" not in st.session_state:
    st.session_state.messages = []
if "bot" not in st.session_state:
    with st.spinner("Memuat model dan data kopi..."):
        st.session_state.bot = CoffeeChatbot()
    st.session_state.messages.append({
        "role": "assistant",
        "content": "Halo! ☕ Saya CoffeeBot. Ceritakan preferensi kopi kamu — "
                   "rasa, tingkat roasting, atau asal daerahnya. "
                   "Contoh: *\"Aku suka kopi fruity light roast dari Ethiopia\"*"
    })

# Sidebar dengan reset button
with st.sidebar:
    st.header("☕ CoffeeBot")
    st.caption("Chatbot rekomendasi kopi dengan AI")
    if st.button("🔄 Mulai Percakapan Baru"):
        st.session_state.messages = []
        st.session_state.bot.reset()
        st.rerun()

# Tampilkan riwayat chat
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Input user
if prompt := st.chat_input("Ketik preferensi kopi kamu..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("CoffeeBot sedang berpikir..."):
            response = st.session_state.bot.process_message(prompt)
        st.markdown(response)
        st.session_state.messages.append({"role": "assistant", "content": response})