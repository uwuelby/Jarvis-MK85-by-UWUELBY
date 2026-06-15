from PyQt6 import QtWidgets, QtCore, QtGui
from .globe import GlobeWidget
from . import commands
import threading
from pynput import keyboard
import datetime

KEY_ROWS = [
    ["ESC","F1","F2","F3","F4","F5","F6","F7","F8","F9","F10","F11","F12"],
    ["`","1","2","3","4","5","6","7","8","9","0","-","=","BACK"],
    ["TAB","Q","W","E","R","T","Y","U","I","O","P","[","]","\\"],
    ["CAPS","A","S","D","F","G","H","J","K","L",";","'","ENTER"],
    ["SHIFT","Z","X","C","V","B","N","M",",",".","/","SHIFT"],
    ["CTRL","WIN","ALT","SPACE","ALT","FN","CTRL"]
]

NEON_STYLE = """
QWidget{background:#04101d; color:#d4f5ff}
QFrame#panel{background:#081a2a; border:1px solid rgba(0,212,255,0.12); border-radius:12px}
QPushButton{color:#d4f5ff; background:#07121f; border:2px solid rgba(0,212,255,0.14); border-radius:12px; min-height:48px}
QPushButton#accent{color:#001518; background:qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00d4ff, stop:1 #0073ff);}
QPushButton:hover{background:rgba(0,212,255,0.12)}
QLineEdit{background:#061421; border:1px solid rgba(255,255,255,0.08); color:#e7f7ff; padding:8px; border-radius:10px}
QTextEdit{background:#061421; border:1px solid rgba(255,255,255,0.08); border-radius:12px; color:#d4f5ff}
QLabel{color:#d4f5ff}
"""

