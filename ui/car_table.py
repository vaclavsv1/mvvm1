import tkinter as tk
from tkinter import ttk

class CarTable(ttk.Frame):
    COLUMNS = ("id", "brand", "model", "year", "price", "color", "mileage")
    COLUMNS_NAME = {
        "id": "ID",
        "brand": "Značka",
        "model": "Model",
        "year": "Rok",
        "price": "Cena",     # Text "Cena" stačí, měnu přidáme k číslu
        "color": "Barva",
        "mileage": "Najeto"
    }

    def __init__(self, parent):
        super().__init__(parent)
        self._create_widgets()

    def _create_widgets(self):
        style = ttk.Style()
        style.configure("Treeview", rowheight=30, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self.tree = ttk.Treeview(
            self,
            columns=self.COLUMNS,
            show="headings",
            selectmode="browse"
        )

        self.scrollbar = ttk.Scrollbar(
            self,
            orient=tk.VERTICAL,
            command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=self.scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._configure_columns()

    def _configure_columns(self):
        column_widths = {
            "id": 50, "brand": 100, "model": 100,
            "year": 70, "price": 120, "color": 100, 
            "mileage": 120}
        
        for col in self.COLUMNS:
            self.tree.heading(col, text=self.COLUMNS_NAME[col])
            # Sloupce s čísly zarovnáme doprava (E - East), texty na střed
            anchor = tk.E if col in ["price", "mileage"] else tk.CENTER
            self.tree.column(col, width=column_widths[col], anchor=anchor)

    def refresh(self, cars_data: list):
        """ Obnoví data v tabulce s českým formátováním čísel """
        for item in self.tree.get_children():
            self.tree.delete(item)

        for car in cars_data:
            # Formátování měny a nájezdu (mezery jako oddělovače tisíců)
            # f"{value:,}" udělá čárky (2,500,000), replace to změní na mezery
            price_str = f"{car['price']:,}".replace(",", " ") + " Kč"
            mileage_str = f"{car['mileage']:,}".replace(",", " ") + " km"

            values = (
                car["id"],
                car["brand"],
                car["model"],
                car["year"],
                price_str,      # Použijeme formátovaný řetězec
                car["color"],
                mileage_str     # Použijeme formátovaný řetězec
            )
            self.tree.insert("", tk.END, values=values)

    def get_selected_car_id(self):
        """ Vrátí ID vybraného auta nebo None, pokud není nic vybráno """
        selected_item = self.tree.selection()
        if not selected_item:
            return None
        
        # Získáme hodnoty z řádku. ID je na indexu 0.
        row_values = self.tree.item(selected_item)["values"]
        return int(row_values[0])