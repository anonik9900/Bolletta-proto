# backend/main.py
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os, sqlite3, re, io, datetime
from pdf2image import convert_from_bytes
from PIL import Image, ImageOps
import pytesseract

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DB_PATH = os.path.join(BASE_DIR, "db.sqlite3")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = FastAPI(title="Bollette OCR Prototype")

# CORS (per sviluppo locale)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Endpoint per upload & analisi ---
@app.post("/api/upload-bolletta/")
async def upload_bolletta(file: UploadFile = File(...)):
    content = await file.read()
    filename = file.filename
    save_path = os.path.join(UPLOAD_DIR, filename)
    with open(save_path, "wb") as f:
        f.write(content)

    # converti PDF in immagini o usa l'immagine direttamente
    images = []
    try:
        if filename.lower().endswith(".pdf"):
            images = pdf_to_images(content)
        else:
            img = Image.open(io.BytesIO(content))
            images = [img]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Errore elaborazione file: {e}")

    # OCR
    try:
        text = image_ocr(images)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Errore OCR: {e}")

    parsed = parse_text(text)
    calc = calcola_preventivo(parsed.get('importo'), parsed.get('consumo_kwh'), parsed.get('period_days'))

    # salva in DB
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
      INSERT INTO bollette (filename, raw_text, importo, consumo_kwh, period_start, period_end, created_at)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        filename,
        text,
        parsed.get('importo'),
        parsed.get('consumo_kwh'),
        parsed.get('period_start'),
        parsed.get('period_end'),
        datetime.datetime.utcnow().isoformat()
    ))
    conn.commit()
    rowid = c.lastrowid
    conn.close()

    return {"id": rowid, "parsed": parsed, "calcolo": calc}
# --- Endpoint per lista bollette ---

# Endpoint per lista bollette (dashboard)
@app.get("/api/bollette/")
def get_bollette():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, filename, importo, consumo_kwh, period_start, period_end FROM bollette ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    result = []
    for r in rows:
        importo = r[2]
        consumo = r[3]
        # ricalcolo preventivo con parametri default
        calc = calcola_preventivo(importo, consumo, None)
        result.append({
            "id": r[0],
            "filename": r[1],
            "importo": importo,
            "consumo_kwh": consumo,
            "period_start": r[4],
            "period_end": r[5],
            "spesa_attuale_annua": calc['spesa_attuale_annua'],
            "spesa_offerta_annua": calc['spesa_offerta_annua'],
            "risparmio_annuo": calc['risparmio_annuo']
        })
    return result


from fastapi.responses import JSONResponse

