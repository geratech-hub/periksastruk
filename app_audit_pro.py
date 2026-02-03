import streamlit as st
import google.generativeai as genai
from PIL import Image
from fpdf import FPDF
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
import pandas as pd # <--- INI BARU (Untuk Excel)
import io
import fitz  # PyMuPDF
import datetime
import tempfile
import os
import re # Untuk regex parsing

# --- 1. Konfigurasi Halaman ---
st.set_page_config(page_title="Aplikasi Periksa struk ", page_icon="📊", layout="wide")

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
    uploaded_file.seek(0)
    if uploaded_file.type == "application/pdf":
        doc = fitz.open(stream=uploaded_file.read(), filetype="pdf")
        page = doc.load_page(0)
        pix = page.get_pixmap(dpi=300)
        return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    else:
        return Image.open(uploaded_file)

# --- PARSER DATA (Extract Text to Excel Data) ---
def parse_analysis_to_dict(filename, text, analysis_date):
    # Default data jika gagal parsing
    data = {
        "Tanggal Analisis": analysis_date,
        "Nama File": filename,
        "Status Audit": "UNKNOWN",
        "Tanggal Struk": "-",
        "Nama Toko": "-",
        "Total Nominal": "-",
        "Isu / Temuan": "-"
    }
    
    try:
        lines = text.split('\n')
        for line in lines:
            clean_line = line.strip().replace('*', '') # Hapus bintang markdown
            
            # Ambil Status
            if "STATUS:" in clean_line:
                data["Status Audit"] = clean_line.split(":")[-1].strip().replace("[", "").replace("]", "")
            
            # Ambil Tanggal Struk
            if "Tanggal Struk:" in clean_line:
                data["Tanggal Struk"] = clean_line.split(":")[-1].strip()
            
            # Ambil Nama Toko
            if "Nama Toko:" in clean_line:
                data["Nama Toko"] = clean_line.split(":")[-1].strip()
                
            # Ambil Total
            if "Total Struk:" in clean_line:
                data["Total Nominal"] = clean_line.split(":")[-1].strip()
                
            # Ambil Temuan Pertama (Jika ada tanda minus -)
            if clean_line.startswith("-") and data["Isu / Temuan"] == "-":
                # Abaikan baris list standar, cari yang unik (opsional logic)
                pass 

    except Exception as e:
        print(f"Parsing error: {e}")
        
    return data

# --- GENERATOR EXCEL ---
def create_excel_report(parsed_data_list):
    df = pd.DataFrame(parsed_data_list)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Rekap Audit')
    output.seek(0)
    return output

# --- GENERATOR PDF & WORD (Sama seperti sebelumnya) ---
class AuditPDF(FPDF):
    def header(self):
        self.set_fill_color(44, 62, 80)
        self.rect(0, 0, 210, 40, 'F')
        self.set_font('Arial', 'B', 24)
        self.set_text_color(255, 255, 255)
        self.cell(0, 25, 'REKAPITULASI AUDIT', 0, 1, 'C')
        self.ln(20)

def create_advanced_pdf(audit_data_list):
    pdf = AuditPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    for item in audit_data_list:
        pdf.add_page()
        pdf.set_font("Arial", "B", 14)
        pdf.set_text_color(0, 0, 0)
        pdf.cell(0, 10, f"FILE: {item['filename']}", 0, 1)
        
        # Gambar
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
                item['image'].save(tmp.name)
                tmp_path = tmp.name
            pdf.image(tmp_path, x=55, w=100)
            os.unlink(tmp_path)
            pdf.ln(5)
        except: pass

        # Teks
        pdf.set_font("Arial", "", 11)
        clean_content = item['text'].replace('*', '').encode('latin-1', 'replace').decode('latin-1')
        pdf.multi_cell(0, 6, clean_content)
        pdf.ln(10)
    return pdf.output(dest='S').encode('latin-1')

def create_advanced_docx(audit_data_list):
    doc = Document()
    doc.add_heading('LAPORAN AUDIT', 0)
    for item in audit_data_list:
        doc.add_heading(f"File: {item['filename']}", level=1)
        try:
            img_byte_arr = io.BytesIO()
            item['image'].save(img_byte_arr, format='JPEG')
            doc.add_picture(img_byte_arr, width=Inches(4))
        except: pass
        
        doc.add_heading("Analisis:", level=2)
        doc.add_paragraph(item['text'])
        doc.add_page_break()
    
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer

