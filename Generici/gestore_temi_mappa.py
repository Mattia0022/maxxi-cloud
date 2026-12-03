# -*- coding: utf-8 -*-
from qgis.utils import iface
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QInputDialog, QLabel,
    QAbstractItemView, QTextBrowser
)
from qgis.core import QgsProject, QgsLayerTreeGroup, QgsLayerTreeLayer


class GestoreTemiVerticale(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Gestione Rapida Layer e Gruppi nei Temi")
        self.resize(1300, 700)
        self.setStyleSheet("font-size: 11pt;")

        self.project = QgsProject.instance()
        self.themes = self.project.mapThemeCollection()

        # Cache interna in memoria per layer e gruppi: { chiave_elemento: set(temi_attivi) }
        self.cache_stati = {}
        self._inizializza_cache()

        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)

        # ----------------------------------------------------
        # BARRA SUPERIORE: GESTIONE TEMI E SALVATAGGIO
        # ----------------------------------------------------
        lay_top = QHBoxLayout()

        btn_nuovo = QPushButton("➕ Crea Nuovo Tema")
        btn_nuovo.setStyleSheet("background-color: #e1f5fe; font-weight: bold; padding: 6px; border-radius: 4px;")
        btn_nuovo.clicked.connect(self.crea_tema)
        lay_top.addWidget(btn_nuovo)

        btn_elimina = QPushButton("🗑️ Elimina Tema...")
        btn_elimina.setStyleSheet("background-color: #ffebee; font-weight: bold; padding: 6px; border-radius: 4px;")
        btn_elimina.clicked.connect(self.elimina_tema)
        lay_top.addWidget(btn_elimina)

        btn_annulla = QPushButton("↩️ Annulla Modifiche")
        btn_annulla.setStyleSheet("background-color: #fffde7; font-weight: bold; padding: 6px; border-radius: 4px;")
        btn_annulla.clicked.connect(self.annulla_modifiche)
        lay_top.addWidget(btn_annulla)

        lay_top.addStretch()

        btn_salva = QPushButton("💾 Salva Tutte le Modifiche nel Progetto")
        btn_salva.setStyleSheet("background-color: #e8f5e9; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_salva.clicked.connect(self.salva_modifiche)
        lay_top.addWidget(btn_salva)

        main_layout.addLayout(lay_top)

        # ----------------------------------------------------
        # PANNELLI CENTRALI A 3 COLONNE (Elementi | Temi | Guida)
        # ----------------------------------------------------
        lay_split = QHBoxLayout()
        lay_split.setSpacing(15)

        # --- COLONNA 1: LAYER E GRUPPI ---
        lay_sinistra = QVBoxLayout()
        lay_sinistra.addWidget(QLabel("<b>1. Seleziona Layer o Gruppi (anche multipli):</b>"))

        self.search_layer = QLineEdit()
        self.search_layer.setPlaceholderText("🔍 Cerca layer o gruppo...")
        self.search_layer.textChanged.connect(self.filtra_elementi)
        lay_sinistra.addWidget(self.search_layer)

        self.list_layers = QListWidget()
        self.list_layers.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list_layers.itemSelectionChanged.connect(self.aggiorna_stato_temi_destra)
        lay_sinistra.addWidget(self.list_layers)

        lay_split.addLayout(lay_sinistra, 1)

        # --- COLONNA 2: TEMI DI MAPPA ---
        lay_centro = QVBoxLayout()
        lay_centro.addWidget(QLabel("<b>2. In quali temi devono essere visibili?</b>"))

        self.search_tema = QLineEdit()
        self.search_tema.setPlaceholderText("🔍 Cerca tema...")
        self.search_tema.textChanged.connect(self.filtra_temi)
        lay_centro.addWidget(self.search_tema)

        self.list_temi = QListWidget()
        self.list_temi.itemChanged.connect(self.on_tema_item_changed)
        lay_centro.addWidget(self.list_temi)

        # Pulsanti rapidi per la lista dei temi
        lay_temi_rec = QHBoxLayout()
        btn_tutti_si = QPushButton("✔ Spunta Tutti")
        btn_tutti_si.clicked.connect(lambda: self.imposta_tutti_temi(True))
        btn_tutti_no = QPushButton("✖ Togli Tutti")
        btn_tutti_no.clicked.connect(lambda: self.imposta_tutti_temi(False))
        lay_temi_rec.addWidget(btn_tutti_si)
        lay_temi_rec.addWidget(btn_tutti_no)
        lay_centro.addLayout(lay_temi_rec)

        lay_split.addLayout(lay_centro, 1)

        # --- COLONNA 3: GUIDA DETTAGLIATA FISSA A DESTRA ---
        lay_destra = QVBoxLayout()
        lay_destra.addWidget(QLabel("<b>ℹ️ Guida d'Uso Rapida:</b>"))

        guida_browser = QTextBrowser()
        guida_browser.setOpenExternalLinks(True)
        guida_browser.setHtml("""
            <h3 style='color: #0277bd; margin-top: 0;'>📖 Come funziona</h3>

            <hr style='border: 0; border-top: 1px solid #ccc;'>

            <h4 style='color: #333;'>1. Selezione Elementi</h4>
            <ul>
                <li>Seleziona singoli <b>Layer</b> o interi <b>Gruppi/Sottogruppi</b> (usa <code>CTRL</code> o <code>SHIFT</code>).</li>
            </ul>

            <h4 style='color: #333;'>2. Modifiche in Memoria</h4>
            <ul>
                <li>Spunta o togli i temi al centro: <b>le modifiche vengono memorizzate subito in memoria</b>.</li>
                <li>Se una casella è <b>mista</b>, il tema è attivo solo su alcuni elementi selezionati.</li>
                <li>Puoi usare <b>↩️ Annulla Modifiche</b> per tornare allo stato salvato.</li>
            </ul>

            <h4 style='color: #333;'>3. Gruppi Genitori e Salvataggio</h4>
            <ul>
                <li>Quando attivi un elemento, vengono accesi anche i suoi <b>gruppi genitori</b> così resta visibile anche nel layout di stampa.</li>
                <li>Clicca in alto su <b>💾 Salva Tutte le Modifiche nel Progetto</b> per applicarle a QGIS.