@app.delete("/api/bolletta/{bolletta_id}/")
def delete_bolletta(bolletta_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Recupera il file per cancellarlo dalla cartella uploads
    c.execute("SELECT filename FROM bollette WHERE id=?", (bolletta_id,))
    row = c.fetchone()
    if row:
        filename = row[0]
        file_path = os.path.join(UPLOAD_DIR, filename)
        if os.path.exists(file_path):
            os.remove(file_path)
        # Cancella dal DB
        c.execute("DELETE FROM bollette WHERE id=?", (bolletta_id,))
        conn.commit()
        conn.close()
        return JSONResponse({"status":"ok", "message": f"Bolletta {bolletta_id} eliminata"})
    else:
        conn.close()
        return JSONResponse({"status":"error", "message": "ID non trovato"}, status_code=404)

@app.get("/api/bolletta/{bolletta_id}/")
def get_bolletta_text(bolletta_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT filename, raw_text FROM bollette WHERE id=?", (bolletta_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return {"filename": row[0], "raw_text": row[1]}
    else:
        return JSONResponse({"status":"error","message":"ID non trovato"}, status_code=404)



# Serve static frontend (index.html nella cartella frontend)
# Se hai spostato frontend fuori, modifica il path
frontend_path = os.path.join(BASE_DIR, "..", "frontend")
app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")


# --- Database minimale (SQLite) ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS bollette (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      filename TEXT,
      raw_text TEXT,
      importo REAL,
      consumo_kwh REAL,
      period_start TEXT,
      period_end TEXT,
      created_at TEXT
    )
    """)
    conn.commit()
    conn.close()

init_db()

# --- Helper per OCR ---
def pdf_to_images(file_bytes):
    # usa pdf2image (richiede poppler)
    images = convert_from_bytes(file_bytes, dpi=300)
    return images

def image_ocr(images):
    texts = []
    for img in images:
        # preprocessing minimo
        img = img.convert("L")  # scala di grigi
        img = ImageOps.invert(img) if img.getextrema()[0] > 200 else img  # tentativo di migliorare OCR su sfondi chiari
        txt = pytesseract.image_to_string(img, lang='ita')  # assicurati lingua italiana installata
        texts.append(txt)
    return "\n".join(texts)

# --- Parsing semplice da testo OCR ---
def parse_text(text):
    result = {"raw_text": text}
    # importo (prima occorrenza tipo € 123,45)
    m = re.search(r'([€\u20AC]?\s?)(\d{1,3}(?:[.\s]\d{3})*(?:[.,]\d{2}))', text)
    if m:
        num = m.group(2).replace('.', '').replace(' ', '').replace(',', '.')
        try:
            result['importo'] = float(num)
        except:
            result['importo'] = None
    else:
        result['importo'] = None

    # consumo kWh
    m2 = re.search(r'(\d{1,7}(?:[.,]\d+)?)\s*k\s?wh', text, re.IGNORECASE)
    if m2:
        try:
            result['consumo_kwh'] = float(m2.group(1).replace(',', '.'))
        except:
            result['consumo_kwh'] = None
    else:
        result['consumo_kwh'] = None

    # periodo range dd/mm/yyyy - dd/mm/yyyy (semplice)
    m3 = re.search(r'(\d{1,2}[\/\.-]\d{1,2}[\/\.-]\d{2,4})\s*(?:-|al|–|—)\s*(\d{1,2}[\/\.-]\d{1,2}[\/\.-]\d{2,4})', text)
    if m3:
        result['period_start'] = m3.group(1)
        result['period_end'] = m3.group(2)
        # try parse to compute days
        def try_parse(d):
            for fmt in ("%d/%m/%Y","%d/%m/%y","%d-%m-%Y","%d.%m.%Y"):
                try:
                    return datetime.datetime.strptime(d, fmt)
                except:
                    pass
            return None
        sd = try_parse(result['period_start'])
        ed = try_parse(result['period_end'])
        if sd and ed:
            days = (ed - sd).days
            result['period_days'] = days if days > 0 else None
        else:
            result['period_days'] = None
    else:
        result['period_start'] = result['period_end'] = None
        result['period_days'] = None

    return result

# --- Calcolo preventivo (semplice) ---
def calcola_preventivo(importo, consumo_kwh, period_days, prezzo_kwh_offerta=0.25, costi_fissi_annui=50):
    # mesi stimati dal periodo (giorni/30)
    if period_days and period_days > 0:
        mesi = max(0.5, round(period_days / 30.0, 2))
    else:
        mesi = 1.0
    result = {"mesi_rilevati": mesi}
    if importo is not None:
        result['spesa_attuale_annua'] = round(importo * (12.0 / mesi), 2)
    else:
        result['spesa_attuale_annua'] = None

    if consumo_kwh is not None:
        consumo_annuo = consumo_kwh * (12.0 / mesi)
        result['consumo_annuo_kwh'] = round(consumo_annuo, 2)
        result['spesa_offerta_annua'] = round(consumo_annuo * prezzo_kwh_offerta + costi_fissi_annui, 2)
    else:
        result['consumo_annuo_kwh'] = None
        result['spesa_offerta_annua'] = None

    if result['spesa_attuale_annua'] is not None and result['spesa_offerta_annua'] is not None:
        result['risparmio_annuo'] = round(result['spesa_attuale_annua'] - result['spesa_offerta_annua'], 2)
    else:
        result['risparmio_annuo'] = None

    return result


