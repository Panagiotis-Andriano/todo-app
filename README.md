# Todo App - FastAPI + Jinja2 + SQLite
Μικρή web εφαρμογή διαχείρισης εργασιών (to-do list) με δυνατότητες:
-  Προσθήκη νέας εργασίας
-  Επεξεργασία (inline)
-  Ολοκλήρωση / Αναίρεση
-  Διαγραφή
-  Φίλτρα προβολής (Όλες / Εκκρεμείς / Ολοκληρωμένες)
-  Μόνιμη αποθήκευση σε SQLite
-  Server-side validation τίτλου

## Εκτέλεση τοπικά
1. **Ενεργοποίησε το virtual environment (.venv)**  
   - Windows:  
     ```bash
     .venv\Scripts\activate
     ```
   - macOS / Linux:  
     ```bash
     source .venv/bin/activate
     ```

2. **Εγκατέστησε τα πακέτα**
   ```bash
   pip install -r requirements.txt

3. **Τρέξε τον server**
   uvicorn app.main:app --reload

4. **Άνοιξε τον browser στη διεύθυνση**
   http://127.0.0.1:8000 
