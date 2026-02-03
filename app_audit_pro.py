import streamlit as st
import google.generativeai as genai
from PIL import Image
from fpdf import FPDF
from docx import Document
import io
import fitz  # PyMuPDF
import datetime 

# --- 1. Konfigurasi Halaman ---
# NAMA TAB BROWSER DIGANTI JADI 'PERIKSASTRUK'
st.set_page_config(page_title="Periksastruk", page_icon="🧾", layout="wide")

st.markdown("""
<style>
    .stApp { background: linear-gradient(to right, #f8f9fa, #e9ecef); }
    .css-card {
        background-color: white; padding: 25px; border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1); border: 1px solid #e9ecef; margin-bottom: 20px;
    }
    .css-card-danger {
        background-color: #fff5f5; padding: 25px; border-radius: 12px;
        border: 1px solid #ffc9c9; border-left: 5px solid #ff6b6b; margin-bottom: 20px;
    }
    .css-card-warning {
        background-color: #fffbf0; padding: 25px; border-radius: 12px;
        border: 1px solid #ffeeba; border-left: 5px solid #ffc107; margin-bottom: 20px;
    }
</style>
""", unsafe_allow_html=True)

# --- 2. Fungsi Helper ---
def load_image_from_file(uploaded_file):
    if uploaded_file.type == "application/pdf":
        doc = fitz.open(stream=uploaded_file.read(), filetype="pdf")
        page = doc.load_page(0)
        pix = page.get_pixmap(dpi=300)
        return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    else:
        return Image.open(uploaded_file)

def create_pdf(report_text):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=10)
    clean_text = report_text.encode('latin-1', 'replace').decode('latin-1')
    pdf.multi_cell(0, 6, clean_text)
    return pdf.output(dest='S').encode('latin-1')

def create_docx(report_text):
    doc = Document()
    doc.add_heading('Laporan Audit - Periksastruk', 0)
    doc.add_paragraph(report_text)
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer

# --- 3. Sidebar Konfigurasi ---
with st.sidebar:
    st.header("⚙️ Pengaturan")
    api_key = st.text_input("🔑 API Key:", type="password")
    
    st.markdown("---")
    st.subheader("🗓️ Sistem Waktu")
    today_date = datetime.date.today().strftime("%d %B %Y")
    st.success(f"Hari ini: **{today_date}**")
    
    st.markdown("---")
    st.subheader("🧮 Tarif Pajak")
    ref_tax_rate = st.number_input("PPN (%):", value=11.0, step=0.5)
    ref_service_rate = st.number_input("Service (%):", value=5.0, step=0.5)
    
    st.markdown("---")
    model_choice = st.selectbox("Model AI:", ["gemini-1.5-pro", "gemini-2.5-flash", "gemini-3-flash-preview", "gemini-3-pro-preview"])

# --- 4. System Prompt ---
def get_system_prompt(tax_rate, service_rate, current_date_str):
    return f"""
    ROLE: SISTEM PERIKSASTRUK (AUDITOR FORENSIK).
    
    TANGGAL HARI INI (REAL-TIME): {current_date_str}
    Gunakan tanggal ini sebagai patokan kebenaran.
    
    TARIF ACUAN: PPN {tax_rate}%, Service {service_rate}%.

    TUGAS ANALISIS:
    1. CEK KRONOLOGIS (WAKTU):
       - Apakah tanggal di struk > {current_date_str}? Jika YA -> PALSU (Masa Depan).
       - Apakah tanggal sangat lampau (>5 tahun)? -> Beri catatan.

    2. CEK PAJAK & SERVICE:
       - Jika ada kata "Pajak/PPN", hitung ulang pakai {tax_rate}%.
       - Jika ada kata "Service", hitung ulang pakai {service_rate}%.
       - Jika tidak ada komponen itu, jangan dipaksakan (kecuali Brand Besar).

    3. CEK MATEMATIKA:
       - Total Item = Harga x Qty.
       - Grand Total = Subtotal + Pajak + Service.

    FORMAT OUTPUT (Markdown):
    ### 🧾 HASIL PERIKSA STRUK: [VALID / INVALID / MENCURIGAKAN]
    
    **📅 Cek Waktu:**
    - Tanggal Struk: ...
    - Status: [AMAN / ANOMALI MASA DEPAN]

    **🏢 Toko & Biaya:**
    - Nama Toko: ...
    - Komponen Pajak: [Ada/Tidak]

    **🧮 Hitungan:**
    - Total di Struk: Rp ...
    - Hitungan Sistem: Rp ...
    - **Status:** [COCOK / SELISIH]

    **🚩 Catatan Forensik:**
    - [Tulis temuan yang detail dan kompleks sebanyak-banyaknya...]
    """

# --- 5. Aplikasi Utama ---
# JUDUL DI LAYAR UTAMA DIGANTI
st.title("🕵️‍♂️ Aplikasi Periksa Struk")
st.caption(f"Sistem Audit Dokumen & Struk Digital | Terkalibrasi per: {today_date}")

if api_key:
    genai.configure(api_key=api_key)
    
    with st.container():
        st.markdown('<div class="css-card">', unsafe_allow_html=True)
        uploaded_files = st.file_uploader("📂 Upload Struk/Dokumen", 
                                        type=["jpg", "png", "jpeg", "pdf"], 
                                        accept_multiple_files=True)
        st.markdown('</div>', unsafe_allow_html=True)

    if uploaded_files and st.button("🚀 Periksa Sekarang"):
        full_report = ""
        prompt = get_system_prompt(ref_tax_rate, ref_service_rate, today_date)
        model = genai.GenerativeModel(model_choice, system_instruction=prompt)

        for uploaded_file in uploaded_files:
            try:
                image = load_image_from_file(uploaded_file)
                
                st.markdown("---")
                c1, c2 = st.columns([1, 2])
                with c1:
                    st.image(image, caption=uploaded_file.name, use_container_width=True)
                
                with c2:
                    with st.spinner(f"Sedang memeriksa {uploaded_file.name}..."):
                        response = model.generate_content(image)
                        res_text = response.text
                        
                        if "INVALID" in res_text or "ANOMALI" in res_text or "PALSU" in res_text:
                            style_class = "css-card-danger"
                        elif "MENCURIGAKAN" in res_text or "SELISIH" in res_text:
                            style_class = "css-card-warning"
                        else:
                            style_class = "css-card"
                        
                        st.markdown(f'<div class="{style_class}">{res_text}</div>', unsafe_allow_html=True)
                        full_report += f"FILE: {uploaded_file.name}\n{res_text}\n{'='*30}\n"
            
            except Exception as e:
                st.error(f"Error: {e}")

        # Download
        st.success("Pemeriksaan Selesai.")
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            st.download_button("📥 Unduh PDF", create_pdf(full_report), "Hasil_Periksastruk.pdf", "application/pdf", use_container_width=True)
        with col_d2:
            st.download_button("📥 Unduh Word", create_docx(full_report), "Hasil_Periksastruk.docx", "application/vnd", use_container_width=True)

elif not api_key:
    st.warning("Silakan masukkan API Key untuk memulai pemeriksaan.")
