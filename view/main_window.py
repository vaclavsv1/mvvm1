import tkinter as tk
from tkinter import ttk, messagebox
from ui.car_table import CarTable
import json, random, os, platform, unicodedata, datetime

# -------------------------------------------------------------------------
# VLASTNÍ PDF GENERÁTOR (MiniPDF)
# Tato třída umožňuje vytvářet PDF soubory bez nutnosti instalovat
# -------------------------------------------------------------------------
class MiniPDF:
    def __init__(self, filename):
        self.filename = filename
        self.current_stream = []  # Zde se ukládají příkazy pro vykreslení stránky
        self.objects = []         # Seznam PDF objektů
        self.xref = [0]           # Křížová tabulka odkazů (nutná pro strukturu PDF)

    def add_page(self):
        """ Připraví novou stránku a resetuje barvy na černou. """
        self.current_stream = []
        self.current_stream.append("0 0 0 RG") 
        self.current_stream.append("0 0 0 rg")

    def set_color(self, r, g, b):
        """ Nastaví barvu pro čáry i text (hodnoty 0.0 až 1.0). """
        self.current_stream.append(f"{r} {g} {b} RG") # Barva čáry
        self.current_stream.append(f"{r} {g} {b} rg") # Barva výplně (textu)

    def set_black(self):
        """ Rychlé nastavení černé barvy. """
        self.current_stream.append("0 0 0 RG")
        self.current_stream.append("0 0 0 rg")

    def text(self, x, y, txt, size=12, bold=False):
        """ 
        Vykreslí text na dané souřadnice.
        POZOR: Protože nepoužíváme externí fonty, odstraňujeme diakritiku,
        aby se text v PDF nerozsypal.
        """
        y_pdf = 842 - y  # Přepočet souřadnic (PDF má 0,0 vlevo dole, my chceme vlevo nahoře)
        
        # Odstranění háčků a čárek z textu
        txt = ''.join(c for c in unicodedata.normalize('NFD', str(txt)) if unicodedata.category(c) != 'Mn')
        
        # Ošetření závorek, které jsou v PDF speciální znaky
        txt = txt.replace('(', '\\(').replace(')', '\\)')
        
        font = "/F2" if bold else "/F1" # Výběr fontu (F1=Normální, F2=Tučný)
        self.current_stream.append(f"BT {font} {size} Tf {x} {y_pdf} Td ({txt}) Tj ET")

    def line(self, x1, y1, x2, y2):
        """ Nakreslí jednoduchou čáru. """
        self.current_stream.append(f"1 w {x1} {842-y1} m {x2} {842-y2} l S")

    def bezier(self, start_x, start_y, curves):
        """ 
        Kreslí složité křivky (používáme pro generování podpisů).
        Využívá Beziérovy křivky.
        """
        ops = [f"{start_x} {842-start_y} m"]
        for (c1x, c1y, c2x, c2y, ex, ey) in curves:
            ops.append(f"{c1x} {842-c1y} {c2x} {842-c2y} {ex} {842-ey} c")
        ops.append("S")
        self.current_stream.append(" ".join(ops))

    def save(self):
        """ 
        Sestaví finální soubor PDF.
        Generuje hlavičku, objekty, tabulku XREF a patičku (Trailer).
        """
        stream_data = "\n".join(self.current_stream)
        
        def add_obj(data):
            self.xref.append(sum(len(x) for x in self.objects) + len("%PDF-1.4\n"))
            self.objects.append(f"{len(self.xref)-1} 0 obj\n{data}\nendobj\n")
            return len(self.xref)-1

        # Definice základní struktury PDF (Catalog, Pages, Page, Content)
        add_obj("<< /Type /Catalog /Pages 2 0 R >>")
        add_obj("<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
        add_obj("<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> /F2 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> >> >> /MediaBox [0 0 595 842] /Contents 4 0 R >>")
        add_obj(f"<< /Length {len(stream_data)} >>\nstream\n{stream_data}\nendstream")

        # Zápis do souboru
        with open(self.filename, 'wb') as f:
            f.write(b"%PDF-1.4\n")
            for o in self.objects: f.write(o.encode('latin-1'))
            f.write(b"xref\n")
            f.write(f"0 {len(self.xref)}\n".encode('latin-1'))
            f.write(b"0000000000 65535 f \n")
            for off in self.xref[1:]: f.write(f"{off:010d} 00000 n \n".encode('latin-1'))
            f.write(f"trailer\n<< /Size {len(self.xref)} /Root 1 0 R >>\nstartxref\n{sum(len(x) for x in self.objects) + 9}\n%%EOF".encode('latin-1'))


# -------------------------------------------------------------------------
# HLAVNÍ APLIKACE (GUI)
# -------------------------------------------------------------------------
class MainWindow:
    def __init__(self):
        self.root = tk.Tk()
        self.cars = []       # Seznam aut na skladě
        self.sold_cars = []  # Seznam historie prodaných aut
        self.root.title("🚗 Autobazar Manager (PRO Verze)"); self.root.geometry("1000x650")
        
        # Hlavní kontejner
        p = ttk.Frame(self.root, padding=20); p.pack(fill=tk.BOTH, expand=True)
        ttk.Label(p, text="Správa autobazaru", font=("Segoe UI", 16, "bold")).pack(pady=10)
        
        # Tabulka aut (importovaná z ui/car_table.py)
        self.table = CarTable(p)
        self.table.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Panel tlačítek
        btn_fr = ttk.Frame(p); btn_fr.pack(pady=10)
        ttk.Button(btn_fr, text="+ Přidat", command=self._add).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_fr, text="✎ Upravit", command=self._edit).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_fr, text="🗑️ Smazat", command=self._del).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_fr, text="💰 Koupit / Faktura", command=self._buy_dialog).pack(side=tk.LEFT, padx=5)
        # Tlačítko pro historii prodejů
        ttk.Button(btn_fr, text="📜 Historie prodejů", command=self._show_history_window).pack(side=tk.LEFT, padx=20)

        self.lbl_stats = ttk.Label(p, text=""); self.lbl_stats.pack()
        self._load()

    def _load(self):
        """ Načte data ze dvou souborů: cars.json (sklad) a sold_cars.json (historie). """
        try:
            with open("data/cars.json", "r", encoding="utf-8") as f: self.cars = json.load(f)
        except: self.cars = []
        
        try:
            with open("data/sold_cars.json", "r", encoding="utf-8") as f: self.sold_cars = json.load(f)
        except: self.sold_cars = []
        
        self._refresh()

    def _refresh(self):
        """ Aktualizuje tabulku a statistiky dole. """
        self.table.refresh(self.cars)
        total = sum(c['price'] for c in self.cars)
        self.lbl_stats.config(text=f"Aut skladem: {len(self.cars)} | Hodnota skladu: {total:,} Kč".replace(",", " "))

    def _save(self):
        """ Uloží aktuální stav skladu do JSON. """
        try:
            with open("data/cars.json", "w", encoding="utf-8") as f: 
                json.dump(self.cars, f, indent=2, ensure_ascii=False)
        except Exception as e: messagebox.showerror("Chyba", f"Chyba při ukládání: {e}")
        self._refresh()

    def _save_history(self):
        """ Uloží historii prodejů do JSON. """
        try:
            with open("data/sold_cars.json", "w", encoding="utf-8") as f: 
                json.dump(self.sold_cars, f, indent=2, ensure_ascii=False)
        except: pass

    # --- OKNO HISTORIE (Archiv prodaných aut) ---
    def _show_history_window(self):
        hist_win = tk.Toplevel(self.root)
        hist_win.title("Historie prodaných vozů")
        hist_win.geometry("900x500")
        
        ttk.Label(hist_win, text="Archiv prodaných vozidel", font=("Segoe UI", 14, "bold")).pack(pady=10)

        # Definice sloupců pro tabulku historie
        columns = ("date", "brand", "model", "year", "customer", "price", "vat")
        tree = ttk.Treeview(hist_win, columns=columns, show="headings")
        
        tree.heading("date", text="Datum prodeje")
        tree.heading("brand", text="Značka")
        tree.heading("model", text="Model")
        tree.heading("year", text="Rok")
        tree.heading("customer", text="Zákazník")
        tree.heading("price", text="Cena celkem")
        tree.heading("vat", text="Režim DPH")
        
        # Nastavení šířky sloupců
        tree.column("date", width=120)
        tree.column("brand", width=100)
        tree.column("model", width=100)
        tree.column("year", width=50, anchor="center")
        tree.column("customer", width=150)
        tree.column("price", width=100, anchor="e")
        tree.column("vat", width=80, anchor="center")
        
        tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Naplnění tabulky daty (reverzní pořadí = nejnovější nahoře)
        for item in reversed(self.sold_cars):
            price_str = f"{item['price']:,} Kč".replace(",", " ")
            values = (
                item.get('sold_date', '-'),
                item['brand'],
                item['model'],
                item['year'],
                item.get('sold_to', 'Neznámý'),
                price_str,
                item.get('vat_mode', '-')
            )
            tree.insert("", tk.END, values=values)
            
        ttk.Button(hist_win, text="Zavřít", command=hist_win.destroy).pack(pady=10)


    # --- CRUD OPERACE (Přidat, Upravit, Smazat) ---
    def _add(self): self._car_form(None)
    
    def _edit(self):
        if (id := self.table.get_selected_car_id()): self._car_form(next(c for c in self.cars if c['id'] == id))
    
    def _del(self):
        if (id := self.table.get_selected_car_id()) and messagebox.askyesno("Smazat", "Opravdu smazat ze skladu? (Nepřesune se do historie)"):
            self.cars = [c for c in self.cars if c['id'] != id]; self._save()

    def _car_form(self, car):
        """ Formulář pro přidání nebo úpravu auta. """
        win = tk.Toplevel(self.root); win.title("Vozidlo")
        entries = {}
        fields = [("Značka", "brand"), ("Model", "model"), ("Rok", "year"), ("Cena (s DPH)", "price"), ("Barva", "color"), ("Najeto", "mileage")]
        
        for name, key in fields:
            r = ttk.Frame(win, padding=5); r.pack(fill=tk.X)
            ttk.Label(r, text=name, width=15).pack(side=tk.LEFT)
            e = ttk.Entry(r); e.pack(side=tk.RIGHT, expand=True, fill=tk.X)
            if car: e.insert(0, car[key])
            entries[key] = e

        def save():
            """ Validace a uložení dat z formuláře. """
            try:
                d = {k: entries[k].get() for _, k in fields}
                # Konverze číselných hodnot
                d['year'], d['price'], d['mileage'] = int(d['year']), int(d['price']), int(d['mileage'])
                if not d['brand']: raise ValueError
                
                if car: car.update(d) # Úprava existujícího
                else: 
                    # Přidání nového (vypočítá nové ID)
                    d['id'] = (max([c['id'] for c in self.cars], default=0) + 1)
                    self.cars.append(d)
                self._save(); win.destroy()
            except: messagebox.showerror("Chyba", "Zkontrolujte údaje.")
        ttk.Button(win, text="Uložit", command=save).pack(pady=10)

    # --- PROCES KOUPĚ A FAKTURACE ---
    def _buy_dialog(self):
        """ Krok 1: Okno pro zadání jména zákazníka a volby DPH. """
        if (id := self.table.get_selected_car_id()) is None: return
        car = next(c for c in self.cars if c['id'] == id)

        diag = tk.Toplevel(self.root); diag.title("Fakturační údaje"); diag.geometry("350x200")
        
        ttk.Label(diag, text="Jméno zákazníka / Firmy:").pack(pady=(20, 5))
        entry_name = ttk.Entry(diag, width=40); entry_name.pack()

        var_no_vat = tk.BooleanVar()
        chk = ttk.Checkbutton(diag, text="Nákup bez DPH (Firma)", variable=var_no_vat)
        chk.pack(pady=10)

        def proceed():
            name = entry_name.get()
            if not name: return messagebox.showwarning("Chyba", "Zadejte jméno.")
            is_no_vat = var_no_vat.get()
            diag.destroy()
            self._show_preview(car, name, is_no_vat)

        ttk.Button(diag, text="Pokračovat na náhled", command=proceed).pack(pady=10)

    def _show_preview(self, car, name, without_vat):
        """ Krok 2: Zobrazení náhledu faktury s výpočtem DPH. """
        price_total = car['price']
        price_base = round(price_total / 1.21, 2)
        vat_val = round(price_total - price_base, 2)
        to_pay = price_base if without_vat else price_total
        
        txt = f"""
==================================================
              NÁHLED FAKTURY - DOKLAD
==================================================
Dodavatel:   Python Motors s.r.o., IČ: 12345678
             Programátorská 42, 301 00 Plzeň
             Banka: 123-45678902/0100

Odběratel:   {name}
             {'Režim: Bez DPH (Přenesená daň)' if without_vat else 'Režim: Standardní s DPH'}

PŘEDMĚT PRODEJE:
--------------------------------------------------
Vozidlo:     {car['brand']} {car['model']}
Rok výroby:  {car['year']}       Barva: {car['color']}
VIN/ID:      2024{car['id']:04d}      Najeto: {car['mileage']} km

ROZPIS CENY:
--------------------------------------------------
Cena bez DPH:       {price_base:,.2f} Kč
DPH (21%):          {vat_val:,.2f} Kč
Cena celkem s DPH:  {price_total:,.2f} Kč

==================================================
K ÚHRADĚ CELKEM:    {to_pay:,.2f} Kč
==================================================
        """

        win = tk.Toplevel(self.root); win.title("Náhled faktury")
        t = tk.Text(win, width=65, height=25, font=("Consolas", 10)); t.insert("1.0", txt); t.pack(padx=10, pady=10)
        t.config(state="disabled")

        def do_gen_pdf():
            # Krok 3: Generování, archivace a smazání
            
            # 1. Vygenerovat PDF
            self._gen_pdf(car, name, without_vat, price_base, vat_val, price_total, to_pay)
            
            # 2. Přesunout do historie (ARCHIVACE)
            sold_record = car.copy()
            sold_record['sold_to'] = name
            sold_record['sold_date'] = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
            sold_record['vat_mode'] = "Bez DPH" if without_vat else "S DPH"
            self.sold_cars.append(sold_record)
            self._save_history()

            # 3. Smazat z aktivních a uložit
            self.cars.remove(car)
            self._save()
            
            win.destroy()
            messagebox.showinfo("Hotovo", "Faktura vytvořena a auto přesunuto do historie.")

        ttk.Button(win, text="🖨️ Vystavit fakturu a prodat", command=do_gen_pdf).pack(pady=10)

    def _gen_pdf(self, car, name, without_vat, base, vat, total_vat, pay):
        """ Logika rozložení prvků na PDF stránce (Hlavička, Tabulka, Podpisy). """
        fname = f"Faktura_{car['id']}_{'BezDPH' if without_vat else 'S_DPH'}.pdf"
        pdf = MiniPDF(fname); pdf.add_page()
        pdf.set_black()

        # Hlavička a Číslo dokladu
        pdf.text(40, 40, "FAKTURA - DANOVY DOKLAD", size=18, bold=True)
        pdf.text(350, 40, f"Cislo: 2024{car['id']:04d}", size=14, bold=True)
        pdf.line(40, 60, 550, 60)
        
        # Dodavatel vs Odběratel
        pdf.text(40, 80, "DODAVATEL:", bold=True); pdf.text(40, 95, "Python Motors s.r.o.")
        pdf.text(40, 110, "Programatorska 42, Plzen")
        pdf.text(300, 80, "ODBERATEL:", bold=True); pdf.text(300, 95, name)
        pdf.text(300, 110, "Rezim: " + ("Prenesena dan" if without_vat else "Standardni"))
        
        # Bankovní údaje
        y = 150
        pdf.text(40, y, f"Banka: 123-456789/0100", size=10)
        pdf.text(40, y+15, f"Variabilni symbol: 2024{car['id']}", size=10)
        now = datetime.datetime.now()
        pdf.text(300, y, f"Datum vystaveni: {now.strftime('%d.%m.%Y')}", size=10)
        
        # Tabulka položek
        y_tbl = 220
        pdf.line(40, y_tbl, 550, y_tbl)
        pdf.text(40, y_tbl-12, "Polozka / Popis", bold=True)
        pdf.text(350, y_tbl-12, "Zaklad", bold=True)
        pdf.text(420, y_tbl-12, "DPH", bold=True)
        pdf.text(490, y_tbl-12, "Celkem", bold=True)
        pdf.line(40, y_tbl+10, 550, y_tbl+10)

        # Řádek s autem
        pdf.text(40, y_tbl+30, f"Auto: {car['brand']} {car['model']} ({car['year']})")
        pdf.text(40, y_tbl+45, f"VIN: ...{car['id']:06d}, Najeto: {car['mileage']} km")
        pdf.text(350, y_tbl+30, f"{base:.0f}")
        pdf.text(420, y_tbl+30, f"{vat:.0f}")
        pdf.text(490, y_tbl+30, f"{total_vat:.0f}")
        pdf.line(40, y_tbl+60, 550, y_tbl+60)
        
        # Rekapitulace
        y_sum = 350
        pdf.text(40, y_sum, f"Zaklad dane:  {base:,.2f} Kc".replace(",", " "))
        pdf.text(40, y_sum+15, f"DPH 21%:      {vat:,.2f} Kc".replace(",", " "))
        
        pdf.text(300, y_sum, "K UHRADE CELKEM:", size=14, bold=True)
        pdf.text(300, y_sum+25, f"{pay:,.2f} CZK".replace(",", " "), size=16, bold=True)
        if without_vat: pdf.text(300, y_sum+45, "(Fakturace bez DPH)", size=8)

        # Místo pro podpisy
        y_sig = 650
        pdf.text(40, y_sig, "Vystavil (Dodavatel):")
        pdf.text(320, y_sig, "Prevzal (Zakaznik):")
        
        # 1. Podpis Dodavatele (Modrá propiska)
        pdf.set_color(0.1, 0.1, 0.8) 
        self._generate_signature(pdf, 60, y_sig + 40, seed=car['id'] + 100)
        
        # 2. Podpis Zákazníka (Černá propiska)
        pdf.set_black()
        pdf.line(320, y_sig + 50, 500, y_sig + 50) 
        pdf.set_color(0.1, 0.1, 0.1) 
        self._generate_signature(pdf, 350, y_sig + 35, seed=len(name) + 50)

        pdf.save()
        # Automatické otevření souboru (Windows)
        if platform.system() == 'Windows': os.startfile(fname)

    def _generate_signature(self, pdf, start_x, start_y, seed):
        """ Generuje náhodné křivky, které vypadají jako ruční podpis. """
        random.seed(seed)
        curves = []
        cx, cy = start_x, start_y
        
        # Generování smyček
        for _ in range(random.randint(8, 12)):
            width = random.randint(10, 18)
            height_up = random.randint(15, 30)
            height_down = random.randint(-5, 5)
            
            c1x, c1y = cx + 2, cy - height_up
            c2x, c2y = cx + width - 5, cy - height_up
            ex, ey = cx + width, start_y + height_down + (random.randint(-2, 2))
            curves.append((c1x, c1y, c2x, c2y, ex, ey))
            cx, cy = ex, ey
            
        # Závěrečná čára
        curves.append((cx + 10, cy + 5, cx + 40, cy - 5, cx + 70, cy))
        pdf.bezier(start_x, start_y, curves)

    def run(self): self.root.mainloop()