# --- 3. Sidebar ---
with st.sidebar:
    st.header("⚙️ Pengaturan")
    api_key = st.text_input("🔑 API Key:", type="password")
    st.markdown("---")
    today_date = datetime.date.today().strftime("%d-%m-%Y")
    st.success(f"Tanggal Audit: **{today_date}**")
    
    st.markdown("---")
    ref_tax_rate = st.number_input("PPN (%):", value=11.0)
    ref_service_rate = st.number_input("Service (%):", value=5.0)
    model_choice = st.selectbox("Model AI:", ["gemini-1.5-pro", "gemini-2.5-flash", "gemini-3-flash-preview","gemini-3-pro-preview" ])

# --- 4. System Prompt (Disesuaikan agar mudah diparsing) ---
def get_system_prompt(tax_rate, service_rate, current_date_str):
    return f"""
    ROLE: AUDITOR FORENSIK.
    TANGGAL HARI INI: {current_date_str}.
    
    TUGAS: Analisis struk belanja ini.
    
    FORMAT OUTPUT (WAJIB IKUTI POLA INI AGAR BISA MASUK EXCEL):
    ### STATUS: [VALID / INVALID / MENCURIGAKAN]
    
    **DATA UTAMA:**
    - Tanggal Struk: [DD-MM-YYYY]
    - Nama Toko: [Nama Toko]
    - Total Struk: [Rp Nominal]
    
    **ANALISIS:**
    1. Cek Waktu: [Aman/Masa Depan] vs Hari Ini {current_date_str}
    2. Cek Pajak: [Ada/Tidak] (Acuan {tax_rate}%)
    3. Cek Matematika: [Cocok/Selisih]
    
    **TEMUAN:**
    - [Tulis temuan poin per poin secara detail, akurat, lengkap dan sebanyak-banyaknya...]
    """

# --- 5. Main App ---
st.title("📊 Periksastruk Pro (Excel Support)")
st.caption("Generate Laporan PDF, Word, dan Rekap Excel Otomatis")

if 'audit_results' not in st.session_state:
    st.session_state.audit_results = []

if api_key:
    genai.configure(api_key=api_key)
    
    with st.container():
        st.markdown('<div class="css-card">', unsafe_allow_html=True)
        uploaded_files = st.file_uploader("📂 Upload File", type=["jpg", "png", "jpeg", "pdf"], accept_multiple_files=True)
        st.markdown('</div>', unsafe_allow_html=True)

    if uploaded_files and st.button("🚀 Mulai Audit Batch"):
        st.session_state.audit_results = [] # Reset
        prompt = get_system_prompt(ref_tax_rate, ref_service_rate, today_date)
        model = genai.GenerativeModel(model_choice, system_instruction=prompt)

        progress_bar = st.progress(0)
        
        for i, uploaded_file in enumerate(uploaded_files):
            try:
                image = load_image_from_file(uploaded_file)
                
                # Analisis AI
                response = model.generate_content(image)
                res_text = response.text
                
                # Parsing Data untuk Excel
                parsed_data = parse_analysis_to_dict(uploaded_file.name, res_text, today_date)
                
                # Simpan Hasil
                st.session_state.audit_results.append({
                    "filename": uploaded_file.name,
                    "image": image,
                    "text": res_text,
                    "parsed": parsed_data # Data bersih untuk Excel
                })
                
                # Update Progress
                progress_bar.progress((i + 1) / len(uploaded_files))
                
            except Exception as e:
                st.error(f"Gagal: {uploaded_file.name} - {e}")

        st.success("Selesai! Silakan unduh laporan di bawah.")

    # --- Area Download ---
    if st.session_state.audit_results:
        st.markdown("---")
        st.subheader("📥 Download Center")
        
        # Siapkan Data Excel
        parsed_list = [item['parsed'] for item in st.session_state.audit_results]
        excel_data = create_excel_report(parsed_list)
        
        c1, c2, c3 = st.columns(3)
        
        with c1:
            st.download_button(
                label="📊 Unduh Rekap Excel (.xlsx)",
                data=excel_data,
                file_name=f"Rekap_Audit_{today_date}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
            
        with c2:
            pdf_data = create_advanced_pdf(st.session_state.audit_results)
            st.download_button("📄 Unduh Laporan PDF", pdf_data, "Laporan_Audit.pdf", "application/pdf", use_container_width=True)
            
        with c3:
            docx_data = create_advanced_docx(st.session_state.audit_results)
            st.download_button("📝 Unduh Laporan Word", docx_data, "Laporan_Audit.docx", "application/vnd", use_container_width=True)
            
        # Preview Tabel di Layar
        st.markdown("### Preview Data Rekap:")
        preview_df = pd.DataFrame(parsed_list)
        st.dataframe(preview_df, use_container_width=True)

elif not api_key:
    st.warning("Masukkan API Key dulu.")

