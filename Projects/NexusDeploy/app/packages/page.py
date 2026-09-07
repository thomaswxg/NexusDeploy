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
    QComboBox
)


from app.packages.storage import save_package_file

from app.packages.service import (
    add_package,
    get_packages
)



class PackagePage(QWidget):


    def __init__(self):

        super().__init__()


        self.setWindowTitle(
            "软件包管理"
        )


        self.resize(
            600,
            600
        )


        self.selected_file = None


        self.create_ui()



    def create_ui(self):


        layout = QFormLayout()


        self.package_list = QListWidget()


        self.name_input = QLineEdit()


        self.version_input = QLineEdit()


        self.command_input = QLineEdit()

        self.type_input = QComboBox()

        self.type_input.addItems(
            [
                "GUI",
                "SILENT",
                "COMMAND"
            ]
        )

        self.command_input.setPlaceholderText(
            "安装参数，例如 /S /quiet /qn"
        )

        layout.addWidget(
            QLabel("安装参数")
        )

        layout.addWidget(
            self.command_input
        )
        
        self.file_label = QLabel(
            "未选择文件"
        )

        layout.addRow(
            "安装类型",
            self.type_input
        )

        layout.addRow(
            "软件名称",
            self.name_input
        )


        layout.addRow(
            "版本",
            self.version_input
        )


        layout.addRow(
            "安装命令",
            self.command_input
        )


        select_btn = QPushButton(
            "选择EXE"
        )


        select_btn.clicked.connect(
            self.select_file
        )


        upload_btn = QPushButton(
            "上传软件包"
        )


        upload_btn.clicked.connect(
            self.upload_package
        )


        button_layout = QHBoxLayout()


        button_layout.addWidget(
            select_btn
        )


        button_layout.addWidget(
            upload_btn
        )


        layout.addRow(
            self.file_label
        )


        layout.addRow(
            button_layout
        )


        layout.addRow(
            "软件列表",
            self.package_list
        )


        self.load_packages()


        self.setLayout(
            layout
        )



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



    def upload_package(self):


        if self.selected_file is None:


            QMessageBox.warning(

                self,

                "提示",

                "请选择EXE文件"

            )

            return



        file_info = save_package_file(

            self.selected_file

        )



        data = {


            "name":
            self.name_input.text(),


            "version":
            self.version_input.text(),


            "file_name":
            file_info["file_name"],

            "saved_name":
            file_info["saved_name"],


            "file_path":
            file_info["file_path"],


            "file_size":
            file_info["file_size"],


            "install_command":
            self.command_input.text(),

            "install_type":
            self.type_input.currentText()

        }



        add_package(
            data
        )



        QMessageBox.information(

            self,

            "成功",

            "软件包上传成功"

        )


        self.package_list.clear()


        self.load_packages()



    def load_packages(self):


        packages = get_packages()


        for p in packages:


            self.package_list.addItem(

                f"{p.name}  {p.file_name}"

            )