# -*- coding: utf-8 -*-
from qgis.utils import iface
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QInputDialog, QLabel,
    QAbstractItemView, QTextBrowser
)
from qgis.core import QgsProject, QgsLayerTreeLayer


class GestoreLayerTemi(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Aggiungi / Rimuovi Layer dai Temi Mappa")
        self.resize(1250, 680)
        self.setStyleSheet("font-size: 11pt;")

        self.project = QgsProject.instance()
        self.themes = self.project.mapThemeCollection()

        # { layer_id: set(nomi_temi_in_cui_il_layer_e_visibile) }
        self.cache_layer_temi = {}
        self._inizializza_cache()

        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)

        # Barra superiore
        lay_top = QHBoxLayout()

        btn_nuovo = QPushButton("+ Crea Nuovo Tema")
        btn_nuovo.setStyleSheet("background-color: #e1f5fe; font-weight: bold; padding: 6px; border-radius: 4px;")
        btn_nuovo.clicked.connect(self.crea_tema)
        lay_top.addWidget(btn_nuovo)

        btn_elimina = QPushButton("Elimina Tema...")
        btn_elimina.setStyleSheet("background-color: #ffebee; font-weight: bold; padding: 6px; border-radius: 4px;")
        btn_elimina.clicked.connect(self.elimina_tema)
        lay_top.addWidget(btn_elimina)

        btn_annulla = QPushButton("Annulla Modifiche")
        btn_annulla.setStyleSheet("background-color: #fffde7; font-weight: bold; padding: 6px; border-radius: 4px;")
        btn_annulla.clicked.connect(self.annulla_modifiche)
        lay_top.addWidget(btn_annulla)

        lay_top.addStretch()

        btn_salva = QPushButton("Salva Modifiche nei Temi")
        btn_salva.setStyleSheet("background-color: #e8f5e9; font-weight: bold; padding: 8px 14px; border-radius: 4px;")
        btn_salva.clicked.connect(self.salva_modifiche)
        lay_top.addWidget(btn_salva)

        main_layout.addLayout(lay_top)

        # 3 colonne: Layer | Temi | Guida
        lay_split = QHBoxLayout()
        lay_split.setSpacing(15)

        # Colonna 1: Layer
        lay_sinistra = QVBoxLayout()
        lay_sinistra.addWidget(QLabel("<b>1. Seleziona uno o piu Layer:</b>"))

        self.search_layer = QLineEdit()
        self.search_layer.setPlaceholderText("Cerca layer...")
        self.search_layer.textChanged.connect(self.filtra_layer)
        lay_sinistra.addWidget(self.search_layer)

        self.list_layers = QListWidget()
        self.list_layers.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list_layers.itemSelectionChanged.connect(self.aggiorna_stato_temi)
        lay_sinistra.addWidget(self.list_layers)

        lay_split.addLayout(lay_sinistra, 1)

        # Colonna 2: Temi
        lay_centro = QVBoxLayout()
        lay_centro.addWidget(QLabel("<b>2. Aggiungi o rimuovi dai Temi:</b>"))

        self.search_tema = QLineEdit()
        self.search_tema.setPlaceholderText("Cerca tema...")
        self.search_tema.textChanged.connect(self.filtra_temi)
        lay_centro.addWidget(self.search_tema)

        self.list_temi = QListWidget()
        self.list_temi.itemChanged.connect(self.on_tema_item_changed)
        lay_centro.addWidget(self.list_temi)

        lay_temi_rec = QHBoxLayout()
        btn_tutti_si = QPushButton("Spunta Tutti")
        btn_tutti_si.clicked.connect(lambda: self.imposta_tutti_temi(True))
        btn_tutti_no = QPushButton("Togli Tutti")
        btn_tutti_no.clicked.connect(lambda: self.imposta_tutti_temi(False))
        lay_temi_rec.addWidget(btn_tutti_si)
        lay_temi_rec.addWidget(btn_tutti_no)
        lay_centro.addLayout(lay_temi_rec)

        lay_split.addLayout(lay_centro, 1)

        # Colonna 3: Guida rapida
        lay_destra = QVBoxLayout()
        lay_destra.addWidget(QLabel("<b>Guida Rapida:</b>"))

        guida_browser = QTextBrowser()
        guida_browser.setOpenExternalLinks(True)
        html_guida = "".join([
            "<h3 style='color: #0277bd; margin-top: 0;'>Uso rapido</h3>",
            "<ol>",
            "<li>Seleziona 1 o piu <b>layer</b> a sinistra (<code>CTRL</code> / <code>SHIFT</code>).</li>",
            "<li>Spunta i <b>temi</b> per aggiungere i layer, o togli la spunta per rimuoverli.</li>",
            "<li>Se una casella e <b>mista</b>, il tema e attivo solo su alcuni dei layer selezionati.</li>",
            "<li>Quando attivi un layer, vengono accesi anche i suoi <b>gruppi genitori</b> cosi resta visibile anche nel layout di stampa.</li>",
            "<li>Clicca <b>Salva Modifiche nei Temi</b> per applicare le modifiche.</li>",
            "</ol>"
        ])
        guida_browser.setHtml(html_guida)
        lay_destra.addWidget(guida_browser)

        lay_split.addLayout(lay_destra, 1)
        main_layout.addLayout(lay_split)

        self.carica_layer()
        self.carica_temi()

    def _is_layer_effectively_visible(self, layer_node, root):
        if not layer_node.itemVisibilityChecked():
            return False
        parent = layer_node.parent()
        while parent and parent != root:
            if not parent.itemVisibilityChecked():
                return False
            parent = parent.parent()
        return True

    def _inizializza_cache(self):
        self.cache_layer_temi = {}
        root = self.project.layerTreeRoot()
        model = iface.layerTreeView().layerTreeModel()

        for layer_id in self.project.mapLayers():
            self.cache_layer_temi[layer_id] = set()

        for tema_name in self.themes.mapThemes():
            clone_root = root.clone()
            self.themes.applyTheme(tema_name, clone_root, model)

            stack = list(clone_root.children())
            while stack:
                child = stack.pop()
                if isinstance(child, QgsLayerTreeLayer):
                    layer = child.layer()
                    if layer and layer.id() in self.cache_layer_temi:
                        if self._is_layer_effectively_visible(child, clone_root):
                            self.cache_layer_temi[layer.id()].add(tema_name)
                elif hasattr(child, "children"):
                    stack.extend(child.children())

    def carica_layer(self):
        self.list_layers.blockSignals(True)
        self.list_layers.clear()

        root = self.project.layerTreeRoot()
        stack = list(reversed(root.children()))
        while stack:
            child = stack.pop()
            if isinstance(child, QgsLayerTreeLayer):
                layer = child.layer()
                if layer:
                    item = QListWidgetItem(layer.name())
                    item.setData(Qt.UserRole, layer.id())
                    self.list_layers.addItem(item)
            elif hasattr(child, "children"):
                for sub_child in reversed(child.children()):
                    stack.append(sub_child)

        self.list_layers.blockSignals(False)
        if self.list_layers.count() > 0:
            self.list_layers.setCurrentRow(0)

    def carica_temi(self):
        self.list_temi.blockSignals(True)
        self.list_temi.clear()
        for tema_name in sorted(self.themes.mapThemes()):
            item = QListWidgetItem(tema_name)
            item.setData(Qt.UserRole, tema_name)
            item.setFlags(
                item.flags()
                | Qt.ItemIsUserCheckable
                | Qt.ItemIsAutoTristate
            )
            item.setCheckState(Qt.Unchecked)
            self.list_temi.addItem(item)
        self.list_temi.blockSignals(False)
        self.aggiorna_stato_temi()

    def filtra_layer(self, text):
        text_lower = text.lower()
        for i in range(self.list_layers.count()):
            item = self.list_layers.item(i)
            item.setHidden(text_lower not in item.text().lower())

    def filtra_temi(self, text):
        text_lower = text.lower()
        for i in range(self.list_temi.count()):
            item = self.list_temi.item(i)
            item.setHidden(text_lower not in item.text().lower())

    def aggiorna_stato_temi(self):
        selected_items = self.list_layers.selectedItems()
        self.list_temi.blockSignals(True)

        if not selected_items:
            for i in range(self.list_temi.count()):
                self.list_temi.item(i).setCheckState(Qt.Unchecked)
            self.list_temi.blockSignals(False)
            return

        selected_ids = [item.data(Qt.UserRole) for item in selected_items]
        tot = len(selected_ids)

        for i in range(self.list_temi.count()):
            item_tema = self.list_temi.item(i)
            tema_name = item_tema.data(Qt.UserRole)
            attivi = sum(1 for lid in selected_ids if tema_name in self.cache_layer_temi.get(lid, set()))

            if attivi == 0:
                item_tema.setCheckState(Qt.Unchecked)
            elif attivi == tot:
                item_tema.setCheckState(Qt.Checked)
            else:
                item_tema.setCheckState(Qt.PartiallyChecked)

        self.list_temi.blockSignals(False)

    def on_tema_item_changed(self, item):
        if item.checkState() == Qt.PartiallyChecked:
            return

        selected_items = self.list_layers.selectedItems()
        if not selected_items:
            return

        tema_name = item.data(Qt.UserRole)
        aggiungi = (item.checkState() == Qt.Checked)

        for li in selected_items:
            lid = li.data(Qt.UserRole)
            self.cache_layer_temi.setdefault(lid, set())
            if aggiungi:
                self.cache_layer_temi[lid].add(tema_name)
            else:
                self.cache_layer_temi[lid].discard(tema_name)

    def imposta_tutti_temi(self, aggiungi):
        selected_items = self.list_layers.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "Selezione mancante", "Seleziona prima almeno un layer a sinistra.")
            return

        selected_ids = [li.data(Qt.UserRole) for li in selected_items]
        self.list_temi.blockSignals(True)

        for i in range(self.list_temi.count()):
            item = self.list_temi.item(i)
            if not item.isHidden():
                tema_name = item.data(Qt.UserRole)
                for lid in selected_ids:
                    self.cache_layer_temi.setdefault(lid, set())
                    if aggiungi:
                        self.cache_layer_temi[lid].add(tema_name)
                    else:
                        self.cache_layer_temi[lid].discard(tema_name)

        self.list_temi.blockSignals(False)
        self.aggiorna_stato_temi()

    def annulla_modifiche(self):
        self._inizializza_cache()
        self.aggiorna_stato_temi()
        QMessageBox.information(self, "Annullato", "Modifiche in memoria annullate.")

    def crea_tema(self):
        nome, ok = QInputDialog.getText(self, "Nuovo Tema", "Nome del nuovo tema mappa:")
        if ok and nome.strip():
            nome = nome.strip()
            if self.themes.hasMapTheme(nome):
                QMessageBox.warning(self, "Errore", "Esiste gia un tema con questo nome.")
                return

            root = self.project.layerTreeRoot()
            model = iface.layerTreeView().layerTreeModel()
            rec = self.themes.createThemeFromCurrentState(root, model)
            self.themes.insert(nome, rec)
            self._inizializza_cache()
            self.carica_temi()
            QMessageBox.information(self, "Creato", f"Tema '{nome}' creato.")

    def elimina_tema(self):
        tema_names = sorted(self.themes.mapThemes())
        if not tema_names:
            QMessageBox.warning(self, "Attenzione", "Nessun tema presente nel progetto.")
            return

        tema_scelto, ok = QInputDialog.getItem(self, "Elimina Tema", "Seleziona il tema da eliminare:", tema_names, 0, False)
        if ok and tema_scelto:
            risposta = QMessageBox.question(
                self, "Conferma", f"Vuoi eliminare il tema '{tema_scelto}'?",
                QMessageBox.Yes | QMessageBox.No
            )
            if risposta == QMessageBox.Yes:
                self.themes.removeMapTheme(tema_scelto)
                for lid in self.cache_layer_temi:
                    self.cache_layer_temi[lid].discard(tema_scelto)
                self.carica_temi()
                QMessageBox.information(self, "Eliminato", f"Tema '{tema_scelto}' eliminato.")

    def salva_modifiche(self):
        root = self.project.layerTreeRoot()
        model = iface.layerTreeView().layerTreeModel()
        tema_names = sorted(self.themes.mapThemes())

        if not tema_names:
            QMessageBox.warning(self, "Attenzione", "Nessun tema presente nel progetto.")
            return

        for tema_name in tema_names:
            self.themes.applyTheme(tema_name, root, model)

            stack = list(root.children())
            while stack:
                child = stack.pop()
                if isinstance(child, QgsLayerTreeLayer):
                    layer = child.layer()
                    if layer:
                        visibile = tema_name in self.cache_layer_temi.get(layer.id(), set())
                        child.setItemVisibilityChecked(visibile)
                        if visibile:
                            parent = child.parent()
                            while parent and parent != root:
                                parent.setItemVisibilityChecked(True)
                                parent = parent.parent()
                elif hasattr(child, "children"):
                    stack.extend(child.children())

            rec = self.themes.createThemeFromCurrentState(root, model)
            self.themes.insert(tema_name, rec)

        iface.mapCanvas().refresh()
        QMessageBox.information(self, "Salvato", "Modifiche applicate ai temi del progetto.")


def run():
    if hasattr(iface, "maxxi_temi_layer_dlg") and iface.maxxi_temi_layer_dlg is not None:
        try:
            if iface.maxxi_temi_layer_dlg.isVisible():
                iface.maxxi_temi_layer_dlg.raise_()
                iface.maxxi_temi_layer_dlg.activateWindow()
                return
        except RuntimeError:
            pass

    iface.maxxi_temi_layer_dlg = GestoreLayerTemi(iface.mainWindow())
    iface.maxxi_temi_layer_dlg.show()


run()
