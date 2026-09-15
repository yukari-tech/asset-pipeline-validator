"""
アセットパイプライン バリデーター
====================================
指定フォルダ内のアセットファイル(テクスチャ・モデル)をスキャンし、
命名規則違反やテクスチャサイズの問題を検出するデスクトップツールです。
検出した命名規則違反は、ワンクリックでバッチリネームできます。

TAとして担当していたアセットパイプライン自動化の一例として、
実際の現場でよくある「命名規則チェック」「テクスチャサイズ検証」を
簡略化して再現したデモです。

起動方法:
    uv run python -m app.main
"""

import csv
import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.validator import Status, scan_directory

COLUMN_CHECK = 0
COLUMN_STATUS = 1
COLUMN_FILENAME = 2
COLUMN_CATEGORY = 3
COLUMN_ISSUES = 4
COLUMN_SUGGESTED = 5

STATUS_BG_COLORS = {
    Status.OK: QColor("#DFF3E3"),
    Status.WARNING: QColor("#FCF0CF"),
    Status.ERROR: QColor("#F8DCDA"),
}
STATUS_TEXT_COLORS = {
    Status.OK: QColor("#1F6B3A"),
    Status.WARNING: QColor("#8A6416"),
    Status.ERROR: QColor("#A3312B"),
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("アセットパイプライン バリデーター")
        self.resize(940, 560)

        self.results = []

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # --- フォルダ選択行 ---
        folder_row = QHBoxLayout()
        self.folder_edit = QLineEdit()
        self.folder_edit.setReadOnly(True)
        self.folder_edit.setPlaceholderText("スキャンするフォルダを選択してください(例: sample_assets)")
        browse_button = QPushButton("参照...")
        browse_button.clicked.connect(self.browse_folder)
        scan_button = QPushButton("スキャン")
        scan_button.clicked.connect(self.scan_folder)
        folder_row.addWidget(self.folder_edit)
        folder_row.addWidget(browse_button)
        folder_row.addWidget(scan_button)
        layout.addLayout(folder_row)

        # --- 結果テーブル ---
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["", "ステータス", "ファイル名", "種類", "問題点", "推奨ファイル名"]
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COLUMN_FILENAME, QHeaderView.Stretch)
        header.setSectionResizeMode(COLUMN_ISSUES, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        layout.addWidget(self.table)

        # --- 操作行 ---
        action_row = QHBoxLayout()
        self.summary_label = QLabel("フォルダを選択してスキャンしてください")
        rename_button = QPushButton("選択項目をリネーム")
        rename_button.clicked.connect(self.rename_selected)
        export_button = QPushButton("CSVに出力")
        export_button.clicked.connect(self.export_csv)
        action_row.addWidget(self.summary_label)
        action_row.addStretch()
        action_row.addWidget(rename_button)
        action_row.addWidget(export_button)
        layout.addLayout(action_row)

    def browse_folder(self):
        directory = QFileDialog.getExistingDirectory(self, "スキャンするフォルダを選択")
        if directory:
            self.folder_edit.setText(directory)

    def scan_folder(self):
        directory = self.folder_edit.text()
        if not directory or not os.path.isdir(directory):
            QMessageBox.warning(self, "エラー", "有効なフォルダを選択してください")
            return

        self.results = scan_directory(directory)
        self._populate_table()

    def _populate_table(self):
        self.table.setRowCount(len(self.results))
        ok_count = warning_count = error_count = 0

        for row, result in enumerate(self.results):
            check_item = QTableWidgetItem()
            can_fix = result.suggested_name is not None
            if can_fix:
                check_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                check_item.setCheckState(Qt.Checked)
            else:
                check_item.setFlags(Qt.NoItemFlags)
            self.table.setItem(row, COLUMN_CHECK, check_item)

            status_item = QTableWidgetItem(result.status.value)
            status_item.setBackground(STATUS_BG_COLORS[result.status])
            status_item.setForeground(STATUS_TEXT_COLORS[result.status])
            self.table.setItem(row, COLUMN_STATUS, status_item)

            self.table.setItem(row, COLUMN_FILENAME, QTableWidgetItem(result.filename))
            self.table.setItem(row, COLUMN_CATEGORY, QTableWidgetItem(result.category_label))
            self.table.setItem(row, COLUMN_ISSUES, QTableWidgetItem(" / ".join(result.issues)))
            self.table.setItem(
                row, COLUMN_SUGGESTED, QTableWidgetItem(result.suggested_name or "")
            )

            if result.status is Status.OK:
                ok_count += 1
            elif result.status is Status.WARNING:
                warning_count += 1
            else:
                error_count += 1

        self.summary_label.setText(
            f"合計 {len(self.results)}件  |  OK: {ok_count}  警告: {warning_count}  エラー: {error_count}"
        )

    def rename_selected(self):
        if not self.results:
            return

        renamed = 0
        failed = []
        for row, result in enumerate(self.results):
            check_item = self.table.item(row, COLUMN_CHECK)
            if check_item is None or check_item.checkState() != Qt.Checked:
                continue
            if not result.suggested_name:
                continue

            directory = os.path.dirname(result.path)
            new_path = os.path.join(directory, result.suggested_name)
            try:
                os.rename(result.path, new_path)
                renamed += 1
            except OSError as exc:
                failed.append(f"{result.filename}: {exc}")

        if failed:
            QMessageBox.warning(self, "一部失敗しました", "\n".join(failed))

        QMessageBox.information(self, "完了", f"{renamed}件のファイルをリネームしました")
        self.scan_folder()

    def export_csv(self):
        if not self.results:
            QMessageBox.warning(self, "エラー", "先にスキャンを実行してください")
            return

        path, _selected_filter = QFileDialog.getSaveFileName(
            self, "CSVを保存", "asset_report.csv", "CSV Files (*.csv)"
        )
        if not path:
            return

        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["ファイル名", "種類", "ステータス", "問題点", "推奨ファイル名"])
            for result in self.results:
                writer.writerow(
                    [
                        result.filename,
                        result.category_label,
                        result.status.value,
                        " / ".join(result.issues),
                        result.suggested_name or "",
                    ]
                )

        QMessageBox.information(self, "完了", f"CSVを書き出しました: {path}")


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
