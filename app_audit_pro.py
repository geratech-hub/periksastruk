import streamlit as st
import google.generativeai as genai
from PIL import Image
from fpdf import FPDF
from docx import Document
import io
import fitz  # PyMuPDF

# --- 1. Konfigurasi Halaman ---
st.set_page_config(page_title="Audit Forensik Adaptif", page_icon="🕵️‍♂️", layout="wide")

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
    h3 { color: #2c3e50; }
</style>
""", unsafe_allow_html=True)

# --- 2. Fungsi Helper (Image, PDF, Export) ---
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
    doc.add_heading('Laporan Audit Forensik', 0)
    doc.add_paragraph(report_text)
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer

# --- 3. Sidebar Konfigurasi ---
with st.sidebar:
    st.header("⚙️ Panel Auditor")
    api_key = st.text_input("🔑 API Key:", value="PASTE_KODE_ALZA_ANDA_DISINI", type="password")
    
    st.markdown("---")
    st.subheader("🧮 Tarif Acuan (Jika Ada)")
    st.info("Tarif ini HANYA dipakai jika di struk ditemukan komponen pajak/service.")
    ref_tax_rate = st.number_input("Acuan PPN/VAT (%):", value=11.0, step=0.5)
    ref_service_rate = st.number_input("Acuan Service Charge (%):", value=5.0, step=0.5)
    
    st.markdown("---")
    model_choice = st.selectbox("Model AI:", ["gemini-1.5-pro", "gemini-2.5-flash", "gemini-3-flash-preview", "gemini-3-pro-preview"])
    st.caption("Gunakan **Gemini 1.5 Pro** untuk akurasi hitungan terbaik.")

# --- 4. System Prompt (LOGIKA ADAPTIF) ---
def get_system_prompt(tax_rate, service_rate):
    return f"""
    ROLE: AUDITOR FORENSIK SENIOR (LOGIKA ADAPTIF).
    TUGAS: Analisis struk untuk validitas, akurasi matematika, dan kewajaran lokasi.

    TARIF ACUAN (HANYA JIKA DITEMUKAN KOMPONENNYA):
    - PPN/Tax Rate: {tax_rate}%
    - Service Charge: {service_rate}%

    PROSEDUR ANALISIS (STEP-BY-STEP):

    1. 🔍 DETEKSI KOMPONEN BIAYA (Adaptive Check):
       - Scan struk: Adakah kata "Pajak", "Tax", "PPN", "VAT", "PB1"? -> Simpan status: ADA_PAJAK / TIDAK_ADA.
       - Scan struk: Adakah kata "Service", "Layanan", "SC"? -> Simpan status: ADA_SERVICE / TIDAK_ADA.

    2. 🧮 VALIDASI MATEMATIKA (Sesuai Temuan):
       - Hitung: (Harga Satuan x Qty) = Total Item.
       - Tentukan Subtotal (Total sebelum pajak/service).
       
       [SKENARIO A: JIKA ADA PAJAK/SERVICE]
       - Hitung ulang: Subtotal x {tax_rate/100} (atau tarif yg tertulis jika beda).
       - Bandingkan dengan nominal pajak di struk. Toleransi selisih < Rp 200 (pembulatan).
       - Jika selisih jauh -> STATUS: INVALID/SELISIH.
       
       [SKENARIO B: JIKA TIDAK ADA PAJAK/SERVICE]
       - Pastikan Total Akhir = Sum of Items.
       - JANGAN kenakan pajak otomatis. Anggap 0.
       - PENGECUALIAN PENTING: Jika Toko adalah Franchise Besar (Starbucks, McD, KFC, Hypermart) TAPI tidak ada pajak -> STATUS: MENCURIGAKAN (Potensi Tax Evasion). Jika warung biasa, STATUS: WAJAR.

    3. 📍 CEK LOKASI & FORENSIK:
       - Apakah alamat toko logis?
       - Adakah tanda editan digital (beda font, background aneh)?

    FORMAT OUTPUT (Markdown):
    ### 🚨 STATUS AKHIR: [VALID / INVALID / MENCURIGAKAN]
    
    **🏢 Deteksi Toko & Komponen:**
    - Nama Toko: ...
    - Kategori: [Franchise Besar / UMKM / Tidak Diketahui]
    - **Komponen Pajak:** [Ditemukan / Tidak Ditemukan]
    - **Komponen Service:** [Ditemukan / Tidak Ditemukan]

    **🧮 Audit Perhitungan (Adaptif):**
    - Subtotal: Rp ...
    - Service Charge: Rp ... [Sesuai Acuan / Tidak Ada / Selisih]
    - PPN/Tax: Rp ... [Sesuai Acuan / Tidak Ada / Selisih]
    - **Total Akhir Struk:** Rp ... 
    - **Total Hitungan AI:** Rp ...
    - **Kesimpulan Hitungan:** [MATCH / MISMATCH]

    **🚩 Catatan Forensik:**
    - [Tulis temuan jika ada anomali font, editan, atau lokasi fiktif]
    """

# --- 5. Aplikasi Utama ---
st.title("🕵️‍♂️ Audit Forensik Adaptif")
st.markdown("Sistem mendeteksi otomatis apakah struk menggunakan pajak/service charge atau tidak.")

if api_key:
    genai.configure(api_key=api_key)
    
    with st.container():
        st.markdown('<div class="css-card">', unsafe_allow_html=True)
        uploaded_files = st.file_uploader("📂 Upload Bukti Transaksi", 
                                        type=["jpg", "png", "jpeg", "pdf"], 
                                        accept_multiple_files=True)
        st.markdown('</div>', unsafe_allow_html=True)

    if uploaded_files and st.button("🚀 Mulai Audit Otomatis"):
        full_report = ""
        prompt = get_system_prompt(ref_tax_rate, ref_service_rate)
        model = genai.GenerativeModel(model_choice, system_instruction=prompt)

        for uploaded_file in uploaded_files:
            try:
                image = load_image_from_file(uploaded_file)
                
                st.markdown("---")
                c1, c2 = st.columns([1, 2])
                with c1:
                    st.image(image, caption=uploaded_file.name, use_container_width=True)
                
                with c2:
                    with st.spinner(f"Sedang menganalisis struktur biaya {uploaded_file.name}..."):
                        response = model.generate_content(image)
                        res_text = response.text
                        
                        # Logic pewarnaan kartu
                        if "INVALID" in res_text or "SELISIH" in res_text or "PALSU" in res_text:
                            style_class = "css-card-danger" # Merah (Bahaya)
                        elif "MENCURIGAKAN" in res_text:
                            style_class = "css-card-warning" # Kuning (Peringatan)
                        else:
                            style_class = "css-card" # Putih (Aman)
                        
                        st.markdown(f'<div class="{style_class}">{res_text}</div>', unsafe_allow_html=True)
                        full_report += f"FILE: {uploaded_file.name}\n{res_text}\n{'='*30}\n"
            
            except Exception as e:
                st.error(f"Error pada file {uploaded_file.name}: {e}")

        # Download Section
        st.success("Analisis Selesai.")
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            st.download_button("📥 Unduh PDF", create_pdf(full_report), "Laporan_Audit.pdf", "application/pdf", use_container_width=True)
        with col_d2:
            st.download_button("📥 Unduh Word", create_docx(full_report), "Laporan_Audit.docx", "application/vnd", use_container_width=True)

elif not api_key:
    st.warning("Silakan masukkan API Key di sidebar sebelah kiri.")