#!/usr/bin/env python
import sys
import os
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QComboBox, QLabel, QFileDialog,
                             QMessageBox, QProgressBar, QGroupBox, QListWidget,
                             QAbstractItemView, QCheckBox, QPlainTextEdit)
from PyQt6.QtCore import Qt, QProcess
from PyQt6.QtGui import QIcon

class FfmpegSmartPro(QWidget):
    def __init__(self):
        super().__init__()
        # Справочник ограничений форматов
        self.format_limits = {
            'mp3': {
                'freqs': ['48000', '44100', '32000', '24000', '22050'],
                'bitrates': ['128k', '192k', '256k', '320k'],
                'lossless': False
            },
            'aac': {
                'freqs': ['44100', '48000', '88200', '96000'],
                'bitrates': ['128k', '192k', '256k', '320k'],
                'lossless': False
            },
            'opus': {
                'freqs': ['48000', '24000', '16000', '12000', '8000'],
                'bitrates': ['64k', '96k', '128k', '192k', '256k', '320k'],
                'lossless': False
            },
            'flac': {
                'freqs': ['44100', '48000', '88200', '96000', '192000'],
                'bitrates': ['Lossless'],
                'lossless': True
            },
            'wav': {
                'freqs': ['44100', '48000', '88200', '96000', '192000'],
                'bitrates': ['Uncompressed'],
                'lossless': True
            },
            'm4a': {
                'freqs': ['44100', '48000', '88200', '96000'],
                'bitrates': ['128k', '192k', '256k', '320k'],
                'lossless': False
            }
        }

        self.process = None
        self.queue = []
        self.output_dir = ""
        self.total_files = 0
        self.completed_count = 0
        self.init_ui()
        self.update_available_options()

    def init_ui(self):
        self.setWindowTitle('FFmpeg Batch Audio Smart Converter')
        self.setMinimumSize(750, 750)
        main_layout = QVBoxLayout()

        # --- Список файлов ---
        file_group = QGroupBox("Файлы для обработки")
        file_layout = QVBoxLayout()
        self.file_list = QListWidget()
        self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        btn_file_layout = QHBoxLayout()
        btn_add = QPushButton('Добавить файлы')
        btn_add.clicked.connect(self.browse_files)
        btn_clear = QPushButton('Очистить список')
        btn_clear.clicked.connect(self.file_list.clear)
        btn_file_layout.addWidget(btn_add)
        btn_file_layout.addWidget(btn_clear)
        file_layout.addWidget(self.file_list)
        file_layout.addLayout(btn_file_layout)
        file_group.setLayout(file_layout)
        main_layout.addWidget(file_group)

        # --- Папка сохранения ---
        out_group = QGroupBox("Место сохранения")
        out_layout = QHBoxLayout()
        self.lbl_out_path = QLabel("По умолчанию: рядом с исходниками")
        self.lbl_out_path.setWordWrap(True)
        btn_out = QPushButton("Выбрать папку")
        btn_out.clicked.connect(self.select_output_dir)
        out_layout.addWidget(self.lbl_out_path, 1)
        out_layout.addWidget(btn_out)
        out_group.setLayout(out_layout)
        main_layout.addWidget(out_group)

        # --- Параметры аудио ---
        settings_group = QGroupBox("Параметры кодирования")
        settings_layout = QVBoxLayout()

        row1 = QHBoxLayout()
        self.format_combo = QComboBox()
        self.format_combo.addItems(self.format_limits.keys())
        self.format_combo.currentTextChanged.connect(self.update_available_options)

        self.bitrate_combo = QComboBox()

        row1.addWidget(QLabel("Формат:"))
        row1.addWidget(self.format_combo)
        row1.addWidget(QLabel("Битрейт:"))
        row1.addWidget(self.bitrate_combo)
        settings_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.freq_combo = QComboBox()
        self.channels_combo = QComboBox()
        self.channels_combo.addItems(['1 (Mono)', '2 (Stereo)'])
        self.channels_combo.setCurrentIndex(1)

        row2.addWidget(QLabel("Частота (Hz):"))
        row2.addWidget(self.freq_combo)
        row2.addWidget(QLabel("Каналы:"))
        row2.addWidget(self.channels_combo)
        settings_layout.addLayout(row2)

        settings_group.setLayout(settings_layout)
        main_layout.addWidget(settings_group)

        # --- Лог и Прогресс ---
        log_group = QGroupBox("Лог работы")
        log_layout = QVBoxLayout()
        self.check_show_log = QCheckBox("Отображать подробности выполнения")
        self.check_show_log.setChecked(True)
        self.log_output = QPlainTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setStyleSheet("background-color: #1e1e1e; color: #00ff00; font-family: 'Monospace';")
        self.check_show_log.toggled.connect(self.log_output.setVisible)
        log_layout.addWidget(self.check_show_log)
        log_layout.addWidget(self.log_output)
        log_group.setLayout(log_layout)
        main_layout.addWidget(log_group)

        self.progress_bar = QProgressBar()
        main_layout.addWidget(self.progress_bar)

        self.btn_convert = QPushButton('Запустить пакетную обработку')
        self.btn_convert.setFixedHeight(50)
        self.btn_convert.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold;")
        self.btn_convert.clicked.connect(self.start_batch_conversion)
        main_layout.addWidget(self.btn_convert)

        self.setLayout(main_layout)
        self.setAcceptDrops(True)

    def update_available_options(self):
        fmt = self.format_combo.currentText()
        limits = self.format_limits.get(fmt)

        self.bitrate_combo.clear()
        self.bitrate_combo.addItems(limits['bitrates'])
        self.bitrate_combo.setEnabled(not limits['lossless'])

        current_freq = self.freq_combo.currentText()
        self.freq_combo.clear()
        self.freq_combo.addItems(limits['freqs'])

        index = self.freq_combo.findText(current_freq)
        if index != -1:
            self.freq_combo.setCurrentIndex(index)

    def select_output_dir(self):
        directory = QFileDialog.getExistingDirectory(self, "Выбрать папку")
        if directory:
            self.output_dir = directory
            self.lbl_out_path.setText(f"Сохранить в: {directory}")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls(): event.accept()
        else: event.ignore()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.isfile(path): self.file_list.addItem(path)

    def browse_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Выбрать файлы")
        if files: self.file_list.addItems(files)

    def start_batch_conversion(self):
        self.queue = [self.file_list.item(i).text() for i in range(self.file_list.count())]
        if not self.queue:
            QMessageBox.warning(self, "Ошибка", "Список файлов пуст")
            return

        self.total_files = len(self.queue)
        self.completed_count = 0
        self.log_output.clear()
        self.btn_convert.setEnabled(False)
        self.progress_bar.setMaximum(self.total_files)
        self.progress_bar.setValue(0)
        self.process_next()

    def process_next(self):
        if not self.queue:
            self.btn_convert.setEnabled(True)
            QMessageBox.information(self, "Готово", "Обработка всех файлов завершена")
            return

        input_path = self.queue.pop(0)
        fmt = self.format_combo.currentText()

        if self.output_dir:
            file_name = os.path.basename(input_path)
            output_path = os.path.join(self.output_dir, os.path.splitext(file_name)[0] + f".{fmt}")
        else:
            output_path = os.path.splitext(input_path)[0] + f"_converted.{fmt}"

        args = ['-i', input_path, '-vn', '-y']

        if not self.format_limits[fmt]['lossless']:
            args.extend(['-b:a', self.bitrate_combo.currentText()])
            if fmt == 'mp3': args.extend(['-acodec', 'libmp3lame'])

        args.extend(['-ar', self.freq_combo.currentText()])
        ch = '1' if '1' in self.channels_combo.currentText() else '2'
        args.extend(['-ac', ch])
        args.append(output_path)

        self.process = QProcess()
        self.process.readyReadStandardError.connect(lambda: self.log_output.appendPlainText(
            self.process.readAllStandardError().data().decode(errors='replace').strip()
        ))
        self.process.finished.connect(self.on_file_finished)
        self.process.start('ffmpeg', args)

    def on_file_finished(self):
        self.completed_count += 1
        self.progress_bar.setValue(self.completed_count)
        # Принудительное обновление интерфейса
        QApplication.processEvents()
        self.process_next()

if __name__ == '__main__':
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"
    app = QApplication(sys.argv)
    app.setDesktopFileName("ffmpeg-converter")
    #QIcon.setThemeName("Obsidian-Teal")
    gui = FfmpegSmartPro()
    gui.show()
    sys.exit(app.exec())
