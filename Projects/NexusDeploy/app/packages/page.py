from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QPushButton,
    QListWidget,
    QFormLayout,
    QFileDialog,
    QMessageBox,
    QHBoxLayout,
    QVBoxLayout,
    QComboBox,
    QCheckBox,
    QSpinBox,
    QGroupBox,
    QScrollArea,
)

from app.packages.storage import save_package_file

from app.packages.service import (
    add_package,
    get_packages,
    get_package,
    update_package,
    delete_package,
)


class PackagePage(QWidget):

    def __init__(self):

        super().__init__()

        self.setWindowTitle(
            "软件包管理"
        )

        self.resize(
            800,
            850
        )

        self.selected_file = None
        self.current_package_id = None
        self.create_ui()

    # ============================================================
    # UI
    # ============================================================

    def create_ui(self):

        main_layout = QVBoxLayout()

        # ========================================================
        # 滚动区域
        # ========================================================

        scroll = QScrollArea()

        scroll.setWidgetResizable(
            True
        )

        content = QWidget()

        content_layout = QVBoxLayout()

        # ========================================================
        # 1. 软件基本信息
        # ========================================================

        basic_group = QGroupBox(
            "软件基本信息"
        )

        basic_layout = QFormLayout()

        self.name_input = QLineEdit()

        self.version_input = QLineEdit()

        self.file_label = QLabel(
            "未选择文件"
        )

        select_btn = QPushButton(
            "选择 EXE"
        )

        select_btn.clicked.connect(
            self.select_file
        )

        file_layout = QHBoxLayout()

        file_layout.addWidget(
            self.file_label
        )

        file_layout.addWidget(
            select_btn
        )

        basic_layout.addRow(
            "软件名称",
            self.name_input
        )

        basic_layout.addRow(
            "版本",
            self.version_input
        )

        basic_layout.addRow(
            "安装包",
            file_layout
        )

        basic_group.setLayout(
            basic_layout
        )

        content_layout.addWidget(
            basic_group
        )

        # ========================================================
        # 2. 安装配置
        # ========================================================

        install_group = QGroupBox(
            "安装配置"
        )

        install_layout = QFormLayout()

        # 安装类型

        self.type_input = QComboBox()

        self.type_input.addItems(
            [
                "GUI",
                "SILENT",
                "COMMAND",
            ]
        )

        install_layout.addRow(
            "安装类型",
            self.type_input
        )

        # 安装策略

        self.install_strategy_input = QComboBox()

        self.install_strategy_input.addItems(
            [
                "auto",
                "silent",
                "gui",
                "manual",
                "script",
            ]
        )

        install_layout.addRow(
            "安装策略",
            self.install_strategy_input
        )

        # 安装命令

        self.command_input = QLineEdit()

        self.command_input.setPlaceholderText(
            "例如：setup.exe"
        )

        install_layout.addRow(
            "安装命令",
            self.command_input
        )

        # 安装参数

        self.args_input = QLineEdit()

        self.args_input.setPlaceholderText(
            "例如：/S /quiet /qn"
        )

        install_layout.addRow(
            "安装参数",
            self.args_input
        )

        # 管理员权限

        self.admin_input = QCheckBox(
            "需要管理员权限"
        )

        self.admin_input.setChecked(
            True
        )

        install_layout.addRow(
            "权限要求",
            self.admin_input
        )

        # 安装后命令

        self.post_command_input = QLineEdit()

        self.post_command_input.setPlaceholderText(
            "可选：安装完成后执行的命令"
        )

        install_layout.addRow(
            "安装后命令",
            self.post_command_input
        )

        install_group.setLayout(
            install_layout
        )

        content_layout.addWidget(
            install_group
        )

        # ========================================================
        # 3. 安装完成等待
        # ========================================================

        wait_group = QGroupBox(
            "安装完成等待"
        )

        wait_layout = QFormLayout()

        # 等待策略

        self.wait_strategy_input = QComboBox()

        self.wait_strategy_input.addItems(
            [
                "auto",
                "time",
                "process",
                "manual",
                "none",
            ]
        )

        wait_layout.addRow(
            "等待策略",
            self.wait_strategy_input
        )

        # 最大等待时间

        self.wait_time_input = QSpinBox()

        self.wait_time_input.setRange(
            0,
            86400
        )

        self.wait_time_input.setValue(
            300
        )

        self.wait_time_input.setSuffix(
            " 秒"
        )

        wait_layout.addRow(
            "最大等待时间",
            self.wait_time_input
        )

        # install_wait_type

        self.install_wait_type_input = QComboBox()

        self.install_wait_type_input.addItems(
            [
                "time",
                "process",
                "manual",
                "none",
            ]
        )

        wait_layout.addRow(
            "安装等待类型",
            self.install_wait_type_input
        )

        # 安装进程

        self.install_process_input = QLineEdit()

        self.install_process_input.setPlaceholderText(
            "例如：setup.exe"
        )

        wait_layout.addRow(
            "安装进程",
            self.install_process_input
        )

        wait_group.setLayout(
            wait_layout
        )

        content_layout.addWidget(
            wait_group
        )

        # ========================================================
        # 4. 安装结果验证
        # ========================================================

        verify_group = QGroupBox(
            "安装结果验证"
        )

        verify_layout = QFormLayout()

        # 验证策略

        self.verify_strategy_input = QComboBox()

        self.verify_strategy_input.addItems(
            [
                "none",
                "file",
                "process",
                "driver",
                "command",
                "multi",
            ]
        )

        self.verify_strategy_input.currentTextChanged.connect(
            self.update_verify_fields
        )

        verify_layout.addRow(
            "验证策略",
            self.verify_strategy_input
        )

        # 验证文件

        self.verify_file_input = QLineEdit()

        self.verify_file_input.setPlaceholderText(
            r"例如：C:\Program Files\xxx\xxx.exe"
        )

        verify_layout.addRow(
            "验证文件",
            self.verify_file_input
        )

        # 验证进程

        self.verify_process_input = QLineEdit()

        self.verify_process_input.setPlaceholderText(
            "例如：xxx.exe"
        )

        verify_layout.addRow(
            "验证进程",
            self.verify_process_input
        )

        # 验证驱动

        self.verify_driver_input = QLineEdit()

        self.verify_driver_input.setPlaceholderText(
            "例如：WorldCup_Device.inf"
        )

        verify_layout.addRow(
            "验证驱动",
            self.verify_driver_input
        )

        # 验证命令

        self.verify_command_input = QLineEdit()

        self.verify_command_input.setPlaceholderText(
            "例如：sc query xxx"
        )

        verify_layout.addRow(
            "验证命令",
            self.verify_command_input
        )

        # 日志文件

        self.log_file_input = QLineEdit()

        self.log_file_input.setPlaceholderText(
            "可选：安装日志文件"
        )

        verify_layout.addRow(
            "日志文件",
            self.log_file_input
        )

        verify_group.setLayout(
            verify_layout
        )

        content_layout.addWidget(
            verify_group
        )

        # ========================================================
        # 5. 上传
        # ========================================================

        upload_btn = QPushButton(
            "上传软件包"
        )

        upload_btn.clicked.connect(
            self.upload_package
        )

        content_layout.addWidget(
            upload_btn
        )

        # ========================================================
        # 6. 软件列表
        # ========================================================

        list_group = QGroupBox(
            "软件包列表"
        )

        list_layout = QVBoxLayout()

        self.package_list = QListWidget()

        self.package_list.currentRowChanged.connect(
            self.on_package_selected
        )

        list_layout.addWidget(
            self.package_list
        )

        # ========================================================
        # 软件包操作按钮
        # ========================================================

        package_btn_layout = QHBoxLayout()

        self.save_edit_btn = QPushButton(
            "保存修改"
        )

        self.save_edit_btn.clicked.connect(
            self.save_package_edit
        )

        self.delete_btn = QPushButton(
            "删除软件包"
        )

        self.delete_btn.clicked.connect(
            self.delete_selected_package
        )

        self.clear_edit_btn = QPushButton(
            "清空编辑"
        )

        self.clear_edit_btn.clicked.connect(
            self.clear_package_form
        )

        package_btn_layout.addWidget(
            self.save_edit_btn
        )

        package_btn_layout.addWidget(
            self.delete_btn
        )

        package_btn_layout.addWidget(
            self.clear_edit_btn
        )

        list_layout.addLayout(
            package_btn_layout
        )

        list_group.setLayout(
            list_layout
        )

        content_layout.addWidget(
            list_group
        )

        content_layout.addStretch()

        content.setLayout(
            content_layout
        )

        scroll.setWidget(
            content
        )

        main_layout.addWidget(
            scroll
        )

        self.setLayout(
            main_layout
        )

        # 初始刷新验证字段

        self.update_verify_fields(
            self.verify_strategy_input.currentText()
        )

        # 加载软件列表

        self.load_packages()

    # ============================================================
    # 选择文件
    # ============================================================

    def select_file(self):

        file_path, _ = QFileDialog.getOpenFileName(

            self,

            "选择软件文件",

            "",

            "EXE Files (*.exe)"
        )

        if file_path:

            self.selected_file = file_path

            self.file_label.setText(
                file_path
            )

            # 如果软件名称为空，则自动使用文件名

            if not self.name_input.text().strip():

                from pathlib import Path

                self.name_input.setText(
                    Path(file_path).stem
                )

    # ============================================================
    # 验证字段控制
    # ============================================================

    def update_verify_fields(self, verify_strategy):

        # 全部先启用

        self.verify_file_input.setEnabled(
            False
        )

        self.verify_process_input.setEnabled(
            False
        )

        self.verify_driver_input.setEnabled(
            False
        )

        self.verify_command_input.setEnabled(
            False
        )

        # file

        if verify_strategy == "file":

            self.verify_file_input.setEnabled(
                True
            )

        # process

        elif verify_strategy == "process":

            self.verify_process_input.setEnabled(
                True
            )

        # driver

        elif verify_strategy == "driver":

            self.verify_driver_input.setEnabled(
                True
            )

        # command

        elif verify_strategy == "command":

            self.verify_command_input.setEnabled(
                True
            )

        # multi

        elif verify_strategy == "multi":

            self.verify_file_input.setEnabled(
                True
            )

            self.verify_process_input.setEnabled(
                True
            )

            self.verify_driver_input.setEnabled(
                True
            )

            self.verify_command_input.setEnabled(
                True
            )

    # ============================================================
    # 上传软件包
    # ============================================================

    def upload_package(self):

        if self.selected_file is None:

            QMessageBox.warning(

                self,

                "提示",

                "请选择软件文件"
            )

            return

        # --------------------------------------------------------
        # 基本信息检查
        # --------------------------------------------------------

        name = self.name_input.text().strip()

        if not name:

            QMessageBox.warning(

                self,

                "提示",

                "请输入软件名称"
            )

            return

        # --------------------------------------------------------
        # 保存安装包
        # --------------------------------------------------------

        file_info = save_package_file(
            self.selected_file
        )

        # --------------------------------------------------------
        # 构造完整 Package 数据
        # --------------------------------------------------------

        data = {

            # 基本信息

            "name":
                name,

            "version":
                self.version_input.text().strip(),

            "file_name":
                file_info["file_name"],

            "saved_name":
                file_info["saved_name"],

            "file_path":
                file_info["file_path"],

            "file_size":
                file_info["file_size"],

            "package_type":
                "exe",

            # 安装配置

            "install_type":
                self.type_input.currentText(),

            "install_strategy":
                self.install_strategy_input.currentText(),

            "install_command":
                self.command_input.text().strip(),

            "install_args":
                self.args_input.text().strip(),

            "require_admin":
                1 if self.admin_input.isChecked() else 0,

            "post_install_command":
                self.post_command_input.text().strip(),

            # 等待配置

            "wait_time":
                self.wait_time_input.value(),

            "install_wait_type":
                self.install_wait_type_input.currentText(),

            "wait_strategy":
                self.wait_strategy_input.currentText(),

            "install_process":
                self.install_process_input.text().strip(),

            # 验证配置

            "verify_strategy":
                self.verify_strategy_input.currentText(),

            "verify_type":
                self.verify_strategy_input.currentText(),

            "verify_file":
                self.verify_file_input.text().strip(),

            "verify_process":
                self.verify_process_input.text().strip(),

            "verify_driver":
                self.verify_driver_input.text().strip(),

            "verify_command":
                self.verify_command_input.text().strip(),

            "log_file":
                self.log_file_input.text().strip(),
        }

        # --------------------------------------------------------
        # 写入数据库
        # --------------------------------------------------------

        package = add_package(
            data
        )

        if package is None:

            QMessageBox.critical(

                self,

                "错误",

                "软件包保存失败"
            )

            return

        # --------------------------------------------------------
        # 成功
        # --------------------------------------------------------

        QMessageBox.information(

            self,

            "成功",

            f"软件包上传成功\n\n"
            f"软件名称：{package.name}\n"
            f"软件版本：{package.version}\n"
            f"软件包 ID：{package.id}"
        )

        # --------------------------------------------------------
        # 清空当前选择
        # --------------------------------------------------------

        self.selected_file = None
        
        self.file_label.setText(
            "未选择文件"
        )

        # --------------------------------------------------------
        # 刷新列表
        # --------------------------------------------------------

        self.package_list.clear()

        self.load_packages()

    # ============================================================
    # 加载软件包
    # ============================================================

    def load_packages(self):

        packages = get_packages()

        for p in packages:

            self.package_list.addItem(

                f"[{p.id}] "
                f"{p.name} "
                f"{p.version}    "
                f"{p.install_strategy}    "
                f"{p.verify_strategy}"
            )
    # ============================================================
    # 选择软件包
    # ============================================================

    def on_package_selected(self, row):

        if row < 0:
            return

        packages = get_packages()

        if row >= len(packages):
            return

        package = packages[row]

        self.current_package_id = package.id

        # ========================================================
        # 基本信息
        # ========================================================

        self.name_input.setText(
            package.name or ""
        )

        self.version_input.setText(
            package.version or ""
        )

        self.selected_file = None

        self.file_label.setText(
            package.file_name or "已保存软件包"
        )

        # ========================================================
        # 安装配置
        # ========================================================

        self.set_combo_value(
            self.type_input,
            package.install_type
        )

        self.set_combo_value(
            self.install_strategy_input,
            package.install_strategy
        )

        self.command_input.setText(
            package.install_command or ""
        )

        self.args_input.setText(
            package.install_args or ""
        )

        self.admin_input.setChecked(
            bool(package.require_admin)
        )

        self.post_command_input.setText(
            package.post_install_command or ""
        )

        # ========================================================
        # 等待配置
        # ========================================================

        self.wait_time_input.setValue(
            package.wait_time or 0
        )

        self.set_combo_value(
            self.install_wait_type_input,
            package.install_wait_type
        )

        self.set_combo_value(
            self.wait_strategy_input,
            package.wait_strategy
        )

        self.install_process_input.setText(
            package.install_process or ""
        )

        # ========================================================
        # 验证配置
        # ========================================================

        verify_strategy = (
            package.verify_strategy
            or package.verify_type
            or "none"
        )

        self.set_combo_value(
            self.verify_strategy_input,
            verify_strategy
        )

        self.verify_file_input.setText(
            package.verify_file or ""
        )

        self.verify_process_input.setText(
            package.verify_process or ""
        )

        self.verify_driver_input.setText(
            package.verify_driver or ""
        )

        self.verify_command_input.setText(
            package.verify_command or ""
        )

        self.log_file_input.setText(
            package.log_file or ""
        )

        self.update_verify_fields(
            verify_strategy
        )

    # ============================================================
    # 设置 ComboBox
    # ============================================================

    def set_combo_value(self, combo, value):

        if value is None:
            return

        value = str(value)

        index = combo.findText(
            value,
            Qt.MatchFixedString
        )

        if index < 0:

            # 兼容数据库中的大小写差异
            value_lower = value.lower()

            for i in range(combo.count()):

                if combo.itemText(i).lower() == value_lower:

                    index = i
                    break

        if index >= 0:

            combo.setCurrentIndex(
                index
            )

    # ============================================================
    # 保存软件包修改
    # ============================================================

    def save_package_edit(self):

        if self.current_package_id is None:

            QMessageBox.warning(
                self,
                "提示",
                "请先从软件包列表中选择一个软件包"
            )

            return

        package = get_package(
            self.current_package_id
        )

        if package is None:

            QMessageBox.warning(
                self,
                "提示",
                "软件包不存在，可能已经被删除"
            )

            self.load_packages()

            return

        name = self.name_input.text().strip()

        if not name:

            QMessageBox.warning(
                self,
                "提示",
                "软件名称不能为空"
            )

            return

        data = {

            "name":
                name,

            "version":
                self.version_input.text().strip(),

            "package_type":
                "exe",

            # ====================================================
            # 安装
            # ====================================================

            "install_type":
                self.type_input.currentText(),

            "install_strategy":
                self.install_strategy_input.currentText(),

            "install_command":
                self.command_input.text().strip(),

            "install_args":
                self.args_input.text().strip(),

            "require_admin":
                1 if self.admin_input.isChecked() else 0,

            "post_install_command":
                self.post_command_input.text().strip(),

            # ====================================================
            # 等待
            # ====================================================

            "wait_time":
                self.wait_time_input.value(),

            "install_wait_type":
                self.install_wait_type_input.currentText(),

            "wait_strategy":
                self.wait_strategy_input.currentText(),

            "install_process":
                self.install_process_input.text().strip(),

            # ====================================================
            # 验证
            # ====================================================

            "verify_strategy":
                self.verify_strategy_input.currentText(),

            "verify_type":
                self.verify_strategy_input.currentText(),

            "verify_file":
                self.verify_file_input.text().strip(),

            "verify_process":
                self.verify_process_input.text().strip(),

            "verify_driver":
                self.verify_driver_input.text().strip(),

            "verify_command":
                self.verify_command_input.text().strip(),

            "log_file":
                self.log_file_input.text().strip(),
        }

        updated = update_package(
            self.current_package_id,
            data
        )

        if updated is None:

            QMessageBox.critical(
                self,
                "错误",
                "软件包修改失败"
            )

            return

        QMessageBox.information(
            self,
            "成功",
            f"软件包修改成功\n\n"
            f"软件名称：{updated.name}\n"
            f"软件版本：{updated.version}\n"
            f"软件包 ID：{updated.id}"
        )

        self.load_packages()

    # ============================================================
    # 删除软件包
    # ============================================================

    def delete_selected_package(self):

        if self.current_package_id is None:

            QMessageBox.warning(
                self,
                "提示",
                "请先选择一个软件包"
            )

            return

        package = get_package(
            self.current_package_id
        )

        if package is None:

            QMessageBox.warning(
                self,
                "提示",
                "软件包不存在"
            )

            self.load_packages()

            return

        result = QMessageBox.question(

            self,

            "确认删除",

            f"确定要删除软件包吗？\n\n"
            f"ID：{package.id}\n"
            f"名称：{package.name}\n"
            f"版本：{package.version}",

            QMessageBox.Yes | QMessageBox.No,

            QMessageBox.No
        )

        if result != QMessageBox.Yes:
            return

        success = delete_package(
            self.current_package_id
        )

        if not success:

            QMessageBox.critical(
                self,
                "错误",
                "软件包删除失败"
            )

            return

        QMessageBox.information(
            self,
            "成功",
            "软件包删除成功"
        )

        self.current_package_id = None

        self.clear_package_form()

        self.package_list.clear()

        self.load_packages()

    # ============================================================
    # 清空编辑表单
    # ============================================================

    def clear_package_form(self):

        self.current_package_id = None

        self.selected_file = None

        self.name_input.clear()

        self.version_input.clear()

        self.file_label.setText(
            "未选择文件"
        )

        self.type_input.setCurrentIndex(
            0
        )

        self.install_strategy_input.setCurrentIndex(
            0
        )

        self.command_input.clear()

        self.args_input.clear()

        self.admin_input.setChecked(
            True
        )

        self.post_command_input.clear()

        self.wait_strategy_input.setCurrentIndex(
            0
        )

        self.wait_time_input.setValue(
            300
        )

        self.install_wait_type_input.setCurrentIndex(
            0
        )

        self.install_process_input.clear()

        self.verify_strategy_input.setCurrentIndex(
            0
        )

        self.verify_file_input.clear()

        self.verify_process_input.clear()

        self.verify_driver_input.clear()

        self.verify_command_input.clear()

        self.log_file_input.clear()

        self.update_verify_fields(
            self.verify_strategy_input.currentText()
        )