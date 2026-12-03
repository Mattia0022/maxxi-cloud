# -*- coding: utf-8 -*-
from qgis.utils import iface
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
    QListWidget, QListWidgetItem, QMessageBox, QLabel,
    QAbstractItemView
)
from qgis.gui import QgsMapToolEmitPoint
from qgis.core import (
    QgsProject,
    QgsLayoutItemMap,
    QgsRectangle,
    QgsCoordinateTransform
)


class ListaLayoutSelezionabile(QListWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(False)
        self._drag_selecting = False
        self._drag_mode_select = True
        self._drag_anchor_row = -1

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not (event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
            item = self.itemAt(event.pos())
            if item is not None:
                self._drag_selecting = True
                self._drag_anchor_row = self.row(item)
                self._drag_mode_select = not item.isSelected()
                self.setCurrentItem(item)
                item.setSelected(self._drag_mode_select)
                event.accept()
                return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_selecting and (event.buttons() & Qt.LeftButton):
            item = self.itemAt(event.pos())
            if item is not None:
                curr_row = self.row(item)
                start_row = min(self._drag_anchor_row, curr_row)
                end_row = max(self._drag_anchor_row, curr_row)
                self.blockSignals(True)
                for r in range(start_row, end_row + 1):
                    row_item = self.item(r)
                    if row_item is not None:
                        row_item.setSelected(self._drag_mode_select)
                self.blockSignals(False)
                self.itemSelectionChanged.emit()
                event.accept()
                return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._drag_selecting:
            self._drag_selecting = False
            self._drag_anchor_row = -1
            event.accept()
            return

        super().mouseReleaseEvent(event)


class SelezionaLayoutDialog(QDialog):

    def __init__(self, layouts, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Seleziona Layout da Centrare")
        self.resize(450, 360)
        self.setStyleSheet("font-size: 11pt;")

        layout_ui = QVBoxLayout(self)
        layout_ui.setSpacing(10)

        layout_ui.addWidget(QLabel("<b>Seleziona i layout:</b>"))

        self.list_layouts = ListaLayoutSelezionabile()
        self.list_layouts.setSelectionMode(QAbstractItemView.ExtendedSelection)
        for layout in layouts:
            item = QListWidgetItem(layout.name())
            item.setData(Qt.UserRole, layout)
            item.setFlags(
                item.flags()
                | Qt.ItemIsUserCheckable
                | Qt.ItemIsEnabled
                | Qt.ItemIsSelectable
            )
            item.setCheckState(Qt.Unchecked)
            self.list_layouts.addItem(item)

        self.list_layouts.clearSelection()
        self.list_layouts.itemSelectionChanged.connect(self._sincronizza_spunte_con_selezione)
        layout_ui.addWidget(self.list_layouts)

        lay_sel = QHBoxLayout()
        btn_tutti = QPushButton("Seleziona Tutti")
        btn_tutti.clicked.connect(lambda: self._imposta_tutti(True))
        btn_nessuno = QPushButton("Deseleziona Tutti")
        btn_nessuno.clicked.connect(lambda: self._imposta_tutti(False))
        lay_sel.addWidget(btn_tutti)
        lay_sel.addWidget(btn_nessuno)
        layout_ui.addLayout(lay_sel)

        lay_azioni = QHBoxLayout()
        lay_azioni.addStretch()

        btn_annulla = QPushButton("Annulla")
        btn_annulla.clicked.connect(self.reject)
        lay_azioni.addWidget(btn_annulla)

        btn_conferma = QPushButton("Centra Selezionati")
        btn_conferma.setStyleSheet("font-weight: bold; padding: 6px 12px;")
        btn_conferma.clicked.connect(self.accept)
        lay_azioni.addWidget(btn_conferma)

        layout_ui.addLayout(lay_azioni)

    def _sincronizza_spunte_con_selezione(self):
        self.list_layouts.blockSignals(True)
        for i in range(self.list_layouts.count()):
            item = self.list_layouts.item(i)
            item.setCheckState(Qt.Checked if item.isSelected() else Qt.Unchecked)
        self.list_layouts.blockSignals(False)

    def _imposta_tutti(self, checked):
        self.list_layouts.blockSignals(True)
        if checked:
            self.list_layouts.selectAll()
            stato = Qt.Checked
        else:
            self.list_layouts.clearSelection()
            stato = Qt.Unchecked
        for i in range(self.list_layouts.count()):
            self.list_layouts.item(i).setCheckState(stato)
        self.list_layouts.blockSignals(False)

    def get_selected_layouts(self):
        selezionati = [
            item.data(Qt.UserRole)
            for item in self.list_layouts.selectedItems()
        ]
        return selezionati


class SelezionaPunto(QgsMapToolEmitPoint):

    def __init__(self, canvas):
        super().__init__(canvas)
        self.canvas = canvas

    def canvasReleaseEvent(self, event):
        if event.button() == Qt.RightButton:
            self.canvas.unsetMapTool(self)
            print("Selezione annullata con tasto destro.")
            return

        punto = self.toMapCoordinates(event.pos())
        x = punto.x()
        y = punto.y()
        crs_authid = QgsProject.instance().crs().authid()

        print("")
        print("==============================================")
        print("PUNTO SELEZIONATO")
        print("X =", x)
        print("Y =", y)
        print("CRS =", crs_authid)
        print("==============================================")

        risposta = QMessageBox.question(
            iface.mainWindow(),
            "Punto di centratura",
            (
                "Hai selezionato il seguente punto:\n\n"
                f"X = {x:.3f}\n"
                f"Y = {y:.3f}\n\n"
                f"CRS = {crs_authid}\n\n"
                "Vuoi scegliere quali layout centrare su questo punto?"
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes
        )

        if risposta == QMessageBox.Yes:
            layouts_disponibili = QgsProject.instance().layoutManager().layouts()
            if not layouts_disponibili:
                QMessageBox.information(
                    iface.mainWindow(),
                    "Nessun layout",
                    "Non ci sono layout di stampa nel progetto corrente."
                )
                self.canvas.unsetMapTool(self)
                return

            dlg = SelezionaLayoutDialog(layouts_disponibili, iface.mainWindow())
            if dlg.exec_() == QDialog.Accepted:
                layouts_scelti = dlg.get_selected_layouts()
                if not layouts_scelti:
                    QMessageBox.information(
                        iface.mainWindow(),
                        "Nessuna selezione",
                        "Non hai selezionato alcun layout."
                    )
                    return

                centra_layout_selezionati(punto, layouts_scelti)
                self.canvas.unsetMapTool(self)
            else:
                print("Scelta layout annullata.")
        else:
            print("Selezione annullata. Clicca nuovamente sulla mappa (tasto destro per uscire).")


def centra_layout_selezionati(punto_progetto, layouts_selezionati):
    project = QgsProject.instance()
    crs_progetto = project.crs()

    n_layout = 0
    n_mappe = 0
    n_saltate_atlante = 0

    for layout in layouts_selezionati:
        n_layout += 1

        for item in layout.items():
            if not isinstance(item, QgsLayoutItemMap):
                continue

            if item.atlasDriven():
                n_saltate_atlante += 1
                continue

            extent = item.extent()
            width = extent.width()
            height = extent.height()

            crs_mappa = item.crs()
            if not crs_mappa.isValid():
                crs_mappa = crs_progetto

            if crs_progetto != crs_mappa:
                transform = QgsCoordinateTransform(crs_progetto, crs_mappa, project)
                punto_mappa = transform.transform(punto_progetto)
            else:
                punto_mappa = punto_progetto

            nuova_estensione = QgsRectangle(
                punto_mappa.x() - width / 2.0,
                punto_mappa.y() - height / 2.0,
                punto_mappa.x() + width / 2.0,
                punto_mappa.y() + height / 2.0
            )

            item.setExtent(nuova_estensione)
            item.refresh()
            n_mappe += 1

    project.setDirty(True)

    msg = (
        "CENTRATURA COMPLETATA\n\n"
        f"Layout elaborati: {n_layout}\n"
        f"Mappe centrate: {n_mappe}\n"
        f"Mappe atlante saltate: {n_saltate_atlante}\n\n"
        "La scala originale delle mappe NON e stata modificata."
    )

    QMessageBox.information(iface.mainWindow(), "Operazione completata", msg)

    print("")
    print("==============================================")
    print("CENTRATURA COMPLETATA")
    print("==============================================")
    print("Layout elaborati:", n_layout)
    print("Mappe centrate:", n_mappe)
    print("Mappe atlante saltate:", n_saltate_atlante)
    print("==============================================")


def run():
    canvas = iface.mapCanvas()
    tool = SelezionaPunto(canvas)
    iface._strumento_centratura = tool
    canvas.setMapTool(tool)

    print("")
    print("==============================================")
    print("SELEZIONE PUNTO DI CENTRATURA")
    print("==============================================")
    print("Clicca sulla mappa nel punto desiderato (tasto destro per annullare).")
    print("==============================================")


run()
