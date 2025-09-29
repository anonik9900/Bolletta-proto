# Bolletta-proto
Semplice lettore di Bollette con OCR che permette di valutare in tempo reale il risparmio in bolletta

⚙️ Guida per Windows
1) Installazioni necessarie
🐍 Python

Vai su python.org/downloads

Scarica Python 3.10 o 3.11 (64 bit)

Durante l’installazione spunta:

✅ Add Python to PATH

✅ Install pip

🔡 Tesseract OCR

Scarica l’installer Windows da:
👉 UB Mannheim Tesseract builds

Installa in C:\Program Files\Tesseract-OCR\ (default).

Aggiungi la cartella al PATH di Windows:

Premi Win + R → digita sysdm.cpl

Vai su Avanzate → Variabili d’ambiente

In Path aggiungi:

C:\Program Files\Tesseract-OCR\


Verifica con:

tesseract --version


Deve stamparti la versione.

Per la lingua italiana, di solito è inclusa (ita.traineddata). Se manca, puoi scaricarla e metterla in:

C:\Program Files\Tesseract-OCR\tessdata

📄 Poppler (per convertire PDF in immagini)

Scarica da: 👉 Poppler Windows binaries

Estrai ad esempio in:

C:\poppler-xx\


Aggiungi al PATH:

C:\poppler-xx\Library\bin


Verifica con:

pdfinfo -v


Se funziona, sei a posto.

2) Crea il progetto

Apri PowerShell o Prompt dei comandi e fai:

mkdir bollette-proto
cd bollette-proto
python -m venv venv
.\venv\Scripts\activate
python -m pip install --upgrade pip


Crea file requirements.txt con dentro:

fastapi
uvicorn[standard]
python-multipart
pillow
pytesseract
pdf2image


Installa:

pip install -r requirements.txt

3) Struttura cartelle

Crea queste cartelle e file:

bollette-proto/
  backend/
    main.py
  frontend/
    index.html


Copia dentro main.py e index.html che ti ho preparato nel messaggio precedente (non cambia niente tra Linux e Windows 🚀).

4) Avvio del server

Da PowerShell, sempre dentro bollette-proto\backend\:

..\venv\Scripts\activate
uvicorn main:app --reload --host 127.0.0.1 --port 8000


Se vedi Uvicorn running on http://127.0.0.1:8000, significa che funziona.

5) Test del prototipo

Apri il browser su 👉 http://127.0.0.1:8000/

Carica una bolletta (PDF o immagine chiara).

Vedrai:

Testo OCR estratto

Importo trovato

Consumi kWh trovati

Periodo (se riconosciuto)

Preventivo stimato con risparmio