class JarvisInterface(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("J.A.R.V.I.S. Kali Hub")
        self.resize(1280, 820)
        self.setStyleSheet(NEON_STYLE)

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)

        main_layout = QtWidgets.QVBoxLayout(central)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(14,14,14,14)

        main_layout.addWidget(self._build_header())

        body_layout = QtWidgets.QHBoxLayout()
        body_layout.setSpacing(12)
        body_layout.addLayout(self._build_left_panel(), stretch=2)
        body_layout.addLayout(self._build_center_panel(), stretch=3)
        body_layout.addLayout(self._build_right_panel(), stretch=2)
        main_layout.addLayout(body_layout)
        main_layout.addLayout(self._build_keyboard_panel())

        self._start_listeners()
        self.append_log("J.A.R.V.I.S. interface ready.")

    def _build_header(self):
        panel = QtWidgets.QFrame()
        panel.setObjectName('panel')
        layout = QtWidgets.QHBoxLayout(panel)
        label = QtWidgets.QLabel("J.A.R.V.I.S. Kali Hub")
        label.setFont(QtGui.QFont('Segoe UI', 16, QtGui.QFont.Weight.Bold))
        layout.addWidget(label)
        layout.addStretch()
        self.status_label = QtWidgets.QLabel("Status: starting...")
        layout.addWidget(self.status_label)
        return panel

    def _build_left_panel(self):
        layout = QtWidgets.QVBoxLayout()
        layout.setSpacing(10)

        self.command_log = QtWidgets.QTextEdit()
        self.command_log.setReadOnly(True)
        self.command_log.setPlaceholderText("Command output and events...")
        self.command_log.setFixedHeight(260)
        layout.addWidget(self.command_log)

        buttons = QtWidgets.QHBoxLayout()
        self.kali_button = QtWidgets.QPushButton("KALI")
        self.kali_button.setObjectName('accent')
        self.kali_button.clicked.connect(self.on_kali)
        self.block_button = QtWidgets.QPushButton("BLOCK")
        self.block_button.clicked.connect(self.on_block)
        buttons.addWidget(self.kali_button)
        buttons.addWidget(self.block_button)
        layout.addLayout(buttons)

        actions = QtWidgets.QHBoxLayout()
        self.exploit_button = QtWidgets.QPushButton("EXPLOIT")
        self.exploit_button.clicked.connect(lambda: self.run_action('exploit'))
        self.stealth_button = QtWidgets.QPushButton("STEALTH")
        self.stealth_button.clicked.connect(lambda: self.run_action('stealth'))
        self.builder_button = QtWidgets.QPushButton("BUILDER")
        self.builder_button.clicked.connect(lambda: self.run_action('builder'))
        actions.addWidget(self.exploit_button)
        actions.addWidget(self.stealth_button)
        actions.addWidget(self.builder_button)
        layout.addLayout(actions)

        node_card = QtWidgets.QFrame()
        node_card.setObjectName('panel')
        node_layout = QtWidgets.QVBoxLayout(node_card)
        node_layout.addWidget(QtWidgets.QLabel("Active Kali Nodes"))
        self.nodes_list = QtWidgets.QListWidget()
        self.nodes_list.addItems(["nmap","hydra","sqlmap","osint"])
        node_layout.addWidget(self.nodes_list)
        layout.addWidget(node_card)

        return layout

    def _build_center_panel(self):
        layout = QtWidgets.QVBoxLayout()
        self.globe = GlobeWidget()
        self.globe.setMinimumHeight(420)
        layout.addWidget(self.globe)
        self.last_key_label = QtWidgets.QLabel("Last key: -")
        self.last_key_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.last_key_label.setStyleSheet("color:#7df1ff; font-size:13px;")
        self.last_key_label.setFixedHeight(28)
        layout.addWidget(self.last_key_label)
        return layout

    def _build_right_panel(self):
        layout = QtWidgets.QVBoxLayout()
        layout.setSpacing(10)

        status_card = QtWidgets.QFrame()
        status_card.setObjectName('panel')
        status_layout = QtWidgets.QVBoxLayout(status_card)
        status_layout.addWidget(QtWidgets.QLabel("Connection Status"))
        self.connection_label = QtWidgets.QLabel("Kali SSH: unknown")
        status_layout.addWidget(self.connection_label)
        self.ready_label = QtWidgets.QLabel("Ready for commands.")
        status_layout.addWidget(self.ready_label)
        layout.addWidget(status_card)

        info_card = QtWidgets.QFrame()
        info_card.setObjectName('panel')
        info_layout = QtWidgets.QVBoxLayout(info_card)
        info_layout.addWidget(QtWidgets.QLabel("Live Pipeline"))
        self.pipeline_label = QtWidgets.QLabel("No active command.")
        info_layout.addWidget(self.pipeline_label)
        layout.addWidget(info_card)

        return layout

    def _build_keyboard_panel(self):
        layout = QtWidgets.QVBoxLayout()
        keyboard_card = QtWidgets.QFrame()
        keyboard_card.setObjectName('panel')
        grid = QtWidgets.QGridLayout(keyboard_card)
        grid.setSpacing(6)
        self.key_labels = {}

        for row, keys in enumerate(KEY_ROWS):
            for col, key in enumerate(keys):
                label = QtWidgets.QLabel(key)
                label.setFixedSize(54, 42)
                label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
                label.setStyleSheet("background:#061421; border:1px solid rgba(255,255,255,0.08); border-radius:6px;")
                grid.addWidget(label, row, col, 1, 1)
                self.key_labels[key] = label

        layout.addWidget(keyboard_card)
        return layout

    def _start_listeners(self):
        self._active_keys = set()
        listener = keyboard.Listener(on_press=self._on_key)
        listener.start()
        self._flash_timer = QtCore.QTimer(self)
        self._flash_timer.timeout.connect(self._clear_key_highlights)
        self._flash_timer.start(260)

    def _on_key(self, key):
        try:
            key_name = key.char.upper()
        except AttributeError:
            key_name = str(key).upper().replace('KEY_', '')
        if key_name == ' ':
            key_name = 'SPACE'
        self._highlight_key(key_name)

    def _highlight_key(self, name: str):
        if name in self.key_labels:
            label = self.key_labels[name]
            label.setStyleSheet("background:#00d4ff; color:#001518; border:2px solid #7df1ff; border-radius:6px;")
            self._active_keys.add(name)
        self.last_key_label.setText(f"Last key: {name}")

    def _clear_key_highlights(self):
        if not self._active_keys:
            return
        for name in list(self._active_keys):
            label = self.key_labels.get(name)
            if label:
                label.setStyleSheet("background:#061421; border:1px solid rgba(255,255,255,0.08); border-radius:6px;")
        self._active_keys.clear()

    def on_kali(self):
        menu = QtWidgets.QMenu(self)
        menu.addAction("nmap", lambda: self.run_action('nmap'))
        menu.addAction("hydra", lambda: self.run_action('hydra'))
        menu.addAction("sqlmap", lambda: self.run_action('sqlmap'))
        menu.addAction("osint", lambda: self.run_action('osint'))
        menu.exec(QtGui.QCursor.pos())

    def on_block(self):
        result = commands.block_mode()
        self.append_log(result)
        self.status_label.setText("Status: blocked")
        self.pipeline_label.setText("All Kali processes stopped.")

    def run_action(self, name: str):
        self.append_log(f"Starting {name}...")
        self.pipeline_label.setText(f"Launching {name}...")
        thread = threading.Thread(target=self._execute_action, args=(name,), daemon=True)
        thread.start()

    def _execute_action(self, name: str):
        output = commands.execute_action(name, simulate=False)
        self.append_log(output)
        self.pipeline_label.setText(f"Last command: {name}")

    def append_log(self, message: str):
        timestamp = datetime.datetime.now().strftime('%H:%M:%S')
        self.command_log.append(f"[{timestamp}] {message}")
        scrollbar = self.command_log.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def set_connection_status(self, text: str):
        self.connection_label.setText(text)
        self.status_label.setText(f"Status: {text.split(':')[0]}")
